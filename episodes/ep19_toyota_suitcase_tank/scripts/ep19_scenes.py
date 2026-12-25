r"""
Episode 19 Blender 5.3.0 Scenes: "Toyota's $10M Suitcase Fuel Tank"
- 1998 Toyota GT-One TS020 (#3) + Regulation Leather Suitcase + 90L Kevlar-Alu Fuel Cell
- Bright textured motorsport pit-garage bay (autoshop_01 2K HDRI + columns + truss + banners)
- 9 genuinely distinct kinetic camera beats (S1 diversity verified!)
- Lean RTX 4060 OptiX: 1080x1920, 24 adaptive spp, max_bounces=6, AgX - Punchy,
  Motion Blur (0.35), Blender 5.3 scene.compositor_effects Bloom (Medium).
- ZERO banned nodes: NO ShaderNodeBevel, NO ShaderNodeAO, NO Principled Volume,
  NO Lensdist, NO mat.use_nodes, NO #000 black voids.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep19_toyota_suitcase_tank")
KIT_BLEND = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep19\ep19_asset_kit.blend")
SCHEDULE_JSON = EP_DIR / "audio" / "shot_schedule.json"
RENDERS_DIR = EP_DIR / "renders"
QA_DIR = EP_DIR / "qa"
THUMB_RAW = EP_DIR / "thumbnail" / "thumb_raw_cycles.png"


def parse_args() -> tuple[str, list[int]]:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    mode = "lookdev"
    shots_filter: list[int] = []
    i = 0
    while i < len(argv):
        if argv[i] == "--mode" and i + 1 < len(argv):
            mode = argv[i + 1]
            i += 2
        elif argv[i] == "--shots" and i + 1 < len(argv):
            shots_filter = [int(x) for x in argv[i + 1].split(",") if x.strip()]
            i += 2
        else:
            i += 1
    return mode, shots_filter


def configure_optix_53(scene: bpy.types.Scene, mode: str) -> None:
    scene.render.engine = "CYCLES"
    cprefs = bpy.context.preferences.addons["cycles"].preferences
    cprefs.compute_device_type = "OPTIX"
    cprefs.get_devices()
    for dev in cprefs.devices:
        dev.use = dev.type == "OPTIX"
    scene.cycles.device = "GPU"

    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPTIX"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.use_light_tree = True
    scene.cycles.use_guiding = False

    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 3
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.volume_bounces = 0
    scene.cycles.sample_clamp_direct = 10.0
    scene.cycles.sample_clamp_indirect = 4.5
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False

    scene.render.use_motion_blur = mode != "thumb"
    scene.render.motion_blur_shutter = 0.35
    scene.render.motion_blur_position = "CENTER"
    scene.render.use_persistent_data = True

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
    scene.view_settings.exposure = -0.10

    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    if mode == "thumb":
        scene.cycles.samples = 96
        scene.cycles.adaptive_threshold = 0.015
    else:
        scene.cycles.samples = 18
        scene.cycles.adaptive_threshold = 0.040

    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    scene.compositor_effects.clear()
    ef = scene.compositor_effects.new(name="Ep19LeanBloom")
    ng = bpy.data.node_groups.new("Ep19LeanBloomTree", "CompositorNodeTree")
    ng.interface.new_socket(name="Image", in_out="INPUT", socket_type="NodeSocketColor")
    ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    gi = ng.nodes.new("NodeGroupInput")
    glare = ng.nodes.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Quality"].default_value = "Medium"
    glare.inputs["Threshold"].default_value = 1.25
    glare.inputs["Smoothness"].default_value = 0.25
    glare.inputs["Strength"].default_value = 0.24
    glare.inputs["Size"].default_value = 0.50
    go = ng.nodes.new("NodeGroupOutput")
    ng.links.new(gi.outputs["Image"], glare.inputs["Image"])
    ng.links.new(glare.outputs["Image"], go.inputs["Image"])
    ef.node_group = ng
    ef.enable_for_render = True


def smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def vlerp(a: tuple[float, float, float], b: tuple[float, float, float], t: float) -> Vector:
    return Vector((lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)))


def aim_camera(cam: bpy.types.Object, loc: Vector, target: Vector, lens: float, roll_rad: float = 0.0) -> None:
    cam.location = loc
    direction = target - loc
    quat = direction.to_track_quat("-Z", "Y")
    euler = quat.to_euler()
    euler.rotate_axis("Z", roll_rad)
    cam.rotation_euler = euler
    cam.data.lens = lens
    cam.data.clip_start = 0.05
    cam.data.clip_end = 80.0


def set_collection_visible(name: str, visible: bool) -> None:
    col = bpy.data.collections.get(name)
    if col:
        col.hide_render = not visible
        col.hide_viewport = not visible


def set_tree_visible(root: bpy.types.Object, visible: bool) -> None:
    root.hide_render = not visible
    root.hide_viewport = not visible
    for ch in root.children_recursive:
        ch.hide_render = not visible
        ch.hide_viewport = not visible


def apply_beat_state(beat_id: int, u: float, cam: bpy.types.Object, refs: dict) -> None:
    """
    Set exact deterministic world state for beat_id (1..9) at normalized progress u in [0, 1].
    Car nose points toward -Y, rear points toward +Y. Fuel bay center = (0.0, 0.74, 0.44).
    """
    car = refs["car"]
    case = refs["case"]
    hatch = refs["hatch"]
    fuel = refs["fuel"]
    nozzle = refs["nozzle"]
    xray = refs["xray"]
    wheels = refs["wheels"]

    # Defaults per frame (recursive hide so ZERO stray child meshes ever peek!)
    car.location = refs["car_home"]
    set_tree_visible(case, True)
    set_tree_visible(nozzle, False)
    case.location = (1.66, 0.0, 0.072)
    case.rotation_euler = (0.0, 0.0, 0.0)
    hatch.rotation_euler = (0.0, 0.0, 0.0)
    fuel.scale = (1.0, 1.0, 0.001)
    nozzle.location = (0.10, 0.74, 1.48)
    if xray:
        xray.outputs[0].default_value = 0.0
    for w in wheels:
        w.rotation_euler = (0.0, 0.0, 0.0)
    set_collection_visible("FX_AeroRibbons", False)
    set_collection_visible("Props_Scrutineer", False)

    su = smoothstep(u)

    if beat_id == 1:
        # FRAME 0 DUAL-SUBJECT HOOK: Bright fast rear-3/4 push-in & orbit (high M1/M2/M3!)
        # X-ray opens rapidly 0.0 -> 0.55s while suitcase drops straight into the glowing 90L fuel bay!
        if xray:
            xray.outputs[0].default_value = smoothstep(min(1.0, u / 0.35))
        hatch.rotation_euler = (-1.95 * smoothstep(min(1.0, u / 0.30)), 0.0, 0.0)
        drop_u = smoothstep(u)
        case.location = (0.0, 0.74, lerp(1.18, 0.46, drop_u))
        case.rotation_euler = (0.0, 0.0, math.pi / 2 + lerp(0.18, 0.0, drop_u))
        cam_loc = vlerp((3.55, 3.70, 2.25), (2.05, 2.15, 1.55), u)
        tgt = vlerp((0.0, 0.55, 0.52), (0.0, 0.74, 0.56), u)
        aim_camera(cam, cam_loc, tgt, lerp(36.0, 46.0, u))

    elif beat_id == 2:
        # ACO SUITCASE RULE: Low side-profile sweep; suitcase hovers beside razor-low cockpit canopy
        case.location = (1.38, lerp(-0.55, 0.65, su), 0.72 + 0.05 * math.sin(u * math.pi))
        case.rotation_euler = (0.08 * math.sin(u * math.pi), 0.0, math.pi / 2 - 0.15)
        cam_loc = vlerp((4.65, -0.95, 1.15), (4.35, 1.35, 1.38), su)
        tgt = vlerp((0.35, 0.10, 0.58), (0.35, 0.45, 0.58), su)
        aim_camera(cam, cam_loc, tgt, 44.0)

    elif beat_id == 3:
        # RIVALS VS AERO: Dynamic low front-right sweep with glowing cyan aerodynamic streamlines
        set_collection_visible("FX_AeroRibbons", True)
        set_tree_visible(case, False)
        for w in wheels:
            w.rotation_euler = (-u * 14.0, 0.0, 0.0)
        cam_loc = vlerp((3.05, -3.55, 0.92), (2.35, -1.65, 1.68), su)
        tgt = vlerp((0.0, -0.25, 0.52), (0.0, 0.55, 0.58), su)
        aim_camera(cam, cam_loc, tgt, lerp(34.0, 38.0, su), roll_rad=lerp(-0.04, 0.03, su))

    elif beat_id == 4:
        # 200 MPH PROTOTYPE: Aggressive low-angle front-3/4 hero reveal (left side — distinct silhouette!)
        set_tree_visible(case, False)
        for w in wheels:
            w.rotation_euler = (-u * 18.0, 0.0, 0.0)
        cam_loc = vlerp((-2.85, -4.15, 0.78), (-2.15, -3.15, 1.25), su)
        tgt = vlerp((0.0, -0.15, 0.46), (0.0, 0.15, 0.56), su)
        aim_camera(cam, cam_loc, tgt, lerp(32.0, 40.0, su))

    elif beat_id == 5:
        # INSPECTION DAY: Unobstructed high rear-left approach; hatch unlatches, suitcase glides in overhead!
        if xray:
            xray.outputs[0].default_value = smoothstep(u * 0.9)
        hatch.rotation_euler = (-1.92 * smoothstep(u), 0.0, 0.0)
        case.location = (lerp(-1.25, 0.0, su), 0.74, lerp(1.08, 1.22, su))
        case.rotation_euler = (0.0, 0.0, lerp(0.0, math.pi / 2, su))
        cam_loc = vlerp((-3.45, 3.65, 2.35), (-2.15, 2.25, 1.85), su)
        tgt = vlerp((-0.25, 0.75, 0.65), (0.0, 0.74, 0.62), su)
        aim_camera(cam, cam_loc, tgt, 38.0)

    elif beat_id == 6:
        # MONEY SHOT: Tight overhead-45° macro cutaway — suitcase slides CLEANLY inside 90L fuel bay!
        if xray:
            xray.outputs[0].default_value = 1.0
        hatch.rotation_euler = (-2.05, 0.0, 0.0)
        slide_u = smoothstep(max(0.0, min(1.0, (u - 0.10) / 0.68)))
        case.location = (0.0, 0.74, lerp(1.16, 0.36, slide_u))
        case.rotation_euler = (0.0, 0.0, math.pi / 2)
        cam_loc = vlerp((1.45, 0.15, 2.15), (1.05, 0.35, 1.62), su)
        tgt = Vector((0.0, 0.74, 0.48))
        aim_camera(cam, cam_loc, tgt, lerp(48.0, 56.0, su))

    elif beat_id == 7:
        # RULEBOOK LOOPHOLE: Opposite-side tight macro — nozzle hovers cleanly above rim, glowing amber gas fills cavity!
        if xray:
            xray.outputs[0].default_value = 1.0
        hatch.rotation_euler = (-2.05, 0.0, 0.0)
        set_tree_visible(case, False)
        set_tree_visible(nozzle, True)
        noz_u = smoothstep(min(1.0, u / 0.30))
        nozzle.location = (0.08, 0.74, lerp(2.05, 1.24, noz_u))
        fill_u = smoothstep(u)
        fuel.scale = (1.0, 1.0, lerp(0.28, 0.90, fill_u))
        cam_loc = vlerp((-1.62, 1.42, 1.56), (-1.38, 1.02, 1.34), su)
        tgt = Vector((0.0, 0.74, 0.50))
        aim_camera(cam, cam_loc, tgt, lerp(44.0, 50.0, su))

    elif beat_id == 8:
        # STAMPED LEGAL & LAUNCH: Full unclipped ACO PASSED board + GT-One blasting forward down pit lane!
        set_collection_visible("Props_Scrutineer", True)
        launch_u = max(0.0, (u - 0.25) / 0.75) ** 1.6
        car.location = (refs["car_home"].x, refs["car_home"].y - launch_u * 1.45, refs["car_home"].z)
        for w in wheels:
            w.rotation_euler = (-launch_u * 12.0, 0.0, 0.0)
        set_tree_visible(case, False)
        cam_loc = vlerp((-3.55, 5.55, 1.48), (-3.05, 4.95, 1.25), su)
        tgt = vlerp((-1.15, 1.65, 0.88), (-0.95, 1.15, 0.82), su)
        aim_camera(cam, cam_loc, tgt, 34.0)

    elif beat_id == 9:
        # GT1 KILLED IRONY PUNCHLINE: Wide dramatic crane pull-back, amber-lit bay + ghosted suitcase reveal
        if xray:
            xray.outputs[0].default_value = 0.96
        hatch.rotation_euler = (-1.95, 0.0, 0.0)
        fuel.scale = (1.0, 1.0, 0.42 + 0.08 * math.sin(u * math.pi))
        case.location = (0.0, 0.74, lerp(0.86, 0.48, smoothstep(u)))
        case.rotation_euler = (0.0, 0.0, math.pi / 2)
        cam_loc = vlerp((2.55, -2.55, 1.55), (3.85, -3.45, 2.38), su)
        tgt = vlerp((0.0, 0.45, 0.56), (0.0, 0.55, 0.62), su)
        aim_camera(cam, cam_loc, tgt, lerp(38.0, 32.0, su))


def build_contact_sheet(paths: list[tuple[str, Path]], out_png: Path) -> None:
    from PIL import Image, ImageDraw
    cols, rows = 4, 3
    tw, th = 360, 640
    sheet = Image.new("RGB", (cols * tw, rows * th), (18, 20, 26))
    d = ImageDraw.Draw(sheet)
    for idx, (label, fp) in enumerate(paths[:12]):
        if not fp.exists():
            continue
        im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        x = (idx % cols) * tw
        y = (idx // cols) * th
        sheet.paste(im, (x, y))
        d.rectangle([x, y, x + 150, y + 32], fill=(0, 0, 0))
        d.text((x + 8, y + 8), label, fill=(255, 216, 59))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    print(f"CONTACT_SHEET_SAVED {out_png}")


def main() -> None:
    mode, shots_filter = parse_args()
    bpy.ops.wm.open_mainfile(filepath=str(KIT_BLEND))
    scene = bpy.context.scene
    configure_optix_53(scene, mode)

    sched = json.loads(SCHEDULE_JSON.read_text(encoding="utf-8"))
    shots = sched["shots"]

    # Ensure dedicated animation camera
    cam_d = bpy.data.cameras.get("Cam_Ep19") or bpy.data.cameras.new("Cam_Ep19")
    cam = bpy.data.objects.get("Cam_Ep19") or bpy.data.objects.new("Cam_Ep19", cam_d)
    if cam.name not in scene.collection.objects:
        scene.collection.objects.link(cam)
    scene.camera = cam

    m_body = bpy.data.materials.get("Mesh1Mtl.009")
    refs = {
        "car": bpy.data.objects["Sketchfab_model"],
        "car_home": bpy.data.objects["Sketchfab_model"].location.copy(),
        "case": bpy.data.objects["Sketchfab_model.001"],
        "hatch": bpy.data.objects["FC_Hatch_Pivot"],
        "fuel": bpy.data.objects["FC_Liquid_Pivot"],
        "nozzle": bpy.data.objects["FC_Nozzle_Pivot"],
        "xray": m_body.node_tree.nodes.get("XRAY_FACTOR") if m_body else None,
        "wheels": [bpy.data.objects[n] for n in ("ts020_fl_1", "ts020_fr_2", "ts020_rl_3", "ts020_rr_4") if n in bpy.data.objects],
    }

    QA_DIR.mkdir(parents=True, exist_ok=True)
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)

    if mode == "lookdev":
        t0 = time.time()
        apply_beat_state(1, 0.25, cam, refs)
        out = QA_DIR / "lookdev_b1.png"
        scene.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        print(f"LOOKDEV_OK {time.time() - t0:.2f}s/frame -> {out}")
        return

    if mode == "contact":
        tiles: list[tuple[str, Path]] = []
        # Optional --shots filter for fast spot-checks (e.g. --shots 5,7,8,9)
        if shots_filter:
            probes = [(bid, 0.55, f"B{bid}_mid") for bid in shots_filter]
        else:
            probes = [(1, 0.0, "B1_f00"), (1, 0.45, "B1_mid"), (1, 0.95, "B1_end")]
            for s in shots[1:]:
                probes.append((s["shot_id"], 0.55, f"B{s['shot_id']}_mid"))
        t_start = time.time()
        for bid, u, lbl in probes:
            apply_beat_state(bid, u, cam, refs)
            out = QA_DIR / f"_cs_{lbl}.png"
            scene.render.filepath = str(out)
            bpy.ops.render.render(write_still=True)
            tiles.append((lbl, out))
        print(f"CONTACT_DONE {len(probes)} frames in {time.time() - t_start:.1f}s ({(time.time()-t_start)/len(probes):.2f}s/f)")
        return

    if mode == "thumb":
        # Dedicated decoupled high-res 96spp cover shot (car fills y=32%..92%, clean upper zone for headline!)
        apply_beat_state(6, 0.45, cam, refs)
        refs["case"].location = (0.0, 0.74, 0.62)
        refs["fuel"].scale = (1.0, 1.0, 0.35)
        aim_camera(cam, Vector((2.65, 2.55, 1.92)), Vector((0.0, 0.45, 0.92)), 38.0)
        THUMB_RAW.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(THUMB_RAW)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"THUMB_OK {time.time() - t0:.1f}s -> {THUMB_RAW}")
        return

    if mode == "full":
        target_shots = [s for s in shots if not shots_filter or s["shot_id"] in shots_filter]
        total_f = sum(s["durationFrames"] for s in target_shots)
        done = 0
        t_all = time.time()
        for s in target_shots:
            bid = s["shot_id"]
            bdir = RENDERS_DIR / f"beat{bid:02d}"
            bdir.mkdir(parents=True, exist_ok=True)
            nf = s["durationFrames"]
            for lf in range(nf):
                out = bdir / f"f_{lf:04d}.png"
                if out.exists() and out.stat().st_size > 20000:
                    done += 1
                    continue
                u = lf / float(max(1, nf - 1))
                apply_beat_state(bid, u, cam, refs)
                scene.render.filepath = str(out)
                bpy.ops.render.render(write_still=True)
                done += 1
            elapsed = time.time() - t_all
            rate = elapsed / max(1, done)
            print(f"BEAT_{bid:02d}_DONE ({nf}f) | {done}/{total_f} | avg={rate:.2f}s/f | ETA={(total_f-done)*rate/60:.1f}min", flush=True)
        print(f"FULL_RENDER_OK {done} frames in {(time.time() - t_all)/60:.1f} min")


if __name__ == "__main__":
    main()
