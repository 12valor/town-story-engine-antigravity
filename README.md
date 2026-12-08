# Town Story Engine

Make **“In this town…”** story Shorts with blocky characters, spring animation, narration, and word-by-word captions. The engine renders locally with Python, Blender, and FFmpeg. Final videos are 1080 × 1920 MP4s.

[Watch the bundled demo](examples/demo/demo_preview.mp4) (10.6 seconds, 1080 × 1920, 24 fps, with audio).

![Town Story Engine cast lineup](assets/cast_lineup.jpg)

## Quick start with one prompt

If you downloaded a ZIP, extract it first. Open the folder that directly contains `AGENTS.md`, `setup-windows.ps1`, and `make_video.py` in Antigravity, Claude Code, or another local coding agent with terminal access. Paste this into its chat.

```text
Set up Town Story Engine in this Windows workspace. Run the commands
yourself. Read AGENTS.md and follow .agents/skills/town-setup/SKILL.md.

Check for Python 3.10+, FFmpeg, and Blender 4.2+. Reuse working tools
and ask before installing missing system tools. Create or reuse the
project-local .venv and run the Blender EEVEE check.

Render the narrated demo with the default Edge TTS voice. Preserve
existing settings and ask before rerendering an existing demo. Verify
the MP4 has video and audio streams. Give me its full local path so
I can play it and check that the narration is audible.
```

The default Microsoft Edge TTS voice requires internet access and works without an API key. In Antigravity, you can also run `/town-setup` or type `set-up "<full path to the extracted project folder>"`. For the Claude Code walkthrough, see [TUTORIAL.md](TUTORIAL.md).

<details>
<summary>Manual setup commands for Windows</summary>

Run these from the project folder in PowerShell.

### 1. Check tools and set up the project

```powershell
powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1
powershell -ExecutionPolicy Bypass -File .\setup-windows.ps1 -Setup
```

The first command checks dependencies. The second creates or reuses `.venv`, installs the Python packages into it, creates missing local config files, and tests Blender by rendering one small EEVEE frame. If system tools are missing and you want setup to install them with WinGet, rerun with `-Setup -InstallSystemTools`.

### 2. Render and check the demo

After setup reports **EEVEE render check passed**, run the demo if the demo folder is new or you intend to replace its render.

```powershell
.\.venv\Scripts\python.exe make_video.py demo
ffprobe -v error -show_entries 'format=duration:stream=codec_type,width,height' -of compact .\bounce\clips\demo\out.mp4
```

Expect a 540 × 960 video stream, an audio stream, and a positive duration. Open `bounce/clips/demo/out.mp4` and play it with sound.

</details>

<details>
<summary>Upgrade an older installation</summary>

Extract the new edition into a sibling folder and keep the old folder as a backup. Reuse your installed Python, FFmpeg, and Blender. Run setup in the new folder to create its own virtual environment, then copy compatible stories, custom assets, and settings into it. Verify the demo from the new folder before switching your work over.

</details>

## Give your agent a video brief

```text
Follow .agents/skills/make-town-video/SKILL.md. Make a 30-second vertical
short from this idea: In this town, every watch warns its owner about
danger. Mine warns me about everybody else.

If I supply a script, keep my wording. If I attach narration, use it
to time the action and captions. Stage the story, run the clip checks,
and show me the preview before rendering the final MP4.
```

| Antigravity command | What it does |
| --- | --- |
| `/town-setup` | Check your tools and render the demo |
| `/make-town-video` | Turn an idea or script into a Short |
| `/town-story-scripts` | Pitch story ideas and draft scripts |
| `/new-character` | Create or customize a member of the cast |

## Where videos live

Each video lives in `bounce/clips/<name>/`.

| File | Purpose |
| --- | --- |
| `script.txt` | Narration text |
| `plan.json` | Cast, locations, and actions timed to the narration |
| `audio/vo_raw.mp3` | Optional recording supplied before the voice step |
| `timings.json` | Generated word timings used for animation and captions |
| `out.mp4` | Latest rendered video |

Preview and final renders share `out.mp4`. Copy the preview to another filename before running the final render if you want to keep both.

## Render a story manually

Create a new clip and use [the demo plan](examples/demo/plan.json) and [story pipeline guide](bounce/STORY_PIPELINE.md) to stage its cast and actions in `plan.json`.

```powershell
.\.venv\Scripts\python.exe make_video.py new my-short --text "In this town, every watch predicts danger."
```

Once the plan is ready, prepare narration and word timings, check the staging, and render a preview.

```powershell
.\.venv\Scripts\python.exe make_video.py voice my-short --target 30
.\.venv\Scripts\python.exe make_video.py check my-short
.\.venv\Scripts\python.exe make_video.py preview my-short
```

Review the 540 × 960 preview with sound and fix any issues before exporting the 1080 × 1920 final.

```powershell
.\.venv\Scripts\python.exe make_video.py final my-short
```

## Voice, music, and characters

- **Voice.** The default is Microsoft Edge TTS. For offline narration, run setup with `-Setup -Kokoro` and set `voice.provider` to `kokoro` in `settings.json`. For ElevenLabs, set it to `elevenlabs` and save `ELEVENLABS_API_KEY` in local `keys.env`. A supplied `audio/vo_raw.mp3` takes priority over generated speech.
- **Music.** Add an instrumental at `bounce/clips/<name>/audio/music.mp3` to override the track configured in `settings.json`. Without a music file, the mixer generates a background bed.
- **Characters.** Use the bundled cast or customize it with [the character guide](CHARACTERS.md).

## Troubleshooting

- **Antigravity doesn’t show the slash commands.** Reopen the folder that directly contains `AGENTS.md` and `make_video.py`, then start a fresh chat. You can also use the setup prompt above.
- **Blender or FFmpeg is missing after installation.** Reopen your agent or PowerShell so it picks up PATH changes, then rerun the check. For a custom Blender install, set `blender` in `settings.json` to the full executable path.
- **The render stops before writing `out.mp4`.** Check the Blender error and run `make_video.py check <name>` with the project’s Python. If Blender runs out of memory during the final render, set `render_jobs` to `1` in `settings.json` and retry.

## Credits and license

Adapted from [Town Story Engine](https://github.com/CocajolaOffical/town-story-engine). The code and documentation use the [MIT license](LICENSE). Bundled third-party assets have separate terms.

- Roblox avatar items and models belong to Roblox and their respective creators.
- Sound effects come from Kenney and BigSoundBank. See the [sound effect licenses](assets/sfx/LICENSES.md).
- Ground textures come from ambientCG under CC0. See the [texture credits](assets/textures/LICENSES.md).
- Fredoka and Montserrat use the SIL Open Font License.
