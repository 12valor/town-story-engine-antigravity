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


def test_render_device_selection_and_logging():
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    import settings
    import render_device

    # 1. Software vs hardware classification (vendor-agnostic: AMD, Intel, Apple, NVIDIA)
    assert not render_device.is_software_renderer("AMD", "AMD Radeon RX 7800 XT", "AMD")
    assert not render_device.is_software_renderer("INTEL", "Intel(R) Arc(TM) A750", "Intel")
    assert not render_device.is_software_renderer("APPLE", "Apple M3 Max", "Apple")
    assert not render_device.is_software_renderer("NVIDIA", "NVIDIA GeForce RTX 3050", "NVIDIA Corporation")
    assert render_device.is_software_renderer("SOFTWARE", "llvmpipe (LLVM 17)", "Mesa")
    assert render_device.is_software_renderer("UNKNOWN", "Microsoft Basic Render Driver", "Microsoft")
    assert render_device.is_software_renderer("UNKNOWN", "SwiftShader", "Google")

    # 2. Render log formatting never mistakes silent software fallback for GPU
    sw_log = render_device.format_render_log({
        "actual": "cpu", "requested": "gpu", "name": "llvmpipe", "backend": "OPENGL",
        "compositor": "CPU", "engine": "BLENDER_EEVEE",
        "reason": "silent GPU fallback: Blender used software renderer llvmpipe / OPENGL",
    })
    assert sw_log.startswith("Render device: CPU [") and "silent GPU fallback" in sw_log
    gpu_log = render_device.format_render_log({
        "actual": "gpu", "requested": "gpu", "name": "AMD Radeon RX 7800 XT", "backend": "VULKAN",
        "compositor": "GPU", "engine": "BLENDER_EEVEE", "reason": "",
    })
    assert gpu_log.startswith("Render device: GPU [AMD Radeon RX 7800 XT / VULKAN]")

    # 3. Configure selection logic against isolated temp settings.json
    orig_settings = settings.SETTINGS
    orig_env = {k: os.environ.get(k) for k in ("TSE_TEST_GPU_PROBE", "TSE_TEST_GPU_RENDER", "TSE_RENDER_DEVICE")}
    try:
        with tempfile.TemporaryDirectory() as td:
            settings.SETTINGS = os.path.join(td, "settings.json")
            os.environ.pop("TSE_RENDER_DEVICE", None)

            # 3a. Preserve existing explicit CPU override even if GPU exists
            json.dump({"render_device": "cpu", "music": "keep_me.mp3"}, open(settings.SETTINGS, "w"))
            r_keep = render_device.configure_render_device(write_settings=True)
            assert r_keep["device"] == "cpu" and r_keep["preserved"] is True
            saved = json.load(open(settings.SETTINGS))
            assert saved["render_device"] == "cpu" and saved["music"] == "keep_me.mp3"

            # 3b. No usable GPU -> CPU fallback with explanation
            json.dump({"render_device": "auto"}, open(settings.SETTINGS, "w"))
            os.environ["TSE_TEST_GPU_PROBE"] = "none"
            r_none = render_device.configure_render_device(write_settings=True)
            assert r_none["device"] == "cpu" and "software/CPU" in r_none["reason"]
            assert json.load(open(settings.SETTINGS))["render_device"] == "cpu"
            os.environ.pop("TSE_TEST_GPU_PROBE", None)

            # 3c. Tiny GPU test render fails -> CPU fallback
            json.dump({"render_device": "auto"}, open(settings.SETTINGS, "w"))
            os.environ["TSE_TEST_GPU_RENDER"] = "fail"
            r_fail = render_device.configure_render_device(write_settings=True)
            assert r_fail["device"] == "cpu" and "failed" in r_fail["reason"].lower()
            assert json.load(open(settings.SETTINGS))["render_device"] == "cpu"

            # 3d. Tiny GPU test render silently falls back to software -> CPU fallback
            json.dump({"render_device": "auto"}, open(settings.SETTINGS, "w"))
            os.environ["TSE_TEST_GPU_RENDER"] = "software"
            r_sw = render_device.configure_render_device(write_settings=True)
            assert r_sw["device"] == "cpu" and "software" in r_sw["reason"].lower()
            os.environ.pop("TSE_TEST_GPU_RENDER", None)

            # 3e. Explicit CLI override to CPU
            r_ov = render_device.configure_render_device(override="cpu", write_settings=True)
            assert r_ov["device"] == "cpu" and json.load(open(settings.SETTINGS))["render_device"] == "cpu"
    finally:
        settings.SETTINGS = orig_settings
        for k, v in orig_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    print("  [PASS] test_render_device_selection_and_logging")


if __name__ == "__main__":
    print("Running Town Story Engine regression tests...")
    test_validation_catches_unsupported_and_malformed()
    test_continuity_knock_setdown_pickup_and_determinism()
    test_legacy_demo_compatibility()
    test_render_device_selection_and_logging()
    print("ALL REGRESSION TESTS PASSED!")
