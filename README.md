# Town Story Engine

Make **"In this town..."** story videos: vertical Roblox-style Shorts (1080 × 1920) where a weird rule runs a whole
town. Blocky characters in real Roblox clothing, bouncy animation, a narrator, one-word captions, fast cuts. You
describe the idea; **Google Antigravity** or **Claude Code** writes it, stages it, voices it, and renders it locally on
your computer.

![The 33 characters that come with it](assets/cast_lineup.jpg)

**Cost:** the default Antigravity setup is **free** and does **not** require Claude Pro or an ElevenLabs API key.
Voices (Microsoft Edge TTS), music bed, Blender, FFmpeg, and all core tools are free. If you choose the **Claude Code**
workflow instead, that workflow requires a **Claude Pro plan** (or higher) or a Claude API key.

---

## Start here

This is the updated edition of Town Story Engine with a Windows setup for Antigravity. If you followed my original
tutorial, you can upgrade from the folder you already have. If you’re new, start with the ZIP from **this** repository.

### Already installed the engine from my original tutorial?

1. Open your **old Town Story Engine folder** in Antigravity.
2. Paste this into the agent chat:

   ```text
   Update this to https://github.com/12valor/town-story-engine-antigravity and follow the upgrade instructions in its README.
   ```

3. When Antigravity gives you the new folder path, open it and play the test preview with sound. Keep your old folder as
   a backup.

You don’t need to download the ZIP manually or run fresh setup first. The upgrade downloads the new engine files and
reuses your working Python, Blender, FFmpeg, GPU tools/drivers, and compatible Python packages, including PyTorch if
needed. If anything is missing or incompatible, Antigravity should ask before installing it.

### New to Town Story Engine?

1. On this GitHub page, click **Code → Download ZIP**. You don’t need the original repository or Git.
2. On Windows, right-click the downloaded ZIP and select **Extract All**.
3. Open the extracted folder that contains `README.md`, `AGENTS.md`, and `make_video.py` in Antigravity.
4. In the agent chat, run `/town-setup`. Review any prompts to install missing tools.
   - **GPU check:** `/town-setup` checks whether Blender can actually render on your GPU with a tiny test render before
     enabling it. A supported GPU is optional—if none is usable, setup automatically falls back to CPU. To choose CPU
     yourself (or re-run auto-detection), set `"render_device": "cpu"` (or `"auto"`) in `settings.json`, run
     `.\setup-windows.ps1 -Setup -RenderDevice cpu`, pass `--device cpu` to `make_video.py`, or set
     `TSE_RENDER_DEVICE=cpu`.
5. Play `bounce/clips/demo/out.mp4` with sound. When setup succeeds, Antigravity will show the render device, available
   slash commands, and an example for each.

### Upgrade instructions for Antigravity

Treat the currently open folder as the old installation. Confirm that it contains `make_video.py`, then download the
source ZIP from the updated repo URL and extract it into a new sibling folder. Leave the old installation unchanged.

Reuse working tools, GPU drivers/tools, and compatible packages without reinstalling them. Do not move, copy, or modify
the old `.venv`. If a dependency is missing or incompatible, explain what needs to change and ask before installing
anything. Copy compatible stories, custom assets, and settings (including any explicit `render_device` choice such as
CPU) without overwriting originals or exposing credentials.

Test the updated engine with a fresh narrated preview. Report the new folder and preview paths, and list the slash
commands you can verify once the new workspace is open. If the test fails, report the blocker and leave the old
installation usable.

