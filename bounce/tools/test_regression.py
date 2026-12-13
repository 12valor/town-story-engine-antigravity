"""Focused regression checks for Town Story Engine staging, continuity, validation, and determinism.

    python bounce/tools/test_regression.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BOUNCE = os.path.dirname(HERE)
ROOT = os.path.dirname(BOUNCE)
sys.path[:0] = [HERE, os.path.join(BOUNCE, "core"), os.path.join(BOUNCE, "moves"), os.path.join(BOUNCE, "camera")]

import plan_story  # noqa: E402
import setinfo  # noqa: E402
import shots  # noqa: E402


def _make_temp_clip(plan_dict):
    d = tempfile.mkdtemp(prefix="tse_reg_")
    with open(os.path.join(d, "plan.json"), "w", encoding="utf8") as f:
        json.dump(plan_dict, f)
    return d


def test_validation_catches_unsupported_and_malformed():
    bad_plan = {
        "cast": {"hero": "red"},
        "beats": [
            {
                "text": "He sets the bag down and knocks three times.",
                "set": "apartment_hall",
                "place": {"hero": [0, 0, 0]},
                "do": [
                    {"who": "hero", "do": "backflip", "at": "w0"},
                    {"who": "hero", "do": "walk", "at": "word2"},
                    {"who": "hero", "do": "hold", "item": "nonexistent_prop", "at": "w1"},
                    {"who": "ghost", "do": "nod", "at": "w2"},
                    {"who": "hero", "do": "pose", "pose": "invalid_pose", "at": "w3"},
                    {"who": "hero", "do": "knock", "count": 0, "at": "w4"},
                ],
            }
        ],
    }
    errs = plan_story.validate_plan(bad_plan)
    msgs = [m for _, m in errs]
    assert any("unsupported action verb 'backflip'" in m for m in msgs), msgs
    assert any("invalid timing 'word2'" in m for m in msgs), msgs
    assert any("missing valid 'to'" in m for m in msgs), msgs
    assert any("not a renderable hand prop" in m for m in msgs), msgs
    assert any("unknown or missing actor 'who'='ghost'" in m for m in msgs), msgs
    assert any("unknown pose 'invalid_pose'" in m for m in msgs), msgs
    assert any("'count' must be an integer 1..10" in m for m in msgs), msgs
    assert any("setting something down" in m for m in msgs), msgs
    print("  [PASS] test_validation_catches_unsupported_and_malformed (%d errors caught)" % len(errs))


def test_continuity_knock_setdown_pickup_and_determinism():
    plan_dict = {
        "seed": 42,
        "cast": {"courier": "red", "mia": "mia"},
        "beats": [
            {
                "text": "Courier carries the delivery bag down the hall.",
                "set": "apartment_hall",
                "place": {"courier": [-7.0, -1.6, -90]},
                "do": [
                    {"who": "courier", "do": "hold", "item": "delivery_bag", "at": "w0"},
                    {"who": "courier", "do": "walk", "to": [-2.0, -1.6], "at": "w0"},
                ],
                "shots": [{"at": "w0", "on": "courier", "size": "wide", "height": "high", "az": 30}],
                "life": [0, 0],
            },
            {
                "text": "He sets the bag down and knocks three times.",
                "set": "apartment_hall",
                "place": {"courier": [-2.0, -4.5, -120]},
                "do": [
                    {"who": "courier", "do": "set_down", "pos": [-0.3, -4.8, 0.05], "at": "w3"},
                    {"who": "courier", "do": "knock", "count": 3, "interval": 0.30, "target_xy": [0.0, -6.9], "at": "w6"},
                ],
                "life": [0, 0],
            },
            {
                "text": "Mia reacts in shock and picks the bag up.",
                "set": "apartment_hall",
                "place": {"courier": [-3.6, -2.6, -40], "mia": [1.0, -3.6, 15]},
                "do": [
                    {"who": "mia", "do": "react", "style": "look_down", "look_at": "prop:delivery bag", "at": "w1"},
                    {"who": "mia", "do": "pick_up", "item": "delivery_bag", "at": "w5"},
                ],
                "life": [0, 0],
            },
            {
                "text": "Outside at night the courier walks away.",
                "set": "cafe_street",
                "look": "night",
                "place": {"courier": [-2.0, 0.5, -90]},
                "do": [{"who": "courier", "do": "walk", "to": [4.0, 0.5], "at": "w0"}],
                "life": [0, 0],
            },
        ],
    }
    errs = plan_story.validate_plan(plan_dict)
    assert not errs, "Unexpected validation errors: %r" % (errs,)

    clip = _make_temp_clip(plan_dict)
    p1 = plan_story.Plan(clip)
    p2 = plan_story.Plan(clip)

    # Beat 0: high camera must remain below apartment_hall ceiling (11.0)
    s0 = plan_story.build_beat(p1, 0)
    b0 = s0.bake(24)
    max_cam_z = max(fr["cam"]["pos"][2] for fr in b0["frames"])
    assert max_cam_z < setinfo.get("apartment_hall")["ceiling"] - 0.2, "Camera pierced ceiling: %.2f" % max_cam_z

    # Beat 1: delivery_bag carried in from Beat 0, dropped at set_down, 3 wood_knock SFX synced to 3 impact pulses
    s1 = plan_story.build_beat(p1, 1)
    b1 = s1.bake(24)
    held_b1 = b1.get("held", {}).get("courier", [])
    assert held_b1 and held_b1[0][0] == "delivery_bag" and held_b1[0][1] == 0.0, held_b1
    drop_t = held_b1[0][2]
    assert 0.2 < drop_t < s1.duration, "Invalid drop time: %r" % drop_t
    bag_props = [pr for pr in b1["props"] if pr.get("prop") == "delivery_bag"]
    assert bag_props and bag_props[0]["vis"][-1] == [drop_t, True], bag_props
    knock_sfx = [e["t"] for e in b1["effects"] if e["kind"] == "sfx" and e["name"] == "wood_knock"]
    knock_imp = [e["t"] for e in b1["effects"] if e["kind"] == "impact"]
    assert len(knock_sfx) == 3 and knock_sfx == knock_imp, (knock_sfx, knock_imp)
    assert all(abs((knock_sfx[k + 1] - knock_sfx[k]) - 0.30) < 1e-3 for k in range(2)), knock_sfx

    # Beat 2: delivery_bag persists on the floor across the cut, hides when Mia picks it up, Mia now holds it
    s2 = plan_story.build_beat(p1, 2)
    b2 = s2.bake(24)
    bag_b2 = [pr for pr in b2["props"] if pr.get("prop") == "delivery_bag"]
    assert bag_b2 and bag_b2[0]["pos"][:2] == (-0.3, -4.8), bag_b2
    assert any(v[1] is False for v in bag_b2[0].get("vis", [])), bag_b2[0].get("vis")
    assert any(h[0] == "delivery_bag" for h in b2.get("held", {}).get("mia", [])), b2.get("held")

    # Beat 3: deliberate outdoor night look preserved
    s3 = plan_story.build_beat(p1, 3)
    b3 = s3.bake(24)
    assert b3.get("look") == "night" and b3.get("set") == "cafe_street"

    # Determinism: second independent Plan + bake produces byte-identical JSON across all beats
    for idx in range(4):
        j1 = json.dumps(plan_story.build_beat(p1, idx).bake(24), sort_keys=True)
        j2 = json.dumps(plan_story.build_beat(p2, idx).bake(24), sort_keys=True)
        assert j1 == j2, "Non-deterministic bake on beat %d" % idx

    print("  [PASS] test_continuity_knock_setdown_pickup_and_determinism")


def test_legacy_demo_compatibility():
    demo_plan = json.load(open(os.path.join(ROOT, "examples", "demo", "plan.json"), encoding="utf8"))
    errs = plan_story.validate_plan(demo_plan)
    assert not errs, "Legacy demo failed validation: %r" % (errs,)
    p = plan_story.Plan(os.path.join(ROOT, "examples", "demo"))
    for i in range(len(demo_plan["beats"])):
        s = plan_story.build_beat(p, i)
        bk = s.bake(24)
        assert len(bk["frames"]) > 0
    print("  [PASS] test_legacy_demo_compatibility (%d beats)" % len(demo_plan["beats"]))


def test_eevee_render_check():
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    import settings
    import render_device

    # 1. Real Blender EEVEE tiny test render (passes on this machine using EEVEE, never Cycles)
    exe = settings.blender_exe(required=False)
    if exe:
        res = render_device.eevee_render_check(blender_exe=exe)
        assert res["ok"] is True, "Real EEVEE render check failed: %r" % (res,)
        assert res["summary"] == "EEVEE render check passed"
        assert "EEVEE" in res["engine"] and "CYCLES" not in res["engine"].upper()

    # 2. Failure captures actual Blender error and reports rendering is blocked (no CPU fallback)
    with tempfile.TemporaryDirectory() as td:
        stub = os.path.join(td, "fake_blender.cmd")
        open(stub, "w", encoding="utf8").write(
            "@echo off\r\n"
            "echo Error: Unsupported Graphics Card or Driver (OpenGL 4.3 required) 1>&2\r\n"
            "exit /b 1\r\n"
        )
        fail_res = render_device.eevee_render_check(blender_exe=stub, backend="")
        assert fail_res["ok"] is False
        assert "blocked" in fail_res["summary"].lower()
        assert "Unsupported Graphics Card or Driver" in fail_res["error"]

    # 3. Missing Blender reports blocked cleanly
    miss = render_device.eevee_render_check(blender_exe="", backend="")
    assert miss["ok"] is False and "blocked" in miss["summary"].lower()

    print("  [PASS] test_eevee_render_check")


def test_facial_expressions_timing_continuity_and_legacy():
    # 1. Invalid expression names are rejected by validate_plan
    bad_plan = {
        "cast": {"me": "red"},
        "beats": [{
            "text": "I stood in the hall.",
            "set": "apartment_hall",
            "place": {"me": [0, -3, 0]},
            "do": [{"who": "me", "do": "expression", "expression": "not_a_real_face", "at": "w0"}],
        }],
    }
    errs = plan_story.validate_plan(bad_plan)
    assert any("unknown expression" in m for _, m in errs), errs

    # 2. Timed cues + cross-cut continuity + return to neutral + post-knock surprise + untouched bystander
    with tempfile.TemporaryDirectory() as td:
        p = {
            "seed": 11,
            "cast": {"me": "red", "friend": "mia"},
            "beats": [
                {
                    # Sudden knock: friend knocks, me looks surprised ONLY AFTER knock #1
                    "text": "Someone knocks on the door while I wait.",
                    "set": "apartment_hall",
                    "place": {"me": [1.5, -3.5, 0], "friend": [-1.5, -5.0, -90]},
                    "do": [{"who": "friend", "do": "knock", "count": 2, "at": "w1"}],
                },
                {
                    # Same hallway: me's worried expression holds across cut into beat 2, friend stays neutral until w3
                    "text": "I felt worried as danger came closer. Friend noticed the danger.",
                    "set": "apartment_hall",
                    "place": {"me": [1.5, -3.5, 0], "friend": [-1.5, -3.5, 0]},
                    "do": [
                        {"who": "me", "do": "expression", "expression": "worried", "at": "w1"},
                        {"who": "friend", "do": "expression", "expression": "worried", "at": "w7"},
                    ],
                },
                {
                    # Same hallway: both start worried (carried across cut!), then relieved, then return to neutral
                    "text": "Then the danger passed and we felt safe again.",
                    "set": "apartment_hall",
                    "place": {"me": [1.5, -3.5, 0], "friend": [-1.5, -3.5, 0]},
                    "do": [
                        {"who": "me", "do": "expression", "expression": "relieved", "at": "w4", "until": "w7"},
                        {"who": "friend", "do": "expression", "expression": "relieved", "at": "w5", "until": "end"},
                    ],
                },
                {
                    # New beat after until:"end" -> both back to neutral!
                    "text": "We walked down the hall.",
                    "set": "apartment_hall",
                    "place": {"me": [1.5, -3.5, 0], "friend": [-1.5, -3.5, 0]},
                    "do": [{"who": "me", "do": "walk", "to": [3.5, -3.5], "at": "w0"}],
                },
            ],
        }
        json.dump(p, open(os.path.join(td, "plan.json"), "w"))
        assert not plan_story.validate_plan(p)
        pl = plan_story.Plan(td)

        # Beat 0: me starts neutral BEFORE knock, becomes surprised AFTER knock #1
        b0 = plan_story.build_beat(pl, 0).bake(24)
        assert b0["frames"][0]["actors"]["me"]["face"] is None, "me should start neutral before knock"
        assert any(fr["actors"]["me"]["face"] == "surprised" for fr in b0["frames"][10:]), "me should look surprised after knock"
        assert all(fr["actors"]["friend"]["face"] is None for fr in b0["frames"]), "knocker should stay neutral"

        # Beat 1: friend stays neutral until w7, then worried
        b1 = plan_story.build_beat(pl, 1).bake(24)
        assert b1["frames"][0]["actors"]["friend"]["face"] is None
        assert b1["frames"][-1]["actors"]["friend"]["face"] == "worried"
        assert b1["frames"][-1]["actors"]["me"]["face"] == "worried"

        # Beat 2: carried worried across cut at frame 0, transitions to relieved, me returns to neutral at w7
        b2 = plan_story.build_beat(pl, 2).bake(24)
        assert b2["frames"][0]["actors"]["me"]["face"] == "worried"
        assert b2["frames"][0]["actors"]["friend"]["face"] == "worried"
        assert any(fr["actors"]["me"]["face"] == "relieved" for fr in b2["frames"])
        assert b2["frames"][-1]["actors"]["me"]["face"] is None, "me should return to neutral after until"
        assert b2["frames"][-1]["actors"]["friend"]["face"] == "relieved"

        # Beat 3: ordinary walk after until:"end" -> both stay neutral throughout
        b3 = plan_story.build_beat(pl, 3).bake(24)
        assert all(fr["actors"]["me"]["face"] is None for fr in b3["frames"])
        assert all(fr["actors"]["friend"]["face"] is None for fr in b3["frames"])

    # 3. Old plan with NO expression cues and ordinary movement renders unchanged (all face=None)
    with tempfile.TemporaryDirectory() as td:
        old = {
            "cast": {"leo": "red", "mia": "mia"},
            "beats": [{
                "text": "Leo walked across the sidewalk to meet Mia.",
                "set": "school_front",
                "place": {"leo": [-4, 0, -90], "mia": [3, 0, 90]},
                "do": [{"who": "leo", "do": "walk", "to": [0, 0], "at": "w0"}],
            }],
        }
        json.dump(old, open(os.path.join(td, "plan.json"), "w"))
        assert not plan_story.validate_plan(old)
        bk = plan_story.build_beat(plan_story.Plan(td), 0).bake(24)
        assert all(fr["actors"]["leo"]["face"] is None and fr["actors"]["mia"]["face"] is None for fr in bk["frames"])

    print("  [PASS] test_facial_expressions_timing_continuity_and_legacy")


def test_event_reaction_performance_and_lighting():
    with tempfile.TemporaryDirectory() as td:
        beat = {
            "text": "I was alone until someone knocked twice at my door.",
            "set": "apartment_hall",
            "place": {"listener": [1.5, -3.5, 0], "visitor": [-2.5, -4, -90]},
            "life": [0, 0],
            "do": [{"who": "visitor", "do": "knock", "at": 0.75, "count": 2}],
        }
        p = {"cast": {"listener": "red", "visitor": "mia"}, "beats": [beat]}

        def build():
            with open(os.path.join(td, "plan.json"), "w", encoding="utf-8") as f:
                json.dump(p, f)
            assert not plan_story.validate_plan(p)
            return plan_story.build_beat(plan_story.Plan(td), 0)

        scene = build()
        listener = next(a for a in scene.actors if a.name == "listener")
        baked = scene.bake(30)
        assert baked["shot_lighting"]
        assert baked == build().bake(30)
        assert listener.face_at(0.85) is None
        assert listener.face_at(1.10) == "surprised"
        assert listener.face_at(1.80) == "worried"
        assert abs(listener.sample(1.01)["head.turn"]) > 15
        assert abs(listener.sample(1.10)["rarm.swing"]) > 12
        assert abs(listener.sample(1.65)["head.turn"]) < 4
        assert any(cam.info["subjects"] == [listener] and 0.85 < t < 1.05 for t, cam in scene.cuts)

        # Authored expression and shot choices take priority over inference.
        p["shot_lighting"] = False
        beat["do"].append({"who": "listener", "do": "expression", "face": "worried", "at": 0.0})
        beat["shots"] = [{"on": "visitor", "size": "medium", "at": 0.0}]
        authored = build()
        assert len(authored.cuts) == 1
        assert authored.cuts[0][1].info["subjects"][0].name == "visitor"
        baked = authored.bake(30)
        assert "shot_lighting" not in baked
        assert all(fr["actors"]["listener"]["face"] == "worried" for fr in baked["frames"])
        beat["shot_lighting"] = True
        assert build().bake(30)["shot_lighting"]
    print("  [PASS] test_event_reaction_performance_and_lighting")


if __name__ == "__main__":
    print("Running Town Story Engine regression tests...")
    test_validation_catches_unsupported_and_malformed()
    test_continuity_knock_setdown_pickup_and_determinism()
    test_legacy_demo_compatibility()
    test_eevee_render_check()
    test_facial_expressions_timing_continuity_and_legacy()
    test_event_reaction_performance_and_lighting()
    print("ALL REGRESSION TESTS PASSED!")
