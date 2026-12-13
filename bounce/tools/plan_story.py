"""Automatic staging: plan.json (beats: line, place, marks, actions, optional shots) -> animated segments.

A clip folder with plan.json gets this story.py (make_video.py writes it):

    import os, sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
    import plan_story
    FPS, SEGMENTS, frames_of, build = plan_story.load(os.path.dirname(os.path.abspath(__file__)))

plan.json
{
  "cast": {"leo": "red", "mia": "mia"},                 role -> avatar (assets/avatars_classic/<avatar> preferred)
  "beats": [
    {"text": "In this world, when you fall for someone, you literally fall.",   exact script words, in order
     "set": "school_front",                                                     render/sets.py, sets_school, setlib
     "place": {"leo": [-7, 0.5, -90], "mia": [9, -1.5, 90]},                    x, y, yaw (yaw 0 faces the camera +y)
     "do": [{"who": "leo", "do": "run", "to": [-0.5, 0.5], "at": "w0"},
            {"who": "leo", "do": "face", "face": "love", "at": "w5"},
            {"who": "leo", "do": "fall", "at": "w9"}],                          fall: the IMPACT lands at that word
     "shots": [{"at": "w0", "on": "leo", "size": "medium", "height": "chest", "az": 45, "follow": true}],  optional
     "shot_lighting": true,   optional side key and edge light for close coverage (default true)
     "life": [4, 2],            extras: walkers, idle groups (default from the set; [0, 0] = nobody)
     "bus": "w2",               a school bus passes behind (school_front)
     "sfx": [["sparkle", "w5", 0.5]],
     "look": "hall_night"}      optional look override
  ]
}

"at": "wN" = start of the beat's N-th word (0-based), "wN+0.3" / "wN-0.2" offsets, or seconds from the beat start.
Verbs: walk run scurry carry (to [x,y], "stop": false keeps walking), fall (face, direction), fall_back,
drop (height: falls out of the sky, impact at "at"), sink (to/by, slam), pop (out of the floor), slide (dist, after a fall), backwards (dist, dur), get_up,
help_up (target), jump (dx, dy, height), hop, pose (pose, face), look (turn, nod), nod, shock, wave (side),
point (xy), face (face), turn (yaw), alive (until), hide, show, sfx (name, gain), hold (item), sit (on), stand,
lie, sleep (on: bed), eat (item, until), ride (to, until), give (to, item). See STORY_PIPELINE "Using the set".
Actors with no actions in a beat stay alive (breathing). Shots: omitted -> automatic coverage (a cut every
<= 2.2 s, size/angle variety, follow on walkers, a low kick shot on every fall, a punch on reactions).
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
B = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(B, "core"), os.path.join(B, "moves"), os.path.join(B, "camera")]
import anim  # noqa: E402
import walk as W  # noqa: E402
import jump as J  # noqa: E402
import fall as FL  # noqa: E402
import sit as SI  # noqa: E402
import act as A  # noqa: E402
import shots as C  # noqa: E402
import crowd  # noqa: E402
import setinfo  # noqa: E402
import propinfo  # noqa: E402
import use as U  # noqa: E402

F = anim.F30
FPS = 24
AUTO = [("medium", "chest", 20), ("wide", "chest", -35), ("close", "chest", 10), ("medium", "high", 55),
        ("medium", "ground", -50), ("wide", "high", 120), ("close", "chest", -25)]

SUPPORTED_VERBS = {
    "sfx", "walk", "run", "scurry", "carry", "fall", "drop", "fall_back", "slide", "backwards",
    "get_up", "help_up", "jump", "hop", "pose", "look", "nod", "shock", "wave", "point", "face",
    "expression", "flash", "turn", "alive", "turkey", "unturkey", "sink", "pop", "hold", "selfie",
    "photo", "loop", "pushup", "sit", "stand", "lie", "sleep", "eat", "rock_race", "ride", "give",
    "bug", "cure", "hug", "high_five", "draw", "scoop", "fly", "land", "hide", "vanish", "show",
    "knock", "set_down", "put_down", "pick_up", "grab", "react",
}

FACE_ALIASES = {
    "surprise": "surprised",
    "worry": "worried",
    "relief": "relieved",
    "scared": "worried",
    "fear": "terror",
    "confused": "sus",
}

_FACES_DIR = os.path.join(os.path.dirname(B), "assets", "generated", "faces")
_KNOWN_FACES_CACHE = None


def _known_faces():
    global _KNOWN_FACES_CACHE
    if _KNOWN_FACES_CACHE is None:
        names = {"neutral"} | set(FACE_ALIASES.keys()) | set(FACE_ALIASES.values())
        if os.path.isdir(_FACES_DIR):
            for fn in os.listdir(_FACES_DIR):
                if fn.endswith(".png"):
                    names.add(fn[:-4])
        _KNOWN_FACES_CACHE = names
    return _KNOWN_FACES_CACHE


def _canon_face(name):
    if name is None:
        return None
    s = str(name).strip().lower()
    if not s or s == "neutral":
        return "neutral"
    return FACE_ALIASES.get(s, s)

_AT_RE = re.compile(r"^w(\d+)\s*([+-]\s*[\d.]+)?$")


def _valid_at_token(v, n_words):
    if isinstance(v, (int, float)):
        return None if v >= 0 else "negative time %r" % (v,)
    m = _AT_RE.match(str(v).strip())
    if not m:
        return "invalid timing %r (expected seconds or 'wN[+-sec]')" % (v,)
    idx = int(m.group(1))
    if n_words > 0 and idx >= n_words + 2:
        return "word index w%d exceeds beat length (%d words)" % (idx, n_words)
    return None


def validate_plan(plan_dict):
    """Validate action names, actors, targets, required props, timing, and essential beat actions.
    Returns list of (beat_index, message) errors. Never silently accepts unsupported verbs."""
    errors = []
    cast = plan_dict.get("cast") or {}
    if "shot_lighting" in plan_dict and not isinstance(plan_dict["shot_lighting"], bool):
        errors.append((0, "plan shot_lighting must be true or false"))
    held_state = {}      # actor -> item carried across beats
    placed_state = {}    # set_name -> {item_name}
    prev_set = None

    for i, b in enumerate(plan_dict.get("beats", [])):
        cur_set = b.get("set", "baseplate")
        if "shot_lighting" in b and not isinstance(b["shot_lighting"], bool):
            errors.append((i, "beat shot_lighting must be true or false"))
        if cur_set != prev_set:
            placed_state.setdefault(cur_set, set())
        prev_set = cur_set

        words = _words(b.get("text", ""))
        place = b.get("place") or {}
        known_actors = set(place) | set(cast)
        beat_held = {k: v for k, v in held_state.items() if k in known_actors}
        beat_verbs = set()

        for j, d in enumerate(b.get("do", [])):
            if not isinstance(d, dict) or "do" not in d:
                errors.append((i, "action #%d is missing required 'do' verb" % j))
                continue
            verb = d["do"]
            if verb not in SUPPORTED_VERBS:
                errors.append((i, "unsupported action verb %r (supported verbs include: knock, set_down, pick_up, react, walk, carry, hold, ...)" % verb))
                continue
            beat_verbs.add(verb)

            for tf in ("at", "until"):
                if tf in d and d[tf] is not None:
                    if tf == "until" and str(d[tf]).strip().lower() == "end":
                        continue
                    err = _valid_at_token(d[tf], len(words))
                    if err:
                        errors.append((i, "%s.%s: %s" % (verb, tf, err)))

            if verb == "sfx":
                if not d.get("name"):
                    errors.append((i, "sfx action is missing 'name'"))
                continue

            who = d.get("who")
            if not who or who not in known_actors:
                errors.append((i, "%s: unknown or missing actor 'who'=%r" % (verb, who)))
                continue

            if verb in ("walk", "run", "scurry", "carry", "ride", "rock_race"):
                to = d.get("to")
                if not (isinstance(to, (list, tuple)) and len(to) >= 2 and all(isinstance(v, (int, float)) for v in to[:2])):
                    errors.append((i, "%s (%s): missing valid 'to': [x, y]" % (verb, who)))
            elif verb in ("help_up", "scoop"):
                tg = d.get("target")
                if not tg or tg not in known_actors:
                    errors.append((i, "%s (%s): unknown or missing 'target'=%r" % (verb, who, tg)))
            elif verb in ("give", "hug", "high_five"):
                tg = d.get("to")
                if not tg or tg not in known_actors:
                    errors.append((i, "%s (%s): unknown or missing target 'to'=%r" % (verb, who, tg)))
                if verb == "give":
                    item = d.get("item", "cookie")
                    if item not in propinfo.HAND:
                        errors.append((i, "give (%s): item %r is not a renderable hand prop" % (who, item)))
                    else:
                        beat_held.pop(who, None)
                        if tg in known_actors:
                            beat_held[tg] = item
            elif verb == "pose":
                ps = d.get("pose")
                if isinstance(ps, str) and ps not in A.POSES:
                    errors.append((i, "pose (%s): unknown pose %r" % (who, ps)))
                elif not isinstance(ps, (str, dict)):
                    errors.append((i, "pose (%s): missing 'pose' name or dict" % who))
            elif verb == "hold":
                item = d.get("item", "phone")
                if item not in propinfo.HAND:
                    errors.append((i, "hold (%s): item %r is not a renderable hand prop" % (who, item)))
                else:
                    if "until" not in d:
                        beat_held[who] = item
                    else:
                        beat_held.pop(who, None)
            elif verb in ("pick_up", "grab"):
                item = d.get("item")
                if not item or item not in propinfo.HAND:
                    errors.append((i, "%s (%s): item %r must be a renderable hand prop" % (verb, who, item)))
                else:
                    beat_held[who] = item
                    placed_state.setdefault(cur_set, set()).discard(item)
            elif verb in ("set_down", "put_down"):
                item = d.get("item") or beat_held.get(who)
                if not item:
                    errors.append((i, "%s (%s): no 'item' specified and actor is not holding anything" % (verb, who)))
                elif item not in propinfo.PROPS:
                    errors.append((i, "%s (%s): item %r is not in propinfo.PROPS" % (verb, who, item)))
                else:
                    beat_held.pop(who, None)
                    placed_state.setdefault(cur_set, set()).add(item)
            elif verb == "knock":
                cnt = d.get("count", 3)
                if not isinstance(cnt, int) or cnt < 1 or cnt > 10:
                    errors.append((i, "knock (%s): 'count' must be an integer 1..10 (got %r)" % (who, cnt)))
            elif verb in ("face", "expression"):
                expr = d.get("face") if "face" in d else d.get("expression")
                if not expr:
                    errors.append((i, "%s (%s): missing 'face'/'expression' name" % (verb, who)))
                elif str(expr).strip().lower() not in _known_faces():
                    errors.append((i, "%s (%s): unknown expression %r" % (verb, who, expr)))
                if "until" in d and str(d["until"]).strip().lower() != "end":
                    uerr = _valid_at_token(d["until"], len(words))
                    if uerr:
                        errors.append((i, "%s (%s) until: %s" % (verb, who, uerr)))
            elif "face" in d and d["face"] is not None:
                if str(d["face"]).strip().lower() not in _known_faces():
                    errors.append((i, "%s (%s): unknown face %r" % (verb, who, d["face"])))

        # Essential narration-action checks so key described physical beats never silently degrade into idle
        low = b.get("text", "").lower()
        waived = {k.lower() for k in (b.get("not_shown") or {})}
        if re.search(r"\bknocks?\b|\bknocked\b|\bknocking\b", low) and "knock" not in beat_verbs and "knock" not in waived and "knocks" not in waived:
            # Allow reaction beats ("I hear three knocks") when waived or when another beat stages the knocks,
            # but flag beats where an actor is actively knocking ("knocks three times", "knock on").
            if re.search(r"\b(he|she|it|i|they|\w+)\s+knocks?\b|\bknocks?\s+(three|twice|once|\d+|on|at)\b", low):
                errors.append((i, "narration describes knocking but beat has no 'knock' action"))
        if re.search(r"\b(sets?|puts?)\s+(the\s+|his\s+|her\s+|a\s+)?(\w+\s+){0,2}down\b", low):
            if not (beat_verbs & {"set_down", "put_down"}) and "set_down" not in waived:
                errors.append((i, "narration describes setting something down but beat has no 'set_down' action"))

        held_state.update(beat_held)
        for actor_k in list(held_state):
            if actor_k in known_actors and actor_k not in beat_held:
                held_state.pop(actor_k, None)

    return errors


def _words(text):
    return [w for w in text.split() if w.strip()]


def _norm(w):
    return re.sub(r"[^a-z0-9']", "", w.lower())


class Plan:
    def __init__(self, clip):
        self.clip = clip
        self.p = json.load(open(os.path.join(clip, "plan.json"), encoding="utf8"))
        tp = os.path.join(clip, "timings.json")
        self.tm = json.load(open(tp)) if os.path.exists(tp) else None
        self._time_beats()
        self._compute_continuity()

    def _compute_continuity(self):
        """Carry forward location look, deterministic location seed, held props, and set-down props across beats."""
        base_seed = self.p.get("seed")
        prev_set = None
        prev_look = None
        loc_run = 0
        held_state = {}      # actor -> item still held at end of previous beat
        placed_by_set = {}   # set_name -> list of {prop, name, pos, yaw, scale}
        face_state = {}      # actor -> (face_name, carry_across_sets)
        run_state = {}       # actor -> {gait, style, phi, yaw, speed} when exiting beat in motion
        beats = self.p["beats"]

        for i, b in enumerate(beats):
            cur_set = b.get("set", "baseplate")
            same_loc = (cur_set == prev_set)
            if not same_loc:
                loc_run += 1
                prev_look = None
                face_state = {k: v for k, v in face_state.items() if v[1]}
                run_state = {}
            eff_look = b.get("look") if b.get("look") is not None else prev_look
            b["_eff_look"] = eff_look
            # Preserve legacy per-beat crowd seeds when no top-level plan seed is declared
            b["_loc_seed"] = (int(base_seed) * 1009 + loc_run * 37) if base_seed is not None else i

            who = set(b.get("place", {})) | {d["who"] for d in b.get("do", []) if "who" in d}
            # Snapshot incoming state for this beat
            explicit_hold_t0 = {
                d["who"] for d in b.get("do", [])
                if d.get("do") == "hold" and d.get("who") and str(d.get("at", 0.0)) in ("0", "0.0", "w0")
            }
            explicit_face_t0 = {
                d["who"] for d in b.get("do", [])
                if d.get("do") in ("face", "expression") and d.get("who") and str(d.get("at", 0.0)) in ("0", "0.0", "w0")
            }
            b["_in_held"] = {
                a: item for a, item in held_state.items()
                if a in who and a not in explicit_hold_t0
            }
            b["_in_face"] = {
                a: fn for a, (fn, _pin) in face_state.items()
                if a in who and a not in explicit_face_t0
            }
            b["_in_run"] = {a: dict(st) for a, st in run_state.items() if a in who}
            # Determine which actors continue running across the cut into beat i + 1 (same set)
            next_b = beats[i + 1] if i + 1 < len(beats) else None
            next_continues = set()
            if next_b and next_b.get("set", "baseplate") == cur_set:
                for nd in next_b.get("do", []):
                    if nd.get("do") in ("walk", "run", "scurry", "carry") and nd.get("who") in who:
                        nat = nd.get("at", 0.0)
                        if nat in (0, 0.0, "0", "0.0", "w0"):
                            next_continues.add(nd["who"])
            b["_cont_cut"] = sorted(next_continues)
            existing_prop_names = {
                (pr.get("name") or pr.get("prop") or "").lower()
                for pr in b.get("props", [])
            }
            b["_in_props"] = [
                dict(pr) for pr in placed_by_set.get(cur_set, [])
                if (pr.get("name") or pr.get("prop") or "").lower() not in existing_prop_names
            ]

            # Advance state to end of beat i for beat i + 1
            cur_held = dict(held_state)
            cur_face = dict(face_state)
            cur_placed = list(placed_by_set.get(cur_set, []))
            cur_pos = {k: list(v[:3]) for k, v in (b.get("place") or {}).items()}
            for d in b.get("do", []):
                v = d.get("do")
                w = d.get("who")
                if not w:
                    continue
                if v in ("face", "expression"):
                    fn = _canon_face(d.get("face") if "face" in d else d.get("expression"))
                    if fn in (None, "neutral") or "until" in d or d.get("hold") is False:
                        cur_face.pop(w, None)
                    else:
                        cur_face[w] = (fn, bool(d.get("carry", False)))
                elif v == "react":
                    kind = d.get("kind", "shock")
                    rface = _canon_face(d.get("face") or ("worried" if kind == "worry" else ("relieved" if kind == "relief" else "surprised")))
                    if rface in (None, "neutral") or d.get("hold") is False:
                        cur_face.pop(w, None)
                    else:
                        cur_face[w] = (rface, bool(d.get("carry", False)))
                elif v == "shock":
                    cur_face[w] = ("shock", False)
                elif v == "flash":
                    cur_face[w] = ("surprised", False)
                elif "face" in d and d["face"] is not None:
                    fn = _canon_face(d["face"])
                    if fn in (None, "neutral"):
                        cur_face.pop(w, None)
                    else:
                        cur_face[w] = (fn, False)
                if v in ("walk", "run", "scurry", "carry", "ride", "rock_race") and isinstance(d.get("to"), (list, tuple)) and len(d["to"]) >= 2:
                    p0 = cur_pos.get(w, [0.0, 0.0, 0.0])
                    dx, dy = d["to"][0] - p0[0], d["to"][1] - p0[1]
                    yw = math.degrees(math.atan2(-dx, dy)) if math.hypot(dx, dy) > 1e-4 else p0[2]
                    cur_pos[w] = [d["to"][0], d["to"][1], yw]
                elif v == "turn" and "yaw" in d:
                    cur_pos.setdefault(w, [0.0, 0.0, 0.0])[2] = d["yaw"]
                elif v == "hold":
                    item = d.get("item", "phone")
                    if "until" in d:
                        cur_held.pop(w, None)
                    else:
                        cur_held[w] = item
                elif v in ("pick_up", "grab"):
                    item = d.get("item")
                    if item:
                        cur_held[w] = item
                        cur_placed = [p for p in cur_placed if p.get("prop") != item]
                elif v in ("set_down", "put_down"):
                    item = d.get("item") or cur_held.get(w)
                    cur_held.pop(w, None)
                    if item:
                        pos = d.get("pos")
                        if not pos:
                            pl = cur_pos.get(w) or [0.0, 0.0, 0.0]
                            yw = math.radians(pl[2] if len(pl) > 2 else 0.0)
                            pos = [round(pl[0] - math.sin(yw) * 1.45, 3), round(pl[1] + math.cos(yw) * 1.45, 3), 0.05]
                        else:
                            pos = (list(pos) + [0.05])[:3]
                        cur_placed = [p for p in cur_placed if p.get("prop") != item]
                        cur_placed.append(dict(
                            prop=item, name=d.get("name", item.replace("_", " ")),
                            pos=tuple(pos), yaw=d.get("yaw", 0.0), scale=d.get("scale", 1.0),
                        ))
                elif v == "give":
                    item = d.get("item", "cookie")
                    cur_held.pop(w, None)
                    if d.get("to") and "until" not in d:
                        cur_held[d["to"]] = item
            held_state = cur_held
            face_state = cur_face
            placed_by_set[cur_set] = cur_placed
            # Compute deterministic outgoing stride phase for actors continuing a move across the cut
            cur_run_out = {}
            f0_, f1_ = frames_of(b["_t0"], b["_t1"])
            T0_, dur_ = f0_ / FPS, (f1_ - f0_) / FPS
            for w_cont in next_continues:
                w_acts = [d for d in b.get("do", []) if d.get("who") == w_cont]
                if not w_acts or w_acts[-1].get("do") not in ("walk", "run", "scurry", "carry"):
                    continue
                last_m = w_acts[-1]
                if last_m.get("stop") is True:
                    continue
                p0 = (b.get("place") or {}).get(w_cont, [0.0, 0.0, 0.0])
                pts = [(p0[0], p0[1])]
                for prev_m in w_acts[:-1]:
                    if prev_m.get("do") in ("walk", "run", "scurry", "carry") and prev_m.get("to"):
                        pts = [(prev_m["to"][0], prev_m["to"][1])]
                for vp in (last_m.get("via") or []):
                    pts.append((vp[0], vp[1]))
                pts.append((last_m["to"][0], last_m["to"][1]))
                dist_m = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(pts, pts[1:]))
                t_start = _at(b, last_m.get("at", 0.0), T0_)
                rem = max(0.15, dur_ - t_start)
                gait_m = W.resolve_gait(last_m["do"], last_m.get("style"))
                in_r = b["_in_run"].get(w_cont)
                start_mv = bool(in_r and t_start <= 0.08)
                phi_in = in_r["phi"] if start_mv else None
                t_dur = (float(last_m["dur"]) if "dur" in last_m
                         else (rem if dist_m / rem >= 4.5 else None))
                end_phi = W.estimate_end_phi(dist_m, gait=gait_m, start_moving=start_mv, stop_at_end=False,
                                             phi0=phi_in, target_dur=t_dur, speed=last_m.get("speed"))
                dx_, dy_ = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
                yw_ = math.degrees(math.atan2(-dx_, dy_)) if math.hypot(dx_, dy_) > 1e-4 else p0[2]
                cur_run_out[w_cont] = dict(gait=gait_m, phi=end_phi, yaw=yw_, speed=last_m.get("speed"))
            run_state = cur_run_out
            prev_set = cur_set
            prev_look = eff_look

    def _time_beats(self):
        beats = self.p["beats"]
        if self.tm:
            words, times = self.tm["words"], self.tm["times"]
            dur = self.tm["duration"]
        else:                                    # no voice yet: 2.6 words per second placeholder timing
            words = [w for b in beats for w in _words(b["text"])]
            times = [[i / 2.6, (i + 1) / 2.6] for i in range(len(words))]
            dur = len(words) / 2.6 + 0.5
        k = 0
        for b in beats:
            bw = _words(b["text"])
            b["_wt"] = []
            for w in bw:
                # tolerate small mismatches: search forward a few words for the same word
                j = k
                while j < min(len(words), k + 4) and _norm(words[j]) != _norm(w):
                    j += 1
                if j >= len(words) or _norm(words[j]) != _norm(w):
                    j = min(k, len(words) - 1)
                b["_wt"].append(times[j][0])
                k = j + 1
        for i, b in enumerate(beats):
            t0 = 0.0 if i == 0 else b["_wt"][0]
            t1 = beats[i + 1]["_wt"][0] if i + 1 < len(beats) else dur
            b["_t0"], b["_t1"] = t0, t1
        self.duration = dur

    def segments(self):
        return [("b%02d" % i, b["_t0"], b["_t1"], b.get("set", "baseplate"), None) for i, b in enumerate(self.p["beats"])]


def frames_of(t0, t1):
    return int(round(t0 * FPS)), int(round(t1 * FPS))


def _at(b, v, T0):
    """'wN[+-x]' or seconds-from-beat-start -> segment-local seconds."""
    if isinstance(v, (int, float)):
        return max(0.0, b["_t0"] - T0 + v)
    m = re.match(r"w(\d+)\s*([+-]\s*[\d.]+)?$", str(v).strip())
    if not m:
        return max(0.0, b["_t0"] - T0)
    i = min(int(m.group(1)), len(b["_wt"]) - 1)
    off = float(m.group(2).replace(" ", "")) if m.group(2) else 0.0
    return max(0.0, b["_wt"][i] - T0 + off)


# ------------------------------------------------------------------ story helpers (segment-local times)

def fall_now(S, a, t, face="love", direction=1):
    t0 = t - 5 * F
    if face:
        a.face(t0 - F, face)
    W.release(a, t0 - F)
    FL.trip_fall(a, t0, direction=direction, scene=S)


def drop_from(a, s, e, h):
    @a.layer
    def fn(actor, t):
        if t <= s:
            return {"root.z": h}
        if t >= e:
            return {}
        u = (t - s) / (e - s)
        return {"root.z": h * (1 - u * u)}


def slide(a, s, dist, dur=0.45):
    @a.layer
    def fn(actor, t):
        if t <= s:
            return {}
        u = min(1.0, (t - s) / dur)
        d = dist * (1 - (1 - u) ** 3)
        yaw = math.radians(actor.value("root.yaw", t))
        return {"root.x": -math.sin(yaw) * d, "root.y": math.cos(yaw) * d}


def backwards(a, s, e, dist):
    yaw = math.radians(a.value("root.yaw", s))
    x0, y0 = a.value("root.x", s), a.value("root.y", s)
    a.hold(s, ["root.x", "root.y"])
    a.ch["root.x"].key(e, x0 + math.sin(yaw) * dist, "linear")
    a.ch["root.y"].key(e, y0 - math.cos(yaw) * dist, "linear")

    @a.layer
    def fn(actor, t):
        if t < s or t > e:
            return {}
        k = math.sin(2 * math.pi * (t - s) / (10 * F))
        return {"lleg.swing": 26 * k, "rleg.swing": -26 * k, "larm.swing": -22 * k, "rarm.swing": 22 * k,
                "root.z": 0.05 * abs(k), "torso.pitch": -6}


def reach_down(a, t):
    W.release(a, t - F)
    A.pose(a, t, {"torso.pitch": 42, "head.nod": 18, "rarm.swing": 75, "larm.swing": 20, "rarm.raise": 6}, dur=2 * F)


def straighten(a, t, face=None):
    A.pose(a, t, {"torso.pitch": 0, "head.nod": 0, "rarm.swing": 0, "larm.swing": 0, "rarm.raise": 0}, dur=2 * F,
           face=face)


def bus_pass(S, t_mid, y=-9.5, speed=42.0, direction=1):
    span = 140.0
    ta, tb = t_mid - span / 2 / speed, t_mid + span / 2 / speed
    yaw = 0.0 if direction > 0 else 180.0
    S.props.append(dict(kind="bus", pos=(-direction * span / 2, y, 0.06), yaw=yaw,
                        path=[(ta, -direction * span / 2, y, yaw), (tb, direction * span / 2, y, yaw)]))
    S.effect(t_mid - 3.0, "sfx", name="bus_pass", gain=0.45)


# ------------------------------------------------------------------ creature props (turkey)

def _turkey_keys(start, legs, pecks, dur, speed=5.5, z0=0.0):
    """Waddle keys: start (t, x, y, yaw); legs [(t, x, y)] walk to each point from t; pecks [t]. Body bobs and
    rocks while walking, a peck pitches the whole bird forward. Keys every 1/12 s."""
    t0, x, y, yaw = start
    plan = []                         # (t_start, t_end, x0, y0, x1, y1)
    cx, cy, ct = x, y, t0
    for (t, x1, y1) in legs:
        ts = max(t, ct)
        d = math.hypot(x1 - cx, y1 - cy)
        plan.append((ts, ts + d / speed, cx, cy, x1, y1))
        cx, cy, ct = x1, y1, ts + d / speed
    keys = []
    n = int(dur * 12) + 1
    yw = yaw
    for i in range(n):
        t = i / 12.0
        px, py, z, rock, moving = x, y, 0.0, 0.0, False
        for (a, b_, x0, y0, x1, y1) in plan:
            if t >= b_:
                px, py = x1, y1
            elif t >= a:
                u = (t - a) / max(1e-6, b_ - a)
                px, py = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
                yw = math.degrees(math.atan2(-(x1 - x0), (y1 - y0)))
                z = 0.18 * abs(math.sin((t - a) * 14))
                rock = 8 * math.sin((t - a) * 14)
                moving = True
                break
        pitch = 0.0
        for pk in pecks:
            if 0 <= t - pk < 0.35:
                pitch = -28 * math.sin(math.pi * (t - pk) / 0.35)
        if not moving and pitch == 0.0:
            z = 0.03 * math.sin(t * 5)
        keys.append((t, px, py, yw + rock, z + z0, pitch))
        x, y = px, py
    return keys


def add_turkeys(S, b, at, actors):
    """beat["turkeys"]: [{"id": "t1", "at": [x, y, yaw] or actor name, "show": "w3" (default 0), "hide": "w9",
    "walk": [["w4", x, y], ...], "pecks": ["w12"], "scale": 1.0}] -> animated turkey props.
    Verbs: {"who": "dad", "do": "turkey", "id": "t1", "at": "w5"} hides the person and pops the turkey in at their
    spot; {"who": "jax", "do": "unturkey", "id": "t1", "at": ...} pops the person back and removes the turkey."""
    out = {}
    for tk in b.get("turkeys", []):
        show = at(tk["show"]) if "show" in tk else 0.0
        if isinstance(tk.get("at"), str) and tk["at"] in actors:
            a = actors[tk["at"]]
            x, y, yaw = a.value("root.x", show), a.value("root.y", show), a.value("root.yaw", show)
        else:
            x, y, yaw = (tk.get("at") or [0, 0, 0])[:3]
        vis = [[0.0, show <= 0.0]]
        if show > 0:
            vis.append([show, True])
        if "hide" in tk:
            vis.append([at(tk["hide"]), False])
        legs = [(at(w[0]), w[1], w[2]) for w in tk.get("walk", [])]
        keys = _turkey_keys((0.0, x, y, yaw), legs, [at(p) for p in tk.get("pecks", [])], S.duration,
                            speed=tk.get("speed", 5.5), z0=tk.get("z", 0.0))
        if tk.get("trail") in actors:                # glued to an actor's path (e.g. the person who poofed)
            src = actors[tk["trail"]]
            keys = [(t, src.value("root.x", t), src.value("root.y", t), src.value("root.yaw", t), z, pt)
                    for (t, _x, _y, _yw, z, pt) in keys]
        # cooties creatures: "z_keys" [["w3", -9], ["w5", 0]] (rise out of the sand / dive), "hover": 0.3 (buzzing
        # bob for fliers), "scale_keys" [["w9", 1], ["w11", 0.2]] (shrink / grow, x the base scale)
        zk = [(at(w), v) for w, v in tk.get("z_keys", [])]
        sk = [(at(w), v) for w, v in tk.get("scale_keys", [])]
        hov = tk.get("hover", 0.0)
        if zk or sk or hov:
            def _lerp(ks, t, dflt):
                if not ks:
                    return dflt
                if t <= ks[0][0]:
                    return ks[0][1]
                for (ta, va), (tb, vb) in zip(ks, ks[1:]):
                    if ta <= t <= tb:
                        u = (t - ta) / max(1e-6, tb - ta)
                        u = u * u * (3 - 2 * u)
                        return va + (vb - va) * u
                return ks[-1][1]
            base = tk.get("scale", 1.0)
            keys = [(t, x_, y_, yw, (_lerp(zk, t, z) if zk else z) + hov * math.sin(t * 2 * math.pi * 1.4), pt,
                     base * _lerp(sk, t, 1.0))
                    for (t, x_, y_, yw, z, pt) in keys]
        S.props.append(dict(kind="turkey", pos=(x, y, 0.0), yaw=yaw, scale=tk.get("scale", 1.0), path=keys,
                            vis=vis, style=tk.get("style", "turkey")))
        out[tk["id"]] = (x, y)
    return out


# ------------------------------------------------------------------ follower crowds

def add_followers(S, b, at, actors, cast, seed):
    """beat["followers"]: [{"leader": "jax", "n": 30, "cols": 5, "gap": 2.0, "row": 2.2, "back": 3.0,
    "leave": "w12", "gait": "walk", "avatars": [...]}] -> extras in a block BEHIND the leader that walk where he
    walks (same start/end, each a beat later), stand idle when he stands, and with "leave" turn around one by one
    and walk away. Formation is built against the leader's heading over the beat."""
    import random
    for k, fd in enumerate(b.get("followers", [])):
        L = actors[fd["leader"]]
        dur = S.duration
        x0, y0 = L.value("root.x", 0.0), L.value("root.y", 0.0)
        x1, y1 = L.value("root.x", dur), L.value("root.y", dur)
        moving = math.hypot(x1 - x0, y1 - y0) > 1.0
        hd = math.radians(L.value("root.yaw", 0.0)) if not moving else math.atan2(-(x1 - x0), (y1 - y0))
        fx, fy = -math.sin(hd), math.cos(hd)           # leader forward
        rx, ry = fy, -fx                               # leader right
        n, cols = fd.get("n", 20), fd.get("cols", 5)
        gap, row, back = fd.get("gap", 2.0), fd.get("row", 2.3), fd.get("back", 3.2)
        rng = random.Random(seed * 31 + k)
        pool = fd.get("avatars") or [a for a in crowd.EXTRAS if a not in set(cast.values())]
        leave = at(fd["leave"]) if "leave" in fd else None
        for i in range(n):
            r, c = i // cols, i % cols
            off_r = (c - (cols - 1) / 2) * gap + rng.uniform(-0.35, 0.35)
            off_b = back + r * row + rng.uniform(-0.3, 0.3)
            sx = x0 - fx * off_b + rx * off_r
            sy = y0 - fy * off_b + ry * off_r
            yaw = math.degrees(math.atan2(-fx, fy))
            a = S.actor(crowd._name(S), avatar=rng.choice(pool), x=sx, y=sy, yaw=yaw)
            a.extra = True
            a.face(0.0, rng.choice(("happy", "neutral", "joy", "smug")))
            if "appear" in fd:                          # pops in on a cue (one by one, front rows first)
                ta = at(fd["appear"]) + i * fd.get("appear_step", 0.03)
                a.visible = [(0.0, False), (ta, True)]
                if i % 6 == 0:
                    S.effect(ta, "sparkle", pos=(sx, sy, 5.0), n=1)
            if fd.get("loop"):                          # copy the leader's action (brushing teeth, waving...)
                A.loop(a, at(fd.get("loop_at", 0.0)) + rng.uniform(0, 0.2), leave if leave else dur, kind=fd["loop"])
            if moving:
                ex = x1 - fx * off_b + rx * off_r
                ey = y1 - fy * off_b + ry * off_r
                W.walk(a, 0.12 + 0.05 * r + rng.uniform(0, 0.12), ex, ey, scene=S, gait=fd.get("gait", "walk"),
                       stop_at_end=not fd.get("through", False))
            elif not fd.get("loop"):
                SI.hold(a, 0.0, leave if leave else dur, kind="alive")
            if leave is not None:                       # one by one: turn around and walk away
                tl = leave + (n - 1 - i) * fd.get("leave_step", 0.06) + rng.uniform(0, 0.1)
                ax, ay = a.value("root.x", tl), a.value("root.y", tl)
                W.walk(a, tl, ax - fx * 40 + rx * rng.uniform(-6, 6), ay - fy * 40 + ry * rng.uniform(-6, 6),
                       scene=S, stop_at_end=False)


