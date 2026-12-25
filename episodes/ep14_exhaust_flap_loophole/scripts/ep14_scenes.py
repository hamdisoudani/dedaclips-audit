r"""
Episode 14 Blender 5.3.0 Scenes: "Why One Exhaust Pipe Hides a Door"
Follows Carbon Locked Blueprint (ep14_carbon_locked_blueprint.md) & skill.md v8.0:
- Lean RTX 4060 Cycles OptiX config: 1080x1920, 22 adaptive spp, max_bounces=6,
  AgX - Punchy, Motion Blur (0.35), Blender 5.3 scene.compositor_effects Bloom (Medium).
- ZERO banned nodes: NO ShaderNodeBevel, NO ShaderNodeAmbientOcclusion,
  NO Principled Volume, NO CompositorNodeLensdist, NO mat.use_nodes, NO deda_mascot.
- Decoupled Cam_Thumbnail vs Cam_S1 (78% macro fill, 0.65 m/s LINEAR push at f=1,
  MANIFOLD Boolean cutaway slicing open f=6..20 / <= 1.0s).
- Per-shot isolated animation (zero shared-rig/M4/hand keyframe collisions).
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep14_exhaust_flap_loophole")
KIT_BLEND = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep14\ep14_asset_kit.blend")
TEX_ROOT = r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep14\textures"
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
            shots_filter = [int(x) for x in argv[i].split(",") if x.strip()]
            i += 2
        else:
            i += 1
    return mode, shots_filter


def configure_ep14_lean_optix_53(scene: bpy.types.Scene, mode: str) -> None:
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

    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 4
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
    scene.view_settings.exposure = 0.0

    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    if mode == "thumb":
        scene.cycles.samples = 96
        scene.cycles.adaptive_threshold = 0.015
    else:
        scene.cycles.samples = 22
        scene.cycles.adaptive_threshold = 0.042

    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    scene.compositor_effects.clear()
    ef = scene.compositor_effects.new(name="Ep14LeanBloom")
    ng = bpy.data.node_groups.new("Ep14LeanBloomTree", "CompositorNodeTree")
    ng.interface.new_socket(name="Image", in_out="INPUT", socket_type="NodeSocketColor")
    ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")

    gi = ng.nodes.new("NodeGroupInput")
    glare = ng.nodes.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Quality"].default_value = "Medium"
    glare.inputs["Threshold"].default_value = 1.25
    glare.inputs["Smoothness"].default_value = 0.25
    glare.inputs["Strength"].default_value = 0.30
    glare.inputs["Size"].default_value = 0.55

    go = ng.nodes.new("NodeGroupOutput")
    ng.links.new(gi.outputs["Image"], glare.inputs["Image"])
    ng.links.new(glare.outputs["Image"], go.inputs["Image"])
    ef.node_group = ng
    ef.enable_for_render = True


def get_col(name: str) -> bpy.types.Collection:
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def link_to(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def set_tree_visible(obj: bpy.types.Object, visible: bool) -> None:
    obj.hide_render = not visible
    obj.hide_viewport = not visible
    for ch in obj.children_recursive:
        if ch.name in ("Diffuser_Slot_Cut", "Cutter_Pipe_Right"):
            ch.hide_render = True
            ch.hide_viewport = True
        else:
            ch.hide_render = not visible
            ch.hide_viewport = not visible


def clear_anim(obj_or_nt) -> None:
    if getattr(obj_or_nt, "animation_data", None):
        obj_or_nt.animation_data_clear()


def get_fcurves(action: bpy.types.Action):
    if hasattr(action, "layers") and len(action.layers) > 0:
        for layer in action.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    for fc in cb.fcurves:
                        yield fc
    elif hasattr(action, "fcurves"):
        for fc in action.fcurves:
            yield fc


def add_camera_noise(cam: bpy.types.Object, strength: float = 0.004, scale: float = 10.0) -> None:
    if not cam.animation_data or not cam.animation_data.action:
        cam.keyframe_insert("location", frame=1)
    for fc in get_fcurves(cam.animation_data.action):
        if fc.data_path == "location":
            m = fc.modifiers.new("NOISE")
            m.strength = strength
            m.scale = scale
            m.offset = fc.array_index * 17.3


def set_linear_key(obj: bpy.types.Object, data_path: str, frame: int) -> None:
    if not obj.animation_data or not obj.animation_data.action:
        return
    for fc in get_fcurves(obj.animation_data.action):
        if fc.data_path == data_path:
            for kp in fc.keyframe_points:
                if abs(kp.co[0] - frame) < 0.1:
                    kp.interpolation = "LINEAR"


def make_mat(name: str, base_rgba=(0.5, 0.5, 0.5, 1.0), metallic=0.0, roughness=0.4, emission_rgba=None, emission_strength=0.0) -> bpy.types.Material:
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = base_rgba
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission_rgba is not None and emission_strength > 0:
        bsdf.inputs["Emission Color"].default_value = emission_rgba
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return m


def ensure_ep14_pbr_materials() -> None:
    # 1. Clean surgical brushed silver titanium (zero rust blotches!)
    if "Mat_TitaniumClean" in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials["Mat_TitaniumClean"])
    m_ti = bpy.data.materials.new("Mat_TitaniumClean")
    nt_ti = m_ti.node_tree
    bsdf_ti = nt_ti.nodes["Principled BSDF"]
    bsdf_ti.inputs["Base Color"].default_value = (0.78, 0.83, 0.90, 1.0)
    bsdf_ti.inputs["Metallic"].default_value = 0.96
    tc_ti = nt_ti.nodes.new("ShaderNodeTexCoord")
    mp_ti = nt_ti.nodes.new("ShaderNodeMapping")
    mp_ti.inputs["Scale"].default_value = (4.0, 28.0, 28.0)
    ns_ti = nt_ti.nodes.new("ShaderNodeTexNoise")
    ns_ti.inputs["Scale"].default_value = 18.0
    ns_ti.inputs["Detail"].default_value = 5.0
    rmp_ti = nt_ti.nodes.new("ShaderNodeValToRGB")
    rmp_ti.color_ramp.elements[0].color = (0.14, 0.14, 0.14, 1)
    rmp_ti.color_ramp.elements[1].color = (0.26, 0.26, 0.26, 1)
    nt_ti.links.new(tc_ti.outputs["Object"], mp_ti.inputs["Vector"])
    nt_ti.links.new(mp_ti.outputs["Vector"], ns_ti.inputs["Vector"])
    nt_ti.links.new(ns_ti.outputs["Fac"], rmp_ti.inputs["Fac"])
    nt_ti.links.new(rmp_ti.outputs["Color"], bsdf_ti.inputs["Roughness"])

    # 2. Jet-black carbon soot (Metal048C) & gleaming machined gold brass (Metal049A)
    specs = [
        ("Mat_CarbonSoot", "Metal048C", "Metal048C", (0.004, 0.004, 0.005), 0.95, 0.52, 0.04, 3.2),
        ("Mat_MachinedBrass", "Metal049A", "Metal049A", (0.98, 0.78, 0.30), 0.55, 0.05, 0.97, 3.8),
    ]
    for mat_name, folder, prefix, tint, rough_mult, rough_add, metallic_val, box_scale in specs:
        if mat_name in bpy.data.materials:
            bpy.data.materials.remove(bpy.data.materials[mat_name])
        mat = bpy.data.materials.new(mat_name)
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        texcoord = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (box_scale, box_scale, box_scale)
        nt.links.new(texcoord.outputs["Object"], mapping.inputs["Vector"])

        def load_tex(suffix, colorspace="Non-Color"):
            p = os.path.join(TEX_ROOT, folder, f"{prefix}_2K-JPG_{suffix}.jpg")
            if not os.path.exists(p):
                return None
            img = bpy.data.images.load(p, check_existing=True)
            img.colorspace_settings.name = colorspace
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = img
            tn.projection = "BOX"
            tn.projection_blend = 0.25
            nt.links.new(mapping.outputs["Vector"], tn.inputs["Vector"])
            return tn

        col_n = load_tex("Color", "sRGB")
        if col_n:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs["B"].default_value = (*tint, 1.0)
            nt.links.new(col_n.outputs["Color"], mix.inputs["A"])
            nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

        bsdf.inputs["Metallic"].default_value = metallic_val
        rgh_n = load_tex("Roughness", "Non-Color")
        if rgh_n:
            math_m = nt.nodes.new("ShaderNodeMath")
            math_m.operation = "MULTIPLY_ADD"
            math_m.inputs[1].default_value = rough_mult
            math_m.inputs[2].default_value = rough_add
            math_m.use_clamp = True
            nt.links.new(rgh_n.outputs["Color"], math_m.inputs[0])
            nt.links.new(math_m.outputs["Value"], bsdf.inputs["Roughness"])

        nrm_n = load_tex("NormalGL", "Non-Color")
        if nrm_n:
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = 0.55
            nt.links.new(nrm_n.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


def make_flow_ribbon_mat(name: str, color_rgba: tuple[float, float, float, float], strength: float = 5.5, bands: float = 4.5) -> tuple[bpy.types.Material, bpy.types.Node, bpy.types.NodeTree]:
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = color_rgba
    em.inputs["Strength"].default_value = strength

    uv = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = bands
    wave.inputs["Distortion"].default_value = 1.8

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.45
    ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)

    fade_ramp = nt.nodes.new("ShaderNodeValToRGB")
    fade_ramp.color_ramp.elements[0].position = 0.0
    fade_ramp.color_ramp.elements[0].color = (0.20, 0.20, 0.20, 1)
    fade_ramp.color_ramp.elements[1].position = 0.85
    fade_ramp.color_ramp.elements[1].color = (1, 1, 1, 1)

    grad = nt.nodes.new("ShaderNodeMath")
    grad.operation = "MULTIPLY"

    nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(uv.outputs["UV"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["X"], fade_ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], grad.inputs[0])
    nt.links.new(fade_ramp.outputs["Color"], grad.inputs[1])
    nt.links.new(grad.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return m, mp, nt


def make_xray_mat(name: str, color=(0.0, 0.84, 1.0, 1.0), base_alpha=0.10) -> bpy.types.Material:
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = color
    em.inputs["Strength"].default_value = 2.8
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.32
    math_a = nt.nodes.new("ShaderNodeMath")
    math_a.operation = "MAXIMUM"
    math_a.inputs[1].default_value = base_alpha
    nt.links.new(lw.outputs["Fresnel"], math_a.inputs[0])
    nt.links.new(math_a.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return m


def add_bevel(obj: bpy.types.Object, width: float = 0.002, segs: int = 2) -> None:
    for p in obj.data.polygons:
        p.use_smooth = True
    bv = obj.modifiers.new("Bevel", "BEVEL")
    bv.width = width
    bv.segments = segs
    bv.limit_method = "ANGLE"
    wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    wn.keep_sharp = True


def create_curve_pipe(name: str, pts: list[tuple[float, float, float]], radius: float, mat: bpy.types.Material, col: bpy.types.Collection, res: int = 12) -> bpy.types.Object:
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = res
    curve.use_fill_caps = False
    sp = curve.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (p[0], p[1], p[2], 1.0)
    sp.use_endpoint_u = True
    sp.order_u = min(4, len(pts))
    obj = bpy.data.objects.new(name, curve)
    link_to(obj, col)
    obj.data.materials.append(mat)
    return obj


def instance_bolt(proto_name: str, name: str, loc, rot_deg, scale: float, mat, col) -> bpy.types.Object:
    proto = bpy.data.objects[proto_name]
    obj = bpy.data.objects.new(name, proto.data)
    obj.location = loc
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    obj.scale = (scale, scale, scale)
    link_to(obj, col)
    if mat:
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    return obj


def make_aim_cam(name: str, lens: float, loc: tuple[float, float, float], target_loc: tuple[float, float, float], fstop: float = 5.0, col: bpy.types.Collection | None = None):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.02
    cam_data.clip_end = 100.0
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = fstop

    cam = bpy.data.objects.new(name, cam_data)
    cam.location = loc
    tgt = bpy.data.objects.new(f"{name}_Target", None)
    tgt.location = target_loc
    target_col = col or bpy.context.scene.collection
    link_to(cam, target_col)
    link_to(tgt, target_col)
    cam_data.dof.focus_object = tgt

    trk = cam.constraints.new("TRACK_TO")
    trk.target = tgt
    trk.track_axis = "TRACK_NEGATIVE_Z"
    trk.up_axis = "UP_Y"
    return cam, tgt


def add_area_light(name: str, loc, rot_deg, energy: float, size: float, color=(1.0, 1.0, 1.0), col=None, spread_deg=65.0):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy
    ld.size = size
    ld.color = color
    ld.spread = math.radians(spread_deg)
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc
    lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    lo.visible_camera = False
    link_to(lo, col or bpy.context.scene.collection)
    return lo


def add_spot_light(name: str, loc, target_loc, energy: float, spot_deg: float, color=(1.0, 1.0, 1.0), col=None):
    ld = bpy.data.lights.new(name, type="SPOT")
    ld.energy = energy
    ld.spot_size = math.radians(spot_deg)
    ld.spot_blend = 0.45
    ld.shadow_soft_size = 0.06
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc
    d = Vector(target_loc) - Vector(loc)
    lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    lo.visible_camera = False
    link_to(lo, col or bpy.context.scene.collection)
    return lo


def make_translucent_fuse_mat(name: str, rgb: tuple[float, float, float]) -> bpy.types.Material:
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.14
    bsdf.inputs["Transmission Weight"].default_value = 0.42
    bsdf.inputs["IOR"].default_value = 1.49
    return m


def tune_m4_exhaust_materials() -> None:
    """Prevent pure mirror black crush on BMW M4 rear diffuser & quad chrome tailpipes."""
    overrides = {
        "ARm4_common_chrome": ((0.94, 0.96, 1.0, 1.0), 0.92, 0.18),
        "ARm4_common_black": ((0.09, 0.095, 0.11, 1.0), 0.25, 0.34),
        "ARm4_common_black.001": ((0.55, 0.58, 0.62, 1.0), 0.72, 0.24),
    }
    for mn, (col, met, rgh) in overrides.items():
        m = bpy.data.materials.get(mn)
        if m and getattr(m, "node_tree", None):
            bsdf = m.node_tree.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Base Color"].default_value = col
                bsdf.inputs["Metallic"].default_value = met
                bsdf.inputs["Roughness"].default_value = rgh


def move_obj_to_col(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    for ch in obj.children_recursive:
        for c in list(ch.users_collection):
            c.objects.unlink(ch)
        col.objects.link(ch)


def build_shared_studio(col: bpy.types.Collection):
    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0, 0, 0.0))
    floor = bpy.context.active_object
    floor.name = "Dyno_Floor"
    link_to(floor, col)

    m_floor = bpy.data.materials.new("Mat_DynoFloor")
    nt = m_floor.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.015, 0.018, 0.022, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.05
    texc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 7.5
    noise.inputs["Detail"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.16, 0.16, 0.16, 1)
    ramp.color_ramp.elements[1].color = (0.34, 0.34, 0.34, 1)
    nt.links.new(texc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Roughness"])
    floor.data.materials.append(m_floor)

    bm = bmesh.new()
    verts_bot, verts_top = [], []
    for i in range(25):
        ang = math.radians(-110 + i * (220 / 24))
        verts_bot.append(bm.verts.new((6.5 * math.sin(ang), 5.5 * math.cos(ang), -0.05)))
        verts_top.append(bm.verts.new((6.5 * math.sin(ang), 5.5 * math.cos(ang), 5.0)))
    for i in range(24):
        bm.faces.new((verts_bot[i], verts_bot[i + 1], verts_top[i + 1], verts_top[i]))
    me = bpy.data.meshes.new("Dyno_Cyclorama")
    bm.to_mesh(me)
    bm.free()
    cyc = bpy.data.objects.new("Dyno_Cyclorama", me)
    link_to(cyc, col)
    for p in cyc.data.polygons:
        p.use_smooth = True
    cyc.data.materials.append(make_mat("Mat_DarkCyclorama", (0.010, 0.012, 0.016, 1.0), metallic=0.0, roughness=0.90))

    world = bpy.context.scene.world
    if world and getattr(world, "node_tree", None):
        for node in world.node_tree.nodes:
            if node.type == "BACKGROUND":
                node.inputs["Strength"].default_value = 0.42

    return floor, cyc


def build_macro_exhaust_rig(col: bpy.types.Collection, origin_z: float = 0.55):
    root = bpy.data.objects.new("Macro_Exhaust_Rig", None)
    root.location = (0, 0, origin_z)
    link_to(root, col)

    m_ti = bpy.data.materials["Mat_TitaniumClean"]
    m_soot = bpy.data.materials["Mat_CarbonSoot"]
    m_brass = bpy.data.materials["Mat_MachinedBrass"]
    # Subtle anodized CNC machined cut-edge highlight (zero orange glow spilling onto silver bore!)
    m_cap = make_mat("Mat_CutCapOrange", (0.72, 0.24, 0.06, 1.0), metallic=0.82, roughness=0.28, emission_rgba=(0.85, 0.26, 0.05, 1.0), emission_strength=0.14)
    m_servo = make_mat("Mat_ServoBlack", (0.014, 0.016, 0.020, 1.0), metallic=0.25, roughness=0.38)
    m_carbon_diff = make_mat("Mat_CarbonDiffuser", (0.008, 0.009, 0.011, 1.0), metallic=0.14, roughness=0.44)
    m_dark_tip = make_mat("Mat_SootOuter", (0.014, 0.014, 0.016, 1.0), metallic=0.60, roughness=0.48)

    # Rear carbon diffuser shroud + lower aero strake valance (cleanly separated Z, zero bevel overlap)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.28, 0.01))
    diff = bpy.context.active_object
    diff.name = "Macro_Diffuser_Shroud"
    diff.scale = (0.76, 0.14, 0.34)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    link_to(diff, col)
    diff.parent = root
    add_bevel(diff, 0.008, 3)
    diff.data.materials.append(m_carbon_diff)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.07, -0.062))
    tray = bpy.context.active_object
    tray.name = "Diffuser_Lower_Tray"
    tray.scale = (0.42, 0.26, 0.012)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    link_to(tray, col)
    tray.parent = root
    add_bevel(tray, 0.002, 2)
    tray.data.materials.append(m_carbon_diff)

    for fx in (-0.135, -0.045, 0.045, 0.135):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(fx, 0.08, -0.142))
        fin = bpy.context.active_object
        fin.name = f"Diffuser_Strake_{fx:.3f}"
        fin.scale = (0.012, 0.25, 0.140)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        link_to(fin, col)
        fin.parent = root
        add_bevel(fin, 0.002, 2)
        fin.data.materials.append(m_carbon_diff)

    def make_hollow_barrel(name: str, x_pos: float, length: float, y_center: float, outer_r: float, wall: float, outer_mat, inner_mat=None):
        bpy.ops.mesh.primitive_cylinder_add(vertices=56, radius=outer_r, depth=length, location=(0, 0, 0))
        o = bpy.context.active_object
        o.name = name
        link_to(o, col)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        to_del = [f for f in bm.faces if abs(f.normal.z) > 0.7]
        bmesh.ops.delete(bm, geom=to_del, context="FACES")
        bm.to_mesh(o.data)
        bm.free()

        o.rotation_euler = (math.radians(90), 0, 0)
        o.location = (x_pos, y_center, 0.0)
        o.parent = root

        o.data.materials.append(outer_mat)
        if inner_mat:
            o.data.materials.append(inner_mat)
        sol = o.modifiers.new("Solidify", "SOLIDIFY")
        sol.thickness = wall
        sol.offset = -1.0
        sol.use_rim = True
        if inner_mat:
            sol.material_offset = 1
        for p in o.data.polygons:
            p.use_smooth = True
        return o

    # Left pipe (x = -0.088m): Soot-caked inner bore!
    pipe_L = make_hollow_barrel("Macro_Pipe_Left", -0.088, 0.64, 0.19, 0.056, 0.0045, m_dark_tip, m_soot)
    wn_L = pipe_L.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    wn_L.keep_sharp = True

    # Right pipe (x = +0.088m): inner_mat=None so Solidify uses pure Mat_TitaniumClean (slot 0); slot 1 reserved for cut_R!
    pipe_R = make_hollow_barrel("Macro_Pipe_Right", 0.088, 0.74, 0.24, 0.056, 0.0045, m_ti, None)
    pipe_R.data.materials.append(m_cap)

    # Flange hex bolts around both diffuser exhaust collars (BoltFactory hardware)
    for sx in (-0.088, 0.088):
        for ang_deg in (35, 145, 215, 325):
            ang = math.radians(ang_deg)
            bx = sx + 0.068 * math.cos(ang)
            bz = 0.0 + 0.068 * math.sin(ang)
            fb = instance_bolt("Proto_HexBolt_M10", f"FlangeBolt_{sx:.3f}_{ang_deg}", (bx, 0.205, bz), (90, 0, 0), 0.85, m_ti, col)
            fb.parent = root

    # Rolled front tips at y = -0.13m
    for sx, nm, mat_t in ((-0.088, "Tip_Lip_L", m_dark_tip), (0.088, "Tip_Lip_R", m_ti)):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.0535, minor_radius=0.0045, major_segments=48, minor_segments=14, location=(sx, -0.13, 0.0), rotation=(math.radians(90), 0, 0))
        lip = bpy.context.active_object
        lip.name = nm
        link_to(lip, col)
        lip.parent = root
        for p in lip.data.polygons:
            p.use_smooth = True
        lip.data.materials.append(mat_t)

    # Boolean cutaway cutter for Right pipe (create at origin, apply scale ONLY!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
    cut_R = bpy.context.active_object
    cut_R.name = "Cutter_Pipe_Right"
    cut_R.scale = (0.105, 0.30, 0.085)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    cut_R.location = (0.105, 0.025, 0.036)
    link_to(cut_R, col)
    cut_R.parent = root
    cut_R.display_type = "WIRE"
    cut_R.hide_render = True
    cut_R.hide_viewport = True
    cut_R.data.materials.append(m_cap)

    b_r = pipe_R.modifiers.new("Cutaway_R", "BOOLEAN")
    b_r.operation = "DIFFERENCE"
    b_r.solver = "MANIFOLD"
    b_r.object = cut_R
    wn_R = pipe_R.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    wn_R.keep_sharp = True

    # Machined Brass Butterfly Valve inside Right pipe at y = +0.06m
    valve_pivot = bpy.data.objects.new("Valve_Pivot", None)
    valve_pivot.location = (0.088, 0.060, 0.0)
    link_to(valve_pivot, col)
    valve_pivot.parent = root

    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.049, depth=0.005, location=(0, 0, 0), rotation=(math.radians(90), 0, 0))
    disc = bpy.context.active_object
    disc.name = "Butterfly_Brass_Disc"
    link_to(disc, col)
    disc.parent = valve_pivot
    add_bevel(disc, 0.0008, 2)
    disc.data.materials.append(m_brass)

    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.0045, depth=0.145, location=(0, 0, 0.025))
    spindle = bpy.context.active_object
    spindle.name = "Butterfly_Spindle"
    link_to(spindle, col)
    spindle.parent = valve_pivot
    spindle.data.materials.append(m_ti)

    for k in range(4):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.011, minor_radius=0.0018, location=(0.088, 0.060, 0.068 + k * 0.004))
        spr = bpy.context.active_object
        spr.name = f"Valve_Spring_{k}"
        link_to(spr, col)
        spr.parent = root
        spr.data.materials.append(m_ti)

    # Bosch-style PWM Servo Actuator above spindle (z = +0.112m)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.088, 0.060, 0.112))
    servo = bpy.context.active_object
    servo.name = "Valve_PWM_Servo"
    servo.scale = (0.072, 0.066, 0.044)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    link_to(servo, col)
    servo.parent = root
    add_bevel(servo, 0.004, 2)
    servo.data.materials.append(m_servo)

    for bx, by in ((0.062, 0.036), (0.114, 0.036), (0.088, 0.084)):
        b = instance_bolt("Proto_AllenCap_M6", f"ServoBolt_{bx:.3f}", (bx, by, 0.136), (0, 0, 0), 0.75, m_ti, col)
        b.parent = root

    bpy.ops.mesh.primitive_torus_add(major_radius=0.061, minor_radius=0.008, major_segments=40, minor_segments=12, location=(0.088, 0.19, 0.0), rotation=(math.radians(90), 0, 0))
    vband = bpy.context.active_object
    vband.name = "VBand_Clamp_R"
    link_to(vband, col)
    vband.parent = root
    vband.data.materials.append(m_ti)
    vb_bolt = instance_bolt("Proto_HexBolt_M10", "VBand_Bolt_R", (0.153, 0.19, 0.018), (0, 90, 0), 1.1, m_ti, col)
    vb_bolt.parent = root

    m_flow_L, mp_L, nt_L = make_flow_ribbon_mat("Mat_Flow_Left", (1.0, 0.34, 0.07, 1.0), strength=4.8, bands=4.8)
    m_flow_R, mp_R, nt_R = make_flow_ribbon_mat("Mat_Flow_Right", (1.0, 0.28, 0.04, 1.0), strength=6.8, bands=5.2)

    flow_L = create_curve_pipe("Flow_Left_Plume", [(-0.088, 0.42, 0.0), (-0.088, 0.08, 0.0), (-0.088, -0.24, 0.008)], 0.024, m_flow_L, col)
    flow_L.parent = root
    flow_R = create_curve_pipe("Flow_Right_Plume", [(0.088, 0.46, 0.0), (0.088, 0.08, 0.0), (0.088, -0.26, 0.008)], 0.025, m_flow_R, col)
    flow_R.parent = root

    return {
        "root": root,
        "cut_R": cut_R,
        "valve_pivot": valve_pivot,
        "flow_L": flow_L,
        "flow_R": flow_R,
        "mp_L": mp_L,
        "mp_R": mp_R,
        "nt_L": nt_L,
        "nt_R": nt_R,
    }


def keyframe_rig_for_shot(sid: int, rig: dict, sched: dict, dur: int) -> None:
    """Isolated per-shot animation on shared rig so shots NEVER overwrite each other."""
    cut = rig["cut_R"]
    vp = rig["valve_pivot"]
    mp_L, nt_L = rig["mp_L"], rig["nt_L"]
    mp_R, nt_R = rig["mp_R"], rig["nt_R"]
    for obj in (cut, vp, nt_L, nt_R):
        clear_anim(obj)

    if sid == 1:
        cut.location = (0.105, 0.025, 0.145)
        cut.keyframe_insert("location", frame=1)
        cut.keyframe_insert("location", frame=4)
        cut.location = (0.105, 0.025, 0.036)
        cut.keyframe_insert("location", frame=19)
        cut.keyframe_insert("location", frame=dur)
        vp.rotation_euler = (0, 0, math.radians(15))
        mp_L.inputs["Location"].default_value = (0.0, 0, 0)
        mp_L.inputs["Location"].keyframe_insert("default_value", frame=1)
        mp_L.inputs["Location"].default_value = (-1.8, 0, 0)
        mp_L.inputs["Location"].keyframe_insert("default_value", frame=dur)
    elif sid == 3:
        cut.location = (0.105, -0.18, 0.036)
        cut.keyframe_insert("location", frame=1)
        cut.location = (0.105, 0.025, 0.036)
        cut.keyframe_insert("location", frame=min(48, dur - 24))
        cut.keyframe_insert("location", frame=dur)
        tf = int(sched.get("trapdoorShot3LocalFrame", 79))
        vp.rotation_euler = (0, 0, math.radians(12))
        vp.keyframe_insert("rotation_euler", frame=1)
        vp.keyframe_insert("rotation_euler", frame=max(49, tf - 6))
        vp.rotation_euler = (0, 0, math.radians(24))
        vp.keyframe_insert("rotation_euler", frame=tf)
        vp.rotation_euler = (0, 0, math.radians(12))
        vp.keyframe_insert("rotation_euler", frame=min(dur, tf + 6))
    elif sid == 4:
        cut.location = (0.105, 0.025, 0.036)
        vp.rotation_euler = (0, 0, math.radians(40))
    elif sid == 5:
        cut.location = (0.105, 0.025, 0.036)
        slam_f = int(sched.get("slamShutShot5LocalFrame", 29))
        blast_f = int(sched.get("blastOpenShot5LocalFrame", 73))
        vp.rotation_euler = (0, 0, math.radians(55))
        vp.keyframe_insert("rotation_euler", frame=1)
        vp.keyframe_insert("rotation_euler", frame=max(2, slam_f - 6))
        vp.rotation_euler = (0, 0, 0)
        vp.keyframe_insert("rotation_euler", frame=slam_f)
        vp.keyframe_insert("rotation_euler", frame=max(slam_f + 2, blast_f - 6))
        vp.rotation_euler = (0, 0, math.radians(90))
        vp.keyframe_insert("rotation_euler", frame=blast_f)
        vp.keyframe_insert("rotation_euler", frame=dur)
        mp_L.inputs["Location"].default_value = (0.0, 0, 0)
        mp_L.inputs["Location"].keyframe_insert("default_value", frame=1)
        mp_L.inputs["Location"].default_value = (-3.2, 0, 0)
        mp_L.inputs["Location"].keyframe_insert("default_value", frame=dur)
        mp_R.inputs["Location"].default_value = (0.0, 0, 0)
        mp_R.inputs["Location"].keyframe_insert("default_value", frame=1)
        mp_R.inputs["Location"].default_value = (-3.6, 0, 0)
        mp_R.inputs["Location"].keyframe_insert("default_value", frame=dur)
    elif sid == 6:
        # Retract cutaway cleanly across final 14 frames so final frame matches uncut Frame 0 loop!
        cut.location = (0.098, 0.06, 0.042)
        cut.keyframe_insert("location", frame=133)
        cut.keyframe_insert("location", frame=max(140, dur - 16))
        cut.location = (0.105, 0.025, 0.145)
        cut.keyframe_insert("location", frame=dur)
        vp.rotation_euler = (0, 0, math.radians(90))
        vp.keyframe_insert("rotation_euler", frame=133)
        vp.keyframe_insert("rotation_euler", frame=max(140, dur - 18))
        vp.rotation_euler = (0, 0, math.radians(15))
        vp.keyframe_insert("rotation_euler", frame=dur)
        mp_L.inputs["Location"].default_value = (0.0, 0, 0)
        mp_L.inputs["Location"].keyframe_insert("default_value", frame=133)
        mp_L.inputs["Location"].default_value = (-1.6, 0, 0)
        mp_L.inputs["Location"].keyframe_insert("default_value", frame=dur)
        mp_R.inputs["Location"].default_value = (0.0, 0, 0)
        mp_R.inputs["Location"].keyframe_insert("default_value", frame=133)
        mp_R.inputs["Location"].default_value = (-1.6, 0, 0)
        mp_R.inputs["Location"].keyframe_insert("default_value", frame=dur)


def setup_shot1(rig, shared_lights_col: bpy.types.Collection, dur: int):
    # Frame 1: 50mm @ (-0.18, -0.74, 0.51) aiming (0.00, 0.00, 0.52) -> ~72% vertical fill, ZERO horizontal rim clipping!
    # Frame 1->25 (1.00s): moves 0.542m -> 0.542 m/s LINEAR >= 0.45 m/s!
    cam_s1, tgt_s1 = make_aim_cam("Cam_S1", 50.0, (-0.18, -0.74, 0.51), (0.00, 0.00, 0.52), fstop=5.6, col=shared_lights_col)
    cam_s1.location = (-0.18, -0.74, 0.51)
    tgt_s1.location = (0.00, 0.00, 0.52)
    cam_s1.data.lens = 50.0
    cam_s1.keyframe_insert("location", frame=1)
    tgt_s1.keyframe_insert("location", frame=1)
    cam_s1.data.keyframe_insert("lens", frame=1)

    cam_s1.location = (0.15, -0.34, 0.71)
    tgt_s1.location = (0.05, 0.03, 0.56)
    cam_s1.data.lens = 48.0
    cam_s1.keyframe_insert("location", frame=25)
    tgt_s1.keyframe_insert("location", frame=25)
    cam_s1.data.keyframe_insert("lens", frame=25)

    cam_s1.location = (0.18, -0.29, 0.67)
    tgt_s1.location = (0.09, 0.04, 0.56)
    cam_s1.data.lens = 46.0
    cam_s1.keyframe_insert("location", frame=dur)
    tgt_s1.keyframe_insert("location", frame=dur)
    cam_s1.data.keyframe_insert("lens", frame=dur)

    set_linear_key(cam_s1, "location", 1)
    set_linear_key(tgt_s1, "location", 1)
    add_camera_noise(cam_s1, strength=0.003, scale=9.0)

    cam_th, _ = make_aim_cam("Cam_Thumbnail", 48.0, (0.02, -0.64, 0.66), (0.00, 0.01, 0.61), fstop=6.3, col=shared_lights_col)

    # Put S1 lighting on Shared_Exhaust_Rig so Shot 1 Frame 0 AND Shot 6 final loop frames share 100% identical illumination!
    # Also isolate Left soot spot vs crisp cool white/cyan on spotless Right silver pipe (ZERO orange spill inside Right bore!)
    add_area_light("S1_KeyTop", (0.12, -0.40, 1.38), (28, 0, 8), 11.0, 0.90, (0.94, 0.97, 1.0), shared_lights_col)
    add_spot_light("S1_LeftSootSpot", (-0.34, -0.32, 0.62), (-0.09, 0.0, 0.55), 4.2, 36.0, (1.0, 0.48, 0.16), shared_lights_col)
    add_area_light("S1_RightSilverKey", (0.58, -0.36, 0.66), (72, 0, 52), 14.0, 0.55, (0.86, 0.94, 1.0), shared_lights_col)
    add_spot_light("S1_BrassSpot", (0.14, -0.22, 0.95), (0.09, 0.06, 0.55), 7.0, 32.0, (1.0, 0.92, 0.78), shared_lights_col)
    return cam_s1, cam_th


def setup_shot2(col: bpy.types.Collection, dur: int):
    m4 = bpy.data.objects["Asset_BMWM4"]
    hand = bpy.data.objects["Asset_GlovedHand"]
    wrench = bpy.data.objects["combination_wrench"]

    for o in m4.children_recursive:
        if o.type == "MESH" and o.data:
            for m in o.data.materials:
                if not m or not getattr(m, "node_tree", None):
                    continue
                bsdf = m.node_tree.nodes.get("Principled BSDF")
                if not bsdf:
                    continue
                if "taillight" in m.name.lower() or "headsignal" in m.name.lower():
                    bsdf.inputs["Emission Color"].default_value = (1.0, 0.06, 0.03, 1.0)
                    bsdf.inputs["Emission Strength"].default_value = 3.5

    # Soft feathered steam shader (Facing^2.4 * Noise -> radial fade to 0.0 alpha, zero hard ball outlines!)
    m_vapor = bpy.data.materials.new("Mat_VaporMist")
    nt_v = m_vapor.node_tree
    bsdf_v = nt_v.nodes["Principled BSDF"]
    bsdf_v.inputs["Base Color"].default_value = (0.88, 0.94, 1.0, 1.0)
    bsdf_v.inputs["Roughness"].default_value = 0.95
    lw_v = nt_v.nodes.new("ShaderNodeLayerWeight")
    lw_v.inputs["Blend"].default_value = 0.42
    inv_v = nt_v.nodes.new("ShaderNodeMath")
    inv_v.operation = "SUBTRACT"
    inv_v.inputs[0].default_value = 1.0
    nt_v.links.new(lw_v.outputs["Facing"], inv_v.inputs[1])
    pw_v = nt_v.nodes.new("ShaderNodeMath")
    pw_v.operation = "POWER"
    pw_v.inputs[1].default_value = 2.4
    nt_v.links.new(inv_v.outputs["Value"], pw_v.inputs[0])
    tc_v = nt_v.nodes.new("ShaderNodeTexCoord")
    ns_v = nt_v.nodes.new("ShaderNodeTexNoise")
    ns_v.inputs["Scale"].default_value = 6.5
    ns_v.inputs["Detail"].default_value = 4.0
    nt_v.links.new(tc_v.outputs["Object"], ns_v.inputs["Vector"])
    mul_v = nt_v.nodes.new("ShaderNodeMath")
    mul_v.operation = "MULTIPLY"
    nt_v.links.new(pw_v.outputs["Value"], mul_v.inputs[0])
    nt_v.links.new(ns_v.outputs["Fac"], mul_v.inputs[1])
    rmp_v = nt_v.nodes.new("ShaderNodeValToRGB")
    rmp_v.color_ramp.elements[0].position = 0.14
    rmp_v.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1)
    rmp_v.color_ramp.elements[1].position = 0.62
    rmp_v.color_ramp.elements[1].color = (0.36, 0.36, 0.36, 1)
    nt_v.links.new(mul_v.outputs["Value"], rmp_v.inputs["Fac"])
    nt_v.links.new(rmp_v.outputs["Color"], bsdf_v.inputs["Alpha"])

    # Emit from screen-LEFT M4 tailpipe (x = +0.35 in BMW space looking -Y, z = 0.31 real chrome pipe height!)
    v_puffs = []
    for k in range(22):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.048 + 0.014 * (k % 3), location=(0.35, 2.34, 0.31))
        pf = bpy.context.active_object
        pf.name = f"VaporPuff_{k}"
        link_to(pf, col)
        pf.data.materials.append(m_vapor)
        for p in pf.data.polygons:
            p.use_smooth = True
        v_puffs.append(pf)

    for f in range(1, 96, 5):
        for k, pf in enumerate(v_puffs):
            phase = ((f / 24.0) * 0.90 + k / len(v_puffs)) % 1.0
            pf.location = (
                0.35 + 0.09 * phase + 0.025 * math.sin(k * 2.1 + phase * 6.0),
                2.32 + 0.92 * phase,
                0.31 + 0.36 * (phase ** 1.15) + 0.018 * math.cos(k),
            )
            sc = 0.65 + 1.45 * phase
            pf.scale = (sc * 0.85, sc * 1.45, sc * 0.95)
            pf.keyframe_insert("location", frame=f)
            pf.keyframe_insert("scale", frame=f)

    cam2a, _ = make_aim_cam("Cam_S2_A", 38.0, (-0.22, 4.95, 0.56), (0.0, 2.28, 0.42), fstop=4.5, col=col)
    cam2a.location = (-0.24, 4.95, 0.56)
    cam2a.keyframe_insert("location", frame=1)
    cam2a.location = (0.14, 4.22, 0.52)
    cam2a.keyframe_insert("location", frame=82)
    set_linear_key(cam2a, "location", 1)

    cam2b, _ = make_aim_cam("Cam_S2_B", 44.0, (-0.58, 3.38, 0.56), (-0.34, 2.08, 0.34), fstop=5.0, col=col)
    cam2b.location = (-0.60, 3.44, 0.56)
    cam2b.keyframe_insert("location", frame=83)
    cam2b.location = (-0.48, 3.12, 0.48)
    cam2b.keyframe_insert("location", frame=dur)
    set_linear_key(cam2b, "location", 83)

    # Glowing Fresnel X-Ray bumper + hollow cutaway titanium valve assembly tucked INSIDE bumper (y = 1.98)!
    m_xray = make_xray_mat("Mat_XRay_Bumper", (0.0, 0.88, 1.0, 1.0), base_alpha=0.14)
    bumper_parts = [o for o in m4.children_recursive if o.type == "MESH" and ("bumper_r" in o.name.lower() or "rear_diffuser" in o.name.lower())]
    saved_mats = {o.name: list(o.data.materials) for o in bumper_parts}

    m_ti = bpy.data.materials["Mat_TitaniumClean"]
    m_brass = bpy.data.materials["Mat_MachinedBrass"]
    xray_valve_grp = bpy.data.objects.new("S2_XRay_InnerValve", None)
    xray_valve_grp.location = (-0.34, 1.96, 0.32)
    link_to(xray_valve_grp, col)

    # Hollow inner titanium barrel (open Z ends -> zero protruding silver cap ball!)
    bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=0.044, depth=0.34, location=(0, 0, 0))
    xr_pipe = bpy.context.active_object
    xr_pipe.name = "S2_Inner_TiPipe"
    link_to(xr_pipe, col)
    bm_xr = bmesh.new()
    bm_xr.from_mesh(xr_pipe.data)
    bmesh.ops.delete(bm_xr, geom=[f for f in bm_xr.faces if abs(f.normal.z) > 0.7], context="FACES")
    bm_xr.to_mesh(xr_pipe.data)
    bm_xr.free()
    xr_pipe.rotation_euler = (math.radians(90), 0, 0)
    xr_pipe.parent = xray_valve_grp
    sol_xr = xr_pipe.modifiers.new("Solidify", "SOLIDIFY")
    sol_xr.thickness = 0.004
    sol_xr.offset = -1.0
    for p in xr_pipe.data.polygons:
        p.use_smooth = True
    xr_pipe.data.materials.append(m_ti)

    bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.041, depth=0.008, location=(0, 0.06, 0), rotation=(math.radians(72), 0, math.radians(24)))
    xr_flap = bpy.context.active_object
    xr_flap.name = "S2_Inner_BrassFlap"
    link_to(xr_flap, col)
    xr_flap.parent = xray_valve_grp
    xr_flap.data.materials.append(m_brass)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.06, 0.085))
    xr_act = bpy.context.active_object
    xr_act.name = "S2_Inner_Servo"
    xr_act.scale = (0.058, 0.050, 0.038)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    link_to(xr_act, col)
    xr_act.parent = xray_valve_grp
    add_bevel(xr_act, 0.003, 2)
    xr_act.data.materials.append(m_ti)

    add_area_light("S2_CoolKey", (-1.1, 4.2, 2.2), (55, 0, -25), 110.0, 1.8, (0.72, 0.88, 1.0), col)
    add_area_light("S2_WarmRim", (1.2, 3.6, 1.4), (65, 0, 35), 75.0, 1.2, (1.0, 0.78, 0.55), col)
    add_area_light("S2_TailpipeRim", (0.0, 3.65, 0.34), (82, 0, 0), 280.0, 1.8, (0.86, 0.93, 1.0), col)
    add_spot_light("S2_DiffuserSpot", (-0.42, 3.85, 0.85), (0.0, 2.32, 0.33), 240.0, 56.0, (0.94, 0.97, 1.0), col)
    xr_spot = add_spot_light("S2_XRayInnerSpot", (-0.52, 2.65, 0.55), (-0.34, 2.02, 0.34), 260.0, 52.0, (1.0, 0.90, 0.65), col)

    def restore_mats():
        for o in bumper_parts:
            o.data.materials.clear()
            for m in saved_mats[o.name]:
                o.data.materials.append(m)

    def configure_hand_s2():
        clear_anim(hand)
        clear_anim(wrench)
        hand.parent = None
        # Real 1:1 scale relative to 2.02m BMW M4!
        hand.scale = (0.068, 0.068, 0.068)
        wrench.parent = hand
        wrench.scale = (4.2, 4.2, 4.2)
        wrench.location = (-0.25, -0.35, -0.45)
        wrench.rotation_euler = (math.radians(78), math.radians(12), math.radians(22))
        for fr, loc, rot in [
            (83, (-0.58, 2.68, 0.35), (-72, 12, 155)),
            (94, (-0.39, 2.48, 0.34), (-78, 16, 148)),
            (102, (-0.44, 2.55, 0.35), (-72, 12, 155)),
            (110, (-0.39, 2.48, 0.34), (-78, 16, 148)),
            (122, (-0.65, 2.74, 0.32), (-68, 10, 160)),
        ]:
            hand.location = loc
            hand.rotation_euler = tuple(math.radians(a) for a in rot)
            hand.keyframe_insert("location", frame=fr)
            hand.keyframe_insert("rotation_euler", frame=fr)

    def per_frame_shot2(local_f: int):
        xray_on = local_f >= 128
        show_tap = 83 <= local_f <= 122
        set_tree_visible(hand, show_tap)
        set_tree_visible(wrench, show_tap)
        set_tree_visible(xray_valve_grp, xray_on)
        xr_spot.hide_render = not xray_on
        for o in bumper_parts:
            o.data.materials.clear()
            if xray_on:
                o.data.materials.append(m_xray)
            else:
                for m in saved_mats[o.name]:
                    o.data.materials.append(m)
        return cam2a if local_f <= 82 else cam2b

    return per_frame_shot2, restore_mats, configure_hand_s2


def setup_shot3(col: bpy.types.Collection, dur: int):
    mid_f = min(48, dur // 2)
    cam3, tgt3 = make_aim_cam("Cam_S3", 50.0, (0.34, -0.26, 0.66), (0.09, 0.02, 0.56), fstop=5.6, col=col)
    cam3.location = (0.34, -0.28, 0.66)
    tgt3.location = (0.09, -0.04, 0.56)
    cam3.keyframe_insert("location", frame=1)
    tgt3.keyframe_insert("location", frame=1)

    cam3.location = (0.31, -0.18, 0.67)
    tgt3.location = (0.09, 0.05, 0.56)
    cam3.keyframe_insert("location", frame=mid_f)
    tgt3.keyframe_insert("location", frame=mid_f)

    cam3.data.lens = 50.0
    cam3.data.keyframe_insert("lens", frame=mid_f)
    cam3.data.lens = 58.0
    cam3.data.keyframe_insert("lens", frame=min(dur, mid_f + 12))
    cam3.location = (0.29, -0.18, 0.66)
    tgt3.location = (0.09, 0.05, 0.56)
    cam3.keyframe_insert("location", frame=dur)
    tgt3.keyframe_insert("location", frame=dur)
    set_linear_key(cam3, "location", 1)

    add_spot_light("S3_BrassKey", (0.36, -0.18, 1.02), (0.09, 0.05, 0.55), 11.0, 38.0, (1.0, 0.92, 0.78), col)
    add_area_light("S3_Rim", (-0.45, -0.15, 0.75), (75, 0, -65), 10.0, 0.55, (0.82, 0.92, 1.0), col)
    return cam3


def setup_shot4(col: bpy.types.Collection, dur: int):
    m4 = bpy.data.objects["Asset_BMWM4"]
    mic = bpy.data.objects["Asset_NoiseMic"]
    harness = bpy.data.objects["Asset_WiringHarness"]

    mic.location = (1.30, 1.75, 0.0)
    mic.rotation_euler = (0, 0, math.radians(-115))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.025, location=(1.26, 1.72, 1.24))
    led = bpy.context.active_object
    led.name = "Mic_Status_LED"
    link_to(led, col)
    led.data.materials.append(make_mat("Mat_MicLED", (0.0, 1.0, 0.46, 1.0), emission_rgba=(0.0, 1.0, 0.46, 1.0), emission_strength=6.0))

    m_stripe = make_mat("Mat_TestStripe", (0.95, 0.72, 0.12, 1.0), roughness=0.45, emission_rgba=(0.95, 0.72, 0.12, 1.0), emission_strength=1.2)
    for sx in (-1.35, 1.35):
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(sx, 0.0, 0.004))
        st = bpy.context.active_object
        st.name = f"ISO_Stripe_{sx:.1f}"
        st.scale = (0.08, 11.0, 1.0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        link_to(st, col)
        st.data.materials.append(m_stripe)

    split_f = 84
    cam4a, _ = make_aim_cam("Cam_S4_A", 34.0, (2.65, 4.35, 1.24), (0.25, 0.35, 0.65), fstop=5.0, col=col)
    cam4a.location = (2.70, 4.45, 1.26)
    cam4a.keyframe_insert("location", frame=1)
    cam4a.location = (2.40, 3.85, 1.14)
    cam4a.keyframe_insert("location", frame=split_f)
    set_linear_key(cam4a, "location", 1)

    # Finned Cast-Aluminum Bosch-style ECU Housing (zero bare green primitive_cube!)
    m_ti = bpy.data.materials["Mat_TitaniumClean"]
    m_servo = bpy.data.materials.get("Mat_ServoBlack") or make_mat("Mat_ServoBlack2", (0.015, 0.018, 0.022, 1.0), roughness=0.38)
    m_pcb = make_mat("Mat_ECUPCB", (0.02, 0.20, 0.12, 1.0), metallic=0.20, roughness=0.30)

    ecu_root = bpy.data.objects.new("ECU_Bosch_Housing", None)
    ecu_root.location = (-0.18, 0.25, 0.87)
    link_to(ecu_root, col)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
    ecu = bpy.context.active_object
    ecu.name = "ECU_Module_PCB"
    ecu.scale = (0.175, 0.145, 0.032)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    link_to(ecu, col)
    ecu.parent = ecu_root
    add_bevel(ecu, 0.004, 2)
    ecu.data.materials.append(m_ti)

    # Cooling fins along top of cast-aluminum ECU housing
    for fy in (-0.048, -0.024, 0.0, 0.024, 0.048):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, fy, 0.020))
        rib = bpy.context.active_object
        rib.name = f"ECU_Fin_{fy:.3f}"
        rib.scale = (0.150, 0.008, 0.010)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        link_to(rib, col)
        rib.parent = ecu_root
        add_bevel(rib, 0.001, 2)
        rib.data.materials.append(m_ti)

    # Anodized dark Molex connector header on front-right edge + recessed green circuit badge + 4 M6 corner bolts
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.068, -0.056, -0.004))
    hdr = bpy.context.active_object
    hdr.name = "ECU_Molex_Header"
    hdr.scale = (0.046, 0.038, 0.022)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    link_to(hdr, col)
    hdr.parent = ecu_root
    add_bevel(hdr, 0.002, 2)
    hdr.data.materials.append(m_servo)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.035, -0.040, 0.017))
    badge = bpy.context.active_object
    badge.name = "ECU_PCB_Badge"
    badge.scale = (0.052, 0.030, 0.004)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    link_to(badge, col)
    badge.parent = ecu_root
    badge.data.materials.append(m_pcb)

    for bx, by in ((-0.072, -0.058), (0.072, -0.058), (-0.072, 0.058), (0.072, 0.058)):
        eb = instance_bolt("Proto_AllenCap_M6", f"ECU_Bolt_{bx:.3f}_{by:.3f}", (bx, by, 0.018), (0, 0, 0), 0.72, m_servo, col)
        eb.parent = ecu_root

    # Route braided loom sheath slightly behind/beside glowing cyan ECU CAN signal so BOTH read crisply!
    set_tree_visible(harness, False)
    sheath = create_curve_pipe(
        "ECU_Braided_Loom",
        [(-0.135, 0.215, 0.87), (-0.085, 0.190, 0.79), (-0.015, 0.140, 0.72), (0.065, 0.082, 0.67)],
        0.007, m_servo, col,
    )

    m_pulse, mp_pulse, nt_pulse = make_flow_ribbon_mat("Mat_ECUPulse", (0.0, 0.90, 1.0, 1.0), strength=8.5, bands=6.5)
    wire_pulse = create_curve_pipe(
        "ECU_Signal_Wire",
        [(-0.105, 0.188, 0.86), (-0.045, 0.138, 0.78), (0.032, 0.098, 0.71), (0.090, 0.058, 0.67)],
        0.0085, m_pulse, col,
    )
    mp_pulse.inputs["Location"].default_value = (0.0, 0, 0)
    mp_pulse.inputs["Location"].keyframe_insert("default_value", frame=split_f + 1)
    mp_pulse.inputs["Location"].default_value = (-2.6, 0, 0)
    mp_pulse.inputs["Location"].keyframe_insert("default_value", frame=dur)

    cam4b, tgt4b = make_aim_cam("Cam_S4_B", 46.0, (0.48, -0.44, 0.96), (-0.04, 0.15, 0.72), fstop=5.0, col=col)
    cam4b.location = (0.48, -0.48, 0.98)
    tgt4b.location = (-0.10, 0.20, 0.80)
    cam4b.keyframe_insert("location", frame=split_f + 1)
    tgt4b.keyframe_insert("location", frame=split_f + 1)

    cam4b.location = (0.38, -0.32, 0.82)
    tgt4b.location = (0.06, 0.08, 0.64)
    cam4b.keyframe_insert("location", frame=dur)
    tgt4b.keyframe_insert("location", frame=dur)
    set_linear_key(cam4b, "location", split_f + 1)

    add_area_light("S4_Top", (0.0, 0.4, 2.8), (15, 0, 0), 85.0, 2.2, (0.90, 0.95, 1.0), col)
    add_area_light("S4_Cyan", (0.6, -0.5, 1.0), (70, 0, 35), 16.0, 0.8, (0.0, 0.85, 1.0), col)

    def configure_m4_s4():
        clear_anim(m4)
        m4.location = (0.0, -1.8, 0.0)
        m4.keyframe_insert("location", frame=1)
        m4.location = (0.0, 1.6, 0.0)
        m4.keyframe_insert("location", frame=split_f)
        set_linear_key(m4, "location", 1)

    def per_frame_shot4(local_f: int, rig: dict):
        is_lane = local_f <= split_f
        set_tree_visible(m4, is_lane)
        set_tree_visible(mic, is_lane)
        led.hide_render = not is_lane
        set_tree_visible(ecu_root, not is_lane)
        set_tree_visible(harness, False)
        sheath.hide_render = is_lane
        wire_pulse.hide_render = is_lane
        set_tree_visible(rig["root"], not is_lane)
        rig["flow_L"].hide_render = True
        rig["flow_R"].hide_render = True
        return cam4a if is_lane else cam4b

    return per_frame_shot4, configure_m4_s4


def setup_shot5(rig, col: bpy.types.Collection, sched: dict, dur: int):
    blast_f = int(sched.get("blastOpenShot5LocalFrame", 73))

    cam5, tgt5 = make_aim_cam("Cam_S5", 48.0, (0.18, -0.56, 0.68), (0.01, 0.04, 0.55), fstop=5.6, col=col)
    cam5.location = (0.16, -0.58, 0.68)
    tgt5.location = (0.00, 0.04, 0.55)
    cam5.keyframe_insert("location", frame=1)
    tgt5.keyframe_insert("location", frame=1)

    cam5.location = (0.22, -0.44, 0.63)
    tgt5.location = (0.04, 0.06, 0.55)
    cam5.keyframe_insert("location", frame=50)
    tgt5.keyframe_insert("location", frame=50)

    cam5.location = (0.14, -0.58, 0.60)
    tgt5.location = (0.01, 0.02, 0.55)
    cam5.keyframe_insert("location", frame=dur)
    tgt5.keyframe_insert("location", frame=dur)
    set_linear_key(cam5, "location", 1)
    add_camera_noise(cam5, strength=0.008, scale=14.0)

    add_area_light("S5_Key", (0.10, -0.40, 1.32), (32, 0, 10), 12.0, 0.85, (0.94, 0.96, 1.0), col)
    add_area_light("S5_FireRim", (0.55, -0.35, 0.65), (75, 0, 50), 10.0, 0.50, (1.0, 0.52, 0.22), col)

    def per_frame_shot5(local_f: int):
        rig["flow_L"].hide_render = False
        rig["flow_R"].hide_render = local_f < blast_f
        return cam5

    return per_frame_shot5


def setup_shot6(rig, col: bpy.types.Collection, sched: dict, dur: int):
    hand = bpy.data.objects["Asset_GlovedHand"]
    fuse = bpy.data.objects["Hero_Fuse_75A"]
    puller = bpy.data.objects["Hero_Fuse_Puller"]
    m_ti = bpy.data.materials["Mat_TitaniumClean"]
    m_bus = bpy.data.materials["Mat_MachinedBrass"]

    # Relink fuse & puller strictly inside Shot_6 so they NEVER leak into Shot 4!
    move_obj_to_col(fuse, col)
    move_obj_to_col(puller, col)

    fbox_root = bpy.data.objects.new("FuseBox_F203_Rig", None)
    fbox_root.location = (0.0, 0.0, 1.65)
    link_to(fbox_root, col)

    # Dark trunk liner bay behind the OEM fuse module (eliminates floating-void look)
    m_carpet = make_mat("Mat_TrunkCarpet", (0.018, 0.020, 0.024, 1.0), metallic=0.0, roughness=0.92)
    m_box = make_mat("Mat_FuseBoxOEM", (0.022, 0.025, 0.030, 1.0), metallic=0.08, roughness=0.42)
    m_blade = make_mat("Mat_FuseZincBlade", (0.76, 0.79, 0.84, 1.0), metallic=0.94, roughness=0.22)
    m_f10 = make_translucent_fuse_mat("Mat_Fuse10A_Trans", (0.82, 0.08, 0.08))
    m_f15 = make_translucent_fuse_mat("Mat_Fuse15A_Trans", (0.08, 0.36, 0.88))
    m_f20 = make_translucent_fuse_mat("Mat_Fuse20A_Trans", (0.88, 0.64, 0.08))

    bpy.ops.mesh.primitive_plane_add(size=0.60, location=(0.0, 0.02, -0.024))
    carpet = bpy.context.active_object
    carpet.name = "Trunk_Carpet_Bay"
    link_to(carpet, col)
    carpet.parent = fbox_root
    carpet.data.materials.append(m_carpet)

    # Molded OEM trunk power distribution module with outer rim walls, mounting bolts & brass busbars
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, -0.011))
    base = bpy.context.active_object
    base.name = "FuseBox_Base"
    base.scale = (0.145, 0.115, 0.022)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    link_to(base, col)
    base.parent = fbox_root
    add_bevel(base, 0.0025, 2)
    base.data.materials.append(m_box)

    for wall_nm, loc, sc in [
        ("FuseWall_N", (0.0, 0.052, 0.005), (0.145, 0.010, 0.018)),
        ("FuseWall_S", (0.0, -0.052, 0.005), (0.145, 0.010, 0.018)),
        ("FuseWall_W", (-0.068, 0.0, 0.005), (0.010, 0.115, 0.018)),
        ("FuseWall_E", (0.068, 0.0, 0.005), (0.010, 0.115, 0.018)),
        ("FuseBridge_Mid", (0.0, 0.002, 0.003), (0.128, 0.008, 0.012)),
    ]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        w = bpy.context.active_object
        w.name = wall_nm
        w.scale = sc
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        link_to(w, col)
        w.parent = fbox_root
        add_bevel(w, 0.001, 2)
        w.data.materials.append(m_box)

    for bx, by in ((-0.058, -0.042), (0.058, -0.042), (-0.058, 0.042), (0.058, 0.042)):
        fb = instance_bolt("Proto_AllenCap_M6", f"FuseBox_Bolt_{bx:.3f}_{by:.3f}", (bx, by, 0.003), (0, 0, 0), 0.55, m_ti, col)
        fb.parent = fbox_root

    # Exposed brass power rails along rear & side rows
    for ry in (-0.015, 0.022):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, ry, 0.0008))
        rail = bpy.context.active_object
        rail.name = f"Busbar_Rail_{ry:.3f}"
        rail.scale = (0.110, 0.004, 0.002)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        link_to(rail, col)
        rail.parent = fbox_root
        rail.data.materials.append(m_bus)

    # Braided trunk wire loom feeding rear of fuse box
    loom = create_curve_pipe(
        "Trunk_Wire_Loom",
        [(-0.04, 0.055, -0.008), (-0.05, 0.12, -0.015), (-0.08, 0.22, -0.020)],
        0.008, m_box, col,
    )
    loom.parent = fbox_root

    # Realistic multi-part ATC blade fuses (shoulder cap + translucent body + silver U-link + metal prongs)
    def make_blade_fuse(name: str, fx: float, fy: float, fmat: bpy.types.Material):
        f_grp = bpy.data.objects.new(name, None)
        f_grp.location = (fx, fy, 0.006)
        link_to(f_grp, col)
        f_grp.parent = fbox_root

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.002))
        body = bpy.context.active_object
        body.name = f"{name}_Body"
        body.scale = (0.0110, 0.0044, 0.010)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        link_to(body, col)
        body.parent = f_grp
        add_bevel(body, 0.0005, 2)
        body.data.materials.append(fmat)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.0072))
        cap = bpy.context.active_object
        cap.name = f"{name}_Cap"
        cap.scale = (0.0124, 0.0052, 0.0022)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        link_to(cap, col)
        cap.parent = f_grp
        add_bevel(cap, 0.0004, 2)
        cap.data.materials.append(fmat)

        for sx in (-0.0032, 0.0032):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, 0, -0.0025))
            pr = bpy.context.active_object
            pr.name = f"{name}_Prong_{sx:.4f}"
            pr.scale = (0.0026, 0.0012, 0.007)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            link_to(pr, col)
            pr.parent = f_grp
            pr.data.materials.append(m_blade)

    for idx, (fx, fy, fmat) in enumerate([
        (-0.028, -0.015, m_f10), (-0.014, -0.015, m_f15), (0.014, -0.015, m_f20), (0.028, -0.015, m_f15),
        (-0.028, 0.022, m_f20), (-0.014, 0.022, m_f10), (0.000, 0.022, m_f15), (0.014, 0.022, m_f20), (0.028, 0.022, m_f10),
    ]):
        make_blade_fuse(f"OEM_Fuse_{idx}", fx, fy, fmat)

    for sx in (-0.0032, 0.0032):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, -0.015, 0.003))
        cl = bpy.context.active_object
        cl.name = f"F203_Clip_{sx:.4f}"
        cl.scale = (0.0034, 0.0048, 0.005)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        link_to(cl, col)
        cl.parent = fbox_root
        cl.data.materials.append(m_bus)

    fuse_f = int(sched.get("fusePullShot6LocalFrame", 93))
    fuse.parent = fbox_root
    puller.parent = fbox_root

    def configure_fuse_s6():
        clear_anim(fuse)
        clear_anim(puller)
        clear_anim(hand)

        fuse.location = (0.0, -0.015, -0.004)
        fuse.keyframe_insert("location", frame=1)
        fuse.keyframe_insert("location", frame=fuse_f)
        fuse.location = (0.0, -0.015, 0.024)
        fuse.keyframe_insert("location", frame=fuse_f + 16)
        fuse.keyframe_insert("location", frame=132)

        puller.location = (0.0, -0.015, 0.048)
        puller.keyframe_insert("location", frame=69)
        puller.location = (0.0, -0.015, 0.010)
        puller.keyframe_insert("location", frame=fuse_f)
        puller.location = (0.0, -0.015, 0.038)
        puller.keyframe_insert("location", frame=fuse_f + 16)
        puller.keyframe_insert("location", frame=132)

        # Paint ONLY Hero_Fuse_Puller's own material BEFORE parenting Asset_GlovedHand!
        hand.parent = None
        for ch in [puller] + list(puller.children_recursive):
            if ch.type == "MESH" and ch.data:
                for m in ch.data.materials:
                    if m and getattr(m, "node_tree", None):
                        b = m.node_tree.nodes.get("Principled BSDF")
                        if b:
                            b.inputs["Base Color"].default_value = (0.52, 0.03, 0.02, 1.0)
                            b.inputs["Roughness"].default_value = 0.36

        # Position gloved mechanic hand clasping Hero_Fuse_Puller handle cleanly (slate glove, wrist exiting right)
        hand.parent = puller
        hand.scale = (0.022, 0.022, 0.022)
        hand.location = (0.016, 0.012, 0.048)
        hand.rotation_euler = (math.radians(-58), math.radians(14), math.radians(-96))

    cam6a, _ = make_aim_cam("Cam_S6_A", 52.0, (0.08, -0.20, 1.78), (0.0, -0.01, 1.66), fstop=6.3, col=col)
    cam6a.location = (0.11, -0.22, 1.75)
    cam6a.keyframe_insert("location", frame=1)
    cam6a.location = (0.06, -0.15, 1.78)
    cam6a.keyframe_insert("location", frame=68)
    set_linear_key(cam6a, "location", 1)

    cam6b, _ = make_aim_cam("Cam_S6_B", 48.0, (0.03, -0.23, 1.77), (0.0, -0.015, 1.665), fstop=7.1, col=col)
    cam6b.location = (0.04, -0.24, 1.77)
    cam6b.keyframe_insert("location", frame=69)
    cam6b.location = (0.02, -0.20, 1.78)
    cam6b.keyframe_insert("location", frame=132)
    set_linear_key(cam6b, "location", 69)

    # Seamless loop seam: Cam_S6_C arrives at Cam_S1's exact f=1 position, target & lens=50mm at frame=dur!
    cam6c, tgt6c = make_aim_cam("Cam_S6_C", 46.0, (0.06, -0.48, 0.68), (0.01, 0.03, 0.56), fstop=5.6, col=col)
    cam6c.location = (0.06, -0.48, 0.68)
    tgt6c.location = (0.01, 0.03, 0.56)
    cam6c.data.lens = 46.0
    cam6c.keyframe_insert("location", frame=133)
    tgt6c.keyframe_insert("location", frame=133)
    cam6c.data.keyframe_insert("lens", frame=133)

    cam6c.location = (-0.18, -0.74, 0.51)
    tgt6c.location = (0.00, 0.00, 0.52)
    cam6c.data.lens = 50.0
    cam6c.keyframe_insert("location", frame=dur)
    tgt6c.keyframe_insert("location", frame=dur)
    cam6c.data.keyframe_insert("lens", frame=dur)
    set_linear_key(cam6c, "location", 133)

    add_area_light("S6_FuseKey", (0.10, -0.18, 2.05), (25, 0, 15), 5.5, 0.45, (1.0, 0.96, 0.90), col)
    add_area_light("S6_FuseRim", (-0.15, 0.05, 1.85), (65, 0, -55), 3.6, 0.30, (0.0, 0.85, 1.0), col)

    def per_frame_shot6(local_f: int):
        is_fuse = local_f <= 132
        show_pull = 69 <= local_f <= 132
        set_tree_visible(fbox_root, is_fuse)
        set_tree_visible(fuse, is_fuse)
        set_tree_visible(puller, show_pull)
        set_tree_visible(hand, show_pull)
        set_tree_visible(rig["root"], not is_fuse)
        rig["flow_L"].hide_render = is_fuse
        rig["flow_R"].hide_render = is_fuse or (local_f >= dur - 14)
        if local_f <= 68:
            return cam6a
        if local_f <= 132:
            return cam6b
        return cam6c

    return per_frame_shot6, configure_fuse_s6


def main():
    mode, shots_filter = parse_args()
    sched = json.loads(SCHEDULE_JSON.read_text(encoding="utf-8"))
    shots = sched["shots"]

    bpy.ops.wm.open_mainfile(filepath=str(KIT_BLEND))
    scene = bpy.context.scene
    configure_ep14_lean_optix_53(scene, mode)

    col_studio = get_col("Shared_Studio")
    col_rig = get_col("Shared_Exhaust_Rig")
    shot_cols = {i: get_col(f"Shot_{i}") for i in range(1, 7)}

    ensure_ep14_pbr_materials()
    tune_m4_exhaust_materials()
    build_shared_studio(col_studio)
    rig = build_macro_exhaust_rig(col_rig, origin_z=0.55)

    durs = {s["shot_id"]: s["durationFrames"] for s in shots}
    m4 = bpy.data.objects["Asset_BMWM4"]
    mic = bpy.data.objects["Asset_NoiseMic"]
    hand = bpy.data.objects["Asset_GlovedHand"]
    wrench = bpy.data.objects["combination_wrench"]
    harness = bpy.data.objects["Asset_WiringHarness"]
    chest = bpy.data.objects["Asset_ToolChest"]
    exh_sk = bpy.data.objects["Asset_ExhaustValvetronic"]
    fuse = bpy.data.objects["Hero_Fuse_75A"]
    puller = bpy.data.objects["Hero_Fuse_Puller"]
    chest.location = (-1.9, 1.2, 0.0)
    chest.rotation_euler = (0, 0, math.radians(28))

    # Tuck real Valvetronic Exhaust hardware behind Macro_Diffuser_Shroud feeding the twin pipes!
    exh_sk.parent = rig["root"]
    exh_sk.location = (0.0, 0.58, 0.02)
    exh_sk.rotation_euler = (0, 0, 0)
    exh_sk.scale = (0.052, 0.052, 0.052)

    cam_s1, cam_thumb = setup_shot1(rig, col_rig, durs[1])
    fn_s2, restore_m4_mats, configure_hand_s2 = setup_shot2(shot_cols[2], durs[2])
    cam_s3 = setup_shot3(shot_cols[3], durs[3])
    fn_s4, configure_m4_s4 = setup_shot4(shot_cols[4], durs[4])
    fn_s5 = setup_shot5(rig, shot_cols[5], sched, durs[5])
    fn_s6, configure_fuse_s6 = setup_shot6(rig, shot_cols[6], sched, durs[6])

    def activate_shot(sid: int):
        restore_m4_mats()
        clear_anim(m4)
        m4.location = (0.0, 0.0, 0.0)
        for o in (m4, mic, hand, wrench, harness, chest, exh_sk, fuse, puller):
            set_tree_visible(o, False)
        set_tree_visible(rig["root"], sid not in (2, 4))
        for i, sc in shot_cols.items():
            sc.hide_render = (i != sid)
            sc.hide_viewport = (i != sid)
        keyframe_rig_for_shot(sid, rig, sched, durs[sid])
        if sid in (1, 3, 5):
            set_tree_visible(exh_sk, True)
        if sid == 1:
            rig["flow_L"].hide_render = False
            rig["flow_R"].hide_render = True
        elif sid == 2:
            set_tree_visible(m4, True)
            set_tree_visible(hand, True)
            set_tree_visible(wrench, True)
            set_tree_visible(chest, True)
            configure_hand_s2()
        elif sid == 3:
            rig["flow_L"].hide_render = True
            rig["flow_R"].hide_render = True
        elif sid == 4:
            set_tree_visible(mic, True)
            configure_m4_s4()
        elif sid == 6:
            set_tree_visible(exh_sk, True)
            configure_fuse_s6()

    if mode == "thumb":
        activate_shot(1)
        clear_anim(rig["cut_R"])
        clear_anim(rig["valve_pivot"])
        rig["cut_R"].location = (0.105, 0.025, 0.036)
        rig["valve_pivot"].rotation_euler = (0, 0, math.radians(28))
        rig["flow_L"].hide_render = False
        rig["flow_R"].hide_render = True
        scene.camera = cam_thumb
        scene.frame_set(12)
        scene.render.filepath = str(THUMB_RAW)
        t0 = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        print(f"THUMB_RENDER_OK {THUMB_RAW} ({time.perf_counter() - t0:.2f}s)")
        return

    if mode == "lookdev":
        QA_DIR.mkdir(parents=True, exist_ok=True)
        lookdev_targets = [
            (1, 1, "ld_s1_f001.png"),
            (1, 22, "ld_s1_f022_cutaway.png"),
            (2, 30, "ld_s2_b3_steam.png"),
            (2, 138, "ld_s2_b4_xray.png"),
            (3, 80, "ld_s3_b6_trapdoor.png"),
            (4, 41, "ld_s4_b7_lane.png"),
            (4, 135, "ld_s4_b8_ecu.png"),
            (5, 36, "ld_s5_b9_shut.png"),
            (5, 82, "ld_s5_b10_open.png"),
            (6, 102, "ld_s6_b12_fuse.png"),
            (6, durs[6], "ld_s6_loop_end.png"),
        ]
        times = []
        for sid, lf, fname in lookdev_targets:
            activate_shot(sid)
            scene.frame_set(lf)
            if sid == 1:
                scene.camera = cam_s1
            elif sid == 2:
                scene.camera = fn_s2(lf)
            elif sid == 3:
                scene.camera = cam_s3
            elif sid == 4:
                scene.camera = fn_s4(lf, rig)
            elif sid == 5:
                scene.camera = fn_s5(lf)
            elif sid == 6:
                scene.camera = fn_s6(lf)
            out_p = QA_DIR / fname
            scene.render.filepath = str(out_p)
            t0 = time.perf_counter()
            bpy.ops.render.render(write_still=True)
            dt = time.perf_counter() - t0
            times.append(dt)
            print(f"LOOKDEV_OK {fname:26s} | {dt:.2f}s/f")
        print(f"LOOKDEV_AVG_SEC_PER_FRAME: {sum(times)/len(times):.2f}s (max {max(times):.2f}s)")
        return

    total_t0 = time.perf_counter()
    for s in shots:
        sid = s["shot_id"]
        if shots_filter and sid not in shots_filter:
            continue
        dur = s["durationFrames"]
        out_dir = RENDERS_DIR / f"shot{sid}"
        out_dir.mkdir(parents=True, exist_ok=True)
        activate_shot(sid)
        st_t0 = time.perf_counter()
        for lf in range(1, dur + 1):
            scene.frame_set(lf)
            if sid == 1:
                scene.camera = cam_s1
            elif sid == 2:
                scene.camera = fn_s2(lf)
            elif sid == 3:
                scene.camera = cam_s3
            elif sid == 4:
                scene.camera = fn_s4(lf, rig)
            elif sid == 5:
                scene.camera = fn_s5(lf)
            elif sid == 6:
                scene.camera = fn_s6(lf)
            scene.render.filepath = str(out_dir / f"frame_{lf:04d}.png")
            bpy.ops.render.render(write_still=True)
        dt = time.perf_counter() - st_t0
        print(f"SHOT_{sid}_DONE: {dur}f in {dt:.1f}s ({dt/dur:.2f}s/f)")
    print(f"FULL_RENDER_COMPLETE in {time.perf_counter() - total_t0:.1f}s")


if __name__ == "__main__":
    main()
