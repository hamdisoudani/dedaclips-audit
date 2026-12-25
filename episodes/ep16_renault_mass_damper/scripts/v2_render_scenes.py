"""
Render Ep 16 v2 3D Shots (True @t4ctix Unified Crimson 3D Edition) via Blender 5.3 OptiX.
- Loads assets/3d/ep16/ep16_v2_kit.blend and reads exact frame counts from
  v2_audio/shot_schedule.json.
- Shots:
    - shot01_hook_r26 (101f): Obsidian 2006 R26 dramatic slam + orbit
    - shot03_wireframe_cutaway (108f): White CAD wireframe nosecone sweep + counter-bouncing
      9 kg tungsten mass damper + stretching helical springs + external white airflow
    - shot05a_graph (50f): 2006 Points Gap 3D curve (+25 -> Aug 22 Ban -> 0 TIED)
    - shot05b_faceoff (48f): Obsidian R26 vs Dark-Crimson F2006 nose-to-nose slide
    - shot10_verdict_outro (68f): R26 + F2006 hero duel with white CAD nosecone wireframe pulse
- Modes:
    --mode preview : renders 1 mid-frame of each shot + composites onto #EE0D18 into
                     v2_qa/ep16_v2_3d_preview_grid.png for visual QA gate
    --mode render  : renders all RGBA PNG frames into v2_renders/<shot_name>/f_%04d.png
    --mode thumb   : renders high-res 96-sample transparent R26 + wireframe hero for thumbnail
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import time
from pathlib import Path

import bpy
from mathutils import Euler, Vector

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep16_renault_mass_damper")
KIT_BLEND = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep16\ep16_v2_kit.blend")
SCHEDULE_JSON = EP_DIR / "v2_audio" / "shot_schedule.json"
V2_RENDERS = EP_DIR / "v2_renders"
V2_QA = EP_DIR / "v2_qa"


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    mode = "preview"
    only = None
    i = 0
    while i < len(argv):
        if argv[i] == "--mode" and i + 1 < len(argv):
            mode = argv[i + 1]
            i += 2
        elif argv[i] == "--shot" and i + 1 < len(argv):
            only = argv[i + 1]
            i += 2
        else:
            i += 1
    return mode, only


def set_col(name: str, show: bool):
    col = bpy.data.collections.get(name)
    if col:
        col.hide_render = not show
        col.hide_viewport = not show


def ensure_rig(col_name: str, rig_name: str) -> bpy.types.Object:
    rig = bpy.data.objects.get(rig_name)
    if rig:
        return rig
    col = bpy.data.collections[col_name]
    col.hide_viewport = False
    col.hide_render = False
    bpy.context.view_layer.update()
    roots = [o for o in col.objects if o.parent is None]
    rig = bpy.data.objects.new(rig_name, None)
    rig.location = (0.0, 0.0, 0.0)
    rig.rotation_mode = "XYZ"
    rig.rotation_euler = (0.0, 0.0, 0.0)
    col.objects.link(rig)
    for r in roots:
        # Parent cleanly to identity rig without touching Sketchfab_model local transform!
        r.parent = rig
    bpy.context.view_layer.update()
    return rig


def reset_rigs(r26_rig, f2_rig):
    for rig in (r26_rig, f2_rig):
        rig.location = (0.0, 0.0, 0.0)
        rig.rotation_euler = (0.0, 0.0, 0.0)
    md_root = bpy.data.objects.get("MD_Root")
    if md_root:
        # Keep stored kit base center
        pass
    slug = bpy.data.objects.get("MD_Tungsten_9kg")
    if slug:
        slug.location.z = 0.0
    sp_bot = bpy.data.objects.get("MD_Spring_Bot")
    sp_top = bpy.data.objects.get("MD_Spring_Top")
    if sp_bot:
        sp_bot.scale.z = 0.048
    if sp_top:
        sp_top.scale.z = -0.048
    set_sweep_y(10.0)
    set_flow_phase(0.0)


def set_sweep_y(val: float):
    mat = bpy.data.materials.get("Mat_R26_WireframeSweep")
    if mat and mat.use_nodes:
        n = mat.node_tree.nodes.get("Sweep_Y")
        if n:
            n.outputs[0].default_value = val


def set_flow_phase(val: float):
    mat = bpy.data.materials.get("Mat_Airflow_Pulse")
    if mat and mat.use_nodes:
        n = mat.node_tree.nodes.get("Flow_Phase")
        if n:
            n.outputs[0].default_value = val


def point_camera(loc, target, lens=40.0):
    cam = bpy.context.scene.camera
    cam.data.lens = lens
    cam.location = Vector(loc)
    direction = Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def ease_out(u: float) -> float:
    return 1.0 - (1.0 - u) ** 3


def ease_in_out(u: float) -> float:
    return u * u * (3.0 - 2.0 * u)


def setup_shot_frame(shot_name: str, frame_idx: int, total_f: int, r26_rig, f2_rig, md_base_z: float):
    """Configure exact deterministic frame state (supports both single preview & sequential render)."""
    u = frame_idx / max(1, total_f - 1)
    md_root = bpy.data.objects.get("MD_Root")
    slug = bpy.data.objects.get("MD_Tungsten_9kg")
    sp_bot = bpy.data.objects.get("MD_Spring_Bot")
    sp_top = bpy.data.objects.get("MD_Spring_Top")

    reset_rigs(r26_rig, f2_rig)
    if md_root:
        md_root.location.z = md_base_z

    if shot_name == "shot01_hook_r26":
        set_col("Car_R26", True)
        set_col("Car_F2006", False)
        set_col("MassDamper_Assembly", False)
        set_col("PointsGraph_3D", False)
        set_sweep_y(10.0)
        # Dramatic slam forward into stance on f=0..18, then smooth power orbit
        slam = ease_out(min(1.0, u / 0.22))
        r26_rig.location = Vector((0.0, -1.35 * (1.0 - slam), 0.0))
        cam_loc = (
            3.35 - 1.35 * ease_in_out(u),
            4.55 - 0.55 * ease_in_out(u),
            1.15 - 0.12 * ease_in_out(u),
        )
        point_camera(cam_loc, (0.0, 0.25, 0.55), lens=37.0)

    elif shot_name == "shot03_wireframe_cutaway":
        set_col("Car_R26", True)
        set_col("Car_F2006", False)
        set_col("MassDamper_Assembly", True)
        set_col("PointsGraph_3D", False)
        # White CAD wireframe sweeps backwards from nose tip Y=2.45 -> 0.85 over first 40% of shot
        sw_prog = ease_in_out(min(1.0, u / 0.38))
        set_sweep_y(2.45 - 1.60 * sw_prog)

        # Counter-phase kerb oscillation (~2.6 cycles over 4.5s)
        phase = u * 2.6 * 2.0 * math.pi
        car_dz = 0.012 * math.sin(phase)
        slug_dz = -0.028 * math.sin(phase)  # counter-bounce opposite the kerb!
        r26_rig.location.z = max(0.0, car_dz)
        if md_root:
            md_root.location.z = md_base_z + max(0.0, car_dz)
        if slug:
            slug.location.z = slug_dz
        if sp_bot:
            sp_bot.scale.z = 0.048 + slug_dz
        if sp_top:
            sp_top.scale.z = -(0.048 - slug_dz)
        set_flow_phase(u * 4.2)

        # Camera pulls nicely back so whole wireframe nose + airflow + kerb sit cleanly in lower 60%
        cam_loc = (
            1.58 - 0.36 * ease_in_out(u),
            3.72 - 0.32 * ease_in_out(u),
            1.08 - 0.10 * ease_in_out(u),
        )
        point_camera(cam_loc, (0.0, 1.25, 0.52), lens=35.0)

    elif shot_name == "shot05a_graph":
        set_col("Car_R26", False)
        set_col("Car_F2006", False)
        set_col("MassDamper_Assembly", False)
        set_col("PointsGraph_3D", True)
        cx = -0.85 + 2.05 * ease_in_out(u)
        point_camera((cx, -4.65 + 0.35 * u, 1.48 - 0.25 * u), (cx * 0.9, 0.0, 0.98), lens=36.0)

    elif shot_name == "shot05b_faceoff":
        set_col("Car_R26", True)
        set_col("Car_F2006", True)
        set_col("MassDamper_Assembly", False)
        set_col("PointsGraph_3D", False)
        set_sweep_y(10.0)
        # R26 obsidian (left-front) vs Ferrari dark-crimson (right-front) sliding close without touching wings
        slide = ease_out(min(1.0, u / 0.55))
        r26_rig.location = Vector((-1.28 + 0.16 * slide, 0.25, 0.0))
        r26_rig.rotation_euler = Euler((0.0, 0.0, math.radians(-16.0)), "XYZ")
        f2_rig.location = Vector((1.28 - 0.16 * slide, -0.15, 0.0))
        f2_rig.rotation_euler = Euler((0.0, 0.0, math.radians(16.0)), "XYZ")
        cam_loc = (0.0, 5.85 - 0.65 * ease_in_out(u), 1.75 - 0.18 * ease_in_out(u))
        point_camera(cam_loc, (0.0, 0.25, 0.62), lens=33.0)

    elif shot_name == "shot10_verdict_outro":
        set_col("Car_R26", True)
        set_col("Car_F2006", True)
        set_col("MassDamper_Assembly", True)
        set_col("PointsGraph_3D", False)
        # R26 dominant foreground-left angled toward camera, F2006 cleanly separated behind right
        r26_rig.location = Vector((-0.78, 0.55, 0.0))
        r26_rig.rotation_euler = Euler((0.0, 0.0, math.radians(-24.0)), "XYZ")
        f2_rig.location = Vector((1.15, -1.10, 0.0))
        f2_rig.rotation_euler = Euler((0.0, 0.0, math.radians(14.0)), "XYZ")
        # Quick CAD wireframe pulse across R26 nosecone around middle of outro
        if u < 0.72:
            pulse = math.sin((u / 0.72) * math.pi)
            set_sweep_y(2.50 - 1.35 * pulse)
        else:
            set_sweep_y(10.0)
        set_flow_phase(u * 2.5)
        cam_loc = (
            0.55 - 0.85 * ease_in_out(u),
            5.05 - 0.55 * ease_in_out(u),
            1.50 - 0.16 * ease_in_out(u),
        )
        point_camera(cam_loc, (0.0, 0.15, 0.60), lens=35.0)

    bpy.context.view_layer.update()


def main():
    mode, only_shot = parse_args()
    schedule = json.loads(SCHEDULE_JSON.read_text(encoding="utf-8"))
    shots = {s["shot_id"]: s for s in schedule["shots"]}

    bpy.ops.wm.open_mainfile(filepath=str(KIT_BLEND))
    scene = bpy.context.scene

    # Ensure GPU OptiX only
    cprefs = bpy.context.preferences.addons["cycles"].preferences
    cprefs.compute_device_type = "OPTIX"
    cprefs.get_devices()
    for d in cprefs.devices:
        d.use = (d.type == "OPTIX")
    scene.cycles.device = "GPU"
    scene.cycles.denoiser = "OPTIX"
    scene.render.use_persistent_data = True
    # Disable motion blur on per-frame scripted transforms (no fcurves needed!) for ultra-crisp wireframe & 1.3s/f speed
    scene.render.use_motion_blur = False

    # Ensure both collections are visible in viewport before parenting rigs
    set_col("Car_R26", True)
    set_col("Car_F2006", True)
    bpy.context.view_layer.update()
    r26_rig = ensure_rig("Car_R26", "R26_Rig")
    f2_rig = ensure_rig("Car_F2006", "F2006_Rig")
    md_root = bpy.data.objects.get("MD_Root")
    md_base_z = md_root.location.z if md_root else 0.273

    s5_total = shots[5]["duration_frames"]
    s5a_len = 50
    s5b_len = s5_total - s5a_len

    shot_defs = [
        ("shot01_hook_r26", shots[1]["duration_frames"], "BROKE F1"),
        ("shot03_wireframe_cutaway", shots[3]["duration_frames"], "9 KG WEIGHT"),
        ("shot05a_graph", s5a_len, "-25 PTS"),
        ("shot05b_faceoff", s5b_len, "TIED"),
        ("shot10_verdict_outro", shots[10]["duration_frames"], "LEGAL OR RIGGED?"),
    ]
    if only_shot:
        shot_defs = [s for s in shot_defs if s[0] == only_shot]

    V2_QA.mkdir(parents=True, exist_ok=True)
    V2_RENDERS.mkdir(parents=True, exist_ok=True)

    if mode == "preview":
        scene.cycles.samples = 24
        prev_paths = []
        for sname, n_f, headline in shot_defs:
            mid = n_f // 2
            setup_shot_frame(sname, mid, n_f, r26_rig, f2_rig, md_base_z)
            out_p = V2_QA / f"_prev_{sname}.png"
            scene.render.filepath = str(out_p)
            t0 = time.time()
            bpy.ops.render.render(write_still=True)
            print(f"Preview {sname} f={mid}: {time.time() - t0:.2f}s")
            prev_paths.append((out_p, sname, headline))
        print("PREVIEW_RENDERS_DONE")

    elif mode == "render":
        scene.cycles.samples = 24
        for sname, n_f, _ in shot_defs:
            out_dir = V2_RENDERS / sname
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

    elif mode == "thumb":
        scene.cycles.samples = 64
        scene.cycles.adaptive_threshold = 0.02
        # Hero thumbnail shot: obsidian R26 nosecone swept half-wireframe exposing gold 9kg damper
        set_col("Car_R26", True)
        set_col("Car_F2006", False)
        set_col("MassDamper_Assembly", True)
        set_col("PointsGraph_3D", False)
        reset_rigs(r26_rig, f2_rig)
        if md_root:
            md_root.location.z = md_base_z
        set_sweep_y(1.12)
        set_flow_phase(0.35)
        point_camera((1.35, 3.45, 0.96), (0.0, 1.25, 0.44), lens=36.0)
        bpy.context.view_layer.update()
        out_t = EP_DIR / "v2_renders" / "thumb_r26_wireframe.png"
        out_t.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(out_t)
        bpy.ops.render.render(write_still=True)
        print(f"Saved thumbnail 3D pass: {out_t}")


if __name__ == "__main__":
    main()