# ------------------------------------------------------------------ sinking (heavy = sinks into the floor)

def _sink_layer(a):
    """Additive root.z layer driven by a.sink_keys [(t, depth, dur)] (depth in studs below the floor)."""
    if getattr(a, "_sink_on", False):
        return
    a._sink_on = True

    @a.layer
    def fn(actor, t):
        d = actor.sink_start
        for (t0, depth, dur) in sorted(actor.sink_keys):
            if t >= t0 + dur:
                d = depth
            elif t > t0:
                u = (t - t0) / dur
                e = 1 - (1 - u) ** 3 + 0.12 * math.sin(math.pi * u) * (1 if depth > d else -1)   # small overshoot
                d = d + (depth - d) * min(1.1, e)
                break
            else:
                break
        return {"root.z": -d} if d else {}


# ------------------------------------------------------------------ cooties: bug stages + flying (2026-11-19)
# a.bug_keys [(t, stage, dur)] -> baked "bug" (0..3): 0-1 green spots climb the body (arm, torso, legs, head),
# 2 = antennae pop out, 3 = wings (flapping). Rendered by blender_render (_bug_kit).

CHEAT = 1.8      # hug / high five / draw: face a point this far toward the camera side (+y) of the partner, so
                 # both faces read on camera (stage "cheating out") instead of pure profiles


