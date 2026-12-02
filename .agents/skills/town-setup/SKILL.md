---
name: town-setup
description: Beginner-friendly Windows and cross-platform setup for Town Story Engine in Antigravity. Checks tools read-only, asks before installing missing system tools, sets up project-local .venv and local config files, renders and verifies the demo MP4, and prints available slash commands. Use for /town-setup, "set-up <path>", "set me up", "get started", or missing-tool troubleshooting.
---

# Town Setup (Antigravity)

Guide a beginner from a fresh folder to a verified, playable demo MP4 with audible narration — without requiring Claude Pro or an ElevenLabs API key.

**Rules:**
- Short, friendly, plain sentences. One step at a time.
- Never activate `.venv`, never install Python packages globally, and never change Windows execution policy (`Set-ExecutionPolicy`).
- Never overwrite existing `settings.json`, `keys.env`, or an existing `bounce/clips/demo/out.mp4` without explicit user approval.
- Never print, upload, or ask for real API keys or Roblox cookies in chat.
- Do **not** print `Setup complete` if any required check or demo verification fails.

## Step 0: Verify the folder path

If the user passed a path (for example `set-up "C:\Users\Example\Downloads\town-story-engine-antigravity-main"`):
1. Strip surrounding quotes and preserve spaces.
2. Confirm the path is inside the active Antigravity workspace. If it is outside the active workspace, **stop** and ask the user to open that folder directly in Antigravity first (do not attempt to bypass workspace permissions).
3. Confirm the folder directly contains both `AGENTS.md` and `make_video.py`:
   - **Pointed at a `.zip` file:** tell them to right-click the ZIP in File Explorer, choose **Extract All**, and open the extracted folder containing `AGENTS.md` and `make_video.py`.
   - **Pointed at an outer wrapper folder:** check if an immediate subfolder contains `AGENTS.md` and `make_video.py` (common with Windows **Extract All**). Tell them the exact inner folder path to open in Antigravity, then stop until they open it.

## Step 1: Run read-only dependency check

Explain in one line that you are checking what is already installed (no files changed yet), then run:

- Windows:
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1
  ```
- macOS / Linux:
  ```bash
  python3 setup_check.py
  ```

Read the output carefully. It stays strictly check-only (no files written, no installs, no render).

## Step 2: Handle missing system tools (ask first)

Reuse working Python (3.10+), FFmpeg, Blender, and existing graphics drivers already on the machine. Do not install graphics drivers or switch the render engine to Cycles.

If Python, FFmpeg, or Blender is missing on Windows:
1. List clearly which system tools are missing and what each one does:
   - **Python 3.12** — runs the project scripts inside a local `.venv`.
   - **FFmpeg** — combines frames, captions, and audio into an MP4.
   - **Blender** — free 3D program (~400 MB) that renders the characters and sets.
2. **Ask for approval** before installing any missing system tool with WinGet.
3. If WinGet is unavailable, walk the user through manual downloads (`https://www.python.org/downloads/`, `https://www.gyan.dev/ffmpeg/builds/`, `https://www.blender.org/download/`) and wait until they finish.

## Step 3: Run explicit project setup

Once missing system tools are either already present or approved by the user:

- Windows (system tools already installed):
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup
  ```
- Windows (only after user approved WinGet installs):
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup -InstallSystemTools
  ```
- Optional offline voice (only if the user wants Kokoro offline voice, ~340 MB download):
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup -Kokoro
  ```

This creates or reuses `.venv`, installs `requirements.txt` into `.venv` only, creates `settings.json` and `keys.env` only if missing (preserving existing copies), and renders **one tiny EEVEE test frame** using the same Blender executable and `-b` background mode the engine uses (keeping EEVEE; never switching to Cycles, changing Blender's global preferences, or installing drivers).

- **If the tiny EEVEE test frame succeeds:** report **`EEVEE render check passed`** and continue to Step 4 and the narrated demo.
- **If the tiny EEVEE test frame fails:** show the **actual Blender error** verbatim, tell the user plainly that **rendering is blocked** (even if dependency installation succeeded), and **stop**—do not switch to Cycles, do not install drivers, and do not print `Setup complete`.

**If a tool was just installed but Antigravity cannot see it yet:**
Do **not** reinstall it. Tell the user to close and reopen Antigravity (opening the same folder containing `AGENTS.md` and `make_video.py`), then run `/town-setup` again.

Stop here if setup still reports any missing required tool or if the EEVEE render check failed. Do not claim setup is complete.

## Step 4: Voice overview (keep defaults unless asked)

Default setup uses **Microsoft Edge TTS** (`"provider": "edge"` in `settings.json`): free, internet required, no account or API key.
Briefly mention optional alternatives only if helpful:
- **Kokoro** — free, offline after `-Setup -Kokoro`.
- **ElevenLabs** — user adds `ELEVENLABS_API_KEY=` locally inside `keys.env` (never in chat) and sets `"provider": "elevenlabs"` in `settings.json`.
- **Your own voice recording** — place `bounce/clips/<video-name>/audio/vo_raw.mp3` before running `make_video.py voice`.

## Step 5: Render and verify the shipped demo

First check whether `bounce/clips/demo/out.mp4` already exists:
- **If `bounce/clips/demo/out.mp4` already exists:** do **not** overwrite it automatically. Ask the user whether to keep the existing demo or render a fresh copy.
- **If it does not exist (or the user approves rerendering):** run:
  ```powershell
  .\.venv\Scripts\python.exe make_video.py demo
  ```
  (On macOS/Linux: `python3 make_video.py demo`.)

Verify the rendered file before declaring success:
1. Confirm `bounce/clips/demo/out.mp4` exists and has nonzero size.
2. Run `ffprobe` to verify nonzero duration and decodable video + audio streams:
   ```powershell
   ffprobe -v error -show_entries format=duration,size:stream=codec_type,codec_name,width,height,sample_rate,channels -of json .\bounce\clips\demo\out.mp4
   ```
3. Inspect `bounce/clips/demo/sheet_01.jpg` if present to confirm frames rendered cleanly.

If the render fails or `out.mp4` is missing/empty/missing audio, stop, explain the error plainly, and help fix it. Do **not** print `Setup complete`.

## Step 6: Post-setup summary (only after all checks and demo succeed)

Only when every required dependency check and demo MP4 verification passed, send a clear summary with this structure:

```markdown
### Setup complete

- **Render check:** EEVEE render check passed
- **Demo video:** `bounce\clips\demo\out.mp4` (open it in File Explorer to play it and check that the narration is audible — I can verify the audio stream exists, but I can't listen to it for you)
- **Voice:** default free Microsoft voice via Edge TTS (no Claude Pro or ElevenLabs key needed)

### Available `/` commands

Type `/` in the Antigravity chat box (if they don't appear yet, reopen this folder in Antigravity):

- `/town-setup` — Check dependencies, set up `.venv` and local config, and render the demo video.
  Example: `/town-setup`
- `/make-town-video` — Turn an idea or your exact script into a vertical 1080×1920 video.
  Example: `/make-town-video Make a vertical short from this idea: In this town, every watch warns its owner about danger. Mine warns me about everybody else. Show me a preview before rendering the final video.`
- `/town-story-scripts` — Pitch ideas, write paced scripts, and check beat visualizability.
  Example: `/town-story-scripts Give me 3 ideas about weird school rules`
- `/new-character` — Create a custom blocky character from bundled clothes or your own textures.
  Example: `/new-character Make a gym coach with a red shirt`
```
