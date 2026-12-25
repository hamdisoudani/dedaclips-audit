"""
Headless Blender 5.3 Cycles OptiX Shot Renderer (v2) for @JustDedaClips Ep 9 ("The 1824 Disposable Ships").
Fixes from Critic v1:
- GPU OptiX denoiser for faster RTX 4060 rendering
- Staggered Brick+Noise oak plank shader (replaces zebra-stripe Wave)
- Realistic water roughness + visible_glossy=False on giant point fills (removes circular specular disk)
- Upgraded ship geometry: bowsprit, rigging cables, brass lanterns, recessed cylindrical log hold, half_mode="stern"|"bow"
- Shot 1 Frame 0 active destruction + grounded Deda with shoes & wide grin + J-hooked crowbar
- Shot 2 zero coin clipping + open customs chest + unobstructed centered 0% TAX arch
- Shot 4 synced to "Instead" (f=68) with individual stacked beveled coin discs + thin translucent rain
- Shot 5 single fractured ship splitting at midships + distant striped cliff lighthouse
- Shot 6 grounded Deda + curved billowing canvas sails & rigging
"""
from __future__ import annotations

import argparse
import json
import math
import random
import subprocess
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Vector

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep09_disposable_ships")
SCHEDULE_JSON = EP_DIR / "audio" / "shot_schedule.json"
DEDA_BLEND = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\blender\deda_mascot.blend")
QA_DIR = EP_DIR / "qa"
THUMB_RAW = EP_DIR / "thumbnail" / "thumb_raw_cycles.png"
RENDERS_DIR = EP_DIR / "renders"
VIDEO_MONTAGE_PUB = Path(r"C:\Users\siham\OneDrive\Desktop\video_montage\public\dedaclips\ep09")


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--shot", default="all", help="1..6 or all")
    p.add_argument("--mode", choices=["lookdev", "thumb", "full", "bench"], default="lookdev")
    return p.parse_args(argv)


def srgb(hex_str: str) -> tuple[float, float, float, float]:
    h = hex_str.lstrip("#")
    vals = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in vals]
    return (lin[0], lin[1], lin[2], 1.0)


def reset_scene(fps: int = 24) -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.render.engine = "CYCLES"

    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs:
        cp = prefs.preferences
        for backend in ("OPTIX", "CUDA"):
            try:
                cp.compute_device_type = backend
                cp.get_devices()
                devs = [d for d in cp.devices if d.type == backend]
                if devs:
                    for d in cp.devices:
                        d.use = d.type == backend
                    scene.cycles.device = "GPU"
                    break
            except Exception:
                pass

    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.05
    scene.cycles.use_denoising = True
    # Prefer hardware GPU OptiX denoiser if supported
    for dn in ("OPTIX", "OPENIMAGEDENOISE"):
        try:
            scene.cycles.denoiser = dn
            break
        except TypeError:
            pass
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 3
    scene.cycles.transparent_max_bounces = 16
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    for vt in ("AgX", "Filmic"):
        try:
            scene.view_settings.view_transform = vt
            break
        except TypeError:
            pass
    for lk in ("AgX - Medium High Contrast", "AgX - Base Contrast", "None"):
        try:
            scene.view_settings.look = lk
            break
        except TypeError:
            pass
    scene.view_settings.exposure = 0.16
    return scene


def configure_render_res(scene: bpy.types.Scene, mode: str) -> None:
    if mode == "lookdev":
        scene.render.resolution_x, scene.render.resolution_y = 540, 960
        scene.cycles.samples = 14
    elif mode == "thumb":
        scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
        scene.cycles.samples = 64
    elif mode == "bench":
        scene.render.resolution_x, scene.render.resolution_y = 720, 1280
        scene.cycles.samples = 12
    else:
        scene.render.resolution_x, scene.render.resolution_y = 720, 1280
        scene.cycles.samples = 12
    scene.render.resolution_percentage = 100