def _contact(S, a, b, t0, t1):
    """Intended body contact between a and b from t0 to t1 (hug, carry, high five): the collision check skips it."""
    if not hasattr(S, "contacts"):
        S.contacts = []
    S.contacts.append(((a.name, b.name), t0, t1))


def bug_to(a, t, stage, dur=0.6):
    if not hasattr(a, "bug_keys"):
        a.bug_keys = [(0.0, getattr(a, "bug_start", 0.0), 0.0)]
    a.bug_keys.append((t, max(0.0, min(3.0, stage)), dur))


def _fly_layer(a):
    """Additive root.z layer from a.fly_keys [(t, height, dur)]: eased take-off/landing, a buzz bob in the air."""
    if getattr(a, "_fly_on", False):
        return
    a._fly_on = True

    @a.layer
    def fn(actor, t):
        h = 0.0
        for (t0, hh, dur) in sorted(actor.fly_keys):
            if t >= t0 + dur:
                h = hh
            elif t > t0:
                u = (t - t0) / dur
                h = h + (hh - h) * (1 - (1 - u) ** 3)
                break
            else:
                break
        if h <= 0.01:
            return {}
        return {"root.z": h + 0.25 * math.sin(t * 2 * math.pi * 1.6) * min(1.0, h / 1.5)}


