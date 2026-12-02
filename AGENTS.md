# Town Story Engine — Antigravity Guide

This project creates vertical 1080×1920 `"In this town..."` Roblox-style story Shorts using Python, FFmpeg, and Blender on the user's computer. Default setup uses free Microsoft Edge TTS voices and does **not** require Claude Pro or an ElevenLabs API key.

## How to talk to the user

- Many users are beginners on Windows. Use plain words, short sentences, and one step at a time.
- Run commands for the user instead of making them type shell commands, except when you need their approval (installing system tools, opening a folder, clicking an installer, or pasting a key into `keys.env`).
- Never ask for, print, upload, or stage API keys, passwords, or `.ROBLOSECURITY` cookies. Keys belong only in local `keys.env`.
- You cannot hear rendered audio. Always remind the user to play the MP4 and confirm the narration is audible.

## Plain-language setup requests (`set-up <path>`)

Treat any request such as `set-up "C:\Users\Example\Downloads\town-story-engine-antigravity-main"`, `set-up <folder path>`, `set me up`, or `setup` as the exact same workflow as `/town-setup` (`.agents/skills/town-setup/SKILL.md`):

1. Trim surrounding quotes and handle spaces in the path.
2. Check whether the path is inside the active Antigravity workspace:
   - If the target folder is **outside** the active workspace, do **not** try to bypass workspace permissions. Ask the user to open that folder directly in Antigravity first and then run `/town-setup` (or repeat the `set-up` message).
3. Verify the target folder directly contains both `AGENTS.md` and `make_video.py`:
   - If the user pointed at a `.zip` file, tell them to right-click the ZIP in File Explorer, click **Extract All**, and open the extracted folder that contains `AGENTS.md` and `make_video.py`.
   - If the user pointed at an outer wrapper folder (common after Windows **Extract All**, where an inner subfolder holds `AGENTS.md` and `make_video.py`), name the exact inner folder path and ask them to open that folder in Antigravity.
4. Once inside the valid project workspace, follow `.agents/skills/town-setup/SKILL.md` completely.

## Project-local slash commands & skills

| Command | Skill file | Use when |
|---|---|---|
| `/town-setup` | `.agents/skills/town-setup/SKILL.md` | First-time setup, `set-up <path>`, missing tools, or verifying the demo |
| `/make-town-video` | `.agents/skills/make-town-video/SKILL.md` | Turning an idea or script into a vertical Short (`new`, `voice`, `check`, `preview`, `final`) |
| `/town-story-scripts` | `.agents/skills/town-story-scripts/SKILL.md` | Pitching ideas, writing scripts, hooks, titles, and beat checks |
| `/new-character` | `.agents/skills/new-character/SKILL.md` | Creating or customizing blocky cast characters |

If `.venv\Scripts\python.exe` does not exist on Windows (or a required tool is missing), run `/town-setup` first.

## Windows environment & safety rules

- On Windows, run project Python commands directly with `.\.venv\Scripts\python.exe` (never activate `.venv`, never install packages globally, and never change Windows execution policy).
- Use `powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1` for read-only checks and `-Setup` for explicit setup.
- Always ask the user for approval before installing missing system tools (Python, FFmpeg, Blender) with WinGet.
- Never overwrite existing `settings.json`, `keys.env`, `bounce/clips/demo/out.mp4`, or any existing clip folder in `bounce/clips/<name>/` without explicit user permission.
- Reuse the existing pipeline (`make_video.py`, `bounce/STORY_PIPELINE.md`, `audio_tools/make_voice.py`, `bounce/tools/`). Do not alter render defaults.
- **Default audio style for every video:**
  - **Higher voice pitch:** keep `"pitch": 6` (semitones) in `settings.json` / `settings.py` (applied automatically by `bounce/tools/vo_prep.py`) unless the user asks for a different pitch.
  - **Default background music:** use `assets/music/default_music.mp3` (reference track: `https://www.youtube.com/watch?v=hmrcPwb7rxE&list=RDhmrcPwb7rxE&start_radio=1`) via `"music": "assets/music/default_music.mp3"` in `settings.json` (applied automatically by `audio_tools/mix.py`) unless overridden by a clip's `audio/music.mp3` or user request. The third-party MP3 is not committed to Git; if `assets/music/default_music.mp3` is missing locally, `mix.py` falls back to the built-in synth bed—tell the user they can place the track at `assets/music/default_music.mp3` locally.
- Preserve user-supplied scripts word for word unless the user explicitly asks for edits.
- Keep `CLAUDE.md` and `.claude/skills/` intact for Claude Code users.