Based on [Town Story Engine](https://github.com/CocajolaOffical/town-story-engine) by its contributors. This edition
adds Windows setup and upgrade instructions for Antigravity.

---

## Quick start: Antigravity on Windows

No Git or GitHub CLI is required if you download the ZIP.

### 1. Download and extract the ZIP

1. On GitHub, click the green **Code** button, then click **Download ZIP**.
2. Open your **Downloads** folder, right-click the ZIP file, and click **Extract All**.
3. Open the extracted folder that **directly contains `AGENTS.md` and `make_video.py`**.
   > **Tip:** Windows **Extract All** often creates a nested folder (for example
   > `Downloads\town-story-engine-antigravity-main\town-story-engine-antigravity-main`). Open the **inner** folder
   > where `AGENTS.md` and `make_video.py` live.

### 2. Open the folder in Antigravity and run setup

1. Open that extracted folder in **Google Antigravity**.
2. In the Antigravity chat box, run **either** of these:
   - Slash command:
     ```text
     /town-setup
     ```
   - Or copy and paste this plain-language request (replace the path inside quotes with your extracted folder):
     ```text
     set-up "C:\Users\YourName\Downloads\town-story-engine-antigravity-main\town-story-engine-antigravity-main"
     ```
3. **Approve installs when asked:** Antigravity first checks what you already have without writing files. If Python,
   FFmpeg, or Blender is missing, it asks for your approval before installing with WinGet (or walks you through manual
   downloads). It creates a project-local `.venv` and installs Python packages only inside `.venv` (nothing global, no
   PowerShell execution policy changes).
4. **Reopen Antigravity if prompted:** If a system tool like Blender or FFmpeg was just installed and this window cannot
   see it yet—or if `/town-setup` does not appear yet—close and reopen Antigravity on the same folder (no need to
   reinstall the tool), then run `/town-setup` again.
5. **See the commands and play the demo:** Once setup finishes, Antigravity prints a **Setup complete** summary with the
   demo video path and the **Available `/` commands** list (`/town-setup`, `/make-town-video`, `/town-story-scripts`,
   `/new-character`). Those commands also appear when you type `/` in the Antigravity chat box.
6. **Verify playback:** Open `bounce/clips/demo/out.mp4` in File Explorer (double-click to play in Media Player).
   **Success means the demo video plays smoothly and the narration is audible.**

### PowerShell fallback commands (Windows)

If you prefer running setup or the demo directly in PowerShell from the extracted folder (the one with `AGENTS.md` and
`make_video.py`):

```powershell
# 1. Check dependencies & Blender GPU support only (read-only; no files written, no render, no installs)
powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1

# 2. Create/reuse .venv, install requirements.txt, create missing settings.json/keys.env, and verify GPU/CPU
powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup

# Optional: force CPU instead of GPU auto-detection (saved to settings.json as "render_device": "cpu")
powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup -RenderDevice cpu

# Optional: also approve installing missing Python/FFmpeg/Blender via WinGet during setup
powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup -InstallSystemTools

# Optional: also install the free offline Kokoro voice inside .venv (~340 MB download)
powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup -Kokoro

# 3. Render the demo video -> bounce\clips\demo\out.mp4 (add --device cpu to override per run)
.\.venv\Scripts\python.exe make_video.py demo
```

---

## Make your first video

After setup succeeds, open Antigravity in this folder and paste a request like:

> Make a vertical short from this idea: In this town, every watch warns its owner about danger. Mine warns me about everybody else. Show me a preview before rendering the final video.

You can also invoke `/make-town-video`, `/town-story-scripts`, or `/new-character` directly in chat:

- **Your own script stays exact:** if you paste your own script, the engine keeps your wording word for word unless you
  explicitly ask for edits.
- **Final output:** the full 1080 × 1920 vertical MP4 is saved to `bounce/clips/<video-name>/out.mp4` (ready for YouTube
  Shorts, TikTok, or Reels).

---

## Voice options

Configure your voice in local `settings.json` (created during setup; never overwritten when rerunning setup):

- **Microsoft voice via Edge TTS (default, free):** works out of the box with no API key or account. Requires internet.
- **Kokoro (optional, free, offline):** runs locally on your PC with no internet after a one-time ~340 MB download
  (`powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup -Kokoro` or `python setup_check.py --kokoro`,
  then set `"provider": "kokoro"` in `settings.json`).
- **ElevenLabs (optional, API key):** highest realism (free tier ~10 min/month, then paid). Put `ELEVENLABS_API_KEY=...`
  in local `keys.env` and set `"provider": "elevenlabs"` in `settings.json`.
- **Your own narration recording:** save your recording at `bounce/clips/<video-name>/audio/vo_raw.mp3` **before**
  generating voice and caption timings (`make_video.py voice <video-name>`). Your file automatically takes priority over
  TTS.

> **Keep keys private:** never paste API keys, passwords, or cookies into chat, and never commit `keys.env` to Git
> (`keys.env` is ignored by `.gitignore`). **This project never asks for your Roblox password or `.ROBLOSECURITY`
> browser cookie.**

---

## Quick start: Claude Code (original workflow, about 15 minutes)

New to Claude Code? **[TUTORIAL.md](TUTORIAL.md)** walks through every click, with what you'll see at each step.

> **Note:** A **Claude Pro plan** (or higher) or a Claude API key is required for the **Claude Code** workflow below
> (not required for Antigravity).

### 1. Get Claude

1. Get a Claude plan at **https://claude.ai** (Pro or higher includes Claude Code).
2. Install the **Claude desktop app**: **https://claude.ai/download**, and sign in.

### 2. Get this folder

1. On this GitHub page, click the green **Code** button, then **Download ZIP**.
2. Open your Downloads, right-click the ZIP, click **Extract All**, and put it somewhere easy, like your Desktop.

### 3. Open it in Claude

1. In the Claude app, click **Code** (top left).
2. Choose this folder (the one with `README.md` in it) as your project folder.
3. Type: **`set me up`** and press Enter.

Claude checks your computer and installs what's missing: Python packages, FFmpeg (glues picture and sound together) and
**Blender** (the free 3D program that draws the video). It explains each step and tells you if you need to click
anything. Then it makes a short **test video** so you know it all works.

### 4. Make videos in Claude

Just talk to Claude:

- *"Make a video: in this town, every time you lie, your nose grows."*
- *"Give me 3 video ideas."*
- *"Here's my script: ..."* (it uses your words exactly)
- *"Make a new character: a gym coach with a beard."*

Your finished video appears at `bounce/clips/<name>/out.mp4` (1080x1920, ready for Shorts / TikTok / Reels).

---

## Free vs paid options

| part | free option (default) | other options |
|---|---|---|
| assistant | **Google Antigravity** (no Claude Pro needed) | **Claude Code** (requires Claude Pro or Claude API key) |
| voice | **Microsoft voices** via edge-tts: free, no account, internet required | **Kokoro**: free, offline after setup · **ElevenLabs**: API key in `keys.env` · **Own recording**: `audio/vo_raw.mp3` |
| music | a soft background bed is made for you | drop any instrumental in `audio/music.mp3` (free: YouTube Audio Library, pixabay.com/music) |
| drawing the video | **Blender** (free) | |
| characters | 33 included; mix and match into new ones | any Roblox item with a free Roblox API key ([CHARACTERS.md](CHARACTERS.md)) |

---

## What your computer needs

- Windows 10/11 or a Mac (Linux works too). Tested on Windows 11.
- About 3 GB free space (Blender + this folder + renders).
- Any normal computer works; a graphics card makes rendering faster. A 60-second video takes roughly 5–30 minutes to
  render in full quality, depending on the computer.
- Internet for the free default Microsoft voice (or use the offline Kokoro voice or your own `vo_raw.mp3`).

---

## For the curious: doing it by hand

Antigravity or Claude runs these for you, or you can run them yourself (on Windows with Antigravity setup, replace
`python` with `.\.venv\Scripts\python.exe`):

```text
python setup_check.py                               read-only dependency check
python setup_check.py --fix                         install / check everything (Claude/cross-platform)
python make_video.py demo                           test video -> bounce/clips/demo/out.mp4
python make_video.py new my_video --text "In this town, ..."
# write bounce/clips/my_video/plan.json  (format: top of bounce/tools/plan_story.py; example: examples/demo)
python make_video.py voice my_video --target 30     narration + word timings
python make_video.py check my_video                 fix every problem it lists
python make_video.py preview my_video               quick look
python make_video.py final my_video                 full quality
```

How it works: `plan.json` says, for each sentence, where it happens, who stands where and what they do on which word.
The engine animates it with spring physics, picks camera shots, adds extras, footsteps and effects, and Blender renders
it. Details: [bounce/STORY_PIPELINE.md](bounce/STORY_PIPELINE.md).

---

## Troubleshooting

- **`/town-setup` command does not appear in Antigravity:**
  1. Confirm you opened the extracted folder that **directly contains `AGENTS.md`, `.agents/skills/town-setup/SKILL.md`,
     and `make_video.py`**—not the `.zip` file and not an outer wrapper folder created by Windows **Extract All**.
  2. Close and reopen the folder (or start a new chat after reloading the workspace) in Antigravity so project-local
     skills refresh.
  3. You can also start setup with `set-up "<full path to extracted folder>"` or run
     `powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup` directly.
- **Blender or FFmpeg is not detected (even right after installing):**
  1. New tools are often invisible to terminals/IDEs opened before the install finished. Close and reopen Antigravity
     (or PowerShell) without reinstalling, then run `powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1`.
  2. If Blender is installed in a non-standard folder, put its full `blender.exe` path under `"blender"` in
     `settings.json`.
  3. If WinGet is unavailable on your PC, download Blender from https://www.blender.org/download/ and FFmpeg from
     https://www.gyan.dev/ffmpeg/builds/ (or install **App Installer** from the Microsoft Store to enable WinGet).
- **A render creates JSON files (`plan.json`, `timings.json`, `bake.json`) but no playable `out.mp4`:**
  1. Run `powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1` (or `python setup_check.py`) to confirm both
     **Blender 4.2+** and **FFmpeg** are `[OK]`—JSON files are baked by Python before Blender renders frames and before
     FFmpeg encodes/muxes `out.mp4`.
  2. Run `.\.venv\Scripts\python.exe make_video.py check <video-name>` and fix any reported problems.
  3. If Blender runs out of memory or stalls on parallel segments, set `"render_jobs": 1` in `settings.json` and retry.

---

## Credits & License

Built on and adapted from the upstream **Town Story Engine** project:
**https://github.com/CocajolaOffical/town-story-engine**

The code and documentation are MIT licensed (see [LICENSE](LICENSE)) with the original copyright notice preserved. The
MIT license covers the code and docs, **not** every bundled third-party asset. Third-party assets remain under their own
separate licenses and terms:

- **Roblox avatar items and models:** belong to Roblox and their respective creators (bundled from upstream so the
  engine works out of the box; use under Roblox's terms; not affiliated with Roblox).
- **Sound effects:** Kenney (CC0 1.0) and BigSoundBank (royalty-free; do not resell raw sounds) — see
  [assets/sfx/LICENSES.md](assets/sfx/LICENSES.md).
- **Ground textures:** ambientCG (CC0).
- **Fonts:** Fredoka and Montserrat (SIL Open Font License).