def fly_to(a, t, h, dur=0.5):
    if not hasattr(a, "fly_keys"):
        a.fly_keys = [(0.0, getattr(a, "fly_start", 0.0), 0.0)]
    a.fly_keys.append((t, h, dur))
    _fly_layer(a)


GIRTH_AT = 2.6     # sunk this deep (studs) = full belly (girth 1.0)
BELLY = True       # plan.json "belly": false -> sinking does not grow a belly (e.g. grounded = sinks, not heavy)


def girth_to(a, t, g, dur=0.35):
    if not hasattr(a, "girth_keys"):
        a.girth_keys = [(0.0, min(1.0, getattr(a, "sink_start", 0.0) / GIRTH_AT), 0.0)]
    a.girth_keys.append((t, max(0.0, min(1.0, g)), dur))


def sink_to(a, t, depth, dur=0.35):
    if not hasattr(a, "sink_keys"):
        a.sink_keys, a.sink_start = [], getattr(a, "sink_start", 0.0)
    a.sink_keys.append((t, depth, dur))
    _sink_layer(a)
    if BELLY:
        girth_to(a, t, depth / GIRTH_AT, dur)            # heavier = bigger belly (and back when lifted)


def hold_item(a, item, t0, t1):
    if not hasattr(a, "held"):
        a.held = []
    a.held.append([item, round(t0, 3), round(t1, 3)])


def _depth_at(a, t):
    d = getattr(a, "sink_start", 0.0)
    for (t0, depth, dur) in sorted(getattr(a, "sink_keys", [])):
        if t0 <= t:
            d = depth
    return d


# ------------------------------------------------------------------ build one beat

_SCRIPT_EMOTIONS = (
    ("surprised", {"surprised", "surprise", "shocked", "shock", "stunned", "gasped", "gasp", "astonished"}),
    ("worried", {"worried", "worry", "nervous", "scared", "afraid", "uneasy", "panicked", "anxious", "dread"}),
    ("relieved", {"relieved", "relief", "exhaled", "exhale", "phew"}),
    ("happy", {"happy", "smiling", "smile", "grinned", "delighted", "cheerful"}),
)
_DANGER_WORDS = {"danger", "threat", "trap", "monster", "alarm", "warning", "approaching"}
_SAFETY_WORDS = {"safe", "passed", "cleared", "escaped", "gone"}


def _pick_experiencer(clause_words, actors):
    """Pick the single character referenced in this clause (named actor, or narrator on first-person)."""
    low_set = {_norm(w) for w in clause_words}
    for name in actors:
        if name.lower() in low_set:
            return name
    if low_set & {"i", "my", "me", "i'm", "i've"}:
        for pref in ("me", "narrator", "hero"):
            if pref in actors:
                return pref
        return next(iter(actors), None)
    return None


def _apply_inferred_faces(b, actors, at, dur, explicit_actors, sudden_events, in_face, posed):
    reaction_shots = []
    settles = []
    words = _words(b.get("text", ""))
    inferred_for = set()

    # 1. Explicit emotion words written in the script (honored first, timed to the word)
    for wi, raw in enumerate(words):
        nw = _norm(raw)
        matched = None
        for expr, vocab in _SCRIPT_EMOTIONS:
            if nw in vocab:
                matched = expr
                break
        if not matched:
            continue
        lo = max(0, wi - 5)
        hi = min(len(words), wi + 4)
        who = _pick_experiencer(words[lo:hi], actors)
        if who and who not in explicit_actors and (who, matched) not in inferred_for:
            actors[who].face(at("w%d" % wi), matched)
            inferred_for.add((who, matched))

    # 2. Sudden events give the listener time to register the cue before their reaction peaks.
    for t_ev, kind, src_actor in sorted(sudden_events, key=lambda event: event[0]):
        start = t_ev + (0.15 if kind in ("knock", "wood_knock") else 0.12)
        if start >= dur:
            continue
        eligible = [a for n, a in actors.items()
                    if n not in explicit_actors and not any(w == n for w, _ in inferred_for)
                    and a.visible_at(start)]
        look_xy = None
        if kind == "knock":
            source = actors[src_actor]
            look_xy = (source.value("root.x", t_ev), source.value("root.y", t_ev))
            eligible = sorted((a for a in eligible if a is not source),
                              key=lambda a: math.hypot(a.value("root.x", t_ev) - look_xy[0],
                                                       a.value("root.y", t_ev) - look_xy[1]))
        if kind == "flash" and src_actor:
            eligible = [a for a in eligible if a.name == src_actor]
        if not eligible:
            continue
        target = eligible[0]
        peak = start + (0.10 if kind in ("flash", "fire_alarm") else 0.14)
        if target.name not in posed and peak + 0.18 < dur:
            A.event_reaction(target, start, kind, look_xy)
            if kind in ("flash", "fire_alarm"):
                target.face(start + 0.04, "shock")
            reaction_shots.append((peak, target))
            resting_face = target.face_at(start) if kind == "flash" else "worried"
            settles.append((target, peak, peak + 0.6, resting_face))
        target.face(min(peak, dur - 1e-6), "surprised")
        inferred_for.add((target.name, "surprised"))

    # 3. Danger becoming visible -> worried; safety/danger passing -> relieved (only if previously tense)
    for wi, raw in enumerate(words):
        nw = _norm(raw)
        lo, hi = max(0, wi - 5), min(len(words), wi + 4)
        if nw in _DANGER_WORDS:
            who = _pick_experiencer(words[lo:hi], actors)
            if who and who not in explicit_actors and (who, "worried") not in inferred_for:
                actors[who].face(at("w%d" % wi), "worried")
                inferred_for.add((who, "worried"))
        elif nw in _SAFETY_WORDS:
            who = _pick_experiencer(words[lo:hi], actors)
            tense = {n for n, f in in_face.items() if f in ("worried", "surprised", "shock", "terror")}
            tense |= {w for w, f in inferred_for if f in ("worried", "surprised")}
            cands = [who] if (who and who in tense) else sorted(tense)
            for tgt in cands:
                if tgt in actors and tgt not in explicit_actors and (tgt, "relieved") not in inferred_for:
                    actors[tgt].face(at("w%d" % wi), "relieved")
                    inferred_for.add((tgt, "relieved"))

    for target, peak, end, face in settles:
        if end < dur and not any(t > peak for t, _ in target.face_keys):
            target.face(end, face)
    return reaction_shots


