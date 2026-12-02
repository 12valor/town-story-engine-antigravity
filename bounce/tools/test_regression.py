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


if __name__ == "__main__":
    print("Running Town Story Engine regression tests...")
    test_validation_catches_unsupported_and_malformed()
    test_continuity_knock_setdown_pickup_and_determinism()
    test_legacy_demo_compatibility()
    test_eevee_render_check()
    print("ALL REGRESSION TESTS PASSED!")
