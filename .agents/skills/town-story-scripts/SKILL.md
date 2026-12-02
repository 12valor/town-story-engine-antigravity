---
name: town-story-scripts
description: Pitch ideas and write paced scripts for vertical "In this town..." / "In this world..." Roblox-style story Shorts, including hooks, loopholes, word budgets, titles, and engine visualizability checks. Use for /town-story-scripts or when the user asks for ideas, hooks, titles, or a script.
---

# Town Story Scripts

Write tight, visual scripts tailored for the Town Story Engine. Pair with `/make-town-video` once the user approves the script.

Show the user the title and plain script text first, and wait for approval before building a video.

## 1. Before writing

1. If there is no premise yet, pitch 3 concrete ideas (section 6) and let the user pick. Ask at most one question.
2. Length: suggest **45–60 s for a first video** (faster to render); 90–140 s works well once they are comfortable.
3. Cast: inspect available characters (`.\.venv\Scripts\python.exe make_video.py cast` on Windows, or `python make_video.py cast`) and `assets/cast_lineup.jpg`. Use short, original character names (Leo, Mia, Jax...).
4. If `my-notes/what-works.md` exists, read it first so the user's own notes guide the draft.

## 2. Pacing & word budgets

| Target | Value |
|---|---|
| Narration pace | ~4.3 words/second, no pauses over 0.8 s |
| First sentence | 12 words or fewer, containing the rule AND its consequence |
| Shots | New picture roughly every 1–2 seconds (never over 3 s) |
| Perspective | First person ("I") usually works best; third person is fine |
| Ending | Hard stop on the last word — concrete callback, never a moral |

| Video length | Words (±5%) | Approx. shots |
|---|---|---|
| 30 s | 130 | 28 |
| 60 s | 260 | 55 |
| 90 s | 390 | 82 |
| 120 s | 520 | 110 |

Count the exact words instead of estimating.

## 3. Premise & visualizability

Start with **"In this town,"** or **"In this world,"** plus one visible rule and a cartoon-deadly or permanent consequence.

Check every line against what the engine can animate (`bounce/STORY_PIPELINE.md`):
- Falls, launches, drops, sinking/popping from the floor, flying, running, chases.
- Body size changes, poofing into creatures (turkey, pigeon, bugs, beetles, fireflies), bug spots/antennae/wings.
- Crowds following, copying actions, surging, or leaving.
- Giant creatures, counters/signs, sparkles/flashes.
- 20+ facial expressions, pointing, waving, hugs, high fives, held or placed props.
- Built-in sets: school front/hallway/cafeteria, driveway, bedroom, dining room, park, playground, doctor's office, North Pole, maze, baseplate (plus any custom sets in `bounce/render/setlib/`).

If a line needs a new set or prop, flag it clearly with the script so the user can decide whether to build it or tweak the line.

Keep stories kid-safe: cartoon peril only, no gore, no realistic weapons on people, no copied creator scripts or real brands.

## 4. Beat map (scale to length)

| Time (~110 s) | Beat | What happens |
|---|---|---|
| 0–2.5 s | Hook | `"In this town, [rule + consequence]."` Rule visibly fires with big motion from frame 1. |
| 2.5–15 s | World | 2–4 quick visual examples (1 example for 30–60 s). |
| 15–25 s | Me | Narrator is on the losing end of the rule; best friend introduced. |
| ~25–30 s | Loophole | Second rule mentioned like trivia, visually shown. |
| 15–40 s | Loved one | Someone the narrator loves is put in danger. |
| 35–55 s | First try | Narrator tries to fix it and it backfires. |
| 55–80 s | Escalation | Villain acts, counter ticks, stakes rise every 8–10 s. |
| ~80–88 s | Reveal | `"That's when I realized..."` |
| 88–100 s | Climax | Action win powered by the loophole. |
| Last line | Button | Concrete callback/gag echoing the opening. Hard stop. |

Writing constraints: 4–12 words per sentence, exact numbers, max 4 named characters, never more than two list sentences in a row, no "follow for more".

## 5. Ideas & scorecard

When pitching ideas, start from specific everyday moments (substitute teacher, group project, last slice of pizza, fire drill, borrowed watch) and collide two concrete ideas.

Pitch the top 3 with: (a) first sentence, (b) first visual frame, (c) who is in danger, (d) loophole, (e) final callback line.

Score ideas 0–22 (aim for 15+) across: concrete visual, deadly/permanent stakes, frame-1 rule visibility, loophole payoff, villain with a face, loved one at risk, narrator's weakness turns into the win, reveal, action climax, callback ending, and engine readiness.

## 6. Titles & saving

Offer 3 short titles (2–4 words, at most one word in ALL CAPS).

Save approved drafts to `scripts/<slug>.md` with:
- Title, target length, exact word count, rule, loophole, cast, score
- `## Script` (one clean narration paragraph)
- `## Pictures` table (`sentence | objects | places | actions | engine has it?`)

Before showing the script, verify: starts with `"In this town,"`/`"In this world,"`, sentence 1 ≤ 12 words with consequence, word count within 5%, loophole paid off, callback ending, and all visuals accounted for.