def build_beat(plan, i):
    global BELLY
    BELLY = plan.p.get("belly", True)
    b = plan.p["beats"][i]
    f0, f1 = frames_of(b["_t0"], b["_t1"])
    T0 = f0 / FPS
    S = anim.Scene("beat_%02d" % i, duration=(f1 - f0) / FPS, set_name=b.get("set", "baseplate"))
    S.shot_lighting = b.get("shot_lighting", plan.p.get("shot_lighting", True))
    if b.get("_eff_look"):
        S.look = b["_eff_look"]
    elif b.get("look"):
        S.look = b["look"]
    cast = plan.p["cast"]
    who = set(b.get("place", {})) | {d["who"] for d in b.get("do", []) if "who" in d}
    actors = {}
    for k, name in enumerate(sorted(who)):
        x, y, yaw = (b.get("place", {}).get(name) or [-3.5 * (len(who) - 1) / 2 + 3.5 * k, 0.0, 0.0])[:3]
        actors[name] = S.actor(name, avatar=cast.get(name, name), x=x, y=y, yaw=yaw)
        pl = b.get("place", {}).get(name) or []
        if len(pl) > 3 and pl[3]:                      # 4th value: already sunk this deep (studs)
            actors[name].sink_start = pl[3]
            actors[name].sink_keys = []
            _sink_layer(actors[name])
            if BELLY:
                girth_to(actors[name], 0.0, pl[3] / GIRTH_AT, 0.0)
    for name, st in (b.get("bugs") or {}).items():      # "bugs": {"lily": 2} = starts the beat at that bug stage
        if name in actors:
            actors[name].bug_start = float(st)
            bug_to(actors[name], 0.0, float(st), 0.0)
    for name, h in (b.get("flying") or {}).items():     # "flying": {"fogg": 5} = starts the beat in the air
        if name in actors:
            actors[name].fly_start = float(h)
            fly_to(actors[name], 0.0, float(h), 0.0)
    at = lambda v: _at(b, v, T0)  # noqa: E731
    dur = S.duration
    # Restore carried-over held props and set-down world props from previous beats in this location
    open_holds = {}          # actor_name -> reference to [item, t0, t1] entry in a.held
    for name, item in (b.get("_in_held") or {}).items():
        if name in actors:
            hold_item(actors[name], item, 0.0, dur)
            open_holds[name] = actors[name].held[-1]
            if item not in ("phone", "camera"):
                A.pose(actors[name], 0.0, {"rarm.swing": 88, "rarm.raise": -4}, dur=F)
    carried_world_props = {}  # prop_key -> prop dict in S.props
    for cpr in (b.get("_in_props") or []):
        nm = cpr.get("name", cpr["prop"])
        said = any(w and re.search(r"\b%s" % re.escape(w), b["text"].lower()) for w in nm.lower().split())
        lp = dict(kind="lib", prop=cpr["prop"], name=nm, said=said, pos=tuple(cpr["pos"]),
                  yaw=cpr.get("yaw", 0.0), scale=cpr.get("scale", 1.0),
                  size=tuple(v * cpr.get("scale", 1.0) for v in propinfo.size(cpr["prop"])))
        S.props.append(lp)
        carried_world_props[cpr["prop"]] = lp
    # Restore carried-over expressions across cuts in the same location
    for name, fn in (b.get("_in_face") or {}).items():
        if name in actors and fn and fn != "neutral":
            actors[name].face(0.0, fn)
    busy, falls, walkers, reactions, actions = set(), [], [], [], []
    posed = set()  # actors with authored movement that an inferred body reaction could interfere with
    explicit_face_actors = set()
    sudden_events = []  # (t_event, kind, actor_or_none)
    grabbed_items = {}  # prop_name -> grab time t (also hides matching floor/table props declared in b["props"])
    in_run = b.get("_in_run") or {}
    cont_cut = set(b.get("_cont_cut") or [])
    do_list = b.get("do", [])
    for idx_d, d in enumerate(do_list):
        verb = d["do"]
        t = at(d.get("at", 0.0))
        if verb == "sfx":
            S.effect(t, "sfx", name=d["name"], gain=d.get("gain", 0.8), dur=d.get("dur"))
            if d["name"] in ("fire_alarm", "wood_knock"):
                sudden_events.append((t, d["name"], None))
            continue
        a = actors[d["who"]]
        busy.add(d["who"])
        if verb not in ("flash", "alive", "hide", "show", "face", "expression"):
            posed.add(d["who"])
        if d.get("face") is not None or verb in ("face", "expression", "shock", "react"):
            explicit_face_actors.add(d["who"])
        if verb in ("walk", "run", "scurry", "carry"):
            # Keep held props steady in front when walking instead of swinging the arm overhead
            holding_now = d["who"] in open_holds and open_holds[d["who"]][1] <= t + 0.05 <= open_holds[d["who"]][2]
            base_gait = "carry" if (verb == "walk" and holding_now) else ("walk" if verb == "walk" else verb)
            gait = W.resolve_gait(base_gait, d.get("style"))
            G = W.P["gaits"][gait]
            # Look ahead to the next physical action on this actor so runs never pause awkwardly before a cut/grab/chain
            next_same = None
            for nxt in do_list[idx_d + 1:]:
                if nxt.get("who") == d["who"] and nxt.get("do") not in ("face", "expression", "sfx", "look", "hold", "flash"):
                    next_same = nxt
                    break
            prev_lr = (getattr(a, "_wk", None) or {}).get("last_run")
            chained_here = bool(prev_lr and not prev_lr.get("stopped") and abs(t - prev_lr["t1"]) <= 0.12)
            incoming_cut = (not chained_here) and (d["who"] in in_run) and (t <= 0.08)
            start_moving = chained_here or incoming_cut or bool(d.get("start_moving", False))
            phi0 = prev_lr["phi"] if chained_here else (in_run[d["who"]]["phi"] if incoming_cut else None)
            if d.get("face"):
                a.face(t, _canon_face(d["face"]))
            # Compute total path distance for realistic arrival pacing
            ax0, ay0 = a.value("root.x", t), a.value("root.y", t)
            pts_p = [(ax0, ay0)] + [(vp[0], vp[1]) for vp in (d.get("via") or [])] + [(d["to"][0], d["to"][1])]
            dist_p = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(pts_p, pts_p[1:]))
            continues_out = (next_same is None) and (d["who"] in cont_cut) and (d.get("stop") is not True)
            chains_out = bool(next_same and next_same.get("do") in ("walk", "run", "scurry", "carry"))
            if "stop" in d:
                stop_at_end = bool(d["stop"])
            elif continues_out or chains_out:
                stop_at_end = False
            else:
                # Default to a clean brake/settle when a run finishes inside a beat (no mid-lean freeze)
                stop_at_end = True
            target_dur = None
            into_act = False
            if "dur" in d and d["dur"] is not None:
                target_dur = max(0.10, float(d["dur"]))
            elif "until" in d and d["until"] is not None:
                tu = dur if str(d["until"]).strip().lower() == "end" else at(d["until"])
                if tu > t + 0.08:
                    target_dur = tu - t
            elif continues_out:
                rem = dur - t
                min_v = G.get("min_speed", 4.5) * 0.72
                if rem > 0.12 and dist_p / rem >= min_v:
                    target_dur = rem
            elif next_same is not None:
                t_next = at(next_same.get("at", 0.0))
                nv = next_same.get("do")
                lead = 0.16 if nv in ("pick_up", "grab", "set_down", "put_down") else (0.08 if nv in ("give", "knock") else 0.0)
                avail = t_next - lead - t
                min_v = G.get("min_speed", 4.5) * 0.75
                if avail > 0.18 and dist_p / avail >= min_v and dist_p / avail <= 26.0:
                    target_dur = avail
                    if nv in ("pick_up", "grab", "set_down", "put_down"):
                        into_act = True
            W.walk(a, t, d["to"][0], d["to"][1], scene=S, gait=gait, stop_at_end=stop_at_end,
                   start_moving=start_moving, phi0=phi0, target_dur=target_dur,
                   speed=d.get("speed"), via=d.get("via"), into_action=into_act)
            walkers.append((t, a))
            if d.get("plow"):                        # sunk and moving: floor chunks and dust kick up along the path
                px, py = a.value("root.x", t), a.value("root.y", t)
                tt = t + 0.15
                while tt < dur - 0.1:
                    qx, qy = a.value("root.x", tt), a.value("root.y", tt)
                    if math.hypot(qx - px, qy - py) > 0.9:
                        S.effect(tt, "dust", pos=(qx, qy, 0.0), n=6, spread=1.6, size=0.5)
                        px, py = qx, qy
                    tt += 0.3
                S.effect(t + 0.1, "sfx", name="whoosh", gain=0.35)
        elif verb == "fall":
            fall_now(S, a, t, face=d.get("face", "love"), direction=d.get("direction", 1))
            S.effect(t, "sfx", name="thud", gain=d.get("gain", 0.8))
            falls.append((t, a))
        elif verb == "drop":
            h = d.get("height", 8.0)
            drop_from(a, max(0.0, t - d.get("time", 0.7)), t, h)
            fall_now(S, a, t, face=d.get("face", "love"))
            S.effect(t, "sfx", name="thud", gain=1.0)
            S.effect(t, "impact", pos=(a.value("root.x", t), a.value("root.y", t), 0.3))
            falls.append((t, a))
        elif verb == "fall_back":
            FL.fall_back(a, t, scene=S)
            S.effect(t + 0.2, "sfx", name="thud", gain=0.8)
            falls.append((t + 0.2, a))
        elif verb == "slide":
            slide(a, t, d.get("dist", 6.0), d.get("dur", 0.55))
            S.effect(t + 0.1, "sfx", name="whoosh", gain=0.5)
        elif verb == "backwards":
            backwards(a, t, t + d.get("dur", 1.4), d.get("dist", 5.0))
        elif verb == "get_up":
            FL.get_up(a, t, scene=S)
        elif verb == "help_up":
            tg = actors[d["target"]]
            reach_down(a, t)
            FL.get_up(tg, t + 0.6, scene=S)
            straighten(a, t + 0.8)
            S.effect(t + 0.7, "sfx", name="boing", gain=0.4)
        elif verb == "jump":
            J.jump(a, t, dx=d.get("dx", 0.0), dy=d.get("dy", 0.0), height=d.get("height"), scene=S)
        elif verb == "hop":
            J.hop(a, t, scene=S)
        elif verb == "pose":
            A.pose(a, t, d["pose"], face=d.get("face"))
            reactions.append((t, a))
        elif verb == "look":
            A.look(a, t, turn=d.get("turn", 0.0), nod=d.get("nod", 0.0))
        elif verb == "nod":
            A.nod(a, t)
        elif verb == "shock":
            A.shock(a, t)
            reactions.append((t, a))
        elif verb == "wave":
            A.wave(a, t, side=d.get("side", "r"), face=d.get("face", "happy"))
        elif verb == "point":
            A.point(a, t, at_xy=tuple(d.get("xy", (0.0, 8.0))), face=d.get("face"))
        elif verb in ("face", "expression"):
            expr = _canon_face(d.get("face") if "face" in d else d.get("expression"))
            a.face(t, None if expr == "neutral" else expr)
            if "until" in d and str(d["until"]).strip().lower() != "end":
                t_end = at(d["until"])
                if t_end > t:
                    a.face(t_end, None)
        elif verb == "flash":                        # visible flash/sparkle on an actor (e.g. warning watch flash)
            ax, ay = a.value("root.x", t), a.value("root.y", t)
            yw = math.radians(a.value("root.yaw", t))
            fx, fy = ax - math.sin(yw) * 1.1, ay + math.cos(yw) * 1.1
            S.effect(t, "sparkle", pos=(fx, fy, 3.2), n=d.get("n", 4), area=0.7, size=0.95)
            S.effect(t, "sfx", name=d.get("sfx", "sparkle"), gain=d.get("gain", 0.75))
            sudden_events.append((t, "flash", d["who"]))
            reactions.append((t, a))
        elif verb == "turn":
            W.turn(a, t, d.get("yaw", 0.0), scene=S)
        elif verb == "alive":
            SI.hold(a, t, at(d["until"]) if "until" in d else dur, kind="alive")
        elif verb == "turkey":                       # the person poofs into turkey `id` (its show time = t)
            a.show(t, False)
            S.effect(t, "sparkle", pos=(a.value("root.x", t), a.value("root.y", t), 2.5), n=4, area=1.2)
            S.effect(t, "dust", pos=(a.value("root.x", t), a.value("root.y", t), 0.0), n=9, spread=2.2)
            S.effect(t, "sfx", name="ui_pop", gain=0.6)
            S.effect(t, "sfx", name="sparkle", gain=0.4)
            reactions.append((t, a))
        elif verb == "unturkey":                     # the person pops back (turkey `id` hides at t)
            a.visible = [(0.0, False), (t, True)]
            S.effect(t, "sparkle", pos=(a.value("root.x", t), a.value("root.y", t), 2.5), n=5, area=1.5)
            S.effect(t, "sfx", name="sparkle", gain=0.6)
            reactions.append((t, a))
        elif verb == "sink":                         # {"to": depth studs (0 = standing on the floor), "dur"}
            sink_to(a, t, d.get("to", _depth_at(a, t) + d.get("by", 0.3)), d.get("dur", 0.35))
            if d.get("slam"):                        # "slam": true = a hard drop: thud, dust ring, floor impact
                px, py = a.value("root.x", t), a.value("root.y", t)
                S.effect(t + 0.05, "sfx", name="thud", gain=0.9)
                S.effect(t + 0.05, "dust", pos=(px, py, 0.0), n=9, spread=2.0)
                S.effect(t + 0.05, "impact", pos=(px, py, 0.05), style="ground", radius=2.0)
                reactions.append((t, a))
            else:
                S.effect(t, "sfx", name="hit_soft_light", gain=0.4)
        elif verb == "pop":                          # pop out of the floor like a cork: fast rise + hop + dust
            sink_to(a, t, 0.0, d.get("dur", 0.22))
            J.hop(a, t + d.get("dur", 0.22), scene=S)
            px, py = a.value("root.x", t), a.value("root.y", t)
            S.effect(t, "dust", pos=(px, py, 0.0), n=8, spread=1.8)
            S.effect(t, "sfx", name="boing", gain=0.6)
            S.effect(t + 0.1, "sparkle", pos=(px, py, 4.5), n=2, area=1.0)
            reactions.append((t, a))
        elif verb == "hold":                         # {"item": any propinfo.HAND item, "until", "arm": "down"}
            t_end = at(d["until"]) if "until" in d else dur
            item = d.get("item", "phone")
            hold_item(a, item, t, t_end)
            open_holds[d["who"]] = a.held[-1]
            if item not in ("phone", "camera") and d.get("arm") != "down":   # classic Roblox tool hold
                A.pose(a, t, {"rarm.swing": 88, "rarm.raise": -4}, face=d.get("face"))
                if t_end < dur - 0.2:
                    A.pose(a, t_end, {"rarm.swing": 0, "rarm.raise": 0})
        elif verb in ("set_down", "put_down"):       # deliberate bend + release held prop onto floor
            active = open_holds.pop(d["who"], None)
            item = d.get("item") or (active[0] if active else None)
            if not item:
                raise ValueError("beat %d: %s for %r needs 'item' or an active held item" % (i, verb, d["who"]))
            if active is not None:
                active[2] = round(t, 3)
            else:
                hold_item(a, item, max(0.0, t - 0.35), t)
            ax, ay = a.value("root.x", t), a.value("root.y", t)
            if d.get("pos"):
                px, py, pz = (list(d["pos"]) + [0.05])[:3]
                W.face(a, max(0.0, t - 0.42), px, py, scene=S)
            else:
                yw = math.radians(a.value("root.yaw", t))
                px, py, pz = ax - math.sin(yw) * 1.45, ay + math.cos(yw) * 1.45, 0.05
            W.release(a, max(0.0, t - 0.30))
            A.set_down(a, t, side=d.get("side", "r"), face=d.get("face"), scene=S)
            nm = d.get("name", item.replace("_", " "))
            said = any(w and re.search(r"\b%s" % re.escape(w), b["text"].lower()) for w in nm.lower().split())
            lp = dict(kind="lib", prop=item, name=nm, said=said, pos=(px, py, pz),
                      yaw=d.get("yaw", a.value("root.yaw", t)), scale=d.get("scale", 1.0),
                      size=tuple(v * d.get("scale", 1.0) for v in propinfo.size(item)),
                      vis=[[0.0, False], [round(t, 3), True]])
            S.props.append(lp)
            carried_world_props[item] = lp
            S.effect(t, "sfx", name=d.get("sfx", "hit_soft_light"), gain=d.get("gain", 0.45))
            S.effect(t, "dust", pos=(px, py, pz), n=3, spread=0.8, size=0.25)
            actions.append((t, a))
        elif verb in ("pick_up", "grab"):            # deliberate reach + lift prop from world into hand
            item = d["item"]
            t_end = at(d["until"]) if "until" in d else dur
            lr = (getattr(a, "_wk", None) or {}).get("last_run")
            run_end = lr["t1"] if lr else 0.0
            t_face = max(run_end, t - 0.42)
            px_py = d.get("pos") or (carried_world_props[item]["pos"][:2] if item in carried_world_props else None)
            if px_py:
                ax_, ay_ = a.value("root.x", t_face), a.value("root.y", t_face)
                hd_ = math.degrees(math.atan2(-(px_py[0] - ax_), (px_py[1] - ay_)))
                cur_y = a.value("root.yaw", t_face)
                if abs(((hd_ - cur_y + 180) % 360) - 180) > 22:
                    W.face(a, t_face, px_py[0], px_py[1], scene=S)
            # Never release the walk/plant layer before a preceding run finishes (eliminates mid-run leg snap)
            W.release(a, max(run_end, max(0.0, t - 0.24)))
            A.pick_up(a, t, side=d.get("side", "r"), face=d.get("face"), scene=S)
            hold_item(a, item, t, t_end)
            open_holds[d["who"]] = a.held[-1]
            grabbed_items[item] = round(t, 3)
            if item in carried_world_props:
                vis = carried_world_props[item].setdefault("vis", [[0.0, True]])
                vis.append([round(t, 3), False])
            S.effect(t, "sfx", name=d.get("sfx", "cloth"), gain=d.get("gain", 0.4))
            actions.append((t, a))
        elif verb == "knock":                        # distinct door knocks with exact contact-synced wood_knock SFX
            count = int(d.get("count", 3))
            interval = float(d.get("interval", 0.30))
            if d.get("target_xy"):
                tx, ty = d["target_xy"][0], d["target_xy"][1]
                W.face(a, max(0.0, t - 0.38), tx, ty, scene=S)
            W.release(a, max(0.0, t - 0.26))
            contacts = A.knock(a, t, count=count, interval=interval, side=d.get("side", "r"),
                               face=d.get("face"), scene=S)
            if contacts:
                sudden_events.append((contacts[0], "knock", d["who"]))
            sfx_name = d.get("sfx", "wood_knock")
            gain = float(d.get("gain", 0.85))
            for tk in contacts:
                ax, ay = a.value("root.x", tk), a.value("root.y", tk)
                yw = math.radians(a.value("root.yaw", tk))
                hx, hy = ax - math.sin(yw) * 1.4, ay + math.cos(yw) * 1.4
                S.effect(tk, "sfx", name=sfx_name, gain=gain)
                S.effect(tk, "impact", pos=(hx, hy, 3.6), radius=0.55, n=4, frames=2)
            actions.append((contacts[0], a))
        elif verb == "react":                        # readable setup + reaction + hold after a trigger
            look_xy = None
            la = d.get("look_at")
            if isinstance(la, (list, tuple)) and len(la) >= 2:
                look_xy = (la[0], la[1])
            elif isinstance(la, str) and la.startswith("prop:"):
                pn = la[5:].lower()
                for pr in S.props:
                    if pn in ((pr.get("name") or "").lower(), (pr.get("prop") or "").lower()):
                        look_xy = pr["pos"][:2]
                        break
            elif isinstance(la, str) and la in actors:
                look_xy = (actors[la].value("root.x", t), actors[la].value("root.y", t))
            A.react(a, t, style=d.get("style", "surprise"), look_xy=look_xy,
                    hold=float(d.get("hold", 0.8)), face=d.get("face"), scene=S)
            reactions.append((t, a))
        elif verb == "selfie":                       # arm up, flash, click, sinks a notch
            A.pose(a, t - 0.25, {"rarm.swing": 150, "rarm.raise": -12, "head.nod": -12, "larm.swing": 0},
                   face=d.get("face", "smug"))
            hold_item(a, "phone", max(0.0, t - 0.45), t + 0.9)
            S.effect(t, "flash", color="#ffffff", half=1.5, peak=d.get("flash", 0.45), frames=5)
            S.effect(t, "sfx", name="ui_toggle", gain=0.6)
            if d.get("sink", 0.3):
                sink_to(a, t + 0.05, _depth_at(a, t) + d.get("sink", 0.3), 0.3)
                S.effect(t + 0.1, "sfx", name="hit_soft_light", gain=0.3)
            reactions.append((t, a))
        elif verb == "photo":                        # camera to the eye, flash; the target rises a notch
            A.pose(a, t - 0.3, {"rarm.swing": 95, "larm.swing": 95, "rarm.raise": 18, "larm.raise": 18,
                                "head.nod": 5}, face=d.get("face", "happy"))
            hold_item(a, d.get("item", "camera"), max(0.0, t - 0.5), t + 1.0)
            S.effect(t, "flash", color="#ffffff", half=2.0, peak=d.get("flash", 0.6), frames=6)
            S.effect(t, "sfx", name="ui_toggle", gain=0.7)
            if d.get("target") in actors:
                tg = actors[d["target"]]
                sink_to(tg, t + 0.08, max(0.0, _depth_at(tg, t) - d.get("lift", 0.4)), 0.35)
                S.effect(t + 0.1, "sparkle", pos=(tg.value("root.x", t), tg.value("root.y", t), 4.5), n=1)
                S.effect(t + 0.1, "sfx", name="rise", gain=0.4)
            reactions.append((t, a))
        elif verb == "loop":                         # repeated arm motion: scrub / stir / sharpen
            A.loop(a, t, at(d["until"]) if "until" in d else dur, kind=d.get("kind", "scrub"))
        elif verb == "pushup":                       # deadpan knuckle push-ups on the floor (reps until "until")
            t_end = at(d["until"]) if "until" in d else dur
            rep = float(d.get("rep", 0.55))
            lx = d.get("x", a.value("root.x", t))
            ly = d.get("y", a.value("root.y", t))
            lyaw = d.get("yaw", a.value("root.yaw", t))
            a.move(t, 0.25, {"root.x": lx, "root.y": ly, "root.z": 1.8, "root.yaw": lyaw, "torso.pitch": 88.0,
                             "torso.roll": 0.0, "torso.twist": 0.0, "head.nod": -35.0, "head.turn": 0.0,
                             "larm.swing": 90.0, "rarm.swing": 90.0, "larm.raise": 8.0, "rarm.raise": 8.0,
                             "lleg.swing": 0.0, "rleg.swing": 0.0}, ease="smooth")
            ct = t + 0.28
            while ct + rep <= t_end + 0.05:
                a.move(ct, rep * 0.45, {"root.z": 1.15, "torso.pitch": 92.0, "larm.swing": 45.0, "rarm.swing": 45.0,
                                        "larm.raise": 28.0, "rarm.raise": 28.0}, ease="smooth")
                a.move(ct + rep * 0.48, rep * 0.45, {"root.z": 1.95, "torso.pitch": 86.0, "larm.swing": 90.0,
                                                     "rarm.swing": 90.0, "larm.raise": 8.0, "rarm.raise": 8.0}, ease="smooth")
                ct += rep
            reactions.append((t, a))
        elif verb == "sit":                          # {"on": "chair2" | "bench1" | "bed" | "swing1" | "floor", "h"}
            on = d.get("on", "floor")
            if on == "floor":
                st_ = dict(h=0.0)
            else:
                st_ = propinfo.seat(b.get("set", "baseplate"), on, S.props)
            st_["box"] = False
            done = SI.sit(a, t, seat=st_, scene=S, face=d.get("face"))
            if on.startswith("swing"):
                done = U.hold_ropes(a, done)
            SI.sit_idle(a, done, at(d["until"]) if "until" in d else dur)
            reactions.append((t, a))
        elif verb == "stand":
            SI.stand_up(a, t, face=d.get("face"))
        elif verb in ("lie", "sleep"):              # {"x", "y", "z" (bed top 2.5), "yaw"} or {"on": "bed"}
            if d.get("on") == "bed":
                lx, ly, lz, lyaw = -8.6, -3.6, 2.6, 0.0
            else:
                lx, ly = d.get("x", a.value("root.x", t)), d.get("y", a.value("root.y", t))
                lz, lyaw = d.get("z", 0.0), d.get("yaw", 0.0)
            done = U.lie(a, t, lx, ly, lz, lyaw, face="sleep" if verb == "sleep" else d.get("face"))
            if verb == "sleep":
                U.sleep_layer(a, done, dur)
        elif verb == "eat":                          # pair with "hold" of a cookie / pizza_slice
            if d.get("item"):
                hold_item(a, d["item"], t, at(d["until"]) if "until" in d else dur)
            U.eat(a, t, at(d["until"]) if "until" in d else dur)
            reactions.append((t, a))
        elif verb == "rock_race":                    # {"to": [x, y], "dur": 2.0}: sits in a rocking chair that
            x0, y0 = a.value("root.x", t), a.value("root.y", t)  # rocks itself along to [x, y] (the maze, 2026-11-20)
            x1, y1 = d["to"]
            yaw = math.degrees(math.atan2(-(x1 - x0), (y1 - y0)))
            ride = d.get("dur", 2.0)
            done = SI.sit(a, t, seat=dict(x=x0, y=y0, yaw=yaw, h=1.6, box=False), scene=S, face=d.get("face"))
            cx, cy = a.value("root.x", done), a.value("root.y", done)
            a.move(done, ride, {"root.x": cx + (x1 - x0), "root.y": cy + (y1 - y0)}, ease="linear")
            n = max(2, int(ride / 0.2))
            for k in range(n):                       # rock back and forth while rolling
                a.move(done + k * ride / n, ride / n, {"torso.pitch": 10 if k % 2 else -8, "head.nod": 6 if k % 2 else -4},
                       ease="out")
            fy = math.radians(yaw)
            ox, oy = math.sin(fy) * 0.0, -math.cos(fy) * 0.0
            keys = [(0.0, x0, y0, yaw, 0.0, 0.0), (done, x0, y0, yaw, 0.0, 0.0)]
            for k in range(n + 1):
                tk = done + k * ride / n
                u = k / n
                keys.append((tk, x0 + (x1 - x0) * u + ox, y0 + (y1 - y0) * u + oy, yaw, 0.0, (9 if k % 2 else -9)))
            S.props.append(dict(kind="lib", prop="rocking_chair", name="rocking chair", said=True, pos=(x0, y0, 0.0),
                                yaw=yaw, scale=1.0, size=propinfo.size("rocking_chair"), path=keys))
            walkers.append((t, a))
        elif verb == "ride":                         # {"to": [x, y], "until": "w9"}: pedal a bike there
            U.ride(S, a, t, at(d["until"]) if "until" in d else dur, d["to"][0], d["to"][1])
            walkers.append((t, a))
        elif verb == "give":                         # {"to": "mia", "item": "cookie"}
            U.give(a, actors[d["to"]], t, d.get("item", "cookie"),
                   hold_to=at(d["until"]) if "until" in d else dur)
            busy.add(d["to"])
            reactions.append((t, a))
        elif verb == "bug":                          # {"to": 1 spots | 2 antennae | 3 wings, "dur"}
            st_ = float(d.get("to", 1))
            bug_to(a, t, st_, d.get("dur", 0.9 if st_ <= 1 else 0.3))
            px, py = a.value("root.x", t), a.value("root.y", t)
            if st_ <= 1:
                S.effect(t, "sfx", name=d.get("sfx", "hit_soft_light"), gain=0.5)
            else:
                S.effect(t, "sfx", name="boing" if st_ < 3 else "whoosh", gain=0.6)
                S.effect(t, "sparkle", pos=(px, py, 5.2 if st_ < 3 else 3.5), n=2, area=0.8)
            reactions.append((t, a))
        elif verb == "cure":                         # drawn cootie shot: spots/antennae/wings gone, lands
            bug_to(a, t, 0.0, 0.15)
            if getattr(a, "fly_keys", None):
                fly_to(a, t, 0.0, 0.45)
            px, py = a.value("root.x", t), a.value("root.y", t)
            S.effect(t, "sparkle", pos=(px, py, 3.0), n=6, area=1.6)
            S.effect(t, "sfx", name="sparkle", gain=0.7)
            reactions.append((t, a))
        elif verb == "hug":                          # {"to": "mom", "until"}: both turn in and wrap their arms
            tg = actors[d["to"]]
            busy.add(d["to"])
            t_end = at(d["until"]) if "until" in d else min(dur, t + 1.6)
            hug = {"arms.swing": (88, 88), "arms.raise": (-30, -30), "arms.twist": (0, 0), "head.tilt": 8}
            _contact(S, a, tg, t - 0.4, t_end + 0.4)
            for p_, q_ in ((a, tg), (tg, a)):
                W.face(p_, t - 0.2, q_.value("root.x", t), q_.value("root.y", t) + CHEAT, scene=S)
                A.pose(p_, t, hug, face=d.get("face", "happy"))
                if t_end < dur - 0.2:
                    A.pose(p_, t_end, "neutral")
            S.effect(t + 0.1, "sfx", name="hit_soft_light", gain=0.35)
            reactions.append((t, a))
        elif verb == "high_five":                    # {"to": "red"}: hands meet overhead with a slap
            tg = actors[d["to"]]
            busy.add(d["to"])
            _contact(S, a, tg, t - 0.4, t + 0.6)
            for p_, q_, arm in ((a, tg, "rarm"), (tg, a, "larm")):
                W.face(p_, t - 0.25, q_.value("root.x", t), q_.value("root.y", t) + CHEAT, scene=S)
                A.pose(p_, t - 0.2, {arm + ".swing": 150, arm + ".raise": -18}, face=d.get("face", "happy"))
                A.pose(p_, t + 0.45, "neutral")
            mx = (a.value("root.x", t) + tg.value("root.x", t)) / 2
            my = (a.value("root.y", t) + tg.value("root.y", t)) / 2
            S.effect(t, "sfx", name="punch_light", gain=0.8)
            S.effect(t, "sparkle", pos=(mx, my, 6.0), n=2, area=0.6)
            reactions.append((t, a))
        elif verb == "draw":                         # {"on": "lily" (optional), "until"}: marker circles
            t_end = at(d["until"]) if "until" in d else min(dur, t + 1.2)
            hold_item(a, d.get("item", "marker"), t, t_end)
            if d.get("on") in actors:
                tg = actors[d["on"]]
                W.face(a, t - 0.2, tg.value("root.x", t), tg.value("root.y", t) + CHEAT, scene=S)
                _contact(S, a, tg, t - 0.2, t_end + 0.3)
                busy.add(d["on"])
            A.loop(a, t, t_end, kind="draw")
            if t_end < dur - 0.2:
                A.pose(a, t_end, "neutral")
            S.effect(t + 0.1, "sfx", name="ui_pop", gain=0.3)
        elif verb == "scoop":                        # {"who": "dad", "target": "lily"}: lifts them into his arms
            tg = actors[d["target"]]
            busy.add(d["target"])
            A.lift(a, t, "hold_forward")
            _contact(S, a, tg, t - 0.2, dur)
            yaw = math.radians(a.value("root.yaw", t))
            fx, fy = -math.sin(yaw), math.cos(yaw)
            U.lie(tg, t + 0.1, a.value("root.x", t) + fx * 1.5, a.value("root.y", t) + fy * 1.5, 3.0,
                  a.value("root.yaw", t) + 90.0, face=d.get("face"))
            S.effect(t, "sfx", name="whoosh", gain=0.4)
            reactions.append((t, a))
        elif verb == "fly":                          # {"h": 5 (studs), "dur"}: hover with a buzz bob
            fly_to(a, t, d.get("h", 5.0), d.get("dur", 0.6))
            S.effect(t, "sfx", name="whoosh", gain=0.5)
        elif verb == "land":
            fly_to(a, t, 0.0, d.get("dur", 0.45))
        elif verb == "hide":
            a.show(t, False)
        elif verb == "vanish":                       # gone forever: poof of sparkles and the person disappears
            a.show(t, False)
            S.effect(t, "sparkle", pos=(a.value("root.x", t), a.value("root.y", t), 2.5), n=6, area=1.6)
            S.effect(t, "sfx", name="ui_pop", gain=0.5)
        elif verb == "show":
            a.visible = [(0.0, False), (t, True)]
        else:
            raise ValueError("unknown verb %r in beat %d" % (verb, i))
    # Conservative expression inference for actors without explicit face/expression cues in this beat.
    # Honors script emotion words first; falls back to clear story beats (surprise after sudden event,
    # worry on visible danger, relief after safety). Never touches background extras or ordinary movement.
    reaction_shots = _apply_inferred_faces(b, actors, at, dur, explicit_face_actors, sudden_events,
                                           b.get("_in_face") or {}, posed)
    for d in b.get("do", []):
        if d.get("do") == "turkey":                  # turkeys born from a person appear when the person vanishes
            for tk in b.get("turkeys", []):
                if tk["id"] == d.get("id"):
                    tk.setdefault("show", d.get("at", 0.0))
                    tk.setdefault("at", d["who"])
        if d.get("do") == "unturkey":
            for tk in b.get("turkeys", []):
                if tk["id"] == d.get("id"):
                    tk.setdefault("hide", d.get("at", 0.0))
    for name, a in actors.items():
        if name not in busy:
            SI.hold(a, 0.0, dur, kind="alive")
        else:
            U.alive_layer(a, 0.0, dur)               # busy characters never freeze between actions
    # held reaction poses relax back to rest after ~1.6 s unless something else moves the arms first
    UPPER = ("pose", "point", "wave", "shock", "selfie", "photo", "hold", "eat", "give", "sit", "lie", "sleep",
             "ride", "loop", "fall", "drop", "fall_back", "set_down", "put_down", "pick_up", "grab", "knock", "react")
    evs = [(at(d.get("at", 0.0)), d) for d in b.get("do", []) if d.get("do") in UPPER and "who" in d]
    for t_, d in evs:
        if d["do"] != "pose" or d.get("keep"):
            continue
        nxt = min([u for u, e in evs if e["who"] == d["who"] and u > t_ + 0.01] + [dur])
        tr = t_ + d.get("hold", 1.6)
        if tr < nxt - 0.3 and tr < dur - 0.4:
            A.pose(actors[d["who"]], tr, "neutral")
    add_turkeys(S, b, at, actors)
    add_followers(S, b, at, actors, cast, i)
    for (na, nb, c0, c1) in b.get("contacts", []):  # intended touching: [["kai", "red", "w8", "w12"]] (holding hands)
        _contact(S, actors[na], actors[nb], at(c0), at(c1) if c1 != "end" else dur)
    for fr in b.get("frames", []):                   # invisible framing box for "prop:<name>" shots (aerials):
        S.props.append(dict(kind="frame", name=fr["name"], pos=tuple(fr["pos"]), size=tuple(fr["size"]), yaw=0))
    for sg in b.get("signs", []):                    # floating sign: {"text": "3 DAYS", "over": "lily" | "pos": [x,y,z],
        show = at(sg.get("show", 0.0))               #   "show": "w0", "hide": "w5", "color": "#facc15", "size": 1.0}
        if sg.get("over") in actors:
            o = actors[sg["over"]]
            pos = (o.value("root.x", show), o.value("root.y", show), sg.get("z", 6.4))
        else:
            pos = tuple((list(sg.get("pos", [0, 0, 6])) + [6.0])[:3])
        vis = [[0.0, show <= 0.0]] + ([[show, True]] if show > 0 else [])
        if "hide" in sg:
            vis.append([at(sg["hide"]), False])
        S.props.append(dict(kind="sign", text=sg["text"], pos=pos, vis=vis, show=show, color=sg.get("color", "#facc15"),
                            size=sg.get("size", 1.0), name="sign"))
        S.effect(show, "sfx", name=sg.get("sfx", "ding"), gain=0.5)
    for pr in b.get("props", []):
        if pr.get("prop"):                           # prop library: {"prop": "cookie_jar", "on": "dining_table", "x"}
            if pr.get("on"):
                px, py, pz = propinfo.place_on(b.get("set", "baseplate"), pr["on"], pr.get("x"), pr.get("y"))
            else:
                px, py, pz = (list(pr["pos"]) + [0.0])[:3]
            nm = pr.get("name", pr["prop"])
            said = any(w and re.search(r"\b%s" % re.escape(w), b["text"].lower()) for w in nm.lower().split())
            lp = dict(kind="lib", prop=pr["prop"], name=nm, said=said, pos=(px, py, pz),
                      yaw=pr.get("yaw", 0), scale=pr.get("scale", 1.0),
                      size=tuple(v * pr.get("scale", 1.0) for v in propinfo.size(pr["prop"])))
            if pr.get("path"):          # moving prop: [[t, x, y, yaw(, z, pitch, scale)], ...], t = seconds or "wN"
                lp["path"] = [tuple([at(k[0]) if isinstance(k[0], str) else at(k[0])] + [float(v) for v in k[1:]])
                              for k in pr["path"]]
                for k_ in range(len(lp["path"])):    # pad z with the prop's own height so 4-value keys keep it
                    if len(lp["path"][k_]) == 4:
                        lp["path"][k_] = lp["path"][k_] + (pz,)
            if pr.get("show") is not None or pr.get("hide") is not None:      # {"show": "w3", "hide": "w9"}
                sh = at(pr["show"]) if pr.get("show") is not None else 0.0
                lp["vis"] = [[0.0, sh <= 0.0]] + ([[sh, True]] if sh > 0 else [])
                if pr.get("hide") is not None:
                    lp["vis"].append([at(pr["hide"]), False])
            elif pr["prop"] in grabbed_items:
                lp["vis"] = [[0.0, True], [grabbed_items[pr["prop"]], False]]
            S.props.append(lp)
            continue
        # simple boxes: {"pos": [x, y, z_bottom], "size": [...], "color"}
        nm = pr.get("name")
        said = bool(nm) and any(re.search(r"\b%s" % re.escape(w), b["text"].lower()) for w in nm.lower().split())
        S.props.append(dict(kind="box", pos=tuple(pr["pos"]), size=tuple(pr["size"]), color=pr.get("color", "#a3a2a5"),
                            yaw=pr.get("yaw", 0), name=nm, said=said))
    # extras (seeded consistently across cuts in the same location + top-level plan seed)
    info = setinfo.get(S.set)
    life = b.get("life", [4, 2] if info.get("lanes") else [0, 0])
    if life[0] or life[1]:
        xs = [a.value("root.x", 0) for a in actors.values()] or [0]
        ys = [a.value("root.y", 0) for a in actors.values()] or [0]
        ko = (min(xs) - 8, min(ys) - 4, max(xs) + 8, max(ys) + 4)
        avoid = tuple(set(cast.values()))           # extras never look like a story character
        loc_seed = b.get("_loc_seed", 11 + i)
        if life[0]:
            crowd.walkers(S, 0.0, dur, n=life[0], seed=11 + loc_seed, keep_out=ko, avoid=avoid)
        if life[1]:
            crowd.groups(S, 0.0, dur, n=life[1], seed=61 + loc_seed, avoid=avoid)
    if b.get("bus") is not None:
        bus_pass(S, at(b["bus"]), direction=b.get("bus_dir", 1))
    for name, tt, g in b.get("sfx", []):
        S.effect(at(tt), "sfx", name=name, gain=g)
    # shots
    group = list(actors.values())
    if b.get("shots"):
        for sh in b["shots"]:
            on = sh.get("on")
            if isinstance(on, dict):                 # frame a spot (e.g. a turkey): invisible stand-in actor there
                px = S.actor("_spot%d" % len(S.actors), avatar="red", x=on["x"], y=on["y"], yaw=on.get("yaw", 0))
                px.visible = [(0.0, False)]
                px.extra = False
                SI.hold(px, 0.0, dur, kind="dead")
                subj = px
                # a spot is usually a small creature: frame it wide from chest height (never inside it)
                sh = dict(sh, size="medium" if sh.get("size") in ("close", None) else sh["size"],
                          height="chest" if sh.get("height") == "ground" else sh.get("height", "chest"))
            else:
                def _res(n):                          # "prop:<name>" frames a prop (pos + size) like an actor
                    if isinstance(n, str) and n.startswith("prop:"):
                        pn = n[5:].lower()
                        for pr in S.props:
                            if pn in ((pr.get("name") or "").lower(), (pr.get("prop") or "").lower()):
                                return dict(pos=pr["pos"], size=pr["size"], yaw=pr.get("yaw", 0))
                        raise ValueError("beat %d: shot on unknown prop %r" % (i, n))
                    return actors[n]
                subj = [_res(n) for n in on] if isinstance(on, list) else (_res(on) if on else group)
            t = at(sh.get("at", 0.0))
            t = 0.0 if t < 0.06 else t
            subj_list = subj if isinstance(subj, list) else [subj]
            others = [x for x in actors.values() if x not in subj_list]
            c = None
            base_az = sh.get("az", 0)
            for daz in (0, 45, -45, 90, -90, 135, -135):      # auto-rotate until no cast member blocks the lens
                c = C.shot(S, t, subj, size=sh.get("size", "medium"), height=sh.get("height", "chest"),
                           az=base_az + daz, move=sh.get("move", "push"), amount=sh.get("amount", 0.25),
                           drift=sh.get("drift"), dolly=sh.get("dolly"), decay=sh.get("decay"),
                           follow=sh.get("follow", False), pose_t=at(sh["pose_at"]) if "pose_at" in sh else None,
                           world_az=sh.get("world_az", False))
                if not others or not _blocked(S, t, others):
                    break
                S.cuts.pop()
                c = None
            if c is None:
                c = C.shot(S, t, subj, size=sh.get("size", "medium"), height=sh.get("height", "chest"),
                           az=base_az, move=sh.get("move", "push"), amount=sh.get("amount", 0.25),
                           drift=sh.get("drift"), dolly=sh.get("dolly"), decay=sh.get("decay"),
                           follow=sh.get("follow", False), world_az=sh.get("world_az", False))
            if "kick" in sh:
                C.kick(c, at(sh["kick"]))
            if "punch" in sh:
                C.punch(c, at(sh["punch"]), sh.get("punch_amount", 0.13))
    else:
        _auto_shots(S, i, b, actors, group, falls, walkers, reactions + actions, reaction_shots, dur)
    return S


