"""
Render Episode 18 ("Why $40K Tesla Doors Got Banned") in Blender 5.3 Cycles OptiX.
Supports:
  --mode contact   -> Renders 9 key beat frames (1080x1920) for 3x3 visual QA gate!
  --mode full      -> Renders all shots at 1080x1920 @ 24fps using audio/shot_schedule.json!
  --mode thumb     -> Renders dedicated high-impact thumbnail frame!
  --beats 1,2,3    -> Optional subset for fast patching.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
import bpy
import mathutils

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep18_tesla_door_ban")
KIT_BLEND = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep18\ep18_asset_kit.blend")
SCHED_JSON = EP_DIR / "audio" / "shot_schedule.json"
RENDERS_DIR = EP_DIR / "renders"
QA_DIR = EP_DIR / "qa"


def set_cam(cam: bpy.types.Object, loc: tuple[float, float, float],
            target: tuple[float, float, float], lens: float = 36.0) -> None:
    cam.location = loc
    direction = mathutils.Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def lerp3(a, b, t: float):
    t = max(0.0, min(1.0, t))
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def set_mat_emission(mat_name: str, color, strength: float) -> None:
    m = bpy.data.materials.get(mat_name)
    if not m or not m.node_tree:
        return
    bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = color
        bsdf.inputs["Emission Strength"].default_value = strength


def set_xray_fac(fac: float) -> None:
    m = bpy.data.materials.get("Mat_Door_XRay")
    if not m or not m.node_tree:
        return
    mx = m.node_tree.nodes.get("XRayMix")
    if mx:
        mx.inputs["Fac"].default_value = max(0.0, min(1.0, fac))


def apply_beat_state(sid: int, u: float, cam: bpy.types.Object) -> None:
    """Apply deterministic scene state for shot_id (1..9) at normalized progress u in [0, 1]."""
    eu = ease_in_out(u)
    piv_lf = bpy.data.objects["Door_LF_Hinge"]
    piv_lr = bpy.data.objects["Door_LR_Hinge"]
    mat_piv = bpy.data.objects["Mat_LR_Pivot"]
    sticker = bpy.data.objects["Sticker_LR"]
    glass_drop = bpy.data.objects["Glass_Drop_LR"]
    scan = bpy.data.objects["ScanPlane_Ban"]
    handle_lr = bpy.data.objects["Handle_LR"]
    ghosts = [bpy.data.objects[f"Ghost_Y_{i}"] for i in range(5) if f"Ghost_Y_{i}" in bpy.data.objects]

    # Reset defaults
    piv_lf.rotation_euler = (0.0, 0.0, 0.0)
    piv_lr.rotation_euler = (0.0, 0.0, 0.0)
    mat_piv.rotation_euler = (0.0, 0.0, 0.0)
    if "orig_loc" not in mat_piv:
        mat_piv["orig_loc"] = list(mat_piv.location)
    mat_piv.location = tuple(mat_piv["orig_loc"])
    sticker.scale = (0.001, 0.001, 0.001)
    glass_drop.location.z = 0.39  # local relative to piv_lr
    # Store original local z once
    if "orig_z" not in glass_drop:
        glass_drop["orig_z"] = float(glass_drop.location.z)
    glass_drop.location.z = float(glass_drop["orig_z"])
    if "orig_x" not in handle_lr:
        handle_lr["orig_x"] = float(handle_lr.location.x)
    handle_lr.location.x = float(handle_lr["orig_x"])

    scan.hide_render = True
    scan.hide_viewport = True
    for g in ghosts:
        g.hide_render = True
        g.hide_viewport = True
        for ch in g.children:
            ch.hide_render = True
            ch.hide_viewport = True

    set_xray_fac(0.0)
    set_mat_emission("Mat_Flush_Handle", (0.0, 0.85, 1.0, 1.0), 2.8)
    set_mat_emission("Mat_12V_Wire", (0.0, 0.82, 1.0, 1.0), 6.0)
    set_mat_emission("Mat_Emergency_Cable", (1.0, 0.42, 0.04, 1.0), 7.5)
    set_mat_emission("Mat_Front_Lever_Green", (0.08, 0.95, 0.38, 1.0), 5.0)
    set_mat_emission("Mat_Solenoid_Latch", (0.0, 0.72, 1.0, 1.0), 1.8)

    if sid == 1:
        # HOOK: Fast bright push-in on rear-left 3/4 Model Y + X-ray dissolve reveals dead wire & orange cable!
        # Strong 0->1s motion so M1/M2/M3 pass decisively!
        set_xray_fac(min(1.0, 0.20 + u * 0.75))
        set_cam(cam, lerp3((-3.35, -2.55, 1.18), (-2.05, -1.52, 0.98), eu),
                lerp3((-0.45, -0.55, 0.88), (-0.88, -0.82, 0.90), eu),
                lens=34.0 + u * 8.0)

    elif sid == 2:
        # Flush handle + glowing 12V wire trace from frunk battery to latch
        set_xray_fac(0.84)
        set_mat_emission("Mat_12V_Wire", (0.0, 0.90, 1.0, 1.0), 8.5 + 3.0 * math.sin(u * math.pi * 4))
        set_cam(cam, lerp3((-3.20, 1.55, 1.38), (-2.65, -0.85, 1.12), eu),
                lerp3((-0.68, 0.65, 0.84), (-0.85, -0.55, 0.90), eu),
                lens=34.0)

    elif sid == 3:
        # Crash power loss: wire dies dark, handle flashes RED & vibrates as someone pulls in vain
        set_xray_fac(0.86)
        dead = u > 0.22
        if dead:
            set_mat_emission("Mat_12V_Wire", (0.08, 0.08, 0.10, 1.0), 0.1)
            pulse = 1.0 if int(u * 12) % 2 == 0 else 0.35
            set_mat_emission("Mat_Flush_Handle", (1.0, 0.08, 0.06, 1.0), 9.0 * pulse)
            set_mat_emission("Mat_Solenoid_Latch", (1.0, 0.08, 0.06, 1.0), 5.0 * pulse)
            jiggle = 0.012 * math.sin(u * math.pi * 14)
            handle_lr.location.x = float(handle_lr["orig_x"]) - abs(jiggle)
        shake_z = 0.018 * math.sin(u * math.pi * 16) if (0.18 < u < 0.65) else 0.0
        set_cam(cam, lerp3((-2.15, -1.55, 1.06 + shake_z), (-1.68, -1.22, 0.98), eu),
                (-0.88, -0.94, 0.96), lens=44.0)

    elif sid == 4:
        # Front door swings open 65° outward — green lever dead-center beside window switches!
        piv_lf.rotation_euler = (0.0, 0.0, -math.radians(52.0 + 18.0 * eu))
        set_mat_emission("Mat_Front_Lever_Green", (0.08, 1.0, 0.38, 1.0), 10.5 + 3.0 * math.sin(u * math.pi * 4))
        set_cam(cam, lerp3((-1.15, -0.22, 1.18), (-1.22, -0.02, 1.10), eu),
                (-1.38, 0.64, 0.92), lens=32.0)

    elif sid == 5:
        # Rear door swings open 62°! Mat peels cleanly UP & INWARD (zero armrest clip!) revealing orange cable+ring!
        piv_lr.rotation_euler = (0.0, 0.0, -math.radians(62.0))
        peel = ease_in_out(max(0.0, min(1.0, (u - 0.10) / 0.50)))
        ol = tuple(mat_piv["orig_loc"])
        mat_piv.location = (ol[0] + 0.08 * peel, ol[1], ol[2] + 0.14 * peel)
        mat_piv.rotation_euler = (math.radians(-6.0 * peel), 0.0, 0.0)
        set_mat_emission("Mat_Emergency_Cable", (1.0, 0.44, 0.02, 1.0), 13.5 + 4.0 * math.sin(u * math.pi * 4))
        set_cam(cam, lerp3((-1.02, -1.70, 1.10), (-1.10, -1.46, 0.98), eu),
                (-1.38, -0.58, 0.62), lens=34.0)

    elif sid == 6:
        # China 2.98M record recall — wide overhead showroom with FULL ghosted Model Y fleet!
        for g in ghosts:
            g.hide_render = False
            g.hide_viewport = False
            for ch in g.children:
                ch.hide_render = False
                ch.hide_viewport = False
        set_cam(cam, lerp3((-5.6, -5.8, 3.85), (-4.4, -4.6, 3.35), eu),
                (0.0, -0.5, 0.85), lens=26.0)

    elif sid == 7:
        # Warning sticker pops onto INNER +X door card (100% readable!) + rear glass slides DOWN!
        piv_lr.rotation_euler = (0.0, 0.0, -math.radians(62.0))
        ol = tuple(mat_piv["orig_loc"])
        mat_piv.location = (ol[0] + 0.09, ol[1], ol[2] + 0.14)
        mat_piv.rotation_euler = (math.radians(-6.0), 0.0, 0.0)
        sc_t = ease_in_out(min(1.0, u / 0.32))
        sticker.scale = (sc_t, sc_t, sc_t)
        glass_drop.location.z = float(glass_drop["orig_z"]) - 0.38 * ease_in_out(max(0.0, (u - 0.15) / 0.72))
        set_cam(cam, lerp3((-0.98, -1.78, 1.24), (-1.08, -1.52, 1.12), eu),
                (-1.38, -0.60, 0.80), lens=32.0)

    elif sid == 8:
        # U.S. probes + China GB 48001-2026 ban Jan 1, 2027 — Hero front 3/4 + wall sign + red scan plane!
        scan.hide_render = False
        scan.hide_viewport = False
        scan.location = (-1.18, 1.6 - 3.6 * eu, 1.15)
        set_cam(cam, lerp3((-3.35, 4.45, 1.12), (-2.75, 3.85, 1.04), eu),
                (0.65, 0.85, 1.12), lens=30.0)

    elif sid == 9:
        # Open-wound close: Rubber mat slowly lowers BACK DOWN hiding the orange cable!
        piv_lr.rotation_euler = (0.0, 0.0, -math.radians(62.0))
        close_p = 1.0 - ease_in_out(min(1.0, u / 0.68))
        ol = tuple(mat_piv["orig_loc"])
        mat_piv.location = (ol[0] + 0.08 * close_p, ol[1], ol[2] + 0.14 * close_p)
        mat_piv.rotation_euler = (math.radians(-6.0 * close_p), 0.0, 0.0)
        set_mat_emission("Mat_Emergency_Cable", (1.0, 0.44, 0.02, 1.0), 12.5 * (1.0 - 0.75 * eu))
        set_cam(cam, lerp3((-1.10, -1.46, 0.98), (-1.00, -1.78, 1.12), eu),
                (-1.38, -0.58, 0.62), lens=34.0)


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("contact", "full", "thumb"), default="contact")
    ap.add_argument("--beats", type=str, default="")
    ap.add_argument("--samples", type=int, default=24)
    args = ap.parse_args(argv)

    bpy.ops.wm.open_mainfile(filepath=str(KIT_BLEND))
    sc = bpy.context.scene
    sc.cycles.samples = args.samples
    cam = sc.camera
    if not cam:
        bpy.ops.object.camera_add()
        cam = bpy.context.active_object
        sc.camera = cam
    cam.data.clip_start = 0.05
    cam.data.clip_end = 100.0

    # Ensure OptiX GPU active
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPTIX"
    sc.render.image_settings.file_format = "PNG"

    sched = json.loads(SCHED_JSON.read_text(encoding="utf-8"))
    beat_filter = {int(x) for x in args.beats.split(",") if x.strip()} if args.beats else None

    if args.mode == "contact":
        QA_DIR.mkdir(parents=True, exist_ok=True)
        sc.render.resolution_x = 540
        sc.render.resolution_y = 960
        sc.cycles.samples = 16
        for sh in sched["shots"]:
            sid = sh["shot_id"]
            if beat_filter and sid not in beat_filter:
                continue
            u_pick = 0.0 if sid == 1 else (0.55 if sid in (5, 7, 8) else 0.45)
            apply_beat_state(sid, u_pick, cam)
            out_p = QA_DIR / f"contact_b{sid:02d}.png"
            sc.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)
            print(f"CONTACT beat {sid} -> {out_p}")
        # Also render beat 1 at u=0.85 to verify X-ray dissolve progression!
        apply_beat_state(1, 0.85, cam)
        sc.render.filepath = str(QA_DIR / "contact_b01_end.png")
        bpy.ops.render.render(write_still=True)

    elif args.mode == "thumb":
        sc.render.resolution_x = 1080
        sc.render.resolution_y = 1920
        sc.cycles.samples = 36
        apply_beat_state(1, 0.65, cam)
        set_cam(cam, (-2.65, -2.10, 1.15), (-0.65, -0.60, 0.98), lens=32.0)
        sc.render.filepath = str(EP_DIR / "ep18_thumb_base.png")
        bpy.ops.render.render(write_still=True)
        print("THUMB BASE DONE")

    elif args.mode == "full":
        sc.render.resolution_x = 720
        sc.render.resolution_y = 1280
        sc.cycles.use_adaptive_sampling = True
        sc.cycles.adaptive_threshold = 0.055
        sc.cycles.max_bounces = 4
        sc.cycles.diffuse_bounces = 2
        sc.cycles.glossy_bounces = 2
        sc.cycles.transmission_bounces = 2
        sc.cycles.transparent_max_bounces = 4
        sc.cycles.samples = args.samples
        for sh in sched["shots"]:
            sid = sh["shot_id"]
            if beat_filter and sid not in beat_filter:
                continue
            bdir = RENDERS_DIR / f"beat{sid:02d}"
            bdir.mkdir(parents=True, exist_ok=True)
            f0 = sh["start_frame"]
            f1 = sh["end_frame"]
            n_f = max(1, f1 - f0)
            for idx in range(n_f):
                gf = f0 + idx
                out_p = bdir / f"f_{gf:04d}.png"
                if out_p.exists() and out_p.stat().st_size > 10000:
                    continue
                u = idx / max(1, n_f - 1)
                apply_beat_state(sid, u, cam)
                sc.render.filepath = str(out_p)
                bpy.ops.render.render(write_still=True)
            print(f"RENDERED beat {sid}: frames {f0}..{f1 - 1} ({n_f}f)")


if __name__ == "__main__":
    main()
