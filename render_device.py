"""Tiny EEVEE render check using the project's Blender executable and background mode (-b).

Keeps EEVEE (BLENDER_EEVEE / BLENDER_EEVEE_NEXT), never switches to Cycles, never modifies
Blender's global preferences, and never installs drivers.

CLI:
    python render_device.py --eevee-check [--blender PATH] [--json]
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

_EEVEE_TEST_EXPR = r"""
import json, os, sys, bpy
out_png = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in engines else ('BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in engines else '')
res = {'ok': False, 'engine': engine, 'renderer': '', 'backend': '', 'error': ''}
if not engine:
    res['error'] = 'BLENDER_EEVEE render engine is not available in this Blender build'
else:
    try:
        sc.render.engine = engine
        sc.render.resolution_x = 32
        sc.render.resolution_y = 32
        sc.render.resolution_percentage = 100
        if hasattr(sc.eevee, 'taa_render_samples'):
            sc.eevee.taa_render_samples = 1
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
        try:
            import gpu
            res['renderer'] = str(gpu.platform.renderer_get() or '')
            res['backend'] = str(gpu.platform.backend_type_get() or '')
        except Exception:
            pass
        res['ok'] = os.path.isfile(out_png) and os.path.getsize(out_png) > 0
        if not res['ok']:
            res['error'] = 'Blender finished without writing the EEVEE test frame'
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
print('TSE_EEVEE_CHECK ' + json.dumps(res))
"""


def parse_tagged_json(stdout, tag):
    prefix = tag + " "
    for line in reversed((stdout or "").splitlines()):
        s = line.strip()
        if s.startswith(prefix):
            try:
                return json.loads(s[len(prefix):])
            except Exception:
                return None
    return None


def backend_cli_flags(backend=""):
    b = (backend or "").strip().lower()
    return ["--gpu-backend", b] if b in ("vulkan", "opengl") else []


def _extract_blender_error(stdout, stderr, returncode):
    lines = []
    for text in (stderr or "", stdout or ""):
        for raw in text.splitlines():
            s = raw.strip()
            if not s or s.startswith("TSE_EEVEE_CHECK ") or s in ("Blender quit",):
                continue
            lines.append(s)
    if lines:
        return "\n".join(lines[-8:])
    return "Blender exited with code %d" % returncode


def eevee_render_check(blender_exe=None, backend=None, timeout=120):
    """Render one tiny 32x32 EEVEE frame using the project's Blender executable in -b mode."""
    if blender_exe is None:
        import settings
        blender_exe = settings.blender_exe(required=False)
    if backend is None:
        import settings
        backend = settings.load().get("render_backend", "")
    if not blender_exe:
        return {
            "ok": False, "engine": "BLENDER_EEVEE", "renderer": "", "backend": "",
            "error": "Blender executable was not found.",
            "summary": "EEVEE render check failed (rendering is blocked)",
        }

    with tempfile.TemporaryDirectory(prefix="tse_eevee_check_") as td:
        out_png = os.path.join(td, "test.png")
        cmd = [blender_exe, "-b"] + backend_cli_flags(backend) + ["--python-expr", _EEVEE_TEST_EXPR, "--", out_png]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except Exception as e:
            return {
                "ok": False, "engine": "BLENDER_EEVEE", "renderer": "", "backend": "",
                "error": str(e),
                "summary": "EEVEE render check failed (rendering is blocked)",
            }

        info = parse_tagged_json(r.stdout, "TSE_EEVEE_CHECK")
        if r.returncode == 0 and info and info.get("ok"):
            return {
                "ok": True,
                "engine": info.get("engine") or "BLENDER_EEVEE",
                "renderer": info.get("renderer") or "",
                "backend": info.get("backend") or "",
                "error": "",
                "summary": "EEVEE render check passed",
            }

        err = (info.get("error") if info and info.get("error") else "") or _extract_blender_error(
            r.stdout, r.stderr, r.returncode
        )
        return {
            "ok": False,
            "engine": (info.get("engine") if info else "") or "BLENDER_EEVEE",
            "renderer": (info.get("renderer") if info else "") or "",
            "backend": (info.get("backend") if info else "") or "",
            "error": err,
            "summary": "EEVEE render check failed (rendering is blocked)",
        }


def format_render_log(info):
    name = info.get("name") or "unknown"
    backend = info.get("backend") or "unknown"
    engine = info.get("engine") or "BLENDER_EEVEE"
    return "EEVEE renderer: %s / %s (engine=%s)" % (name, backend, engine)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eevee-check", action="store_true", help="Render one tiny EEVEE test frame in background mode")
    ap.add_argument("--blender", default=None, help="Path to blender executable")
    ap.add_argument("--json", action="store_true", dest="as_json")
    a = ap.parse_args()

    res = eevee_render_check(blender_exe=a.blender)
    if a.as_json:
        print(json.dumps(res))
    else:
        print(res["summary"])
        if not res["ok"] and res["error"]:
            print(res["error"])
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