def _blocked(S, t, others, samples=(0.05, 0.5)):
    """True when another character stands between the camera and the shot's target (start or 0.5 s in)."""
    for dt in samples:
        try:
            cam = S.camera_at(t + dt).sample(t + dt)
        except Exception:
            return False
        c, tg = cam["pos"], cam.get("target")
        if tg is None:
            continue
        d = [tg[k] - c[k] for k in range(3)]
        L2 = sum(v * v for v in d) or 1e-9
        for o in others:
            if not o.visible_at(t + dt):
                continue
            p = (o.value("root.x", t + dt), o.value("root.y", t + dt), 2.6 - getattr(o, "sink_start", 0.0))
            u = sum((p[k] - c[k]) * d[k] for k in range(3)) / L2
            if not 0.05 < u < 0.9:
                continue
            q = [c[k] + d[k] * u for k in range(3)]
            if sum((p[k] - q[k]) ** 2 for k in range(3)) ** 0.5 < 1.5:
                return True
    return False


def _plan_opening_shot(S, b, actors, group, falls, walkers, reactions):
    """Deterministic script-and-action-driven opening shot for Beat 0 (first 1-3 s).
    Chooses subject, framing, angle, and camera move from this story's actual first-beat hook instead of a
    stock identical walk-in or pull-out. Rerendering the same plan always yields the exact same shot."""
    dos = b.get("do", [])
    # 1. Animated prop hook (e.g., reflection lifting a chair while narrator stands still)
    moving_props = [p for p in S.props if p.get("path") and len(p["path"]) > 1]
    if moving_props:
        mp = moving_props[0]
        pdict = dict(pos=mp["pos"], size=mp["size"], yaw=mp.get("yaw", 0))
        subj = list(group[:2]) + [pdict] if group else pdict
        return dict(subj=subj, size="medium", height="chest", az=-22, move="orbit", amount=0.14, follow=False)
    # 2. Flashing / buzzing / camera-snap object hook (e.g., warning watch buzzing + narrator reacting)
    flash_d = next((d for d in dos if d.get("do") in ("flash", "photo", "selfie") and d.get("who") in actors), None)
    if flash_d:
        a = actors[flash_d["who"]]
        return dict(subj=a, size="close", height="chest", az=12, move="push", amount=0.28, follow=False,
                    punch=next((t for t, act in reactions if act is a and t < 1.4), None))
    # 3. Peel-away / separation hook (mover starts near a still owner <= 7 studs and separates, e.g., shadow)
    movers = [d["who"] for d in dos if d.get("do") in ("walk", "run", "scurry", "carry") and d.get("who") in actors]
    still = [n for n in sorted(actors) if n not in movers]
    if movers and still:
        a_still, a_mov = actors[still[0]], actors[movers[0]]
        d_sep = math.hypot(a_still.value("root.x", 0.0) - a_mov.value("root.x", 0.0),
                           a_still.value("root.y", 0.0) - a_mov.value("root.y", 0.0))
        if d_sep <= 7.0:
            return dict(subj=[a_still, a_mov], size="medium", height="chest", az=-18, move="pull",
                        amount=0.16, follow=False)
    # 4. Expressive sprint / chase / dash hook
    run_d = next((d for d in dos if d.get("do") in ("run", "scurry") and d.get("who") in actors), None)
    if run_d:
        st = str(run_d.get("style", "")).lower()
        a = actors[run_d["who"]]
        if st in ("panic", "chase"):
            return dict(subj=a, size="medium", height="chest", az=34, move="push", amount=0.35, follow=True)
        if st == "dash":
            return dict(subj=a, size="medium", height="chest", az=-26, move="push", amount=0.28, follow=True)
        return dict(subj=a, size="medium", height="chest", az=22, move="push", amount=0.38, follow=True)
    # 5. Immediate reaction / grab / knock / reveal hook
    if reactions:
        t_r, a_r = reactions[0]
        return dict(subj=a_r, size="close" if len(group) == 1 else "medium", height="chest", az=-14,
                    move="push", amount=0.28, follow=False, punch=t_r if t_r < 1.5 else None)
    return dict(subj=group if len(group) > 1 else (group[0] if group else None),
                size="medium", height="chest", az=18, move="push", amount=0.35, follow=bool(walkers))


