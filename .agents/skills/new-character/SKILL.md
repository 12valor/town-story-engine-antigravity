---
name: new-character
description: Create a new blocky character for Town Story Engine by mixing bundled clothes/hair/skin, applying custom PNG templates, or using a free Roblox API key stored in keys.env. Use for /new-character or when the user asks to create or customize a character.
---

# Make a New Character

Full reference: `CHARACTERS.md`. Run the commands for the user; they only describe who they want.

Use `.\.venv\Scripts\python.exe` on Windows whenever `.venv\Scripts\python.exe` exists (otherwise `python`).

## 1. Inspect the current cast

```powershell
.\.venv\Scripts\python.exe make_video.py cast
```

Check `assets/cast_lineup.jpg` to see bundled outfits and hairstyles you can mix and match.

## 2. Create the character

Pick the simplest path that matches what the user wants:

**A. Mix and match bundled parts (offline, no account or key needed):**
```powershell
.\.venv\Scripts\python.exe new_character.py coach --like dad --shirt-from principal --pants-from jax --hair-from gary --skin brown --height 1.15 --role "the gym coach"
```
- `--like`: base character. `--shirt-from`, `--pants-from`, `--hair-from`: copy pieces from existing cast.
- `--skin`: `light`, `fair`, `tan`, `brown`, `dark`, `yellow`, `green`, `blue`, or hex `#E0AC86`.
- `--bald`: removes hair/hats. `--height`: `1.0` kid, `1.1`–`1.2` adult.

**B. Custom clothing PNG templates (585×559 Roblox shirt/pants templates):**
```powershell
.\.venv\Scripts\python.exe new_character.py sam --like ben --shirt path\to\shirt.png --pants path\to\pants.png
```

**C. Any Roblox catalog item or account look (optional free Roblox API key):**
- Requires `ROBLOX_API_KEY=` stored locally in `keys.env` (walk the user through `CHARACTERS.md` section "Way 3: Use any Roblox item").
- Never ask for, print, or accept a Roblox password or `.ROBLOSECURITY` cookie.
```powershell
.\.venv\Scripts\python.exe new_character.py sam --like ben --shirt <catalog_id> --pants <catalog_id> --hair <catalog_id>
.\.venv\Scripts\python.exe new_character.py sam --copy-user <RobloxUsername>
```

## 3. Preview the character

```powershell
.\.venv\Scripts\python.exe tools\cast_picture.py <name>
```

Inspect `cast_lineup.png` and show the result to the user. If they want to refresh the full cast sheet, run `.\.venv\Scripts\python.exe tools\cast_picture.py` and update `assets/cast_lineup.jpg` (RGB, half size, JPEG quality 85).

## Common errors

- `"not bundled ... add a free ROBLOX_API_KEY"`: item isn't bundled — use option A/B, or configure a free API key in `keys.env` (option C).
- `"Roblox install not found"`: building new character meshes requires the free Roblox client (`https://www.roblox.com/download`). Videos using existing characters do not need Roblox installed.
- `"Roblox refused the API key"`: check `legacy-asset:manage` permission, expiration, and IP allowlist per `CHARACTERS.md`.
