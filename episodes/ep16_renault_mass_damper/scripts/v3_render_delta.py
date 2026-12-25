"""
Render only the v3 delta 3D shots where v3 duration exceeds v2 frame counts:
  - v3_renders/shot03_wireframe_cutaway (114 frames, up from v2 108f)
  - v3_renders/shot10_verdict_outro     (120 frames, up from v2 68f)

(shot01_hook_r26 [85f <= 101f], shot05a_graph [45f <= 50f], shot05b_faceoff [44f <= 48f],
 and late shot03 frames for shot04 punch-cut are reused verbatim from v2_renders/.)
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import bpy

SCRIPTS_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep16_renault_mass_damper\scripts")
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from v2_render_scenes import KIT_BLEND, ensure_rig, set_col, setup_shot_frame  # noqa: E402

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep16_renault_mass_damper")
V3_RENDERS = EP_DIR / "v3_renders"
SCHEDULE = json.loads((EP_DIR / "v3_audio" / "shot_schedule.json").read_text(encoding="utf-8"))


def main() -> None:
    shots = {s["shot_id"]: s for s in SCHEDULE["shots"]}
    shot_defs = [
        ("shot03_wireframe_cutaway", shots[3]["duration_frames"]),  # 114f
        ("shot10_verdict_outro", shots[10]["duration_frames"]),     # 120f
    ]

    bpy.ops.wm.open_mainfile(filepath=str(KIT_BLEND))
    scene = bpy.context.scene

    cprefs = bpy.context.preferences.addons["cycles"].preferences
    cprefs.compute_device_type = "OPTIX"
    cprefs.get_devices()
    for d in cprefs.devices:
        d.use = (d.type == "OPTIX")
    scene.cycles.device = "GPU"
    scene.cycles.denoiser = "OPTIX"
    scene.cycles.samples = 24
    scene.render.use_persistent_data = True
    scene.render.use_motion_blur = False

    set_col("Car_R26", True)
    set_col("Car_F2006", True)
    bpy.context.view_layer.update()
    r26_rig = ensure_rig("Car_R26", "R26_Rig")
    f2_rig = ensure_rig("Car_F2006", "F2006_Rig")
    md_root = bpy.data.objects.get("MD_Root")
    md_base_z = md_root.location.z if md_root else 0.273

    V3_RENDERS.mkdir(parents=True, exist_ok=True)
    for sname, n_f in shot_defs:
        out_dir = V3_RENDERS / sname
        out_dir.mkdir(parents=True, exist_ok=True)
        t_shot0 = time.time()
        for f_i in range(n_f):
            out_f = out_dir / f"f_{f_i + 1:04d}.png"
            if out_f.exists() and out_f.stat().st_size > 10000:
                continue
            setup_shot_frame(sname, f_i, n_f, r26_rig, f2_rig, md_base_z)
            scene.render.filepath = str(out_f)
            bpy.ops.render.render(write_still=True)
        print(f"Rendered {sname} ({n_f}f) in {time.time() - t_shot0:.1f}s")


if __name__ == "__main__":
    main()