def _auto_shots(S, i, b, actors, group, falls, walkers, reactions, reaction_shots, dur):
    """Coverage with a cut every <= 2.2 s. Beat 0 picks its opening shot from the story's actual hook."""
    cuts = [0.0]
    impact_cuts = [max(0.0, t - 0.35) for t, _ in falls]
    for t, a in reactions:
        cuts.append(max(0.0, t - 0.05))
    for t, _ in reaction_shots:
        cut = round(max(0.0, t - 0.12), 2)
        if not 0.45 < cut < dur - 0.4 or any(abs(cut - impact) <= 0.45 for impact in impact_cuts):
            continue
        # Keep the listener on screen for a quick action/reaction pair.
        cuts = [c for c in cuts if c == 0.0 or abs(c - cut) > 0.45]
        cuts.append(cut)
    cuts = sorted(set(round(c, 2) for c in cuts + impact_cuts if c == 0.0 or c < dur - 0.4))
    filled = []
    for k, c in enumerate(cuts):
        nxt = cuts[k + 1] if k + 1 < len(cuts) else dur
        filled.append(c)
        while nxt - filled[-1] > 2.2:
            filled.append(filled[-1] + min(2.0, (nxt - filled[-1]) / 2))
    out = []
    for c in filled:
        if not out or c - out[-1] > 0.45:
            out.append(c)
    for k, c in enumerate(out):
        fall = next(((t, a) for t, a in falls if c <= t < c + 1.0), None)
        walker = next((a for t, a in walkers if t <= c + 0.3), None)
        if fall:
            sh = C.shot(S, c, fall[1], size="wide", height="ground", az=50 if k % 2 else -50, move="hold",
                        pose_t=fall[0] + 0.3)
            C.kick(sh, fall[0])
            continue
        if i == 0 and k == 0:
            op = _plan_opening_shot(S, b, actors, group, falls, walkers, reactions)
            if op["subj"] is not None:
                sh = C.shot(S, c, op["subj"], size=op["size"], height=op["height"], az=op["az"],
                            move=op["move"], amount=op["amount"], follow=op["follow"])
                if op.get("punch") is not None:
                    C.punch(sh, op["punch"], 0.14)
                continue
        reaction = next(((t, a) for t, a in reaction_shots if 0 <= t - c <= 0.17), None)
        if reaction:
            t, a = reaction
            others = [other for other in actors.values() if other is not a]
            for az in (15, -15, 35, -35):
                sh = C.shot(S, c, a, size="close", height="shoulder", az=az, move="hold", pose_t=t)
                if az == -35 or not _blocked(S, c, others):
                    break
                S.cuts.pop()
            C.punch(sh, t, 0.06)
            continue
        size, height, az = AUTO[(i * 3 + k) % len(AUTO)]
        subj = walker or (group if len(group) > 1 and size != "close" else (group[0] if group else None))
        if subj is None:
            continue
        # If actor-relative az would swing behind -y (into storefront/back walls), mirror az to the open +y side
        if walker is not None:
            wy = walker.value("root.yaw", c)
            waz = ((wy + az + 180) % 360) - 180
            if abs(waz) > 105:
                az = -az
        sh = C.shot(S, c, subj, size=size, height=height, az=az, move="push", amount=0.25, follow=bool(walker))
        r = next((t for t, a in reactions if c <= t < c + 1.0), None)
        if r is not None:
            C.punch(sh, r, 0.13)


# ------------------------------------------------------------------ module interface for story_render / run.py

def load(clip):
    plan = Plan(clip)
    segs = plan.segments()

    def build(index=None):
        i = int(os.environ.get("SEG", "0")) if index is None else index
        return build_beat(plan, i)

    return FPS, segs, frames_of, build
