<#
.SYNOPSIS
Windows dependency check and project-local setup for Town Story Engine.

.DESCRIPTION
Default (no arguments): check-only. Reports missing tools without writing files, downloading, or installing.
Explicit setup (-Setup): creates or reuses a project-local .venv, installs requirements.txt inside .venv,
creates missing settings.json/keys.env without overwriting existing files, and asks before installing
missing system tools via WinGet. Never activates .venv, never installs packages globally, and never
changes Windows execution policy.

.EXAMPLE
powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1
powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup
powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup -RenderDevice cpu
powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup -InstallSystemTools
powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup -Kokoro
#>
[CmdletBinding()]
param(
    [switch]$Setup,
    [switch]$InstallSystemTools,
    [switch]$Kokoro,
    [ValidateSet("", "auto", "gpu", "cpu")]
    [string]$RenderDevice = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Root = $PSScriptRoot
$VenvDir = Join-Path $Root ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$ReqFile = Join-Path $Root "requirements.txt"
$SettingsPath = Join-Path $Root "settings.json"
$SettingsExample = Join-Path $Root "settings.example.json"
$KeysPath = Join-Path $Root "keys.env"
$KeysExample = Join-Path $Root "keys.example.env"
$SetupCheckPy = Join-Path $Root "setup_check.py"
$RenderDevicePy = Join-Path $Root "render_device.py"

$Missing = [System.Collections.Generic.List[string]]::new()
$RestartNeeded = $false

function Write-Ok([string]$Msg) { Write-Host "  [OK]        $Msg" }
function Write-Info([string]$Msg) { Write-Host "  [INFO]      $Msg" }
function Write-Missing([string]$Msg, [string]$Fix) {
    Write-Host "  [MISSING]   $Msg"
    if ($Fix) { Write-Host "              -> $Fix" }
    $Missing.Add($Msg)
}

function Test-PythonCandidate([string]$Exe, [string[]]$PrefixArgs) {
    try {
        $probeArgs = @()
        if ($PrefixArgs) { $probeArgs += $PrefixArgs }
        $probeArgs += @("-c", "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}|{sys.executable}')")
        $out = & $Exe @probeArgs 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $out) { return $null }
        $line = ($out | Select-Object -Last 1).Trim()
        $parts = $line -split "\|", 2
        if ($parts.Count -lt 2) { return $null }
        $ver = [version]$parts[0]
        if ($ver -lt [version]"3.10") {
            return [pscustomobject]@{ Ok = $false; Version = $parts[0]; Exe = $parts[1]; Prefix = $PrefixArgs }
        }
        return [pscustomobject]@{ Ok = $true; Version = $parts[0]; Exe = $parts[1]; Prefix = @() }
    } catch {
        return $null
    }
}

function Find-SystemPython {
    $tooOld = $null
    $candidates = @()

    $pyCmd = Get-Command "py" -ErrorAction SilentlyContinue
    if ($pyCmd) {
        foreach ($tag in @("-3.12", "-3.11", "-3.10", "-3")) {
            $candidates += @{ Exe = $pyCmd.Source; Args = @($tag) }
        }
    }
    foreach ($name in @("python", "python3")) {
        foreach ($cmd in @(Get-Command $name -All -ErrorAction SilentlyContinue)) {
            if ($cmd.Source -and ($cmd.Source -notlike "*\WindowsApps\python*.exe")) {
                $candidates += @{ Exe = $cmd.Source; Args = @() }
            }
        }
    }
    foreach ($base in @($env:LOCALAPPDATA, $env:ProgramFiles)) {
        if (-not $base) { continue }
        foreach ($pat in @("Programs\Python\Python3*\python.exe", "Python3*\python.exe")) {
            foreach ($hit in @(Get-ChildItem -Path (Join-Path $base $pat) -ErrorAction SilentlyContinue | Sort-Object FullName -Descending)) {
                $candidates += @{ Exe = $hit.FullName; Args = @() }
            }
        }
    }

    $seen = @{}
    foreach ($c in $candidates) {
        $key = "$($c.Exe)|$($c.Args -join ' ')"
        if ($seen.ContainsKey($key)) { continue }
        $seen[$key] = $true
        $res = Test-PythonCandidate -Exe $c.Exe -PrefixArgs $c.Args
        if ($null -eq $res) { continue }
        if ($res.Ok) { return $res }
        if ($null -eq $tooOld) { $tooOld = $res }
    }
    return $tooOld
}

