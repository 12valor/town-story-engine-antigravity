"""Automatic Blender GPU detection, tiny test render, and render-device selection.

Uses the project's actual Blender executable (settings.blender_exe()) and render engine
(BLENDER_EEVEE / BLENDER_EEVEE_NEXT) with --factory-startup so global Blender preferences
are never modified. Never assumes NVIDIA and never uses PyTorch or Windows WMI as proof.

CLI:
    python render_device.py --check [--json]                    read-only probe (no render, no writes)
    python render_device.py --configure [--device auto|gpu|cpu] [--json]
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

VALID_DEVICES = ("auto", "gpu", "cpu")
SOFTWARE_TOKENS = (
    "llvmpipe",
    "softpipe",
    "lavapipe",
    "swiftshader",
    "microsoft basic render",
    "gdi generic",
    "mesa offscreen",
    "software rasterizer",
    "warp",
)

_PROBE_EXPR = r"""
import json, bpy, gpu
engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in engines else ('BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in engines else '')
res = {'engine': engine, 'ok': False, 'backend': '', 'device_type': '', 'vendor': '', 'renderer': '', 'compositor_gpu': False, 'error': ''}
if not engine:
    res['error'] = 'BLENDER_EEVEE render engine is not available in this Blender build'
else:
    try:
        if hasattr(gpu, 'init'):
            gpu.init()
        res['backend'] = str(gpu.platform.backend_type_get() or '')
        res['device_type'] = str(gpu.platform.device_type_get() or '')
        res['vendor'] = str(gpu.platform.vendor_get() or '')
        res['renderer'] = str(gpu.platform.renderer_get() or '')
        prop = bpy.context.scene.render.bl_rna.properties.get('compositor_device')
        res['compositor_gpu'] = bool(prop and 'GPU' in [e.identifier for e in prop.enum_items])
        res['ok'] = True
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
print('TSE_GPU_PROBE ' + json.dumps(res))
"""

_TEST_RENDER_EXPR = r"""
import json, os, sys, bpy, gpu
out_png = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in engines else ('BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in engines else '')
res = {'engine': engine, 'ok': False, 'backend': '', 'device_type': '', 'vendor': '', 'renderer': '', 'compositor': 'CPU', 'error': ''}
if not engine:
    res['error'] = 'BLENDER_EEVEE render engine is not available'
else:
    try:
        sc.render.engine = engine
        sc.render.resolution_x = 32
        sc.render.resolution_y = 32
        sc.render.resolution_percentage = 100
        if hasattr(sc.eevee, 'taa_render_samples'):
            sc.eevee.taa_render_samples = 1
        if hasattr(sc.render, 'compositor_device'):
            try:
                sc.render.compositor_device = 'GPU'
            except Exception:
                pass
        cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
        sc.collection.objects.link(cam)
        sc.camera = cam
        cam.location = (0.0, -3.5, 1.0)
        bpy.ops.mesh.primitive_cube_add(location=(0.0, 0.0, 0.0))
        ld = bpy.data.lights.new('l', 'SUN')
        sc.collection.objects.link(bpy.data.objects.new('l', ld))
        sc.render.image_settings.file_format = 'PNG'
        sc.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        res['backend'] = str(gpu.platform.backend_type_get() or '')
        res['device_type'] = str(gpu.platform.device_type_get() or '')
        res['vendor'] = str(gpu.platform.vendor_get() or '')
        res['renderer'] = str(gpu.platform.renderer_get() or '')
        res['compositor'] = str(getattr(sc.render, 'compositor_device', 'CPU'))
        res['ok'] = os.path.isfile(out_png) and os.path.getsize(out_png) > 0
        if not res['ok']:
            res['error'] = 'tiny test render did not write an image'
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
print('TSE_GPU_TEST ' + json.dumps(res))
"""


def is_software_renderer(device_type, renderer, vendor=""):
    """True when Blender is running on a software/CPU rasterizer instead of a hardware GPU."""
    dt = (device_type or "").strip().upper()
    if dt == "SOFTWARE":
        return True
    low = ("%s %s" % (renderer or "", vendor or "")).lower()
    if any(tok in low for tok in SOFTWARE_TOKENS):
        return True
    if not (renderer or "").strip() and dt in ("", "UNKNOWN"):
        return True
    return False


def _parse_tagged_json(stdout, tag):
    prefix = tag + " "
    for line in reversed((stdout or "").splitlines()):
        s = line.strip()
        if s.startswith(prefix):
            try:
                return json.loads(s[len(prefix):])
            except Exception:
                return None
    return None


def _backend_flag(backend):
    b = (backend or "").strip().lower()
    if b in ("vulkan", "opengl"):
        return ["--gpu-backend", b]
    return []


def blender_cli_flags(device, backend=""):
    """Per-run Blender CLI flags for the selected device (never writes global user preferences)."""
    if (device or "").strip().lower() == "gpu":
        return _backend_flag(backend)
    return []


def configured_device(cfg=None, cli_device=None):
    """Resolve requested device: CLI --device > TSE_RENDER_DEVICE env > settings.json > 'auto'."""
    for raw in (cli_device, os.environ.get("TSE_RENDER_DEVICE")):
        v = (raw or "").strip().lower()
        if v in VALID_DEVICES:
            return v
    if cfg is None:
        import settings
        cfg = settings.load()
    v = str(cfg.get("render_device") or "auto").strip().lower()
    return v if v in VALID_DEVICES else "auto"


def _saved_explicit_device():
    """Return ('cpu'|'gpu'|'auto', raw_dict) from project settings.json if it exists."""
    import settings
    if not os.path.exists(settings.SETTINGS):
        return None, {}
    try:
        raw = json.load(open(settings.SETTINGS, encoding="utf-8-sig"))
    except Exception:
        return None, {}
    v = str(raw.get("render_device") or "").strip().lower()
    return (v if v in VALID_DEVICES else None), raw


def _save_settings(updates):
    """Merge updates into project-local settings.json without overwriting unrelated user keys."""
    import settings
    if os.path.exists(settings.SETTINGS):
        data = json.load(open(settings.SETTINGS, encoding="utf-8-sig"))
    else:
        data = json.loads(json.dumps(settings.DEFAULTS))
    data.update(updates)
    with open(settings.SETTINGS, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def _run_probe_once(blender_exe, backend_arg=None, timeout=60):
    cmd = [blender_exe, "-b", "--factory-startup"] + _backend_flag(backend_arg) + ["--python-expr", _PROBE_EXPR]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except Exception as e:
        return {"ok": False, "error": str(e)}
    info = _parse_tagged_json(r.stdout, "TSE_GPU_PROBE")
    if info is None:
        err = (r.stderr or r.stdout or "Blender probe returned no output").strip().splitlines()
        return {"ok": False, "error": err[-1] if err else "Blender probe failed (exit %d)" % r.returncode}
    return info


def probe_gpu(blender_exe=None):
    """Read-only check of what GPU/backend the project's Blender + EEVEE can use.

    Runs no render, installs nothing, and writes no files.
    """
    if not blender_exe:
        import settings
        blender_exe = settings.blender_exe(required=False)
    if not blender_exe:
        return {
            "supported": False, "engine": "BLENDER_EEVEE", "gpu_name": "", "backend": "",
            "device_type": "", "vendor": "", "compositor_gpu": False, "backend_arg": "",
            "reason": "Blender is not installed yet",
        }

    # Allow deterministic automated testing of fallback paths without mocking subprocess globally
    sim = (os.environ.get("TSE_TEST_GPU_PROBE") or "").strip().lower()
    if sim == "none":
        return {
            "supported": False, "engine": "BLENDER_EEVEE", "gpu_name": "llvmpipe (LLVM 17.0, 256 bits)",
            "backend": "OPENGL", "device_type": "SOFTWARE", "vendor": "Mesa", "compositor_gpu": False,
            "backend_arg": "", "reason": "Blender detected only a software/CPU renderer (llvmpipe / OPENGL)",
        }

    tried = []
    first = _run_probe_once(blender_exe, None)
    tried.append((None, first))

    # If Blender's default backend failed or fell back to software, try alternate EEVEE graphics backends on Windows/Linux
    def _is_hw(info):
        return bool(info.get("ok")) and not is_software_renderer(
            info.get("device_type"), info.get("renderer"), info.get("vendor")
        )

    best_arg, best = None, first
    if not _is_hw(first) and sys.platform != "darwin":
        default_b = (first.get("backend") or "").strip().lower()
        alts = ["opengl", "vulkan"] if default_b != "opengl" else ["vulkan", "opengl"]
        for alt in alts:
            if alt == default_b:
                continue
            cand = _run_probe_once(blender_exe, alt)
            tried.append((alt, cand))
            if _is_hw(cand):
                best_arg, best = alt, cand
                break

    if _is_hw(best):
        return {
            "supported": True,
            "engine": best.get("engine") or "BLENDER_EEVEE",
            "gpu_name": best.get("renderer") or best.get("vendor") or "GPU",
            "backend": best.get("backend") or "",
            "device_type": best.get("device_type") or "",
            "vendor": best.get("vendor") or "",
            "compositor_gpu": bool(best.get("compositor_gpu")),
            "backend_arg": best_arg or "",
            "reason": "",
        }

    # Build a plain explanation for why no usable hardware GPU was found
    if best.get("ok"):
        rname = best.get("renderer") or "software rasterizer"
        bname = best.get("backend") or "unknown backend"
        reason = "Blender detected only a software/CPU renderer (%s / %s)" % (rname, bname)
    else:
        reason = "Blender could not initialize a GPU backend (%s)" % (best.get("error") or "unknown error")

    return {
        "supported": False,
        "engine": best.get("engine") or "BLENDER_EEVEE",
        "gpu_name": best.get("renderer") or "",
        "backend": best.get("backend") or "",
        "device_type": best.get("device_type") or "",
        "vendor": best.get("vendor") or "",
        "compositor_gpu": False,
        "backend_arg": "",
        "reason": reason,
    }


def _run_test_render_once(blender_exe, backend_arg=None, timeout=120):
    with tempfile.TemporaryDirectory(prefix="tse_gpu_test_") as td:
        out_png = os.path.join(td, "test.png")
        cmd = (
            [blender_exe, "-b", "--factory-startup"]
            + _backend_flag(backend_arg)
            + ["--python-expr", _TEST_RENDER_EXPR, "--", out_png]
        )
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except Exception as e:
            return {"ok": False, "error": str(e)}
        info = _parse_tagged_json(r.stdout, "TSE_GPU_TEST")
        if info is None:
            err = (r.stderr or r.stdout or "Blender test render produced no output").strip().splitlines()
            return {"ok": False, "error": err[-1] if err else "exit %d" % r.returncode}
        if r.returncode != 0:
            info["ok"] = False
            info["error"] = info.get("error") or ("Blender exited with code %d" % r.returncode)
        return info


def test_gpu_render(blender_exe=None, backend=None):
    """Run a tiny 32x32 1-frame EEVEE test render and confirm Blender actually used the hardware GPU."""
    if not blender_exe:
        import settings
        blender_exe = settings.blender_exe(required=False)
    if not blender_exe:
        return {"ok": False, "gpu_name": "", "backend": "", "engine": "BLENDER_EEVEE", "compositor": "CPU",
                "reason": "Blender executable not found"}

    sim = (os.environ.get("TSE_TEST_GPU_RENDER") or "").strip().lower()
    if sim == "fail":
        return {"ok": False, "gpu_name": "", "backend": backend or "", "engine": "BLENDER_EEVEE", "compositor": "CPU",
                "reason": "GPU test render failed (simulated failure)"}
    if sim == "software":
        return {"ok": False, "gpu_name": "llvmpipe", "backend": "OPENGL", "engine": "BLENDER_EEVEE", "compositor": "CPU",
                "reason": "Blender silently fell back to software renderer (llvmpipe / OPENGL)"}

    candidates = [backend or ""]
    if sys.platform != "darwin":
        b_low = (backend or "").strip().lower()
        alt = "opengl" if b_low == "vulkan" else ("vulkan" if b_low == "opengl" else "opengl")
        if alt not in [c.lower() for c in candidates]:
            candidates.append(alt)

    last_reason = "GPU test render failed"
    for cand in candidates:
        res = _run_test_render_once(blender_exe, cand or None)
        if not res.get("ok"):
            last_reason = "GPU test render failed (%s)" % (res.get("error") or "unknown error")
            continue
        if is_software_renderer(res.get("device_type"), res.get("renderer"), res.get("vendor")):
            last_reason = "Blender fell back to software renderer (%s / %s)" % (
                res.get("renderer") or "software", res.get("backend") or "unknown"
            )
            continue
        return {
            "ok": True,
            "engine": res.get("engine") or "BLENDER_EEVEE",
            "gpu_name": res.get("renderer") or res.get("vendor") or "GPU",
            "backend": res.get("backend") or cand.upper(),
            "device_type": res.get("device_type") or "",
            "compositor": res.get("compositor") or "GPU",
            "reason": "",
        }

    return {
        "ok": False,
        "engine": "BLENDER_EEVEE",
        "gpu_name": "",
        "backend": "",
        "device_type": "",
        "compositor": "CPU",
        "reason": last_reason,
    }


def format_summary(device, gpu_name="", backend="", reason=""):
    """Format the canonical setup summary line."""
    if device == "gpu":
        label = "%s / %s" % (gpu_name or "GPU", backend) if backend else (gpu_name or "GPU")
        return "Render device: GPU [%s]" % label
    return "Render device: CPU [%s]" % (reason or "no usable GPU")


def configure_render_device(blender_exe=None, override=None, write_settings=True):
    """Explicit setup logic: preserve explicit user choices, otherwise test GPU and save verified default."""
    override_norm = (override or "").strip().lower()
    if override_norm and override_norm not in VALID_DEVICES:
        raise ValueError("Invalid render device %r (expected auto, gpu, or cpu)" % override)

    saved_dev, saved_raw = _saved_explicit_device()

    # 1. Explicit CLI override to CPU
    if override_norm == "cpu":
        if write_settings:
            _save_settings({"render_device": "cpu", "render_backend": "", "render_gpu": ""})
        reason = "selected by user override"
        return {
            "device": "cpu", "gpu_name": "", "backend": "", "engine": "BLENDER_EEVEE",
            "reason": reason, "preserved": False, "summary": format_summary("cpu", reason=reason),
        }

    # 2. Preserve an existing explicit CPU choice in settings.json (unless user asked for auto/gpu)
    if not override_norm and saved_dev == "cpu":
        reason = "preserved explicit choice in settings.json"
        return {
            "device": "cpu", "gpu_name": "", "backend": "", "engine": "BLENDER_EEVEE",
            "reason": reason, "preserved": True, "summary": format_summary("cpu", reason=reason),
        }

    # 3. Probe Blender using the project's actual executable and render engine
    probe = probe_gpu(blender_exe)
    if not probe["supported"]:
        reason = probe["reason"]
        # Preserve an explicit "gpu" setting only if user didn't want auto; otherwise store CPU fallback
        if write_settings and (override_norm == "auto" or saved_dev in (None, "auto")):
            _save_settings({"render_device": "cpu", "render_backend": "", "render_gpu": ""})
        return {
            "device": "cpu", "gpu_name": "", "backend": "", "engine": probe["engine"],
            "reason": reason, "preserved": False, "summary": format_summary("cpu", reason=reason),
        }

    # 4. Run tiny EEVEE test render and confirm Blender actually used the hardware GPU
    preferred_backend = saved_raw.get("render_backend") or probe["backend_arg"] or probe["backend"]
    test = test_gpu_render(blender_exe, backend=preferred_backend)
    if test["ok"]:
        if write_settings:
            _save_settings({
                "render_device": "gpu",
                "render_backend": test["backend"],
                "render_gpu": test["gpu_name"],
            })
        return {
            "device": "gpu",
            "gpu_name": test["gpu_name"],
            "backend": test["backend"],
            "engine": test["engine"],
            "reason": "",
            "preserved": (saved_dev == "gpu" and not override_norm),
            "summary": format_summary("gpu", test["gpu_name"], test["backend"]),
        }

    # 5. Tiny GPU test failed -> fall back to CPU cleanly
    reason = test["reason"]
    if write_settings and (override_norm == "auto" or saved_dev in (None, "auto")):
        _save_settings({"render_device": "cpu", "render_backend": "", "render_gpu": ""})
    return {
        "device": "cpu", "gpu_name": "", "backend": "", "engine": test["engine"],
        "reason": reason, "preserved": False, "summary": format_summary("cpu", reason=reason),
    }


def format_render_log(info):
    """Format a clear single-line device log from blender_render.py's RENDER_DEVICE JSON."""
    actual = info.get("actual", "cpu")
    requested = info.get("requested", "auto")
    name = info.get("name") or "unknown"
    backend = info.get("backend") or "unknown"
    comp = info.get("compositor") or "CPU"
    engine = info.get("engine") or "BLENDER_EEVEE"
    reason = info.get("reason") or ""

    if actual == "gpu":
        return "Render device: GPU [%s / %s] (engine=%s, compositor=%s)" % (name, backend, engine, comp)
    if requested == "cpu":
        detail = reason or ("CPU override; compositor=%s" % comp)
        return "Render device: CPU [%s] (engine=%s)" % (detail, engine)
    # Silent software fallback or no hardware GPU
    detail = reason or ("software renderer %s / %s" % (name, backend))
    return "Render device: CPU [%s] (engine=%s, compositor=%s)" % (detail, engine, comp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="Read-only Blender GPU probe (no render, no file writes)")
    ap.add_argument("--configure", action="store_true", help="Explicit setup: test GPU and save project-local default")
    ap.add_argument("--device", choices=VALID_DEVICES, default=None, help="Explicit device override for --configure")
    ap.add_argument("--blender", default=None, help="Path to blender executable")
    ap.add_argument("--json", action="store_true", dest="as_json")
    a = ap.parse_args()

    if a.configure:
        res = configure_render_device(blender_exe=a.blender, override=a.device, write_settings=True)
        if a.as_json:
            print(json.dumps(res))
        else:
            print(res["summary"])
        return

    # Default: read-only --check
    saved_dev, _ = _saved_explicit_device()
    probe = probe_gpu(blender_exe=a.blender)
    if saved_dev == "cpu":
        summary = format_summary("cpu", reason="configured in settings.json")
    elif probe["supported"]:
        summary = format_summary("gpu", probe["gpu_name"], probe["backend"])
    else:
        summary = format_summary("cpu", reason=probe["reason"])
    out = dict(probe, configured=saved_dev or "auto", summary=summary)
    if a.as_json:
        print(json.dumps(out))
    else:
        print(summary)


if __name__ == "__main__":
    main()
