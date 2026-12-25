r"""
Episode 20 Blender 5.3.0 Scenes: "Legal Cold. Faster Hot?"
- 2026 Mercedes F1 Compression-Ratio Trial (7 distinct dynamic beats)
- Lean RTX 4060 OptiX: 1080x1920, 16 adaptive spp, max_bounces=4, AgX - Punchy,
  Motion Blur (0.32), Blender 5.3 scene.compositor_effects Bloom (Medium).
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep20_mercedes_hot_engine")
KIT_BLEND = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep20\ep20_asset_kit.blend")
SCHEDULE_JSON = EP_DIR / "audio" / "shot_schedule.json"
RENDERS_DIR = EP_DIR / "renders"
QA_DIR = EP_DIR / "qa"
THUMB_RAW = EP_DIR / "thumbnail" / "thumb_raw_cycles.png"


def parse_args() -> tuple[str, list[int]]:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    mode = "contact"
    shots_filter: list[int] = []
    i = 0
    while i < len(argv):
        if argv[i] == "--mode" and i + 1 < len(argv):
            mode = argv[i + 1]; i += 2
        elif argv[i] == "--shots" and i + 1 < len(argv):
            shots_filter = [int(x) for x in argv[i + 1].split(",") if x.strip()]; i += 2
        else:
            i += 1
    return mode, shots_filter


def configure_optix_53(scene: bpy.types.Scene, mode: str) -> None:
    scene.render.engine = "CYCLES"
    cp = bpy.context.preferences.addons["cycles"].preferences
    cp.compute_device_type = "OPTIX"
    cp.get_devices()
    for dev in cp.devices:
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
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.volume_bounces = 0
    scene.cycles.sample_clamp_direct = 10.0
    scene.cycles.sample_clamp_indirect = 4.0
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False

    scene.render.use_motion_blur = mode != "thumb"
    scene.render.motion_blur_shutter = 0.32
    scene.render.motion_blur_position = "CENTER"
    scene.render.use_persistent_data = True

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
    scene.view_settings.exposure = 0.05

    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 64 if mode == "thumb" else 16
    scene.cycles.adaptive_threshold = 0.02 if mode == "thumb" else 0.045
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    scene.compositor_effects.clear()
    ef = scene.compositor_effects.new(name="Ep20Bloom")
    ng = bpy.data.node_groups.new("Ep20BloomTree", "CompositorNodeTree")
    ng.interface.new_socket(name="Image", in_out="INPUT", socket_type="NodeSocketColor")
    ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    gi = ng.nodes.new("NodeGroupInput")
    glare = ng.nodes.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Quality"].default_value = "Medium"
    glare.inputs["Threshold"].default_value = 1.25
    glare.inputs["Smoothness"].default_value = 0.25
    glare.inputs["Strength"].default_value = 0.26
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


def aim(cam: bpy.types.Object, loc: Vector, tgt: Vector, lens: float, roll: float = 0.0) -> None:
    cam.location = loc
    e = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
    e.rotate_axis("Z", roll)
    cam.rotation_euler = e
    cam.data.lens = lens
    cam.data.clip_start = 0.05
    cam.data.clip_end = 80.0


def set_col(name: str, vis: bool) -> None:
    c = bpy.data.collections.get(name)
    if c:
        c.hide_render = not vis
        c.hide_viewport = not vis


def apply_beat(bid: int, u: float, cam: bpy.types.Object, refs: dict) -> None:
    cold_p = refs["cold_p"]
    hot_p = refs["hot_p"]
    cold_g = refs["cold_g"]
    hot_g = refs["hot_g"]
    cold_piv = refs["cold_piv"]
    hot_piv = refs["hot_piv"]
    trophy = refs["trophy"]
    car = refs["car"]
    hand = refs["hand"]

    # Defaults
    set_col("Hero_Pistons", True)
    set_col("Hero_Hand", False)
    set_col("Hero_Humans", True)
    set_col("Hero_MercEngineer", True)
    set_col("Hero_Trophy", False)
    set_col("Hero_MercedesCar", False)
    for bnm in ("Dyno_Bench", "Dyno_TopPlate"):
        bo = bpy.data.objects.get(bnm)
        if bo:
            bo.hide_render = False
            bo.hide_viewport = False

    cold_piv.location = (-0.34, 0.0, 0.97)
    hot_piv.location = (0.34, 0.0, 0.97)
    cold_piv.rotation_euler = (0.0, 0.0, 0.0)
    hot_piv.rotation_euler = (0.0, 0.0, 0.0)
    cold_p.location.z = refs["cold_p_home_z"]
    hot_p.location.z = refs["hot_p_home_z"]
    cold_g.location.z = 1.51; cold_g.scale.z = 1.0
    hot_g.location.z = 1.56; hot_g.scale.z = 0.375
    trophy.location = (0.0, 0.0, 1.11); trophy.rotation_euler = (0.0, 0.0, 0.0)
    car.location = refs["car_home"]
    hand.location = (-0.64, -0.82, 1.48)

    su = smoothstep(u)

    if bid == 1:
        # Frame 0 Split Accusation: Cold blue wide gap vs Hot red squeezed gap + pointing rival hand + engineers!
        set_col("Hero_Hand", True)
        # Subtle pulse on pointing hand pointing right at the Hot cylinder
        hand.location.x = -0.64 + 0.08 * math.sin(u * math.pi * 2.0)
        # Subtle breathing on Hot piston expanding even tighter
        dz = 0.035 * math.sin(u * math.pi)
        hot_p.location.z = refs["hot_p_home_z"] + dz
        hot_g.scale.z = max(0.24, 0.375 - dz * 1.8)
        aim(cam, vlerp((0.0, -3.20, 1.54), (0.0, -2.65, 1.48), su), Vector((0.0, 0.12, 1.48)), lerp(30.0, 34.0, su))

    elif bid == 2:
        # 2026 Cold 16:1 Rule: Tight icy-blue dyno macro on Cold piston cycling cleanly to TDC
        set_col("Hero_MercEngineer", False)
        cyc = 0.045 * math.sin(u * math.pi * 4.0)
        cold_p.location.z = refs["cold_p_home_z"] - abs(cyc)
        cold_g.scale.z = 1.0 + abs(cyc) * 4.0
        cold_g.location.z = 1.51 - abs(cyc) * 0.5
        aim(cam, vlerp((-1.05, -2.05, 1.60), (-0.52, -1.65, 1.50), su), Vector((-0.34, 0.05, 1.46)), lerp(34.0, 42.0, su))

    elif bid == 3:
        # Thermal Expansion Allegation: Hot piston dramatically EXPANDS upward closing the chamber gap!
        set_col("Hero_Humans", False)
        set_col("Hero_MercEngineer", False)
        grow = smoothstep(min(1.0, u / 0.72))
        hot_p.location.z = refs["cold_p_home_z"] + grow * 0.115
        hot_g.scale.z = lerp(1.0, 0.28, grow)
        hot_g.location.z = lerp(1.51, 1.568, grow)
        aim(cam, vlerp((0.92, -1.85, 1.52), (0.52, -1.35, 1.50), su), Vector((0.34, 0.0, 1.48)), lerp(38.0, 48.0, su))

    elif bid == 4:
        # Mercedes Defense: Petronas-teal calm engineer beside unobstructed sleek Mercedes F1 W14!
        set_col("Hero_Pistons", False)
        set_col("Hero_Humans", False)
        set_col("Hero_MercedesCar", True)
        for bnm in ("Dyno_Bench", "Dyno_TopPlate"):
            bo = bpy.data.objects.get(bnm)
            if bo:
                bo.hide_render = True
                bo.hide_viewport = True
        car.location = (-0.35, 1.35, refs["car_home"].z)
        car.rotation_euler = (0.0, 0.0, math.radians(-28))
        aim(cam, vlerp((2.85, -3.15, 1.38), (2.25, -2.25, 1.24), su), Vector((0.25, 1.05, 0.82)), lerp(32.0, 36.0, su))

    elif bid == 5:
        # June 1 130C Hot Test: Elevated sweep framing BOTH 130C telemetry screen AND glowing Hot piston!
        set_col("Hero_MercEngineer", False)
        hot_p.location.z = refs["hot_p_home_z"] + 0.015 * math.sin(u * math.pi * 6.0)
        aim(cam, vlerp((-0.85, -2.65, 2.05), (0.72, -2.25, 1.78), su), Vector((0.35, 0.75, 1.72)), 34.0)

    elif bid == 6:
        # Kept Winning & Antonelli 2026 Title: Mercedes F1 nose framing gleaming Golden Trophy cleanly on floor!
        set_col("Hero_Pistons", False)
        set_col("Hero_Humans", False)
        set_col("Hero_MercEngineer", False)
        set_col("Hero_Trophy", True)
        set_col("Hero_MercedesCar", True)
        for bnm in ("Dyno_Bench", "Dyno_TopPlate"):
            bo = bpy.data.objects.get(bnm)
            if bo:
                bo.hide_render = True
                bo.hide_viewport = True
        car.location = (0.0, 2.85, refs["car_home"].z)
        car.rotation_euler = (0.0, 0.0, math.radians(16))
        trophy.location = (0.0, -1.22, 0.143)
        trophy.rotation_euler = (0.0, 0.0, u * 0.65)
        aim(cam, vlerp((-1.45, -3.15, 1.18), (1.15, -2.75, 1.14), su), Vector((0.0, 0.05, 0.58)), 34.0)

    elif bid == 7:
        # Unresolved Verdict (TAINTED vs JUST SLOW): Symmetrical Golden Trophy flanked by Cold & Hot pistons!
        set_col("Hero_Trophy", True)
        set_col("Hero_Humans", True)
        set_col("Hero_MercEngineer", True)
        cold_piv.location = (-0.54, 0.05, 0.97)
        hot_piv.location = (0.54, 0.05, 0.97)
        trophy.location = (0.0, -0.05, 1.09)
        trophy.rotation_euler = (0.0, 0.0, u * 1.1)
        aim(cam, vlerp((0.0, -3.25, 1.62), (0.0, -2.85, 1.55), su), Vector((0.0, 0.0, 1.48)), 31.0)


def main() -> None:
    mode, shots_filter = parse_args()
    bpy.ops.wm.open_mainfile(filepath=str(KIT_BLEND))
    scene = bpy.context.scene
    configure_optix_53(scene, mode)

    sched = json.loads(SCHEDULE_JSON.read_text(encoding="utf-8"))
    shots = sched["shots"]

    cam_d = bpy.data.cameras.get("Cam_Ep20") or bpy.data.cameras.new("Cam_Ep20")
    cam = bpy.data.objects.get("Cam_Ep20") or bpy.data.objects.new("Cam_Ep20", cam_d)
    if cam.name not in scene.collection.objects:
        scene.collection.objects.link(cam)
    scene.camera = cam

    refs = {
        "cold_piv": bpy.data.objects["Cold_Pivot"],
        "hot_piv": bpy.data.objects["Hot_Pivot"],
        "cold_p": bpy.data.objects["Cold_PistonMesh"],
        "hot_p": bpy.data.objects["Hot_PistonMesh"],
        "cold_p_home_z": bpy.data.objects["Cold_PistonMesh"].location.z,
        "hot_p_home_z": bpy.data.objects["Hot_PistonMesh"].location.z,
        "cold_g": bpy.data.objects["Cold_GasGlow"],
        "hot_g": bpy.data.objects["Hot_GasGlow"],
        "trophy": bpy.data.objects["Sketchfab_model.001"],
        "hand": bpy.data.objects["Sketchfab_model.002"],
        "car": bpy.data.objects["Sketchfab_model.004"],
        "car_home": bpy.data.objects["Sketchfab_model.004"].location.copy(),
    }

    QA_DIR.mkdir(parents=True, exist_ok=True)
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)

    if mode == "contact":
        probes = [(1, 0.0, "B1_f00"), (1, 0.85, "B1_end")] + [(s["shot_id"], 0.55, f"B{s['shot_id']}_mid") for s in shots[1:]]
        if shots_filter:
            probes = [(bid, 0.55, f"B{bid}_mid") for bid in shots_filter]
        t0 = time.time()
        for bid, u, lbl in probes:
            apply_beat(bid, u, cam, refs)
            scene.render.filepath = str(QA_DIR / f"_cs_{lbl}.png")
            bpy.ops.render.render(write_still=True)
        print(f"CONTACT_DONE {len(probes)} frames in {time.time()-t0:.1f}s ({(time.time()-t0)/len(probes):.2f}s/f)")
        return

    if mode == "thumb":
        apply_beat(1, 0.35, cam, refs)
        aim(cam, Vector((0.0, -3.15, 1.72)), Vector((0.0, 0.05, 1.72)), 30.0)
        THUMB_RAW.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(THUMB_RAW)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"THUMB_OK {time.time()-t0:.1f}s -> {THUMB_RAW}")
        return

    if mode == "full":
        targets = [s for s in shots if not shots_filter or s["shot_id"] in shots_filter]
        tot = sum(s["durationFrames"] for s in targets)
        done = 0
        t_all = time.time()
        for s in targets:
            bid = s["shot_id"]
            bdir = RENDERS_DIR / f"beat{bid:02d}"
            bdir.mkdir(parents=True, exist_ok=True)
            nf = s["durationFrames"]
            for lf in range(nf):
                out = bdir / f"f_{lf:04d}.png"
                if out.exists() and out.stat().st_size > 15000:
                    done += 1
                    continue
                apply_beat(bid, lf / float(max(1, nf - 1)), cam, refs)
                scene.render.filepath = str(out)
                bpy.ops.render.render(write_still=True)
                done += 1
            el = time.time() - t_all
            rate = el / max(1, done)
            print(f"BEAT_{bid:02d}_DONE ({nf}f) | {done}/{tot} | avg={rate:.2f}s/f | ETA={(tot-done)*rate/60:.1f}min", flush=True)
        print(f"FULL_RENDER_OK {done} frames in {(time.time()-t_all)/60:.1f} min")


if __name__ == "__main__":
    main()