function Find-Ffmpeg {
    $cmd = Get-Command "ffmpeg" -ErrorAction SilentlyContinue
    if ($cmd) {
        return [pscustomobject]@{ Found = $true; OnPath = $true; Path = $cmd.Source }
    }
    $fallbacks = @()
    if ($env:LOCALAPPDATA) {
        $fallbacks += (Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links\ffmpeg.exe")
        $fallbacks += @(Get-ChildItem -Path (Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages\Gyan.FFmpeg*\*\bin\ffmpeg.exe") -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
    }
    foreach ($p in $fallbacks) {
        if ($p -and (Test-Path -LiteralPath $p -PathType Leaf)) {
            return [pscustomobject]@{ Found = $true; OnPath = $false; Path = $p }
        }
    }
    return [pscustomobject]@{ Found = $false; OnPath = $false; Path = $null }
}

function Find-Blender {
    $cands = [System.Collections.Generic.List[string]]::new()
    if (Test-Path -LiteralPath $SettingsPath -PathType Leaf) {
        try {
            $cfg = Get-Content -LiteralPath $SettingsPath -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($cfg.PSObject.Properties["blender"] -and $cfg.blender) { $cands.Add([string]$cfg.blender) }
        } catch {}
    }
    if ($env:BLENDER) { $cands.Add($env:BLENDER) }
    $cmd = Get-Command "blender" -ErrorAction SilentlyContinue
    if ($cmd) { $cands.Add($cmd.Source) }

    foreach ($base in @($env:ProgramFiles, $env:LOCALAPPDATA)) {
        if (-not $base) { continue }
        $hits = Get-ChildItem -Path (Join-Path $base "Blender Foundation\Blender*\blender.exe") -ErrorAction SilentlyContinue |
            Sort-Object FullName -Descending
        foreach ($h in $hits) { $cands.Add($h.FullName) }
    }
    if ($env:ProgramFiles) {
        $hits = Get-ChildItem -Path (Join-Path $env:ProgramFiles "WindowsApps\BlenderFoundation.Blender*\Blender\blender.exe") -ErrorAction SilentlyContinue |
            Sort-Object FullName -Descending
        foreach ($h in $hits) { $cands.Add($h.FullName) }
    }
    $pf86 = ${env:ProgramFiles(x86)}
    if ($pf86) {
        $steamBlender = Join-Path $pf86 "Steam\steamapps\common\Blender\blender.exe"
        $cands.Add($steamBlender)
    }

    foreach ($c in $cands) {
        if ($c -and (Test-Path -LiteralPath $c -PathType Leaf)) {
            try {
                $verOut = & $c --version 2>$null
                $first = ($verOut | Select-Object -First 1)
                if ($first -match "Blender\s+(\d+)\.(\d+)") {
                    $major = [int]$Matches[1]
                    $verStr = "$($Matches[1]).$($Matches[2])"
                    return [pscustomobject]@{ Found = $true; Path = $c; Version = $verStr; Major = $major }
                }
                return [pscustomobject]@{ Found = $true; Path = $c; Version = "?"; Major = 0 }
            } catch {
                return [pscustomobject]@{ Found = $true; Path = $c; Version = "error"; Major = -1 }
            }
        }
    }
    return [pscustomobject]@{ Found = $false; Path = $null; Version = $null; Major = 0 }
}

function Have-Winget {
    return $null -ne (Get-Command "winget" -ErrorAction SilentlyContinue)
}

function Request-WingetInstall([string]$DisplayName, [string]$WingetId, [string]$ManualHint) {
    if (-not (Have-Winget)) {
        Write-Missing "$DisplayName (WinGet is not available on this PC)" $ManualHint
        return $false
    }
    $approved = $false
    if ($InstallSystemTools) {
        $approved = $true
    } elseif ([Environment]::UserInteractive -and -not [Console]::IsInputRedirected) {
        $ans = Read-Host "  Install $DisplayName using WinGet ($WingetId)? [y/N]"
        $approved = ($ans -match "^(?i)y(es)?$")
    } else {
        Write-Missing "$DisplayName (waiting for your approval to install)" `
            "Run:  powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup -InstallSystemTools   (or install manually: $ManualHint)"
        return $false
    }

    if (-not $approved) {
        Write-Missing "$DisplayName (install skipped by user)" $ManualHint
        return $false
    }

    Write-Host "              running: winget install -e --id $WingetId"
    & winget install -e --id $WingetId --accept-source-agreements --accept-package-agreements
    return ($LASTEXITCODE -eq 0)
}

function Copy-ConfigIfMissing([string]$Src, [string]$Dst, [string]$Label) {
    if (Test-Path -LiteralPath $Dst -PathType Leaf) {
        Write-Ok "$Label (existing file preserved)"
        return
    }
    if (Test-Path -LiteralPath $Src -PathType Leaf) {
        Copy-Item -LiteralPath $Src -Destination $Dst
        Write-Ok "Created $Label from example (safe to edit)"
    }
}

Write-Host ""
if ($Setup) {
    Write-Host "Town Story Engine - Windows Setup"
} else {
    Write-Host "Town Story Engine - Windows Dependency Check (read-only)"
}
Write-Host "Project folder: $Root"
Write-Host ""

if (-not (Test-Path -LiteralPath (Join-Path $Root "make_video.py") -PathType Leaf) -or
    -not (Test-Path -LiteralPath (Join-Path $Root "AGENTS.md") -PathType Leaf)) {
    Write-Missing "Expected project files (AGENTS.md and make_video.py) in $Root" `
        "Open the extracted folder that directly contains AGENTS.md and make_video.py."
    exit 1
}

# 1. Python
$venvPyInfo = $null
if (Test-Path -LiteralPath $VenvPython -PathType Leaf) {
    $venvPyInfo = Test-PythonCandidate -Exe $VenvPython -PrefixArgs @()
}
$sysPyInfo = Find-SystemPython
$pyReported = $false

if ($Setup -and -not ($venvPyInfo -and $venvPyInfo.Ok) -and -not ($sysPyInfo -and $sysPyInfo.Ok)) {
    $installed = Request-WingetInstall -DisplayName "Python 3.12" -WingetId "Python.Python.3.12" `
        -ManualHint "Install Python 3.12 from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then reopen Antigravity/PowerShell."
    if ($installed) {
        $sysPyInfo = Find-SystemPython
        if (-not ($sysPyInfo -and $sysPyInfo.Ok)) {
            $RestartNeeded = $true
            $pyReported = $true
            Write-Missing "Python 3.12 was installed, but this window cannot see it yet" `
                "Do not reinstall it. Close and reopen Antigravity (or PowerShell), then run setup again."
        }
    } else {
        $pyReported = $true
    }
}

if ($venvPyInfo -and $venvPyInfo.Ok) {
    Write-Ok "Project .venv Python $($venvPyInfo.Version) ($VenvPython)"
} elseif ($sysPyInfo -and $sysPyInfo.Ok) {
    Write-Ok "System Python $($sysPyInfo.Version) ($($sysPyInfo.Exe))"
    if (-not $Setup) {
        Write-Missing "Project virtual environment (.venv) is not created yet" `
            "Run:  powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup"
    }
} elseif (-not $pyReported) {
    if ($sysPyInfo -and -not $sysPyInfo.Ok) {
        Write-Missing "Python $($sysPyInfo.Version) is too old (need 3.10 or newer)" `
            "Install Python 3.12 from https://www.python.org/downloads/ (or rerun with -Setup to install via WinGet)."
    } else {
        Write-Missing "Python 3.10+ not found" `
            "Install Python 3.12 from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), or run setup with -Setup."
    }
}

# 2. FFmpeg
$ff = Find-Ffmpeg
$ffReported = $false
if ($Setup -and -not $ff.Found) {
    $installed = Request-WingetInstall -DisplayName "FFmpeg" -WingetId "Gyan.FFmpeg" `
        -ManualHint "Install FFmpeg from https://www.gyan.dev/ffmpeg/builds/ (or install Microsoft Store 'App Installer' for WinGet) and add bin\ to PATH."
    if ($installed) {
        $ff = Find-Ffmpeg
        if (-not $ff.OnPath) { $RestartNeeded = $true }
    } else {
        $ffReported = $true
    }
}
if ($ff.Found -and $ff.OnPath) {
    Write-Ok "FFmpeg ($($ff.Path))"
} elseif ($ff.Found -and -not $ff.OnPath) {
    $RestartNeeded = $true
    Write-Missing "FFmpeg is installed ($($ff.Path)) but this window cannot see it on PATH yet" `
        "Do not reinstall FFmpeg. Close and reopen Antigravity (or PowerShell), then run the check again."
} elseif (-not $ffReported) {
    Write-Missing "FFmpeg (glues video frames and audio together)" `
        "Run setup with -Setup (uses WinGet: Gyan.FFmpeg) or install from https://www.gyan.dev/ffmpeg/builds/."
}

# 3. Blender
$bl = Find-Blender
$blReported = $false
if ($Setup -and -not $bl.Found) {
    $installed = Request-WingetInstall -DisplayName "Blender" -WingetId "BlenderFoundation.Blender" `
        -ManualHint "Download Blender free from https://www.blender.org/download/ and install with normal settings."
    if ($installed) {
        $bl = Find-Blender
        if (-not $bl.Found) {
            $RestartNeeded = $true
            $blReported = $true
            Write-Missing "Blender was installed, but this window cannot see it yet" `
                "Do not reinstall Blender. Close and reopen Antigravity (or PowerShell), or set its blender.exe path in settings.json."
        }
    } else {
        $blReported = $true
    }
}
if ($bl.Found) {
    if ($bl.Major -eq -1) {
        Write-Missing "Blender found at $($bl.Path) but failed to start" "Reinstall Blender from https://www.blender.org/download/."
    } elseif ($bl.Major -gt 0 -and $bl.Major -lt 4) {
        Write-Missing "Blender $($bl.Version) is too old (need 4.2 or newer)" "Install the latest Blender from https://www.blender.org/download/."
    } else {
        Write-Ok "Blender $($bl.Version) ($($bl.Path))"
    }
} elseif (-not $blReported) {
    Write-Missing "Blender (free 3D renderer)" `
        "Run setup with -Setup (uses WinGet: BlenderFoundation.Blender) or download from https://www.blender.org/download/."
}

# 4. Explicit setup: create/reuse .venv, install requirements, create missing configs
if ($Setup) {
    if (-not ($venvPyInfo -and $venvPyInfo.Ok)) {
        if ($sysPyInfo -and $sysPyInfo.Ok) {
            Write-Host "  Creating project-local .venv..."
            & $sysPyInfo.Exe -m venv "$VenvDir"
            if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $VenvPython -PathType Leaf)) {
                Write-Missing "Failed to create project .venv" "Check Python installation and folder write permissions."
            } else {
                $venvPyInfo = Test-PythonCandidate -Exe $VenvPython -PrefixArgs @()
                Write-Ok "Created project .venv ($VenvPython)"
            }
        }
    }

    if ($venvPyInfo -and $venvPyInfo.Ok) {
        Write-Host "  Installing Python packages into .venv (no global install)..."
        & $VenvPython -m pip install -r "$ReqFile"
        if ($LASTEXITCODE -ne 0) {
            Write-Missing "Installing requirements.txt into .venv failed" `
                "Check your internet connection and rerun:  powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup"
        } else {
            Write-Ok "Python packages installed in .venv"
        }
    }

    Copy-ConfigIfMissing -Src $SettingsExample -Dst $SettingsPath -Label "settings.json"
    Copy-ConfigIfMissing -Src $KeysExample -Dst $KeysPath -Label "keys.env"

    if ($Kokoro -and $venvPyInfo -and $venvPyInfo.Ok) {
        Write-Host "  Setting up optional offline Kokoro voice in .venv..."
        & $VenvPython "$SetupCheckPy" --kokoro
        if ($LASTEXITCODE -ne 0) {
            Write-Missing "Offline voice (Kokoro) setup failed" "Use the default free Microsoft voice or retry with -Setup -Kokoro."
        }
    }
} else {
    # Check-only: inspect local config presence without writing anything
    if (Test-Path -LiteralPath $SettingsPath -PathType Leaf) {
        Write-Ok "settings.json found"
    } else {
        Write-Info "settings.json not created yet (defaults apply; created on -Setup)"
    }
    if (Test-Path -LiteralPath $KeysPath -PathType Leaf) {
        Write-Ok "keys.env found (contents never printed)"
    } else {
        Write-Info "keys.env not created yet (optional; no keys needed for default voice)"
    }
}