# ==============================================================================
# Procedural PBR + Comic-Ink Materials Library
# ==============================================================================
def make_ink_mat() -> bpy.types.Material:
    if "Mat_SceneInk" in bpy.data.materials:
        return bpy.data.materials["Mat_SceneInk"]
    mat = bpy.data.materials.new("Mat_SceneInk")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    lp = nt.nodes.new("ShaderNodeLightPath")
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    mult = nt.nodes.new("ShaderNodeMath")
    mult.operation = "MULTIPLY"
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    emis = nt.nodes.new("ShaderNodeEmission")
    emis.inputs["Color"].default_value = srgb("#070B14")
    emis.inputs["Strength"].default_value = 1.0
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(geom.outputs["Backfacing"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], mult.inputs[0])
    nt.links.new(lp.outputs["Is Camera Ray"], mult.inputs[1])
    nt.links.new(mult.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(emis.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def add_ink(obj: bpy.types.Object, thickness: float = 0.012) -> None:
    if obj.type != "MESH" or not obj.data.materials:
        return
    ink = make_ink_mat()
    obj.data.materials.append(ink)
    mod = obj.modifiers.new("InkOutline", "SOLIDIFY")
    mod.thickness = thickness
    mod.offset = 1.0
    mod.use_rim = False
    mod.use_flip_normals = True
    mod.material_offset = len(obj.data.materials) - 1


def make_wood_mat(name: str, hex_dark: str, hex_light: str, roughness: float = 0.56, plank_scale: float = 2.6) -> bpy.types.Material:
    """Staggered oak plank shader using Brick + stretched Noise grain (zero zebra stripes!)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 1.0, 1.0)

    # Staggered horizontal plank seams in XZ & YZ
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    add_xy = nt.nodes.new("ShaderNodeMath")
    add_xy.operation = "ADD"
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["X"], add_xy.inputs[0])
    nt.links.new(sep.outputs["Y"], add_xy.inputs[1])
    nt.links.new(add_xy.outputs["Value"], comb.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb.inputs["Y"])

    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.5
    brick.offset_frequency = 2
    brick.inputs["Scale"].default_value = plank_scale
    brick.inputs["Mortar Size"].default_value = 0.018
    brick.inputs["Mortar Smooth"].default_value = 0.15
    brick.inputs["Color1"].default_value = srgb(hex_dark)
    brick.inputs["Color2"].default_value = srgb(hex_light)
    brick.inputs["Mortar"].default_value = srgb("#1D0E05")
    brick.inputs["Brick Width"].default_value = 1.8
    brick.inputs["Row Height"].default_value = 0.28

    # Fine elongated wood fiber grain
    mp_grain = nt.nodes.new("ShaderNodeMapping")
    mp_grain.inputs["Scale"].default_value = (1.2, 1.2, 12.0)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 5.5
    noise.inputs["Detail"].default_value = 5.0
    noise.inputs["Roughness"].default_value = 0.6

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.blend_type = "MULTIPLY"
    mix_col.inputs["Factor"].default_value = 0.25
    ramp_g = nt.nodes.new("ShaderNodeValToRGB")
    ramp_g.color_ramp.elements[0].position = 0.25
    ramp_g.color_ramp.elements[0].color = (0.72, 0.72, 0.72, 1.0)
    ramp_g.color_ramp.elements[1].position = 0.80
    ramp_g.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.02

    nt.links.new(comb.outputs["Vector"], brick.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], mp_grain.inputs["Vector"])
    nt.links.new(mp_grain.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp_g.inputs["Fac"])
    nt.links.new(brick.outputs["Color"], mix_col.inputs[6])
    nt.links.new(ramp_g.outputs["Color"], mix_col.inputs[7])
    nt.links.new(mix_col.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(brick.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_pbr_mat(name: str, hex_col: str, roughness: float = 0.4, metallic: float = 0.0, emission_hex: str | None = None, emission_str: float = 0.0, coat: float = 0.0, alpha: float = 1.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = srgb(hex_col)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if emission_hex and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = srgb(emission_hex)
        bsdf.inputs["Emission Strength"].default_value = emission_str
    return mat


def make_ocean_mat(name: str = "Mat_Ocean", deep_hex: str = "#051626", crest_hex: str = "#0F455C", foam_hex: str = "#CBD5E1", foam_thresh: float = 0.74) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.24
    bsdf.inputs["IOR"].default_value = 1.333

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 12.0
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.62

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = srgb(deep_hex)
    e_mid = ramp.color_ramp.elements.new(0.55)
    e_mid.color = srgb(crest_hex)
    ramp.color_ramp.elements[2].position = foam_thresh
    ramp.color_ramp.elements[2].color = srgb(foam_hex)

    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.inputs["From Min"].default_value = -0.35
    map_r.inputs["From Max"].default_value = 0.55

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.34
    bump.inputs["Distance"].default_value = 0.05

    nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], map_r.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def set_world_gradient(scene: bpy.types.Scene, bottom_hex: str, horizon_hex: str, top_hex: str, strength: float = 1.0) -> None:
    world = bpy.data.worlds.new("Ep09World")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = srgb(bottom_hex)
    e1 = ramp.color_ramp.elements.new(0.35)
    e1.color = srgb(horizon_hex)
    ramp.color_ramp.elements[2].position = 0.85
    ramp.color_ramp.elements[2].color = srgb(top_hex)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_light(scene: bpy.types.Scene, name: str, kind: str, loc: tuple, rot_deg: tuple, energy: float, color_hex: str, size: float = 2.0, glossy: bool = True) -> bpy.types.Object:
    ld = bpy.data.lights.new(name, type=kind)
    ld.energy = energy
    ld.color = srgb(color_hex)[:3]
    if kind == "AREA":
        ld.size = size
    elif kind == "POINT":
        ld.shadow_soft_size = size
    elif kind == "SUN":
        ld.angle = math.radians(size)
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    lo.visible_glossy = glossy
    return lo


def add_camera(scene: bpy.types.Scene, lens: float = 34.0) -> tuple[bpy.types.Object, bpy.types.Object]:
    target = bpy.data.objects.new("Cam_Target", None)
    scene.collection.objects.link(target)
    cd = bpy.data.cameras.new("MainCam")
    cd.lens = lens
    cd.clip_end = 400.0
    cam = bpy.data.objects.new("MainCam", cd)
    scene.collection.objects.link(cam)
    con = cam.constraints.new("TRACK_TO")
    con.target = target
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    scene.camera = cam
    return cam, target


def kf(obj: bpy.types.Object, data_path: str, frame: int, val) -> None:
    setattr(obj, data_path, val)
    obj.keyframe_insert(data_path=data_path, frame=frame)


def smooth_all_fcurves() -> None:
    for act in bpy.data.actions:
        if hasattr(act, "fcurves"):
            for fc in act.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "BEZIER"
                    kp.handle_left_type = "AUTO_CLAMPED"
                    kp.handle_right_type = "AUTO_CLAMPED"


def import_deda(scene: bpy.types.Scene) -> dict[str, bpy.types.Object]:
    with bpy.data.libraries.load(str(DEDA_BLEND), link=False) as (data_from, data_to):
        data_to.collections = ["Deda_Asset"]
    col = data_to.collections[0]
    scene.collection.children.link(col)
    return {o.name: o for o in col.objects}


def set_obj_hidden(obj: bpy.types.Object, hidden: bool) -> None:
    for o in [obj] + list(obj.children_recursive):
        o.hide_render = hidden
        o.hide_viewport = hidden


def create_box(name: str, size: tuple[float, float, float], loc: tuple[float, float, float], mat: bpy.types.Material, bevel_w: float = 0.02, ink: float = 0.0) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel_w > 0:
        bv = obj.modifiers.new("Bevel", "BEVEL")
        bv.width = bevel_w
        bv.segments = 2
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.materials.append(mat)
    if ink > 0:
        add_ink(obj, ink)
    return obj


def create_cyl_log(name: str, length: float, radius: float, loc: tuple[float, float, float], mat: bpy.types.Material, ink: float = 0.008) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=radius, depth=length, location=loc, rotation=(0, math.radians(90), 0))
    obj = bpy.context.active_object
    obj.name = name
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.materials.append(mat)
    if ink > 0:
        add_ink(obj, ink)
    return obj


def create_curved_sail(name: str, width_y: float, height_z: float, mat: bpy.types.Material, ink: float = 0.011) -> bpy.types.Object:
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=6, y_subdivisions=8, size=1.0, location=(0, 0, 0))
    sail = bpy.context.active_object
    sail.name = name
    sail.rotation_euler = (0, math.radians(90), 0)
    sail.scale = (height_z, width_y, 1.0)
    bpy.ops.object.transform_apply(rotation=True, scale=True)
    bm_s = bmesh.new()
    bm_s.from_mesh(sail.data)
    for v in bm_s.verts:
        belly = math.cos((v.co.y / max(0.1, width_y * 0.5)) * 1.1) * math.cos((v.co.z / max(0.1, height_z * 0.5)) * 1.1)
        v.co.x += max(0.0, belly) * 0.36
    bm_s.to_mesh(sail.data)
    bm_s.free()
    for p in sail.data.polygons:
        p.use_smooth = True
    sol = sail.modifiers.new("SailThick", "SOLIDIFY")
    sol.thickness = 0.035
    sail.data.materials.append(mat)
    if ink > 0:
        add_ink(sail, ink)
    return sail


def connect_rope(name: str, p1: tuple, p2: tuple, radius: float, mat: bpy.types.Material, parent: bpy.types.Object) -> bpy.types.Object:
    v1, v2 = Vector(p1), Vector(p2)
    mid = (v1 + v2) * 0.5
    diff = v2 - v1
    dist = diff.length
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=radius, depth=max(0.05, dist), location=mid)
    rope = bpy.context.active_object
    rope.name = name
    rope.rotation_euler = diff.to_track_quat("Z", "Y").to_euler()
    rope.data.materials.append(mat)
    rope.parent = parent
    return rope


def build_ocean(scene: bpy.types.Scene, name: str, size: float = 80.0, amp: float = 0.35, freq: float = 0.32, mat: bpy.types.Material | None = None, end_frame: int = 200) -> bpy.types.Object:
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=65, y_subdivisions=65, size=size, location=(0, 8, 0))
    ocean = bpy.context.active_object
    ocean.name = name
    ocean.visible_shadow = False
    for p in ocean.data.polygons:
        p.use_smooth = True
    ocean.data.materials.append(mat or make_ocean_mat())

    tex = bpy.data.textures.new(f"{name}_WaveTex", type="CLOUDS")
    tex.noise_scale = 2.8 / max(0.1, freq)
    tex.noise_depth = 2
    disp = ocean.modifiers.new("WaveDisp", "DISPLACE")
    disp.texture = tex
    disp.strength = amp

    wave_ctrl = bpy.data.objects.new(f"{name}_TexCtrl", None)
    scene.collection.objects.link(wave_ctrl)
    disp.texture_coords = "OBJECT"
    disp.texture_coords_object = wave_ctrl
    kf(wave_ctrl, "location", 0, (0, 0, 0))
    kf(wave_ctrl, "location", end_frame, (end_frame * 0.055, end_frame * 0.025, 0))
    return ocean


def build_stylized_ship(
    name: str,
    length: float = 10.5,
    beam: float = 2.6,
    height: float = 2.2,
    masts: int = 3,
    mast_height: float = 4.6,
    mat_hull: bpy.types.Material = None,
    mat_deck: bpy.types.Material = None,
    mat_sail: bpy.types.Material = None,
    mat_gold: bpy.types.Material = None,
    mat_rope: bpy.types.Material = None,
    cutaway: bool = False,
    half_mode: str | None = None,
) -> tuple[bpy.types.Object, list[bpy.types.Object]]:
    """
    Upgraded stylized-PBR timber ship with bowsprit, rigging cables, brass-capped lanterns,
    recessed cylindrical cargo logs, and optional half_mode ("stern" | "bow") for clean fracture split.
    """
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)

    if mat_rope is None:
        mat_rope = make_pbr_mat(f"{name}_RopeMat", "#1E1B18", roughness=0.75)
    mat_brass = make_pbr_mat(f"{name}_BrassMat", "#B45309", roughness=0.30, metallic=0.85)
    mat_hold_dark = make_pbr_mat(f"{name}_HoldDark", "#170C05", roughness=0.85)

    # Sculpted boat hull
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, height * 0.45))
    hull = bpy.context.active_object
    hull.name = f"{name}_Hull"
    hull.scale = (length, beam, height)
    bpy.ops.object.transform_apply(scale=True)
    bm = bmesh.new()
    bm.from_mesh(hull.data)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=7, use_grid_fill=True)
    half_l = length * 0.5
    for v in bm.verts:
        nx = v.co.x / half_l
        nz = max(0.0, min(1.0, (v.co.z + height * 0.05) / height))
        if half_mode == "stern":
            # Keep -1..0, flat jagged fracture cut at x = +0.5m
            if v.co.x > 0.0:
                v.co.x = 0.0
            taper = max(0.35, 1.0 - (max(0.0, -nx) ** 2.4) * 0.55)
        elif half_mode == "bow":
            # Keep 0..+1, flat jagged fracture cut at x = 0.0
            if v.co.x < 0.0:
                v.co.x = 0.0
            taper = max(0.08, 1.0 - (max(0.0, nx) ** 1.9) * 0.92)
        else:
            taper = max(0.08, 1.0 - (max(0.0, nx) ** 1.9) * 0.92 - (max(0.0, -nx) ** 2.4) * 0.52)
        keel_flare = 0.58 + 0.42 * (nz ** 0.7)
        v.co.y *= taper * keel_flare
        v.co.z += (nx ** 2) * 0.34
        if cutaway and v.co.y < -0.15 and abs(nx) < 0.60 and 0.14 < nz < 0.90:
            v.co.y = max(v.co.y, -0.05)
    bm.to_mesh(hull.data)
    bm.free()
    for p in hull.data.polygons:
        p.use_smooth = True
    hull.data.materials.append(mat_hull)
    add_ink(hull, 0.022)
    hull.parent = root

    # Deck rail & trim
    deck_x0 = -length * 0.23 if half_mode == "stern" else (length * 0.22 if half_mode == "bow" else 0.0)
    deck_len = length * 0.44 if half_mode else length * 0.85
    deck = create_box(f"{name}_Deck", (deck_len, beam * 0.80, 0.14), (deck_x0, 0, height * 0.96), mat_deck, bevel_w=0.03, ink=0.012)
    deck.parent = root

    # Recessed cylindrical cargo logs inside framed dark cutaway bay
    cargo_logs: list[bpy.types.Object] = []
    if cutaway:
        bay_back = create_box(f"{name}_CutawayBay", (length * 0.58, 0.15, height * 0.62), (0, -beam * 0.10, height * 0.52), mat_hold_dark, bevel_w=0.01)
        bay_back.parent = root
        for row in range(3):
            for col_i in range(4):
                lx = -length * 0.21 + col_i * (length * 0.14)
                lz = height * 0.28 + row * 0.28
                log = create_cyl_log(
                    f"{name}_CargoLog_{row}_{col_i}",
                    length * 0.125, 0.13,
                    (lx, -beam * 0.24, lz),
                    mat_deck,
                    ink=0.008,
                )
                log.parent = root
                cargo_logs.append(log)

    # Bowsprit spar at bow (+X)
    if half_mode != "stern":
        bow_x = length * 0.46
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.075, depth=2.3, location=(bow_x + 0.85, 0, height * 1.15), rotation=(0, math.radians(74), 0))
        sprit = bpy.context.active_object
        sprit.name = f"{name}_Bowsprit"
        sprit.data.materials.append(mat_hull)
        add_ink(sprit, 0.010)
        sprit.parent = root

    # Brass-capped cylindrical harbor lanterns along gunwale
    if mat_gold:
        l_xs = [-length * 0.34, -length * 0.12] if half_mode == "stern" else ([length * 0.12, length * 0.32] if half_mode == "bow" else [-length * 0.32, 0.0, length * 0.28])
        for lx in l_xs:
            l_base = create_box(f"{name}_LanternCap_{lx:.1f}", (0.18, 0.18, 0.06), (lx, -beam * 0.44, height * 1.19), mat_brass, bevel_w=0.01)
            l_base.parent = root
            bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.08, depth=0.16, location=(lx, -beam * 0.44, height * 1.09))
            lamp = bpy.context.active_object
            lamp.name = f"{name}_Lantern_{lx:.1f}"
            lamp.data.materials.append(mat_gold)
            lamp.parent = root

    # Masts + Yardarms + Curved Sails + Standing Rigging Cables
    if half_mode == "stern":
        mast_xs = [-length * 0.34, -length * 0.12][:masts]
    elif half_mode == "bow":
        mast_xs = [length * 0.12, length * 0.32][:masts]
    else:
        mast_xs = [(-length * 0.27 + i * (length * 0.54 / max(1, masts - 1))) for i in range(masts)] if masts > 1 else [0.0]

    mast_objs: list[bpy.types.Object] = []
    for mi, mx in enumerate(mast_xs):
        mh = mast_height if (not half_mode and mi == masts // 2) else mast_height * 0.84
        mz_center = height * 0.95 + mh * 0.5
        bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.10, depth=mh, location=(mx, 0, mz_center))
        mast = bpy.context.active_object
        mast.name = f"{name}_Mast_{mi}"
        for p in mast.data.polygons:
            p.use_smooth = True
        mast.data.materials.append(mat_hull)
        add_ink(mast, 0.013)
        mast.parent = root
        mast_objs.append(mast)

        # Rigging shroud lines down to deck sides
        top_local = (0, 0, mh * 0.42)
        for sy in (-beam * 0.38, beam * 0.38):
            connect_rope(f"{name}_Shroud_{mi}_{sy:.1f}", top_local, (0, sy, -mh * 0.48), 0.016, mat_rope, mast)

        for yi, yz in enumerate((mh * 0.42, mh * 0.76)):
            yw = (2.25 - yi * 0.50) * (mh / 4.6)
            sh = (1.35 - yi * 0.26) * (mh / 4.6)
            local_z = yz - mh * 0.5
            yard = create_box(f"{name}_Yard_{mi}_{yi}", (0.08, yw, 0.08), (0, 0, local_z), mat_hull, bevel_w=0.01, ink=0.009)
            yard.parent = mast
            sail = create_curved_sail(f"{name}_Sail_{mi}_{yi}", yw * 0.90, sh, mat_sail, ink=0.011)
            sail.parent = mast
            sail.location = (0.12, 0, local_z - sh * 0.52)

    return root, mast_objs + cargo_logs


def make_3d_text(name: str, body: str, loc: tuple, size: float, depth: float, mat: bpy.types.Material, ink: float = 0.010) -> bpy.types.Object:
    bpy.ops.object.text_add(location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.body = body
    obj.data.align_x = "CENTER"
    obj.data.align_y = "CENTER"
    obj.data.size = size
    obj.data.extrude = depth
    obj.data.bevel_depth = 0.012
    obj.rotation_euler = (math.radians(90), 0, 0)
    bpy.ops.object.convert(target="MESH")
    obj.data.materials.append(mat)
    if ink > 0:
        add_ink(obj, ink)
    return obj


# ==============================================================================
# Individual Shot Builders (Shots 1..6)
# ==============================================================================
def build_shot_1(scene: bpy.types.Scene, dur: int, is_thumb: bool = False) -> int:
    set_world_gradient(scene, "#06101F", "#142B4D", "#070E1B", strength=1.2)
    add_light(scene, "Key_Amber", "AREA", (-4.5, -7.5, 7.5), (48, 0, -28), 1100.0, "#FFE0A3", 4.5)
    add_light(scene, "Rim_Sky", "AREA", (5.0, 5.0, 6.5), (-55, 0, 145), 800.0, "#38BDF8", 4.0)
    # glossy=False prevents giant circular sun-disc artifact on water!
    add_light(scene, "Harbor_Glow", "POINT", (1.2, 1.5, 3.2), (0, 0, 0), 550.0, "#F59E0B", 2.0, glossy=False)

    mat_hull = make_wood_mat("Mat_ShipOak", "#5C3417", "#854D26", roughness=0.52, plank_scale=2.4)
    mat_deck = make_wood_mat("Mat_DeckPine", "#9E6630", "#CC8F4E", roughness=0.46, plank_scale=3.0)
    mat_sail = make_pbr_mat("Mat_SailCanvas", "#F4EAD2", roughness=0.72)
    mat_lantern = make_pbr_mat("Mat_LanternGlow", "#FFD166", roughness=0.2, emission_hex="#FFB703", emission_str=7.5)

    build_ocean(scene, "Ocean_S1", size=90.0, amp=0.28, freq=0.35, end_frame=dur)

    # Wooden pier dock top surface at z = 0.45
    create_box("Pier_S1", (4.8, 4.2, 0.5), (-2.2, -3.2, 0.20), mat_hull, bevel_w=0.04, ink=0.015)

    # Giant 300ft Timber Ship right-center
    ship, _ = build_stylized_ship("Ship_S1", length=10.5, beam=2.7, height=2.2, masts=3, mast_height=4.5, mat_hull=mat_hull, mat_deck=mat_deck, mat_sail=mat_sail, mat_gold=mat_lantern, cutaway=True)
    ship.location = (1.5, 3.6, -0.25)
    kf(ship, "location", 0, (1.5, 3.6, -0.25))
    kf(ship, "location", dur, (1.5, 3.6, -0.14))
    kf(ship, "rotation_euler", 0, (math.radians(1.2), 0, math.radians(-18)))
    kf(ship, "rotation_euler", dur, (math.radians(-1.2), 0, math.radians(-17)))

    # 8 Hero Breakaway Planks ALREADY mid-explosion high above deck at Frame 0 (pry_start = -18)!
    rng = random.Random(101)
    pry_start = -18
    for pi in range(8):
        px = 0.4 + (pi % 4) * 0.95
        pz = 1.05 + (pi // 4) * 0.55
        plank = create_box(f"BreakPlank_{pi}", (1.15, 0.14, 0.40), (px, 1.75, pz), mat_deck, bevel_w=0.02, ink=0.014)
        kf(plank, "location", pry_start, (px, 1.75, pz))
        kf(plank, "rotation_euler", pry_start, (0, 0, 0))
        fly_f = min(dur, 38 + pi * 8)
        kf(plank, "location", fly_f, (px + rng.uniform(0.0, 1.9), -0.3 - rng.uniform(0.2, 1.0), pz + rng.uniform(1.1, 2.7)))
        kf(plank, "rotation_euler", fly_f, (rng.uniform(-1.6, 1.6), rng.uniform(-1.8, 1.8), rng.uniform(-1.4, 1.4)))

    # Flying Wood Splinter Chips visible right at Frame 0!
    for ci in range(10):
        cx = 0.2 + rng.uniform(-0.4, 2.4)
        cz = 0.9 + rng.uniform(0.0, 1.2)
        chip = create_box(f"Chip_{ci}", (0.24, 0.08, 0.11), (cx, 1.65, cz), mat_deck, bevel_w=0.01, ink=0.008)
        kf(chip, "location", pry_start, (cx, 1.65, cz))
        kf(chip, "location", 60, (cx + rng.uniform(-0.8, 2.0), -0.8, cz + rng.uniform(0.5, 2.9)))
        kf(chip, "rotation_euler", 60, (rng.uniform(-4, 4), rng.uniform(-4, 4), rng.uniform(-4, 4)))

    # Reusable 3D Deda Mascot standing solidly on his shoes atop Pier_S1 (z = 0.45)!
    deda = import_deda(scene)
    d_root = deda["Deda_Root"]
    d_root.location = (-1.15, -3.15, 0.45)
    d_root.rotation_euler = (0, 0, math.radians(-20))
    d_root.scale = (1.06, 1.06, 1.06)
    set_obj_hidden(deda["Deda_Prop_Crowbar"], False)
    set_obj_hidden(deda["Deda_Prop_Sparkle"], True)
    # High-energy wide grin for Hook & Thumbnail!
    set_obj_hidden(deda["Deda_Mouth_Smile"], True)
    set_obj_hidden(deda["Deda_Mouth_WideGrin"], False)
    sh_r = deda["Deda_Shoulder_R_Ctrl"]
    kf(sh_r, "rotation_euler", 0, (math.radians(-74), math.radians(-10), math.radians(32)))
    kf(sh_r, "rotation_euler", 24, (math.radians(-48), math.radians(-8), math.radians(36)))
    kf(sh_r, "rotation_euler", 55, (math.radians(-68), math.radians(-10), math.radians(34)))

    cam, target = add_camera(scene, lens=25.0)
    kf(cam, "location", 0, (-0.15, -11.4, 2.55))
    kf(cam, "location", dur, (0.15, -10.2, 2.40))
    kf(target, "location", 0, (0.20, 1.2, 2.55))
    kf(target, "location", dur, (0.40, 1.4, 2.45))

    return 18 if is_thumb else 22


def build_shot_2(scene: bpy.types.Scene, dur: int, lookdev_part: int = 1) -> int:
    set_world_gradient(scene, "#09101E", "#1C2538", "#0A0F1C", strength=1.15)
    add_light(scene, "Key_Warm", "AREA", (-3.5, -6.5, 6.5), (50, 0, -25), 950.0, "#FFE0A3", 4.0)
    add_light(scene, "Crimson_Tax", "POINT", (-2.6, -1.2, 3.2), (0, 0, 0), 380.0, "#EF4444", 1.5, glossy=False)
    add_light(scene, "Emerald_Free", "POINT", (4.5, 0.2, 5.5), (0, 0, 0), 520.0, "#10B981", 2.0, glossy=False)

    mat_wood = make_wood_mat("Mat_LumberS2", "#8C5A2B", "#C88B48", roughness=0.48, plank_scale=2.8)
    mat_hull = make_wood_mat("Mat_ShipHullS2", "#542E14", "#8A5226", roughness=0.48, plank_scale=2.4)
    mat_sail = make_pbr_mat("Mat_SailS2", "#F8FAFC", roughness=0.68)
    mat_stone = make_pbr_mat("Mat_CustomsStone", "#334155", roughness=0.78)
    mat_iron = make_pbr_mat("Mat_StampIron", "#1E293B", roughness=0.35, metallic=0.85)
    mat_red = make_pbr_mat("Mat_TaxRed", "#EF4444", roughness=0.3, emission_hex="#DC2626", emission_str=3.5)
    mat_green = make_pbr_mat("Mat_FreeGreen", "#10B981", roughness=0.25, emission_hex="#10B981", emission_str=4.5)
    mat_gold = make_pbr_mat("Mat_GoldCoin", "#FBBF24", roughness=0.18, metallic=0.92, coat=0.25)

    build_ocean(scene, "Ocean_S2", size=90.0, amp=0.18, freq=0.4, end_frame=dur)
    create_box("Wharf_S2", (6.5, 5.2, 0.8), (-3.2, 0.0, 0.35), mat_stone, bevel_w=0.05, ink=0.016)

    # Stacked raw lumber logs on the wharf
    for row in range(3):
        for col in range(3):
            create_cyl_log(f"TaxLog_{row}_{col}", 1.9, 0.21, (-2.6, -0.5 + col * 0.45, 0.96 + row * 0.40), mat_wood, ink=0.010)

    # Open Brass-Trimmed Customs Chest on left side of wharf (x = -4.6)
    create_box("Chest_Body", (1.1, 0.8, 0.65), (-4.6, -0.2, 1.05), mat_hull, bevel_w=0.03, ink=0.012)
    create_box("Chest_GoldPile", (0.85, 0.55, 0.16), (-4.6, -0.2, 1.38), mat_gold, bevel_w=0.02)

    # Giant Cast-Iron TAX Stamp slamming down
    stamp_grp = bpy.data.objects.new("TaxStamp_Grp", None)
    scene.collection.objects.link(stamp_grp)
    stamp_base = create_box("Stamp_Head", (2.1, 1.4, 0.42), (0, 0, 0), mat_iron, bevel_w=0.04, ink=0.016)
    stamp_base.parent = stamp_grp
    stamp_handle = create_box("Stamp_Handle", (0.45, 0.45, 2.2), (0, 0, 1.25), mat_iron, bevel_w=0.03, ink=0.014)
    stamp_handle.parent = stamp_grp
    tax_txt = make_3d_text("Tax_Label", "TAX", (0, -0.74, 0.0), 0.72, 0.08, mat_red, ink=0.012)
    tax_txt.parent = stamp_grp

    slam_f = int(dur * 0.22)
    kf(stamp_grp, "location", 0, (-2.6, -0.05, 5.2))
    kf(stamp_grp, "location", slam_f, (-2.6, -0.05, 2.25))
    kf(stamp_grp, "location", slam_f + 4, (-2.6, -0.05, 2.40))
    kf(stamp_grp, "location", slam_f + 8, (-2.6, -0.05, 2.25))

    # Gold coins arc cleanly OVER top of lumber stack into the open Customs Chest (zero log clipping!)
    rng = random.Random(202)
    for ci in range(12):
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.14, depth=0.05, location=(-2.6, -0.2, 2.30))
        coin = bpy.context.active_object
        coin.name = f"Coin_{ci}"
        coin.rotation_euler = (math.radians(78), 0, rng.uniform(0, 3))
        coin.data.materials.append(mat_gold)
        add_ink(coin, 0.005)
        f0 = slam_f + ci * 2
        f_mid = min(dur, f0 + 10)
        f_end = min(dur, f0 + 22)
        kf(coin, "location", 0, (-2.6, -0.2, 2.0))
        kf(coin, "scale", 0, (0.01, 0.01, 0.01))
        kf(coin, "location", f0, (-2.8, -0.2, 2.35))
        kf(coin, "scale", f0, (1.0, 1.0, 1.0))
        kf(coin, "location", f_mid, (-3.7, -0.3, 3.25 + rng.uniform(-0.2, 0.3)))
        kf(coin, "location", f_end, (-4.6 + rng.uniform(-0.25, 0.25), -0.2 + rng.uniform(-0.15, 0.15), 1.48))

    # Right Side: Tall Wide 0% TAX Stone Archway + Shorter Finished Ship sailing cleanly underneath!
    create_box("Arch_Pillar_L", (0.75, 0.9, 6.8), (2.2, 0.5, 3.4), mat_stone, bevel_w=0.04, ink=0.016)
    create_box("Arch_Pillar_R", (0.75, 0.9, 6.8), (6.8, 0.5, 3.4), mat_stone, bevel_w=0.04, ink=0.016)
    create_box("Arch_Top", (5.5, 1.0, 1.1), (4.5, 0.5, 6.95), mat_stone, bevel_w=0.04, ink=0.016)
    make_3d_text("Zero_Label", "0% TAX", (4.5, -0.05, 6.95), 0.72, 0.08, mat_green, ink=0.011)

    ship2, _ = build_stylized_ship("Ship_S2", length=6.2, beam=1.7, height=1.35, masts=2, mast_height=3.2, mat_hull=mat_hull, mat_deck=mat_wood, mat_sail=mat_sail, mat_gold=mat_gold)
    ship2.rotation_euler = (0, 0, math.radians(-88))
    kf(ship2, "location", 0, (4.5, 9.0, -0.15))
    kf(ship2, "location", dur, (4.5, -3.5, -0.15))

    # Camera starts centered on TAX stamp & chest, then pans cleanly right to center 0% TAX Arch + Ship!
    cam, target = add_camera(scene, lens=28.0)
    kf(cam, "location", 0, (-3.3, -9.2, 2.8))
    kf(cam, "location", int(dur * 0.44), (-3.1, -8.8, 2.7))
    kf(cam, "location", dur, (4.5, -10.8, 3.3))
    kf(target, "location", 0, (-3.3, 0.0, 1.9))
    kf(target, "location", int(dur * 0.44), (-3.2, 0.0, 1.9))
    kf(target, "location", dur, (4.5, 0.5, 3.2))

    return int(dur * 0.85) if lookdev_part == 2 else int(dur * 0.28)


def build_shot_3(scene: bpy.types.Scene, dur: int) -> int:
    set_world_gradient(scene, "#0B1528", "#2B3A55", "#0E172A", strength=1.15)
    add_light(scene, "Key_Sunset", "AREA", (-5.5, -7.5, 6.0), (55, 0, -35), 1000.0, "#FDBA74", 4.5)
    add_light(scene, "Fill_Sky", "AREA", (5.0, -5.0, 8.0), (45, 0, 35), 450.0, "#60A5FA", 5.0)
    add_light(scene, "Cargo_Glow", "POINT", (0.0, -0.8, 1.8), (0, 0, 0), 320.0, "#F59E0B", 2.0, glossy=False)

    mat_hull = make_wood_mat("Mat_HullS3", "#5A3216", "#8C5226", roughness=0.48, plank_scale=2.4)
    mat_cargo = make_wood_mat("Mat_CargoS3", "#B97D3B", "#E0AA62", roughness=0.45, plank_scale=3.2)
    mat_sail = make_pbr_mat("Mat_SailS3", "#FAF4E4", roughness=0.68)
    mat_gold = make_pbr_mat("Mat_GoldS3", "#FBBF24", roughness=0.25, emission_hex="#F59E0B", emission_str=5.5)

    build_ocean(scene, "Ocean_S3", size=90.0, amp=0.22, freq=0.35, end_frame=dur)

    ship3, extras = build_stylized_ship("Ship_Columbus", length=11.0, beam=2.8, height=2.2, masts=3, mast_height=4.5, mat_hull=mat_hull, mat_deck=mat_cargo, mat_sail=mat_sail, mat_gold=mat_gold, cutaway=True)
    ship3.location = (0.0, 2.5, -0.25)

    rng = random.Random(303)
    for idx, obj in enumerate(extras):
        final_loc = obj.location.copy()
        final_scale = obj.scale.copy()
        f_start = min(dur - 40, 4 + idx * 6)
        f_land = min(dur - 16, f_start + 18)
        kf(obj, "location", 0, (final_loc.x, final_loc.y - 2.2, final_loc.z + 6.5 + rng.uniform(0, 2.0)))
        kf(obj, "scale", 0, (0.01, 0.01, 0.01))
        kf(obj, "location", f_start, (final_loc.x, final_loc.y - 1.2, final_loc.z + 4.5))
        kf(obj, "scale", f_start, (0.7, 0.7, 0.7))
        kf(obj, "location", f_land, tuple(final_loc))
        kf(obj, "scale", f_land, tuple(final_scale))

    kf(ship3, "location", 0, (0.0, 2.5, -0.25))
    kf(ship3, "location", int(dur * 0.65), (0.0, 2.5, -0.25))
    kf(ship3, "location", dur, (1.8, 2.5, -0.18))

    cam, target = add_camera(scene, lens=24.0)
    kf(cam, "location", 0, (-2.6, -14.8, 3.8))
    kf(cam, "location", dur, (2.4, -15.6, 3.2))
    kf(target, "location", 0, (0.0, 2.0, 2.4))
    kf(target, "location", dur, (0.8, 2.0, 2.6))

    return int(dur * 0.74)


def build_shot_4(scene: bpy.types.Scene, dur: int, lookdev_part: int = 2) -> int:
    set_world_gradient(scene, "#06111E", "#122A42", "#070E1A", strength=1.10)
    add_light(scene, "Key_GoldTable", "AREA", (-11.0, -4.5, 5.0), (48, 0, -22), 900.0, "#FFE0A3", 3.5)
    add_light(scene, "Rim_GoldTable", "AREA", (-7.5, 2.5, 4.0), (-55, 0, 145), 600.0, "#FBBF24", 3.0)
    add_light(scene, "Storm_Key", "AREA", (1.5, -7.5, 9.0), (50, 0, 15), 1200.0, "#93C5FD", 6.0)
    add_light(scene, "Storm_Rim", "AREA", (7.0, 5.0, 6.0), (-50, 0, 135), 800.0, "#FBBF24", 4.0)
    lightning = add_light(scene, "Lightning", "POINT", (4.0, 4.0, 9.0), (0, 0, 0), 0.0, "#E0F2FE", 3.0, glossy=False)

    for lf in (int(dur * 0.55), int(dur * 0.82)):
        kf(lightning.data, "energy", max(0, lf - 2), 0.0)
        kf(lightning.data, "energy", lf, 3800.0)
        kf(lightning.data, "energy", min(dur, lf + 3), 0.0)

    mat_hull = make_wood_mat("Mat_HullS4", "#45240E", "#7D4822", roughness=0.55, plank_scale=2.4)
    mat_deck = make_wood_mat("Mat_DeckS4", "#8F5926", "#C88C4B", roughness=0.48, plank_scale=3.0)
    mat_sail = make_pbr_mat("Mat_SailS4", "#CBD5E1", roughness=0.75)
    mat_gold = make_pbr_mat("Mat_GoldS4", "#FBBF24", roughness=0.16, metallic=0.95, coat=0.25)
    mat_rain = make_pbr_mat("Mat_RainThin", "#BAE6FD", roughness=0.05, alpha=0.35)

    # Left London Dock Table (0..38% = "dismantle into tax-free wood")
    # Shows neatly stacked salvaged oak planks + detailed individual stacked beveled coin discs!
    create_box("GreedyTable", (4.8, 3.4, 0.4), (-10.0, 0.0, 1.35), mat_hull, bevel_w=0.03, ink=0.015)
    for p_i in range(3):
        create_box(f"SalvagedPlank_{p_i}", (1.5, 0.55, 0.16), (-11.3, -0.3 + (p_i % 2) * 0.25, 1.65 + p_i * 0.18), mat_deck, bevel_w=0.02, ink=0.009)

    stack_specs = [(-9.8, -0.4, 10), (-9.2, 0.2, 16), (-8.6, -0.3, 12), (-9.4, -0.9, 8)]
    for si, (sx, sy, n_coins) in enumerate(stack_specs):
        for ci in range(n_coins):
            bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.22, depth=0.045, location=(sx + (ci % 2) * 0.012, sy - (ci % 3) * 0.008, 1.58 + ci * 0.052))
            c = bpy.context.active_object
            c.name = f"CoinDisc_{si}_{ci}"
            bv = c.modifiers.new("Bevel", "BEVEL")
            bv.width = 0.008
            c.data.materials.append(mat_gold)
            add_ink(c, 0.004)

    # Furious Atlantic Storm right side (39%..100% = "Instead, greedy owners sailed it back for round two...")
    ocean = build_ocean(scene, "Ocean_Storm", size=90.0, amp=0.95, freq=0.52, mat=make_ocean_mat("Mat_StormSea", "#030E1A", "#0C3547", "#E2E8F0", 0.62), end_frame=dur)
    ocean.location = (4.0, 6.0, 0.0)

    ship4, _ = build_stylized_ship("Ship_S4_Sink", length=10.5, beam=2.6, height=2.2, masts=3, mast_height=4.4, mat_hull=mat_hull, mat_deck=mat_deck, mat_sail=mat_sail, mat_gold=None)
    turn_f = int(dur * 0.39)  # Syncs right onto "Instead, greedy owners..." (~25.80s)
    kf(ship4, "location", 0, (4.2, 2.0, 0.15))
    kf(ship4, "rotation_euler", 0, (math.radians(4), math.radians(-5), math.radians(-18)))
    kf(ship4, "location", int(dur * 0.65), (3.8, 2.0, -0.15))
    kf(ship4, "rotation_euler", int(dur * 0.65), (math.radians(-10), math.radians(-18), math.radians(-16)))
    kf(ship4, "location", dur, (3.4, 2.0, -2.05))
    kf(ship4, "rotation_euler", dur, (math.radians(14), math.radians(-38), math.radians(-14)))

    # Subtle thin translucent rain streaks (never thick white sticks!)
    rng = random.Random(404)
    for ri in range(22):
        rx = 1.0 + rng.uniform(-3.5, 5.5)
        rz = rng.uniform(1.0, 7.0)
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.009, depth=0.85, location=(rx, -2.5 + rng.uniform(-2, 3), rz), rotation=(0, math.radians(16), 0))
        rain = bpy.context.active_object
        rain.name = f"Rain_{ri}"
        rain.data.materials.append(mat_rain)
        kf(rain, "location", turn_f, (rx + 1.5, rain.location.y, rz + 4.5))
        kf(rain, "location", dur, (rx - 1.5, rain.location.y, rz - 5.5))

    cam, target = add_camera(scene, lens=26.0)
    kf(cam, "location", 0, (-9.8, -5.2, 3.0))
    kf(cam, "location", turn_f - 4, (-9.5, -4.9, 2.9))
    kf(cam, "location", turn_f + 10, (1.8, -12.8, 3.2))
    kf(cam, "location", dur, (2.6, -11.5, 2.6))

    kf(target, "location", 0, (-9.8, 0.0, 1.85))
    kf(target, "location", turn_f - 4, (-9.7, 0.0, 1.85))
    kf(target, "location", turn_f + 10, (3.6, 2.0, 1.8))
    kf(target, "location", dur, (3.4, 2.0, 1.0))

    return int(dur * 0.16) if lookdev_part == 1 else int(dur * 0.78)


def build_shot_5(scene: bpy.types.Scene, dur: int) -> int:
    set_world_gradient(scene, "#06111E", "#132942", "#070E1A", strength=1.12)
    add_light(scene, "Key_Moon", "AREA", (-4.5, -7.5, 7.5), (52, 0, -28), 950.0, "#BAE6FD", 4.5)
    add_light(scene, "Sand_Warm", "POINT", (-0.5, -1.5, 1.2), (0, 0, 0), 480.0, "#F59E0B", 2.0, glossy=False)
    add_light(scene, "Coast_Glow", "POINT", (8.0, 21.0, 5.5), (0, 0, 0), 900.0, "#FBBF24", 1.5, glossy=False)

    mat_hull = make_wood_mat("Mat_BaronHull", "#3B1E0D", "#703E1E", roughness=0.52, plank_scale=2.4)
    mat_cargo = make_wood_mat("Mat_BaronLogs", "#B97D3B", "#E0AA62", roughness=0.45, plank_scale=3.0)
    mat_sail = make_pbr_mat("Mat_SailS5", "#E2E8F0", roughness=0.72)
    mat_sand = make_pbr_mat("Mat_Sandbank", "#D97706", roughness=0.85)
    mat_beacon = make_pbr_mat("Mat_Beacon", "#FEF08A", roughness=0.1, emission_hex="#FDE047", emission_str=12.0)
    mat_lh_red = make_pbr_mat("Mat_LHRed", "#DC2626", roughness=0.6)
    mat_cliff = make_pbr_mat("Mat_Cliff", "#1E293B", roughness=0.85)

    build_ocean(scene, "Ocean_S5", size=90.0, amp=0.48, freq=0.42, mat=make_ocean_mat("Mat_ChannelSea", "#041221", "#0F4057", "#E2E8F0", 0.66), end_frame=dur)

    # Submerged Goodwin Sands Bank
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=3.5, location=(-0.5, 0.8, -1.75))
    sand = bpy.context.active_object
    sand.name = "GoodwinSands"
    sand.scale = (1.6, 1.1, 0.50)
    for p in sand.data.polygons:
        p.use_smooth = True
    sand.data.materials.append(mat_sand)

    # Distant French/English Coastal Cliff & Red/White Striped Lighthouse clearly separated above/right of ship!
    create_box("Coast_Cliff", (6.5, 4.0, 3.2), (10.2, 24.0, 1.2), mat_cliff, bevel_w=0.25, ink=0.02)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.46, depth=2.6, location=(10.2, 24.0, 4.1))
    lh1 = bpy.context.active_object
    lh1.data.materials.append(mat_sail)
    add_ink(lh1, 0.02)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.42, depth=1.8, location=(10.2, 24.0, 6.2))
    lh2 = bpy.context.active_object
    lh2.data.materials.append(mat_lh_red)
    add_ink(lh2, 0.02)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=0.40, location=(10.2, 24.0, 7.3))
    bulb = bpy.context.active_object
    bulb.data.materials.append(mat_beacon)

    # ONE Continuous 5,000-ton Ship split at midships (half_mode="stern" + half_mode="bow")!
    crash_f = int(dur * 0.36)
    stern, _ = build_stylized_ship("Baron_Stern", length=11.8, beam=3.1, height=2.45, masts=2, mast_height=4.4, mat_hull=mat_hull, mat_deck=mat_cargo, mat_sail=mat_sail, mat_gold=mat_beacon, half_mode="stern")
    bow, _ = build_stylized_ship("Baron_Bow", length=11.8, beam=3.1, height=2.45, masts=2, mast_height=4.4, mat_hull=mat_hull, mat_deck=mat_cargo, mat_sail=mat_sail, mat_gold=mat_beacon, half_mode="bow")

    # Joined cleanly until crash_f, then snaps open in a V-crack at midships!
    kf(stern, "location", 0, (-2.0, 1.2, -0.15))
    kf(stern, "rotation_euler", 0, (0, 0, math.radians(-6)))
    kf(stern, "location", crash_f, (0.0, 1.2, -0.05))
    kf(stern, "rotation_euler", crash_f, (0, 0, math.radians(-6)))
    kf(stern, "location", dur, (-0.35, 1.2, -0.30))
    kf(stern, "rotation_euler", dur, (math.radians(6), math.radians(18), math.radians(-10)))

    kf(bow, "location", 0, (-2.0, 1.2, -0.15))
    kf(bow, "rotation_euler", 0, (0, 0, math.radians(-6)))
    kf(bow, "location", crash_f, (0.0, 1.2, -0.05))
    kf(bow, "rotation_euler", crash_f, (0, 0, math.radians(-6)))
    kf(bow, "location", dur, (0.45, 1.1, -0.35))
    kf(bow, "rotation_euler", dur, (math.radians(-8), math.radians(-22), math.radians(2)))

    # Cylindrical timber logs spilling cleanly forward across waves!
    rng = random.Random(505)
    for li in range(18):
        log = create_cyl_log(f"FreeLog_{li}", 1.25, 0.14, (0.0, 0.2, 0.6), mat_cargo, ink=0.008)
        kf(log, "location", 0, (0.0, 1.0, 0.5))
        kf(log, "rotation_euler", 0, (0, math.radians(90), 0))
        kf(log, "scale", 0, (0.01, 0.01, 0.01))
        kf(log, "location", crash_f, (0.0, 0.2, 0.7))
        kf(log, "rotation_euler", crash_f, (0, math.radians(90), 0.2))
        kf(log, "scale", crash_f, (1.0, 1.0, 1.0))
        kf(log, "location", dur, (0.2 + rng.uniform(-3.2, 4.5), -1.5 + rng.uniform(-2.0, 2.5), 0.14))
        kf(log, "rotation_euler", dur, (rng.uniform(-0.15, 0.15), math.radians(90), rng.uniform(-2.0, 2.0)))

    cam, target = add_camera(scene, lens=24.0)
    kf(cam, "location", 0, (-2.2, -13.6, 3.4))
    kf(cam, "location", crash_f, (-0.5, -12.6, 3.1))
    kf(cam, "location", dur, (1.2, -13.4, 3.7))
    kf(target, "location", 0, (0.0, 1.4, 2.0))
    kf(target, "location", dur, (1.0, 2.6, 2.1))

    return int(dur * 0.74)


def build_shot_6(scene: bpy.types.Scene, dur: int) -> int:
    set_world_gradient(scene, "#0D1526", "#16243D", "#0A101E", strength=1.05)
    add_light(scene, "Key_Warm", "AREA", (-3.5, -6.5, 4.5), (55, 0, -28), 800.0, "#FFE4B5", 3.5)
    add_light(scene, "Fill_Cool", "AREA", (4.0, -5.5, 3.0), (65, 0, 35), 260.0, "#7DD3FC", 4.0)

    mat_bg = make_pbr_mat("Mat_StageFloor", "#111A2E", roughness=0.58)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=12.0, depth=0.4, location=(0, 0, -0.2))
    floor = bpy.context.active_object
    floor.data.materials.append(mat_bg)

    # Soft Radial Amber Halo Backdrop Shader
    mat_halo = bpy.data.materials.new("Mat_SoftRadialHalo")
    mat_halo.use_nodes = True
    nt = mat_halo.node_tree
    nt.nodes.clear()
    out_h = nt.nodes.new("ShaderNodeOutputMaterial")
    emis_h = nt.nodes.new("ShaderNodeEmission")
    emis_h.inputs["Strength"].default_value = 1.45
    tc_h = nt.nodes.new("ShaderNodeTexCoord")
    mp_h = nt.nodes.new("ShaderNodeMapping")
    mp_h.inputs["Location"].default_value = (-0.5, -0.5, 0.0)
    mp_h.inputs["Scale"].default_value = (1.65, 1.65, 1.0)
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "QUADRATIC_SPHERE"
    ramp_h = nt.nodes.new("ShaderNodeValToRGB")
    ramp_h.color_ramp.elements[0].position = 0.0
    ramp_h.color_ramp.elements[0].color = srgb("#0D1526")
    e_mid = ramp_h.color_ramp.elements.new(0.45)
    e_mid.color = srgb("#9A4F10")
    ramp_h.color_ramp.elements[2].position = 1.0
    ramp_h.color_ramp.elements[2].color = srgb("#F59E0B")
    nt.links.new(tc_h.outputs["Generated"], mp_h.inputs["Vector"])
    nt.links.new(mp_h.outputs["Vector"], grad.inputs["Vector"])
    nt.links.new(grad.outputs["Fac"], ramp_h.inputs["Fac"])
    nt.links.new(ramp_h.outputs["Color"], emis_h.inputs["Color"])
    nt.links.new(emis_h.outputs["Emission"], out_h.inputs["Surface"])

    bpy.ops.mesh.primitive_plane_add(size=14.0, location=(0.0, 4.2, 3.0))
    halo = bpy.context.active_object
    halo.rotation_euler = (math.radians(90), 0, 0)
    halo.data.materials.append(mat_halo)

    mat_wood = make_wood_mat("Mat_PlankS6", "#8F5926", "#C88C4B", roughness=0.45, plank_scale=2.8)
    mat_sail = make_pbr_mat("Mat_SailS6", "#FAF4E4", roughness=0.60)
    mat_rope = make_pbr_mat("Mat_RopeS6", "#1E1B18", roughness=0.75)

    # Reusable 3D Deda standing solidly on his shoes at z = 0.0!
    deda = import_deda(scene)
    d_root = deda["Deda_Root"]
    d_root.location = (-0.85, -0.5, 0.0)
    d_root.rotation_euler = (0, 0, math.radians(-14))
    d_root.scale = (1.06, 1.06, 1.06)
    set_obj_hidden(deda["Deda_Prop_Crowbar"], True)
    set_obj_hidden(deda["Deda_Prop_Sparkle"], False)
    set_obj_hidden(deda["Deda_Mouth_Smile"], False)
    set_obj_hidden(deda["Deda_Mouth_WideGrin"], True)
    sh_r = deda["Deda_Shoulder_R_Ctrl"]
    sh_r.rotation_euler = (math.radians(-82), math.radians(8), math.radians(24))
    spark = deda["Deda_Prop_Sparkle"]
    spark.location = (0.0, -0.18, 0.14)
    spark.rotation_euler = (math.radians(5), 0, 0)
    kf(spark, "scale", 0, (0.85, 0.85, 0.85))
    kf(spark, "scale", int(dur * 0.55), (1.35, 1.35, 1.35))
    kf(spark, "scale", dur, (1.1, 1.1, 1.1))

    # Right side: Neat stack of oak planks that sprouts 3 masts + REAL curved billowing canvas sails & rigging!
    plank_boat = bpy.data.objects.new("PlankBoat_Grp", None)
    scene.collection.objects.link(plank_boat)
    plank_boat.location = (0.85, -0.2, 0.0)
    plank_boat.rotation_euler = (0, 0, math.radians(24))

    for row in range(3):
        for col in range(2):
            p_box = create_box(
                f"ZingerPlank_{row}_{col}",
                (2.2, 0.46, 0.22),
                (0, -0.24 + col * 0.48, 0.12 + row * 0.24),
                mat_wood,
                bevel_w=0.02,
                ink=0.012,
            )
            p_box.parent = plank_boat

    pop_f = int(dur * 0.50)
    masts_grp = bpy.data.objects.new("PopMasts_Grp", None)
    scene.collection.objects.link(masts_grp)
    masts_grp.parent = plank_boat
    for mi, mx in enumerate((-0.72, 0.0, 0.72)):
        mh = 2.25 if mi == 1 else 1.75
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.05, depth=mh, location=(mx, 0, 0.72 + mh * 0.5))
        m = bpy.context.active_object
        m.data.materials.append(mat_wood)
        add_ink(m, 0.010)
        m.parent = masts_grp

        y_bar = create_box(f"ZingerYard_{mi}", (0.05, 1.0, 0.05), (mx, 0, 0.72 + mh * 0.86), mat_wood, bevel_w=0.01, ink=0.008)
        y_bar.parent = masts_grp
        # Curved billowing canvas sail instead of flat box!
        sail = create_curved_sail(f"ZingerSail_{mi}", 0.92, mh * 0.62, mat_sail, ink=0.010)
        sail.parent = masts_grp
        sail.location = (mx + 0.07, 0, 0.72 + mh * 0.54)
        # Rigging lines down to plank stack edges
        connect_rope(f"ZingerRopeL_{mi}", (mx, 0, 0.72 + mh * 0.92), (mx, -0.42, 0.72), 0.012, mat_rope, masts_grp)
        connect_rope(f"ZingerRopeR_{mi}", (mx, 0, 0.72 + mh * 0.92), (mx, 0.42, 0.72), 0.012, mat_rope, masts_grp)

    kf(masts_grp, "scale", 0, (1.0, 1.0, 0.001))
    kf(masts_grp, "scale", pop_f, (1.0, 1.0, 0.001))
    kf(masts_grp, "scale", min(dur, pop_f + 10), (1.08, 1.08, 1.15))
    kf(masts_grp, "scale", min(dur, pop_f + 16), (1.0, 1.0, 1.0))

    kf(plank_boat, "location", 0, (0.85, -0.2, 0.0))
    kf(plank_boat, "location", pop_f + 8, (0.85, -0.2, 0.0))
    kf(plank_boat, "location", dur, (1.15, -0.6, 0.05))

    cam, target = add_camera(scene, lens=27.0)
    kf(cam, "location", 0, (0.0, -8.2, 1.95))
    kf(cam, "location", dur, (0.0, -7.3, 1.85))
    kf(target, "location", 0, (0.05, 0.0, 1.35))
    kf(target, "location", dur, (0.05, -0.1, 1.40))

    return min(dur - 4, pop_f + 22)


BUILDERS = {
    1: build_shot_1,
    2: build_shot_2,
    3: build_shot_3,
    4: build_shot_4,
    5: build_shot_5,
    6: build_shot_6,
}


def encode_frames_to_mp4(frames_dir: Path, out_mp4: Path, fps: int) -> None:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-framerate", str(fps),
            "-i", str(frames_dir / "frame_%04d.png"),
            "-vf", "scale=1080:1920:flags=lanczos",
            "-c:v", "libx264", "-preset", "fast", "-crf", "14",
            "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-r", str(fps),
            str(out_mp4),
        ],
        check=True,
    )


def main() -> None:
    args = parse_args()
    sched = json.loads(SCHEDULE_JSON.read_text(encoding="utf-8"))
    fps = sched["fps"]
    shots_to_run = [int(args.shot)] if args.shot != "all" else [1, 2, 3, 4, 5, 6]

    QA_DIR.mkdir(parents=True, exist_ok=True)
    THUMB_RAW.parent.mkdir(parents=True, exist_ok=True)

    for sid in shots_to_run:
        s_info = next(s for s in sched["shots"] if s["shot_id"] == sid)
        dur = s_info["durationFrames"]
        scene = reset_scene(fps=fps)

        if args.mode == "thumb" and sid == 1:
            hero_f = build_shot_1(scene, dur, is_thumb=True)
            smooth_all_fcurves()
            configure_render_res(scene, "thumb")
            scene.frame_set(hero_f)
            scene.render.filepath = str(THUMB_RAW)
            bpy.ops.render.render(write_still=True)
            print(f"[ep09_blender] Thumbnail rendered (frame {hero_f}) -> {THUMB_RAW}")
            continue

        if args.mode == "lookdev":
            if sid == 2:
                for part in (1, 2):
                    scene = reset_scene(fps=fps)
                    hf = build_shot_2(scene, dur, lookdev_part=part)
                    smooth_all_fcurves()
                    configure_render_res(scene, "lookdev")
                    scene.frame_set(hf)
                    out_png = QA_DIR / f"lookdev_shot2_p{part}.png"
                    scene.render.filepath = str(out_png)
                    bpy.ops.render.render(write_still=True)
                continue
            if sid == 4:
                for part in (1, 2):
                    scene = reset_scene(fps=fps)
                    hf = build_shot_4(scene, dur, lookdev_part=part)
                    smooth_all_fcurves()
                    configure_render_res(scene, "lookdev")
                    scene.frame_set(hf)
                    out_png = QA_DIR / f"lookdev_shot4_p{part}.png"
                    scene.render.filepath = str(out_png)
                    bpy.ops.render.render(write_still=True)
                continue

        hero_f = BUILDERS[sid](scene, dur)
        smooth_all_fcurves()

        if args.mode == "lookdev":
            configure_render_res(scene, "lookdev")
            scene.frame_set(0 if sid == 1 else hero_f)
            out_png = QA_DIR / f"lookdev_shot{sid}.png"
            scene.render.filepath = str(out_png)
            bpy.ops.render.render(write_still=True)
            print(f"[ep09_blender] Lookdev Shot {sid} -> {out_png}")
        elif args.mode == "bench":
            configure_render_res(scene, "bench")
            scene.frame_set(hero_f)
            out_png = QA_DIR / f"bench_shot{sid}.png"
            scene.render.filepath = str(out_png)
            bpy.ops.render.render(write_still=True)
            print(f"[ep09_blender] Bench Shot {sid} -> {out_png}")
        elif args.mode == "full":
            configure_render_res(scene, "full")
            f_dir = RENDERS_DIR / f"shot{sid}"
            f_dir.mkdir(parents=True, exist_ok=True)
            scene.frame_start = 0
            scene.frame_end = dur - 1
            scene.render.filepath = str(f_dir / "frame_####.png")
            bpy.ops.render.render(animation=True)
            out_mp4 = VIDEO_MONTAGE_PUB / f"shot{sid}.mp4"
            encode_frames_to_mp4(f_dir, out_mp4, fps)
            print(f"[ep09_blender] Full Shot {sid} ({dur}f) -> {out_mp4}")


if __name__ == "__main__":
    main()
