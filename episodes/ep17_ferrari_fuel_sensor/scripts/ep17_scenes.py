"""
Episode 17 Blender 5.3 OptiX Scene Animator & Renderer:
"How Ferrari Beat F1's Fuel Sensor" (v9.0 Bright Dual-Subject + Hybrid Polish).
Modes:
  --mode lookdev  -> timed 1-frame check + 9-beat + thumb 3x4 contact sheet (qa/ep17_3d_contact_sheet_3x4.png)
  --mode render   -> full PNG sequences into renders/beatXX/f_XXXX.png
  --mode thumb    -> 96 spp dedicated thumbnail/thumb_raw_cycles.png
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep17_ferrari_fuel_sensor")
KIT_BLEND = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep17\ep17_asset_kit.blend")
TEX_EP15 = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep15\textures")
TEX_EP16 = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep16\textures")
SCHEDULE_JSON = EP_DIR / "audio" / "shot_schedule.json"
RENDERS_DIR = EP_DIR / "renders"
QA_DIR = EP_DIR / "qa"
THUMB_RAW = EP_DIR / "thumbnail" / "thumb_raw_cycles.png"

# Beats rendered in 3D (Beat 8 uses full-color Vettel vs Verstappen real clip!)
BEATS_3D = [1, 2, 3, 4, 5, 6, 7, 9, 10]


def parse_args() -> tuple[str, list[int]]:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    mode = "lookdev"
    shots: list[int] = []
    i = 0
    while i < len(argv):
        if argv[i] == "--mode" and i + 1 < len(argv):
            mode = argv[i + 1]
            i += 2
        elif argv[i] == "--shots" and i + 1 < len(argv):
            shots = [int(x) for x in argv[i + 1].split(",") if x.strip()]
            i += 2
        else:
            i += 1
    return mode, shots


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
    scene.cycles.transmission_bounces = 1
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.volume_bounces = 0
    scene.cycles.sample_clamp_direct = 10.0
    scene.cycles.sample_clamp_indirect = 4.0
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False

    scene.render.use_motion_blur = False
    scene.render.use_persistent_data = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
    scene.view_settings.exposure = 0.52

    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 64 if mode == "thumb" else 16
    scene.cycles.adaptive_threshold = 0.02 if mode == "thumb" else 0.045
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    scene.compositor_effects.clear()
    ef = scene.compositor_effects.new(name="Ep17LeanBloom")
    ng = bpy.data.node_groups.new("Ep17LeanBloomTree", "CompositorNodeTree")
    ng.interface.new_socket(name="Image", in_out="INPUT", socket_type="NodeSocketColor")
    ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    gi = ng.nodes.new("NodeGroupInput")
    glare = ng.nodes.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Quality"].default_value = "Medium"
    glare.inputs["Threshold"].default_value = 1.45
    glare.inputs["Smoothness"].default_value = 0.25
    glare.inputs["Strength"].default_value = 0.18
    glare.inputs["Size"].default_value = 0.45
    go = ng.nodes.new("NodeGroupOutput")
    ng.links.new(gi.outputs["Image"], glare.inputs["Image"])
    ng.links.new(glare.outputs["Image"], go.inputs["Image"])
    ef.node_group = ng
    ef.enable_for_render = True


def set_col(col_name: str, visible: bool) -> None:
    col = bpy.data.collections.get(col_name)
    if not col:
        return
    for obj in list(col.all_objects):
        if obj is None:
            continue
        obj.hide_render = not visible
        obj.hide_viewport = not visible


def set_xray(strength: float) -> None:
    mat = bpy.data.materials.get("Body_PBR_Material")
    if mat and mat.node_tree:
        n = mat.node_tree.nodes.get("XRay_Strength")
        if n:
            n.outputs[0].default_value = max(0.0, min(1.0, strength))


def set_emissive(mat_name: str, color: tuple[float, float, float, float], strength: float) -> None:
    mat = bpy.data.materials.get(mat_name)
    if mat and mat.node_tree:
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = color
            bsdf.inputs["Emission Color"].default_value = color
            bsdf.inputs["Emission Strength"].default_value = strength


def set_world_hdri(scene: bpy.types.Scene, hdri_path: Path, strength: float) -> None:
    world = scene.world
    if not world or not world.node_tree:
        return
    for n in world.node_tree.nodes:
        if n.type == "TEX_ENVIRONMENT" and hdri_path.exists():
            n.image = bpy.data.images.load(str(hdri_path), check_existing=True)
        elif n.type == "BACKGROUND":
            n.inputs["Strength"].default_value = strength


def point_camera(loc: tuple[float, float, float], target: tuple[float, float, float], lens: float = 35.0) -> None:
    cam = bpy.context.scene.camera
    cam.location = Vector(loc)
    direction = Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * max(0.0, min(1.0, t))


def setup_beat_frame(shot_id: int, f_i: int, n_f: int) -> None:
    scene = bpy.context.scene
    u = f_i / max(1, n_f - 1)

    fer_root = bpy.data.objects.get("Asset_FerrariSF23")
    mcl_root = bpy.data.objects.get("Asset_RivalMCL")
    s1_scan = bpy.data.objects.get("Sensor1_Cyan_ScanRing")
    s1_disc = bpy.data.objects.get("Sensor1_Scan_Disc")
    s2_root = bpy.data.objects.get("Sensor_FIA_Secondary")
    pulses = [bpy.data.objects.get(f"Fuel_Surge_Pulse_{k}") for k in range(5)]

    # Reset defaults
    if fer_root:
        fer_root.location = (0.0, 0.0, 0.0)
        fer_root.rotation_euler = (0.0, 0.0, 0.0)
    if mcl_root:
        mcl_root.location = (0.85, 6.2, 0.0)
    if s2_root:
        s2_root.location = (0.0, 1.18, 0.565)
        s2_root.hide_render = True
        for ch in s2_root.children_recursive:
            ch.hide_render = True
    for p in pulses:
        if p:
            p.scale = (0.01, 0.01, 0.01)

    GREEN = (0.02, 0.90, 0.30, 1.0)
    AMBER_RED = (1.0, 0.14, 0.02, 1.0)
    CYAN = (0.0, 0.72, 1.0, 1.0)
    GOLD = (1.0, 0.65, 0.05, 1.0)

    if shot_id == 3:
        # High-speed straight drag pass on bright daylight asphalt track!
        set_col("Env_Studio", False)
        set_col("Env_Track", True)
        set_col("Rival_McLaren", True)
        set_col("FuelAssembly", False)
        set_world_hdri(scene, TEX_EP16 / "puresky_2k.exr", 0.72)
        set_xray(0.0)
        # Ferrari pulls cleanly away ahead of McLaren down the straight
        fer_root.location = (-0.55, lerp(0.8, -2.6, u), 0.0)
        mcl_root.location = (0.85, lerp(3.4, 7.6, u), 0.0)
        point_camera((lerp(2.6, 2.2, u), lerp(-3.6, -5.8, u), lerp(1.05, 0.92, u)), (0.0, lerp(0.9, -0.5, u), 0.52), lens=32.0)
        return

    # Studio environment for all engineering cutaway beats (1, 2, 4, 5, 6, 7, 9, 10)
    set_col("Env_Studio", True)
    set_col("Env_Track", False)
    set_col("Rival_McLaren", False)
    set_col("FuelAssembly", True)
    set_world_hdri(scene, TEX_EP15 / "aerodynamics_workshop_2k.exr", 0.95)

    # Default legal emerald stream + cyan Sensor #1 steady (saturated, zero AgX white-clip!)
    set_emissive("Mat_Fuel_Flow", GREEN, 4.6)
    set_emissive("Mat_Scan_Cyan", CYAN, 5.5)
    if s1_scan:
        s1_scan.hide_render = False
    if s1_disc:
        s1_disc.hide_render = False

    if shot_id == 1:
        # Bright Dual-Subject Frame 0 Hook: full unclipped Ferrari nose + smooth X-ray opening by f=14!
        xr = lerp(0.28, 0.95, min(1.0, f_i / 14.0))
        set_xray(xr)
        point_camera((lerp(4.75, 3.75, u), lerp(-3.1, -1.5, u), lerp(1.75, 1.48, u)), (0.0, lerp(0.32, 0.58, u), 0.56), lens=28.0)

    elif shot_id == 2:
        # 100 kg/hr legal baseline flow macro (clear scarlet body framing around fuel rail)
        set_xray(0.96)
        set_emissive("Mat_Fuel_Flow", GREEN, 4.8)
        for idx, p in enumerate(pulses):
            if p:
                yy = 0.44 + ((idx * 0.23 + u * 1.15) % 1.05)
                p.location = (0.0, yy, 0.565)
                p.scale = (0.62, 0.95, 0.62)
        point_camera((lerp(2.45, 2.05, u), lerp(-0.55, -0.05, u), lerp(1.36, 1.22, u)), (0.0, 0.88, 0.565), lens=37.0)

    elif shot_id == 4:
        # Live telemetry checked — steady green legal reading through Sensor #1
        set_xray(0.96)
        set_emissive("Mat_Fuel_Flow", GREEN, 4.8)
        for idx, p in enumerate(pulses):
            if p:
                yy = 0.44 + ((idx * 0.22 + u * 1.35) % 1.05)
                p.location = (0.0, yy, 0.565)
                p.scale = (0.58, 0.90, 0.58)
        point_camera((lerp(-2.35, -1.95, u), lerp(-0.05, 0.45, u), lerp(1.30, 1.18, u)), (0.0, 0.86, 0.565), lens=38.0)

    elif shot_id == 5:
        # Strobe light analogy: Sensor #1 electric cyan ring strobes ON/OFF cleanly!
        set_xray(0.98)
        strobe_on = (f_i % 8) < 4
        set_emissive("Mat_Scan_Cyan", CYAN if strobe_on else (0.01, 0.08, 0.12, 1.0), 7.5 if strobe_on else 0.15)
        if s1_disc:
            s1_disc.hide_render = not strobe_on
        point_camera((lerp(1.88, 1.56, u), lerp(-0.08, 0.20, u), lerp(1.18, 1.06, u)), (0.0, 0.80, 0.565), lens=42.0)

    elif shot_id == 6:
        # MONEY SHOT: Pulsing HUGE fiery crimson-orange fuel spikes strictly BETWEEN dark strobe blinks!
        set_xray(0.98)
        cycle = f_i % 10
        strobe_on = cycle < 3  # Sensor checks briefly (30% duty cycle) -> dark gap (70%!)
        set_emissive("Mat_Scan_Cyan", CYAN if strobe_on else (0.01, 0.06, 0.10, 1.0), 8.0 if strobe_on else 0.10)
        if s1_disc:
            s1_disc.hide_render = not strobe_on
        surge_amp = 0.28 if strobe_on else 1.48  # Huge spikes flood during DARK gaps!
        fuel_col = GREEN if strobe_on else AMBER_RED
        set_emissive("Mat_Fuel_Flow", fuel_col, 4.4 if strobe_on else 6.8)
        for idx, p in enumerate(pulses):
            if p:
                yy = 0.44 + ((idx * 0.22 + u * 2.1) % 1.06)
                p.location = (0.0, yy, 0.565)
                p.scale = (surge_amp, surge_amp * 1.45, surge_amp)
        point_camera((lerp(2.15, 1.82, u), lerp(-0.22, 0.22, u), lerp(1.26, 1.14, u)), (0.0, 0.88, 0.565), lens=38.0)

    elif shot_id == 7:
        # Before Austin clampdown: crimson surges shrink abruptly back into flat emerald legal stream
        set_xray(0.96)
        shrink = max(0.0, 1.0 - u * 1.7)
        fuel_col = (
            lerp(GREEN[0], AMBER_RED[0], shrink),
            lerp(GREEN[1], AMBER_RED[1], shrink),
            lerp(GREEN[2], AMBER_RED[2], shrink),
            1.0,
        )
        set_emissive("Mat_Fuel_Flow", fuel_col, lerp(4.6, 6.8, shrink))
        set_emissive("Mat_Scan_Cyan", CYAN, 6.2)
        for idx, p in enumerate(pulses):
            if p:
                yy = 0.44 + ((idx * 0.22 + u * 1.2) % 1.05)
                p.location = (0.0, yy, 0.565)
                sc = lerp(0.45, 1.40, shrink)
                p.scale = (sc, sc * 1.3, sc)
        point_camera((lerp(3.2, 4.2, u), lerp(-1.2, -2.4, u), lerp(1.48, 1.65, u)), (0.0, 0.55, 0.56), lens=29.0)

    elif shot_id == 9:
        # 2020 Secondary Encrypted Gold Sensor #2 drops down and clamps tight onto pipe!
        set_xray(0.98)
        set_emissive("Mat_Fuel_Flow", GREEN, 4.6)
        set_emissive("Mat_Scan_Cyan", CYAN, 5.8)
        set_emissive("Mat_Scan_Gold", GOLD, 6.8)
        if s2_root:
            s2_root.hide_render = False
            for ch in s2_root.children_recursive:
                ch.hide_render = False
            drop = min(1.0, u * 1.85)
            ease = 1.0 - (1.0 - drop) ** 3
            s2_root.location = (0.0, 1.18, lerp(0.96, 0.565, ease))
        point_camera((lerp(2.38, 1.95, u), lerp(-0.08, 0.35, u), lerp(1.36, 1.22, u)), (0.0, 0.96, 0.58), lens=36.0)

    elif shot_id == 10:
        # Final Verdict Orbit: Full bright scarlet Ferrari + BOTH gleaming Cyan & Gold FIA sensors!
        set_xray(0.95)
        set_emissive("Mat_Fuel_Flow", AMBER_RED, 5.8)
        set_emissive("Mat_Scan_Cyan", CYAN, 6.2)
        set_emissive("Mat_Scan_Gold", GOLD, 6.2)
        if s2_root:
            s2_root.hide_render = False
            for ch in s2_root.children_recursive:
                ch.hide_render = False
            s2_root.location = (0.0, 1.18, 0.565)
        for idx, p in enumerate(pulses):
            if p:
                yy = 0.44 + ((idx * 0.22 + u * 1.4) % 1.05)
                p.location = (0.0, yy, 0.565)
                p.scale = (0.95, 1.25, 0.95)
        point_camera((lerp(3.85, 4.65, u), lerp(-1.85, -2.95, u), lerp(1.55, 1.72, u)), (0.0, 0.45, 0.56), lens=28.0)


def setup_thumbnail() -> None:
    scene = bpy.context.scene
    set_col("Env_Studio", True)
    set_col("Env_Track", False)
    set_col("Rival_McLaren", False)
    set_col("FuelAssembly", True)
    set_world_hdri(scene, TEX_EP15 / "aerodynamics_workshop_2k.exr", 0.95)
    set_xray(0.98)

    fer_root = bpy.data.objects.get("Asset_FerrariSF23")
    if fer_root:
        fer_root.location = (0.0, 0.0, 0.0)
    s2_root = bpy.data.objects.get("Sensor_FIA_Secondary")
    if s2_root:
        s2_root.hide_render = True
        for ch in s2_root.children_recursive:
            ch.hide_render = True

    set_emissive("Mat_Scan_Cyan", (0.0, 0.72, 1.0, 1.0), 7.5)
    set_emissive("Mat_Fuel_Flow", (1.0, 0.14, 0.02, 1.0), 6.5)
    for idx in range(5):
        p = bpy.data.objects.get(f"Fuel_Surge_Pulse_{idx}")
        if p:
            p.location = (0.0, 0.46 + idx * 0.22, 0.565)
            p.scale = (1.35, 1.65, 1.35)
    # Full crisp Ferrari front wing + nose + glowing engine-bay X-ray with clean upper sky for headline
    point_camera((3.75, -2.45, 1.68), (0.0, 0.35, 0.78), lens=28.0)


def polish_kit_runtime() -> None:
    """Fast crystal-clear glass pipe, brighter studio cyclorama/lights, and reduced milky X-ray haze."""
    # 1. Replace heavy refractive glass transmission on Fuel_Glass_Pipe with crisp fast transparent Fresnel
    mg = bpy.data.materials.get("Mat_Fuel_Glass")
    if mg and mg.node_tree:
        nt = mg.node_tree
        nt.nodes.clear()
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        tr.inputs["Color"].default_value = (0.94, 0.98, 1.0, 1.0)
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (0.72, 0.92, 1.0, 1.0)
        em.inputs["Strength"].default_value = 0.85
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.30
        mx = nt.nodes.new("ShaderNodeMixShader")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(lw.outputs["Facing"], mx.inputs["Fac"])
        nt.links.new(tr.outputs["BSDF"], mx.inputs[1])
        nt.links.new(em.outputs["Emission"], mx.inputs[2])
        nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])

    # 2. Reduce milky white haze inside Body_PBR_Material X-ray emission so internal fuel rail pops!
    mb = bpy.data.materials.get("Body_PBR_Material")
    if mb and mb.node_tree:
        for n in mb.node_tree.nodes:
            if n.type == "EMISSION":
                n.inputs["Color"].default_value = (0.45, 0.82, 1.0, 1.0)
                n.inputs["Strength"].default_value = 0.42

    # 3. Brighten studio floor & cyclorama + eliminate dark ceiling horizon edge
    cyc = bpy.data.objects.get("Studio_Cyclorama")
    if cyc:
        cyc.scale = (1.1, 1.1, 2.4)
        cyc.location.z = 16.5
    mc = bpy.data.materials.get("Mat_Studio_Cyc")
    if mc and mc.node_tree:
        b = mc.node_tree.nodes.get("Principled BSDF")
        if b:
            b.inputs["Base Color"].default_value = (0.48, 0.52, 0.59, 1.0)
    mf = bpy.data.materials.get("Mat_Studio_Floor")
    if mf and mf.node_tree:
        for n in mf.node_tree.nodes:
            if n.type == "MIX" and n.data_type == "RGBA":
                n.inputs[7].default_value = (0.42, 0.45, 0.51, 1.0)

    # 4. Lift 3-point studio lights for crisp bright Ep 15 workshop punch
    for lname, mult in [("Key_Warm", 1.75), ("Fill_Cool", 1.85), ("Rim_Back", 1.65)]:
        lo = bpy.data.objects.get(lname)
        if lo and lo.data:
            lo.data.energy *= mult


def main() -> None:
    mode, shots_filter = parse_args()
    sched = json.loads(SCHEDULE_JSON.read_text(encoding="utf-8"))
    shot_map = {s["shot_id"]: s for s in sched["shots"]}

    bpy.ops.wm.open_mainfile(filepath=str(KIT_BLEND))
    scene = bpy.context.scene
    polish_kit_runtime()
    configure_optix_53(scene, mode)

    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    THUMB_RAW.parent.mkdir(parents=True, exist_ok=True)

    target_beats = [b for b in BEATS_3D if not shots_filter or b in shots_filter]

    if mode == "lookdev":
        stills = []
        for b in target_beats:
            s = shot_map[b]
            n_f = s["duration_frames"]
            mid = int(n_f * 0.58) if b == 6 else (n_f // 2)
            # For Beat 6, force a DARK strobe frame so we see the giant amber/crimson surge clearly!
            if b == 6:
                mid = (mid // 10) * 10 + 6
            setup_beat_frame(b, mid, n_f)
            out_p = QA_DIR / f"_look_b{b:02d}.png"
            scene.render.filepath = str(out_p)
            t0 = time.time()
            bpy.ops.render.render(write_still=True)
            print(f"Lookdev beat {b:2d} (f={mid}/{n_f}): {time.time() - t0:.2f}s")
            stills.append(out_p)
        setup_thumbnail()
        t_p = QA_DIR / "_look_thumb.png"
        scene.render.filepath = str(t_p)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"Lookdev thumb: {time.time() - t0:.2f}s")
        stills.append(t_p)
        print("LOOKDEV_DONE")

    elif mode == "render":
        for b in target_beats:
            s = shot_map[b]
            n_f = s["duration_frames"]
            out_dir = RENDERS_DIR / f"beat{b:02d}"
            out_dir.mkdir(parents=True, exist_ok=True)
            t_b = time.time()
            for f_i in range(n_f):
                out_f = out_dir / f"f_{f_i + 1:04d}.png"
                if out_f.exists() and out_f.stat().st_size > 10000:
                    continue
                setup_beat_frame(b, f_i, n_f)
                scene.render.filepath = str(out_f)
                bpy.ops.render.render(write_still=True)
            print(f"Rendered beat {b:2d} ({n_f}f) in {time.time() - t_b:.1f}s")

    elif mode == "thumb":
        setup_thumbnail()
        scene.render.filepath = str(THUMB_RAW)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"Saved thumb_raw_cycles.png in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
