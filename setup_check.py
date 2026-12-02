"""Checks that everything this project needs is on your computer, and fixes what it can.

    python setup_check.py           look only, change nothing
    python setup_check.py --fix     also install what is missing (Python packages, FFmpeg, Blender)
    python setup_check.py --kokoro  also set up the free offline voice (Kokoro, ~340 MB download)

Every line says OK, or what is wrong and exactly what to do about it.
"""
import argparse
import importlib
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
WIN, MAC = sys.platform == "win32", sys.platform == "darwin"

PACKAGES = [  # (import name, pip name, what it is for)
    ("numpy", "numpy", "maths"),
    ("scipy", "scipy", "sound"),
    ("PIL", "pillow", "pictures"),
    ("cv2", "opencv-python-headless", "video frames"),
    ("soundfile", "soundfile", "sound files"),
    ("pocketsphinx", "pocketsphinx", "lines the captions up with the voice"),
    ("edge_tts", "edge-tts", "the free voice"),
]

problems = []


def ok(msg):
    print("  [OK]        " + msg)


def bad(msg, fix):
    print("  [MISSING]   " + msg)
    print("              -> " + fix)
    problems.append(msg)


def note(msg):
    print("  [OPTIONAL]  " + msg)


def run(cmd, **kw):
    print("              running: " + " ".join(cmd))
    return subprocess.run(cmd, **kw).returncode == 0


def have_winget():
    return WIN and shutil.which("winget") is not None


def check_python():
    v = sys.version_info
    if v < (3, 10):
        bad("Python %d.%d is too old (need 3.10 or newer)" % v[:2],
            "Install Python 3.12 from https://www.python.org/downloads/ (tick 'Add python.exe to PATH').")
    else:
        ok("Python %d.%d" % v[:2])


def check_packages(fix):
    missing = []
    for mod, pip, why in PACKAGES:
        try:
            importlib.import_module(mod)
        except Exception:
            missing.append((mod, pip, why))
    if missing and fix:
        print("  installing Python packages: " + ", ".join(p for _, p, _ in missing))
        run([sys.executable, "-m", "pip", "install", "--upgrade", "pip"], capture_output=True)
        run([sys.executable, "-m", "pip", "install"] + [p for _, p, _ in missing])
        importlib.invalidate_caches()
        missing = [m for m in missing if not _importable(m[0])]
    for mod, pip, why in missing:
        bad("Python package '%s' (%s)" % (pip, why), "Run:  python setup_check.py --fix")
    if not missing:
        ok("Python packages (%d)" % len(PACKAGES))


def _importable(mod):
    try:
        importlib.import_module(mod)
        return True
    except Exception:
        return False


def check_ffmpeg(fix):
    if shutil.which("ffmpeg"):
        return ok("FFmpeg (puts the video and sound together)")
    if fix:
        if have_winget():
            run(["winget", "install", "-e", "--id", "Gyan.FFmpeg", "--accept-source-agreements",
                 "--accept-package-agreements"])
        elif MAC and shutil.which("brew"):
            run(["brew", "install", "ffmpeg"])
        elif shutil.which("apt-get"):
            run(["sudo", "apt-get", "install", "-y", "ffmpeg"])
        if shutil.which("ffmpeg"):
            return ok("FFmpeg installed")
        if WIN:
            return bad("FFmpeg was installed but this window can't see it yet",
                       "Close this terminal (and your editor/IDE), open it again, and run the check again.")
    how = ("Run:  winget install Gyan.FFmpeg   (then close and reopen the terminal)" if WIN else
           "Run:  brew install ffmpeg" if MAC else "Run:  sudo apt-get install ffmpeg")
    bad("FFmpeg (puts the video and sound together)", how)


def check_blender(fix):
    import settings
    exe = settings.blender_exe(required=False)
    if not exe and fix:
        if have_winget():
            run(["winget", "install", "-e", "--id", "BlenderFoundation.Blender", "--accept-source-agreements",
                 "--accept-package-agreements"])
        elif MAC and shutil.which("brew"):
            run(["brew", "install", "--cask", "blender"])
        exe = settings.blender_exe(required=False)
    if not exe:
        return bad("Blender (the free 3D program that draws the video)",
                   "Download it free from https://www.blender.org/download/ and install it with the normal "
                   "settings. Already installed somewhere unusual? Put its full path in settings.json under "
                   "\"blender\".")
    try:
        out = subprocess.run([exe, "-b", "--factory-startup", "--python-expr",
                              "import bpy;print('BLV', bpy.app.version_string)"],
                             capture_output=True, text=True, timeout=180).stdout
        ver = next((l.split("BLV", 1)[1].strip() for l in out.splitlines() if l.startswith("BLV")), "?")
    except Exception as e:  # noqa: BLE001
        return bad("Blender is installed but would not start (%s)" % e, "Reinstall Blender from blender.org.")
    major = int(ver.split(".")[0]) if ver[:1].isdigit() else 0
    if major and major < 4:
        return bad("Blender %s is too old (need 4.2 or newer)" % ver, "Install the newest Blender from blender.org.")
    ok("Blender %s" % ver)
    return exe


