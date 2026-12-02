---
name: make-town-video
description: Create a finished vertical 1080x1920 "In this town..." Roblox-style story Short from an idea or user script using the existing Town Story Engine pipeline (script, cast, plan.json, voice, check, preview, final). Use for /make-town-video or when the user asks to make or render a video.
---

# Make a Town Story Video

Turn an idea or supplied script into a vertical 1080×1920 MP4 at `bounce/clips/<video-name>/out.mp4` using the existing engine pipeline and render defaults.

Use `.\.venv\Scripts\python.exe` on Windows whenever `.venv\Scripts\python.exe` exists (otherwise `python`). Never activate `.venv` or install packages globally.

## 0. Check readiness

If `.venv\Scripts\python.exe` is missing on Windows, `settings.json` is missing, or a tool check fails, run `/town-setup` first.

## 1. Script & project name

- **User supplied a script:** preserve their wording **word for word** unless they explicitly ask for edits. If a line asks for something not yet in the engine, point out that line and ask whether to build the missing set/prop or adjust the wording.
- **User gave an idea:** draft the script following `.agents/skills/town-story-scripts/SKILL.md`. Show the title and plain script text and ask for approval before building.
- **User has no idea yet:** pitch 3 ideas using `town-story-scripts` and let them pick.
- **Length:** suggest 45–60 seconds for a first video (faster render), or ~90 seconds otherwise.
- Choose a short lowercase slug (`watch_warning`, `nose_grows`).
- **Overwrite protection:** if `bounce/clips/<name>/` already exists, ask before modifying or overwriting it.

## 2. Initialize the clip

```powershell
.\.venv\Scripts\python.exe make_video.py new <name> --text "<exact script>"
.\.venv\Scripts\python.exe make_video.py cast
```

Check `assets/cast_lineup.jpg` to pick characters. If `settings.json` defines a non-empty `"default_hero"`, use it as the default main character unless the user requests someone else; otherwise pick from the bundled cast. If the user wants a new character, use `/new-character`.

## 3. Stage `plan.json`

Before staging the first video in a session, read:
1. `bounce/STORY_PIPELINE.md` (staging rules, sets, props, verbs, checks)
2. The top docstring of `bounce/tools/plan_story.py` (`plan.json` format and verbs)
3. `examples/demo/plan.json` (compact working example)

Fill in `bounce/clips/<name>/plan.json`:
- `"cast"`: role → character name.
- Every beat: `"set"`, `"place"` (`[x, y, yaw]`, yaw 0 faces camera), `"do"` (word-timed actions like `"at": "w3"`), `"life"` (`[walkers, groups]`).
- Beat 1 must be a high-motion hook firing in the first second.
- Every object, place, and action named in a line must appear on screen. Build reusable sets/props if needed rather than misusing unrelated sets.

## 4. Voice & caption timings

If the user has their own recording, place it at `bounce/clips/<name>/audio/vo_raw.mp3` **before** running `voice` (it automatically takes priority over TTS).

```powershell
.\.venv\Scripts\python.exe make_video.py voice <name> --target <seconds>
```

Uses the voice configured in `settings.json` (free Microsoft Edge TTS by default; Kokoro offline if configured; ElevenLabs if configured with a key in `keys.env`) with the default higher voice pitch (`"pitch": 6` semitones, applied automatically by `bounce/tools/vo_prep.py`) unless the user asks for a different pitch. Pass `--redo` only when regenerating voice after a script change.

## 5. Validate staging (must reach 0 problems)

```powershell
.\.venv\Scripts\python.exe make_video.py check <name>
```

Fix every problem reported in `plan.json` and re-run `check` until it prints `0 problem(s)`.

## 6. Preview & inspect

Tell the user you are rendering a quick 540×960 preview:

```powershell
.\.venv\Scripts\python.exe make_video.py preview <name>
```

Inspect `bounce/clips/<name>/sheet_01.jpg`, `sheet_02.jpg`, ... to verify framing, faces, sets, and hook motion. Fix any issues in `plan.json`, re-run `check` and `preview`.

If the user asked to see a preview before rendering the final video, share `bounce/clips/<name>/out.mp4` (and contact sheet highlights) and **wait for their confirmation** before running `final`.

## 7. Final 1080×1920 render

Tell the user this step renders full 1080×1920 quality (roughly 5–30 minutes depending on length and GPU/CPU):

```powershell
.\.venv\Scripts\python.exe make_video.py final <name>
```

Do not change the engine's render defaults. If the user's PC slows down heavily, offer to set `"render_jobs": 1` in `settings.json`.

## 8. Verify & hand off

- Confirm `bounce/clips/<name>/out.mp4` exists, has nonzero duration, and has decodable video + audio (`ffprobe`).
- Share the exact path: `bounce\clips\<name>\out.mp4` (1080×1920, ready for Shorts / TikTok / Reels).
- Remind the user to listen to the video to confirm narration and music sound good (you cannot hear audio).
- **Default background music:** `settings.json` defaults to `"music": "assets/music/default_music.mp3"` (reference track: `https://www.youtube.com/watch?v=hmrcPwb7rxE&list=RDhmrcPwb7rxE&start_radio=1`), applied automatically by `audio_tools/mix.py` whenever that local file exists (not committed to Git; falls back to the built-in synth bed if absent). To use a different track for one clip, place an instrumental file at `bounce/clips/<name>/audio/music.mp3` and run `.\.venv\Scripts\python.exe make_video.py post <name>`.