# 5. Blender GPU detection (read-only on check; tiny test render on explicit -Setup)
$RenderSummary = $null
$probePython = if ($venvPyInfo -and $venvPyInfo.Ok) { $VenvPython } elseif ($sysPyInfo -and $sysPyInfo.Ok) { $sysPyInfo.Exe } else { $null }
if ($probePython -and $bl.Found -and $bl.Major -ge 4 -and (Test-Path -LiteralPath $RenderDevicePy -PathType Leaf)) {
    try {
        if ($Setup) {
            Write-Host "  Checking Blender GPU rendering support (project engine, tiny test render if auto)..."
            $rdArgs = @($RenderDevicePy, "--configure", "--blender", $bl.Path, "--json")
            if ($RenderDevice) { $rdArgs += @("--device", $RenderDevice) }
            $rdOut = & $probePython @rdArgs 2>$null
            if ($LASTEXITCODE -eq 0 -and $rdOut) {
                $rdObj = (($rdOut | Select-Object -Last 1) | ConvertFrom-Json)
                $RenderSummary = [string]$rdObj.summary
                if ($rdObj.device -eq "gpu") {
                    Write-Ok $RenderSummary
                } else {
                    Write-Info "$RenderSummary (GPU is optional)"
                }
            } else {
                $RenderSummary = "Render device: CPU [GPU detection failed; falling back to CPU]"
                Write-Info $RenderSummary
            }
        } else {
            $rdOut = & $probePython $RenderDevicePy --check --blender $bl.Path --json 2>$null
            if ($LASTEXITCODE -eq 0 -and $rdOut) {
                $rdObj = (($rdOut | Select-Object -Last 1) | ConvertFrom-Json)
                $RenderSummary = [string]$rdObj.summary
                if ($rdObj.configured -eq "cpu") {
                    $detNote = if ($rdObj.supported) { " (Blender detects GPU: $($rdObj.gpu_name) / $($rdObj.backend))" } else { "" }
                    Write-Ok "$RenderSummary$detNote"
                } elseif ($rdObj.supported) {
                    Write-Ok "$RenderSummary (detected by Blender; verified during -Setup)"
                } else {
                    Write-Info "$RenderSummary (GPU is optional)"
                }
            }
        }
    } catch {
        $RenderSummary = "Render device: CPU [GPU check encountered an error; GPU is optional]"
        Write-Info $RenderSummary
    }
}