def check_render_device(blender_exe, fix=False, device_override=None):
    import render_device
    if not blender_exe:
        return None
    if fix:
        res = render_device.configure_render_device(blender_exe=blender_exe, override=device_override, write_settings=True)
        if res["device"] == "gpu":
            ok(res["summary"])
        else:
            note(res["summary"] + " (GPU is optional)")
        return res
    saved_dev, _ = render_device._saved_explicit_device()
    probe = render_device.probe_gpu(blender_exe=blender_exe)
    if saved_dev == "cpu":
        det = " (Blender detects GPU: %s / %s)" % (probe["gpu_name"], probe["backend"]) if probe["supported"] else ""
        ok("Render device: CPU [configured in settings.json]" + det)
        return {"device": "cpu", "summary": render_device.format_summary("cpu", reason="configured in settings.json")}
    if probe["supported"]:
        summary = render_device.format_summary("gpu", probe["gpu_name"], probe["backend"])
        ok(summary + " (detected by Blender; verified during --fix / -Setup)")
        return {"device": "gpu", "summary": summary}
    summary = render_device.format_summary("cpu", reason=probe["reason"])
    note(summary + " (GPU is optional)")
    return {"device": "cpu", "summary": summary}


def check_voice(kokoro, fix=False):
    import settings
    cfg = settings.load()["voice"]
    p = cfg.get("provider", "edge")
    if p == "elevenlabs":
        if settings.key("ELEVENLABS_API_KEY"):
            ok("Voice: ElevenLabs (key found in keys.env)")
        else:
            bad("Voice is set to ElevenLabs but there is no key",
                "Put ELEVENLABS_API_KEY=... in keys.env, or set \"provider\": \"edge\" in settings.json (free).")
    elif p == "kokoro":
        if not kokoro and not fix:
            sys.path.insert(0, os.path.join(ROOT, "audio_tools"))
            import make_voice
            if _importable("kokoro_onnx") and make_voice.kokoro_ready():
                ok("Voice: offline voice (Kokoro) ready")
            else:
                bad("Voice is set to Kokoro but the offline voice is not installed yet",
                    "Run:  python setup_check.py --kokoro")
            return
        kokoro = True
    else:
        ok("Voice: free Microsoft voice (%s)" % cfg.get("edge_voice"))
    if kokoro:
        if not _importable("kokoro_onnx"):
            run([sys.executable, "-m", "pip", "install", "kokoro-onnx"])
            importlib.invalidate_caches()
        if _importable("kokoro_onnx"):
            sys.path.insert(0, os.path.join(ROOT, "audio_tools"))
            import make_voice
            make_voice.kokoro_download()
            ok("Offline voice (Kokoro) ready")
        else:
            bad("Offline voice (Kokoro) would not install on this Python",
                "Use the free Microsoft voice instead (the default), or install Python 3.12.")


def check_extras():
    import settings
    if settings.key("ROBLOX_API_KEY"):
        ok("Roblox API key found (you can use any Roblox clothing for new characters)")
    else:
        note("No Roblox API key: new characters can only mix the bundled clothes (that's fine). See CHARACTERS.md")
    roblox = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Roblox", "Versions") if WIN else \
        "/Applications/Roblox.app" if MAC else ""
    if roblox and os.path.exists(roblox):
        ok("Roblox is installed (needed only to make new characters)")
    else:
        note("Roblox is not installed: you can still make videos; install it only to make new characters")


def make_personal_files():
    for src, dst in (("settings.example.json", "settings.json"), ("keys.example.env", "keys.env")):
        if not os.path.exists(os.path.join(ROOT, dst)) and os.path.exists(os.path.join(ROOT, src)):
            shutil.copy(os.path.join(ROOT, src), os.path.join(ROOT, dst))
            print("  made %s (your own settings; safe to edit)" % dst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fix", action="store_true")
    ap.add_argument("--kokoro", action="store_true")
    ap.add_argument("--device", choices=["auto", "gpu", "cpu"], default=None)
    ap.add_argument("--skip-gpu", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    print("\nChecking your computer for the Town Story Engine...\n")
    if a.fix or a.kokoro:
        make_personal_files()
    check_python()
    check_packages(a.fix)
    check_ffmpeg(a.fix)
    blender_exe = check_blender(a.fix)
    rd = None
    if blender_exe and not a.skip_gpu:
        rd = check_render_device(blender_exe, fix=a.fix, device_override=a.device)
    if not any("package" in p for p in problems):
        check_voice(a.kokoro, a.fix)
    check_extras()
    print()
    if problems:
        print("NOT READY YET: %d thing(s) to fix (see [MISSING] above)." % len(problems))
        if not a.fix:
            print("Tip: run  python setup_check.py --fix  to install them automatically.")
        sys.exit(1)
    if rd and rd.get("summary"):
        print(rd["summary"])
    print("ALL READY! Make the test video with:  python make_video.py demo")


if __name__ == "__main__":
    main()