# 6. Run read-only setup_check.py using .venv Python when available
if ($venvPyInfo -and $venvPyInfo.Ok) {
    Write-Host ""
    Write-Host "Running read-only verification via .venv\Scripts\python.exe setup_check.py..."
    & $VenvPython "$SetupCheckPy" --skip-gpu
    $checkExit = $LASTEXITCODE
    if ($checkExit -ne 0) {
        if ($Missing.Count -eq 0) { $Missing.Add("setup_check.py reported missing items") }
    }
} elseif (-not $Setup -and $sysPyInfo -and $sysPyInfo.Ok) {
    Write-Info "Skipping .venv package check until .venv is created with -Setup."
}

Write-Host ""
if ($Missing.Count -gt 0 -or $RestartNeeded) {
    if ($RenderSummary) { Write-Host $RenderSummary }
    Write-Host "NOT READY YET: $($Missing.Count) issue(s) to resolve."
    if ($RestartNeeded) {
        Write-Host "Restart note: Close and reopen Antigravity (or PowerShell) so newly installed tools are visible, then rerun setup."
    } elseif (-not $Setup) {
        Write-Host "Next step:  powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup"
    }
    exit 1
}

if ($RenderSummary) { Write-Host $RenderSummary }
Write-Host "ALL READY! Render the test video with:"
Write-Host "  .\.venv\Scripts\python.exe make_video.py demo"
exit 0
