import math
import os
import bpy
from mathutils import Euler, Vector

EP_DIR = r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep11_toyota_turbo_spring"
DEDA_BLEND = r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\blender\deda_mascot.blend"
QA_DIR = os.path.join(EP_DIR, "qa")
RENDERS_DIR = os.path.join(EP_DIR, "renders")
THUMB_DIR = os.path.join(EP_DIR, "thumbnail")

SHOT_FRAMES = {
    1: 191,
    2: 204,
    3: 212,
    4: 218,
    5: 183,
    6: 128,
}

LOOKDEV_FRAMES = {
    1: 12,
    2: 85,
    3: 155,
    4: 158,
    5: 118,
    6: 68,
}


def srgb(hex_str: str):
    h = hex_str.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), 1.0)


def reset_scene(fps: int = 24):
    # Safe in-process scene clear for Blender MCP: NEVER call read_factory_settings
    # because it unloads user addons and disconnects the live Blender MCP server!
    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for block_col in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.cameras,
        bpy.data.lights,
        bpy.data.materials,
        bpy.data.worlds,
        bpy.data.actions,
        bpy.data.images,
    ):
        for item in list(block_col):
            try:
                if item.users == 0:
                    block_col.remove(item)
            except Exception:
                pass
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.08
    return scene


def configure_render_res(scene, mode: str = "full"):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
    used_gpu = False
    if prefs is not None:
        cprefs = prefs.preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                cprefs.compute_device_type = dev_type
                cprefs.get_devices()
                has_dev = False
                for d in cprefs.devices:
                    if d.type == dev_type:
                        d.use = True
                        has_dev = True
                    else:
                        d.use = False
                if has_dev:
                    scene.cycles.device = "GPU"
                    used_gpu = True
                    break
            except Exception:
                continue
    if not used_gpu:
        scene.cycles.device = "CPU"

    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPTIX" if used_gpu else "OPENIMAGEDENOISE"
    except Exception:
        pass
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.sample_clamp_indirect = 8.0

    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_persistent_data = True

    if mode == "lookdev":
        scene.render.resolution_x = 540
        scene.render.resolution_y = 960
        scene.cycles.samples = 14
    elif mode == "thumb":
        scene.render.resolution_x = 1080
        scene.render.resolution_y = 1920
        scene.cycles.samples = 64
    else:
        scene.render.resolution_x = 720
        scene.render.resolution_y = 1280
        scene.cycles.samples = 12
    scene.render.resolution_percentage = 100


def make_ink_mat(name="Ep11_Ink_Mat", hex_color="#0A0D12"):
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name)
    if not mat.use_nodes:
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    lp = nt.nodes.new("ShaderNodeLightPath")
    sub = nt.nodes.new("ShaderNodeMath")
    sub.operation = "SUBTRACT"
    sub.inputs[0].default_value = 1.0
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mix = nt.nodes.new("ShaderNodeMixShader")
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = srgb(hex_color)
    emit.inputs["Strength"].default_value = 1.0
    # Match Deda's exact Cycles ink rig: visible ONLY on camera rays & backfaces
    # (1 - Backfacing) * IsCameraRay -> zero shadow blocking on inner objects!
    nt.links.new(geom.outputs["Backfacing"], sub.inputs[1])
    nt.links.new(sub.outputs["Value"], mul.inputs[0])
    nt.links.new(lp.outputs["Is Camera Ray"], mul.inputs[1])
    nt.links.new(mul.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix.inputs[1])
    nt.links.new(emit.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    mat.use_backface_culling = True
    return mat


def add_ink(obj, thickness: float = 0.015):
    if obj.type != "MESH" or obj.data is None:
        return
    ink_mat = make_ink_mat()
    if ink_mat.name not in [m.name for m in obj.data.materials if m]:
        obj.data.materials.append(ink_mat)
    idx = list(obj.data.materials).index(ink_mat)
    mod = obj.modifiers.new("InkOutline", "SOLIDIFY")
    mod.thickness = thickness
    mod.offset = 1.0
    mod.use_flip_normals = True
    mod.material_offset = idx


def make_pbr_mat(
    name: str,
    hex_color: str,
    roughness: float = 0.45,
    metallic: float = 0.0,
    emission_hex: str = None,
    emission_strength: float = 0.0,
    transmission: float = 0.0,
    alpha: float = 1.0,
    ior: float = 1.46,
):
    mat = bpy.data.materials.new(name)
    if not mat.use_nodes:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = srgb(hex_color)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.5
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = ior
    if "Transmission Weight" in bsdf.inputs and transmission > 0.0:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if "Alpha" in bsdf.inputs and alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
    if emission_hex and emission_strength > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = srgb(emission_hex)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def set_world_gradient(scene, horizon_hex="#FFE8B8", mid_hex="#8AD8FF", zenith_hex="#1E6FD9", strength=1.55):
    world = bpy.data.worlds.new("Ep11DaylightWorld")
    scene.world = world
    if not world.use_nodes:
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    tex = nt.nodes.new("ShaderNodeTexCoord")

    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = srgb(horizon_hex)
    e1 = cr.elements.new(0.24)
    e1.color = srgb(mid_hex)
    cr.elements[2].position = 0.68
    cr.elements[2].color = srgb(zenith_hex)

    nt.links.new(tex.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_light(name, ltype, loc, rot_deg, energy, color_hex="#FFF8E8", size=3.0, spot_size_deg=45.0):
    ld = bpy.data.lights.new(name, type=ltype)
    ld.energy = energy
    ld.color = srgb(color_hex)[:3]
    if ltype == "SUN":
        ld.angle = math.radians(2.8)
    elif ltype == "AREA":
        ld.size = size
    elif ltype == "SPOT":
        ld.spot_size = math.radians(spot_size_deg)
        ld.spot_blend = 0.35
        ld.shadow_soft_size = size * 0.15
    elif ltype == "POINT":
        ld.shadow_soft_size = size * 0.25
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    if ltype == "POINT":
        ob.visible_glossy = False
    return ob


def add_camera(name, loc, target, lens=35.0):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_start = 0.05
    cam_data.clip_end = 400.0
    cam = bpy.data.objects.new(name, cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = Vector(loc)

    tgt = bpy.data.objects.new(name + "_Target", None)
    bpy.context.scene.collection.objects.link(tgt)
    tgt.location = Vector(target)

    c = cam.constraints.new(type="TRACK_TO")
    c.target = tgt
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    bpy.context.scene.camera = cam
    return cam, tgt


def kf(obj, data_path: str, frame: int, val):
    if hasattr(obj, data_path):
        setattr(obj, data_path, val)
    obj.keyframe_insert(data_path=data_path, frame=frame)


def smooth_all_fcurves():
    for act in bpy.data.actions:
        fcurves = getattr(act, "fcurves", None)
        if not fcurves and hasattr(act, "layers"):
            for layer in act.layers:
                for strip in layer.strips:
                    for bag in getattr(strip, "channelbags", []):
                        for fc in bag.fcurves:
                            for kp in fc.keyframe_points:
                                kp.interpolation = "BEZIER"
                                kp.handle_left_type = "AUTO_CLAMPED"
                                kp.handle_right_type = "AUTO_CLAMPED"
            continue
        if fcurves:
            for fc in fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "BEZIER"
                    kp.handle_left_type = "AUTO_CLAMPED"
                    kp.handle_right_type = "AUTO_CLAMPED"


def import_deda(scene):
    with bpy.data.libraries.load(DEDA_BLEND, link=False) as (data_from, data_to):
        data_to.objects = [n for n in data_from.objects if n.startswith("Deda_")]
    objs = {}
    for ob in data_to.objects:
        if ob is not None:
            scene.collection.objects.link(ob)
            objs[ob.name] = ob
    return objs


def set_obj_hidden(obj, hidden: bool):
    if obj is None:
        return
    obj.hide_viewport = hidden
    obj.hide_render = hidden
    for ch in getattr(obj, "children_recursive", []):
        ch.hide_viewport = hidden
        ch.hide_render = hidden


def shade_smooth(obj):
    if obj and obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True


def make_box(name, loc, scale, mat, rot_deg=(0, 0, 0), ink=0.015, bevel=0.02):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    ob.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        b = ob.modifiers.new("Bevel", "BEVEL")
        b.width = bevel
        b.segments = 2
    ob.data.materials.append(mat)
    if ink > 0.0:
        add_ink(ob, ink)
    return ob


def make_cyl(name, loc, radius, depth, mat, rot_deg=(0, 0, 0), segs=32, ink=0.014, smooth=True):
    bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=radius, depth=depth, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    ob.data.materials.append(mat)
    if smooth:
        shade_smooth(ob)
    if ink > 0.0:
        add_ink(ob, ink)
    return ob


def make_torus(name, loc, major_r, minor_r, mat, rot_deg=(0, 0, 0), ink=0.012):
    bpy.ops.mesh.primitive_torus_add(
        major_segments=36,
        minor_segments=14,
        major_radius=major_r,
        minor_radius=minor_r,
        location=loc,
    )
    ob = bpy.context.active_object
    ob.name = name
    ob.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    ob.data.materials.append(mat)
    shade_smooth(ob)
    if ink > 0.0:
        add_ink(ob, ink)
    return ob


def make_coil_spring(name, loc, radius=0.22, wire_r=0.032, height=0.65, turns=5.5, mat=None, rot_deg=(0, 0, 0), ink=0.012):
    curve_data = bpy.data.curves.new(name + "_Curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = wire_r
    curve_data.bevel_resolution = 4
    curve_data.use_fill_caps = True
    spline = curve_data.splines.new("POLY")
    steps = int(turns * 24)
    spline.points.add(steps)
    for i in range(steps + 1):
        t = i / steps
        ang = t * turns * 2.0 * math.pi
        x = radius * math.cos(ang)
        y = radius * math.sin(ang)
        z = (t - 0.5) * height
        spline.points[i].co = (x, y, z, 1.0)
    ob = bpy.data.objects.new(name, curve_data)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.convert(target="MESH")
    ob = bpy.context.active_object
    ob.name = name
    ob.location = loc
    ob.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    if mat:
        ob.data.materials.append(mat)
    shade_smooth(ob)
    if ink > 0.0:
        add_ink(ob, ink)
    return ob


def build_turbo_unit(prefix, loc, scale=1.0, ink=0.015):
    parent = bpy.data.objects.new(prefix + "_Group", None)
    bpy.context.scene.collection.objects.link(parent)
    parent.location = loc
    parent.scale = (scale, scale, scale)

    m_alloy = make_pbr_mat(prefix + "_Alloy", "#C9D3DF", roughness=0.24, metallic=0.88)
    m_exhaust = make_pbr_mat(prefix + "_Exhaust", "#6B4F43", roughness=0.52, metallic=0.72)
    m_core = make_pbr_mat(prefix + "_Core", "#343D48", roughness=0.40, metallic=0.80)
    m_blade = make_pbr_mat(prefix + "_Blade", "#E8F1FA", roughness=0.14, metallic=0.95)

    # Cold snail shell
    snail = make_torus(prefix + "_Snail", (0.28, 0.0, 0.0), 0.44, 0.21, m_alloy, rot_deg=(0, 90, 0), ink=ink)
    snail.parent = parent

    # Hot exhaust side
    hot = make_torus(prefix + "_Hot", (-0.36, 0.0, 0.0), 0.36, 0.17, m_exhaust, rot_deg=(0, 90, 0), ink=ink)
    hot.parent = parent

    # Center bearing housing
    core = make_cyl(prefix + "_CoreHub", (-0.04, 0.0, 0.0), 0.22, 0.42, m_core, rot_deg=(0, 90, 0), ink=ink)
    core.parent = parent

    # Intake flange opening facing +X
    flange = make_cyl(prefix + "_IntakeSnout", (0.58, 0.0, 0.0), 0.26, 0.36, m_alloy, rot_deg=(0, 90, 0), ink=ink)
    flange.parent = parent

    # Spinning compressor wheel inside +X snout
    wheel = bpy.data.objects.new(prefix + "_Wheel", None)
    bpy.context.scene.collection.objects.link(wheel)
    wheel.location = (0.42, 0.0, 0.0)
    wheel.parent = parent
    hub = make_cyl(prefix + "_WheelHub", (0.0, 0.0, 0.0), 0.08, 0.18, m_blade, rot_deg=(0, 90, 0), segs=18, ink=0.008)
    hub.parent = wheel
    for b in range(8):
        ang = b * (360.0 / 8.0)
        blade = make_box(
            f"{prefix}_Blade_{b}",
            (0.0, 0.13 * math.cos(math.radians(ang)), 0.13 * math.sin(math.radians(ang))),
            (0.11, 0.16, 0.018),
            m_blade,
            rot_deg=(ang, 0, 18),
            ink=0.006,
            bevel=0.002,
        )
        blade.parent = wheel

    return parent, wheel


def build_celica_rally(prefix, loc, scale=1.0, hood_open=False, ink=0.016):
    car = bpy.data.objects.new(prefix + "_Car", None)
    bpy.context.scene.collection.objects.link(car)
    car.location = loc
    car.scale = (scale, scale, scale)

    m_white = make_pbr_mat(prefix + "_White", "#F4F6F9", roughness=0.22, metallic=0.08)
    m_red = make_pbr_mat(prefix + "_Red", "#DC1E28", roughness=0.24, metallic=0.10)
    m_green = make_pbr_mat(prefix + "_Green", "#0D8A4E", roughness=0.28, metallic=0.05)
    m_glass = make_pbr_mat(prefix + "_Glass", "#1C2E45", roughness=0.08, metallic=0.25)
    m_tire = make_pbr_mat(prefix + "_Tire", "#171A1F", roughness=0.72, metallic=0.02)
    m_gold_rim = make_pbr_mat(prefix + "_Rim", "#F2F4F8", roughness=0.22, metallic=0.75)
    m_headlight = make_pbr_mat(prefix + "_Lamp", "#FFF6DC", roughness=0.15, emission_hex="#FFF1C2", emission_strength=2.2)

    body = make_box(prefix + "_Body", (0.0, 0.0, 0.56), (3.95, 1.72, 0.62), m_white, ink=ink, bevel=0.08)
    body.parent = car

    cabin = make_box(prefix + "_Cabin", (-0.28, 0.0, 1.06), (1.92, 1.46, 0.54), m_white, ink=ink, bevel=0.07)
    cabin.parent = car

    windshield = make_box(prefix + "_Glass", (-0.26, 0.0, 1.05), (1.76, 1.50, 0.42), m_glass, ink=0.01, bevel=0.03)
    windshield.parent = car

    # Castrol red + green racing stripe bands along flank
    stripe_r = make_box(prefix + "_StripeR", (0.15, 0.0, 0.62), (3.98, 1.75, 0.16), m_red, rot_deg=(0, -5, 0), ink=0.01, bevel=0.01)
    stripe_r.parent = car
    stripe_g = make_box(prefix + "_StripeG", (0.25, 0.0, 0.46), (3.98, 1.75, 0.12), m_green, rot_deg=(0, -4, 0), ink=0.01, bevel=0.01)
    stripe_g.parent = car

    # Iconic Celica ST205 GT-Four dual round rally headlamps + tall rear wing
    for sy in (-0.54, 0.54):
        hl = make_cyl(prefix + f"_HeadL_{sy}", (1.98, sy, 0.66), 0.13, 0.08, m_headlight, rot_deg=(0, 90, 0), ink=0.008)
        hl.parent = car
        hl_in = make_cyl(prefix + f"_HeadLin_{sy}", (1.98, sy * 0.62, 0.64), 0.10, 0.08, m_headlight, rot_deg=(0, 90, 0), ink=0.008)
        hl_in.parent = car

    wing_blade = make_box(prefix + "_Wing", (-1.78, 0.0, 1.24), (0.36, 1.68, 0.08), m_red, rot_deg=(0, 8, 0), ink=ink, bevel=0.02)
    wing_blade.parent = car
    for sy in (-0.64, 0.64):
        strut = make_box(prefix + f"_Strut_{sy}", (-1.78, sy, 1.02), (0.24, 0.08, 0.36), m_white, ink=0.01, bevel=0.01)
        strut.parent = car

    if hood_open:
        hood = make_box(prefix + "_HoodOpen", (1.05, 0.0, 1.32), (1.35, 1.54, 0.07), m_white, rot_deg=(0, -42, 0), ink=ink, bevel=0.03)
        hood.parent = car
        engine_bay = make_box(prefix + "_Bay", (1.28, 0.0, 0.78), (1.15, 1.28, 0.34), m_glass, ink=0.01, bevel=0.02)
        engine_bay.parent = car

    # Four rally wheels
    for sx in (-1.22, 1.24):
        for sy in (-0.86, 0.86):
            tire = make_cyl(prefix + f"_Tire_{sx}_{sy}", (sx, sy, 0.36), 0.36, 0.24, m_tire, rot_deg=(90, 0, 0), ink=ink)
            tire.parent = car
            rim = make_cyl(prefix + f"_Rim_{sx}_{sy}", (sx, sy * 1.02, 0.36), 0.23, 0.25, m_gold_rim, rot_deg=(90, 0, 0), segs=20, ink=0.01)
            rim.parent = car

    return car


def build_sky_mountains(scene, color_hex="#4C739C"):
    m_mt = make_pbr_mat("MountainMat", color_hex, roughness=0.88)
    for idx, (x, y, z, sx, sy, sz) in enumerate([
        (-16, 48, 2.5, 22, 12, 7),
        (2, 54, 3.0, 26, 14, 8.5),
        (20, 46, 2.2, 24, 12, 6.5),
    ]):
        bpy.ops.mesh.primitive_cone_add(vertices=7, radius1=1.0, depth=2.0, location=(x, y, z))
        mt = bpy.context.active_object
        mt.name = f"DistantPeak_{idx}"
        mt.scale = (sx, sy, sz)
        mt.data.materials.append(m_mt)


def build_pit_curbs_and_tarmac(scene, asphalt_hex="#49525E", stripe_a="#E52B2B", stripe_b="#F5F7FA"):
    m_asphalt = make_pbr_mat("PitTarmac", asphalt_hex, roughness=0.76)
    make_box("PitFloor", (0, 6, -0.05), (42, 42, 0.1), m_asphalt, ink=0.0, bevel=0.0)
    m_a = make_pbr_mat("CurbA", stripe_a, roughness=0.55)
    m_b = make_pbr_mat("CurbB", stripe_b, roughness=0.55)
    for i in range(-8, 9):
        mat = m_a if i % 2 == 0 else m_b
        make_box(f"Curb_{i}", (i * 1.6, 5.2, 0.04), (1.58, 0.65, 0.10), mat, ink=0.01, bevel=0.02)


def add_air_arrow(name, loc, scale=(0.45, 0.14, 0.14), mat=None, rot_deg=(0, 0, 0), ink=0.01):
    grp = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(grp)
    grp.location = loc
    grp.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")

    shaft = make_box(name + "_Shaft", (-0.18, 0, 0), (scale[0] * 1.2, scale[1], scale[2]), mat, ink=ink, bevel=0.015)
    shaft.parent = grp
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=scale[1] * 1.35, depth=scale[0] * 0.72, location=(scale[0] * 0.55, 0, 0))
    tip = bpy.context.active_object
    tip.name = name + "_Tip"
    tip.rotation_euler = Euler((0, math.radians(90), 0), "XYZ")
    tip.data.materials.append(mat)
    if ink > 0:
        add_ink(tip, ink)
    tip.parent = grp
    return grp


# ---------------------------------------------------------------------------
# SHOT 1 (191 frames): Bright Golden-Hour Pit Lane — Hero Celica + $5 Chrome Spring
# Frame 0 & Frame 12 drive the 1:1 Thumbnail! Keep Top 26% crisp sunny sky!
# ---------------------------------------------------------------------------
def build_shot_1(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[1]
    set_world_gradient(scene, "#FFE8B8", "#8AD8FF", "#1E6FD9", strength=1.65)
    add_light("KeySun", "SUN", (6, -8, 12), (48, -18, 28), 4.4, "#FFF4DD")
    add_light("SkyFill", "AREA", (0, -4, 6), (25, 0, 0), 220, "#D6ECFF", size=8.0)
    add_light("RimSun", "AREA", (-4, 4, 3), (-30, 0, 145), 160, "#FFE0A3", size=5.0)

    build_sky_mountains(scene, "#587EA3")
    build_pit_curbs_and_tarmac(scene)

    # Left: Castrol Celica rally car angled cleanly in daylight pit lane
    car = build_celica_rally("S1_Celica", (-1.15, 2.75, 0.0), scale=0.72, hood_open=True, ink=0.013)
    car.rotation_euler = Euler((0, 0, math.radians(-26)), "XYZ")

    # Deda Mascot standing next to open hood holding crowbar/wrench with wide sly grin
    deda = import_deda(scene)
    root = deda["Deda_Root"]
    root.location = (-0.82, 0.25, 0.0)
    root.scale = (0.72, 0.72, 0.72)
    root.rotation_euler = Euler((0, 0, math.radians(22)), "XYZ")
    set_obj_hidden(deda.get("Deda_Mouth_Smile"), True)
    set_obj_hidden(deda.get("Deda_Mouth_Shock"), True)
    set_obj_hidden(deda.get("Deda_Mouth_WideGrin"), False)
    set_obj_hidden(deda.get("Deda_Prop_Crowbar"), False)
    set_obj_hidden(deda.get("Deda_Prop_Sparkle"), True)

    # Foreground Right Hero Display Pedestal / Transparent Mechanic Stand:
    # Oversized Cutaway Turbocharger + Gleaming $5 Steel Coil Spring + Unscrewing Hex Bolt
    m_chrome = make_pbr_mat("S1_ChromeSpring", "#F0F6FF", roughness=0.08, metallic=0.98)
    m_gold_bolt = make_pbr_mat("S1_GoldBolt", "#FFC83D", roughness=0.22, metallic=0.88)
    m_hose_glass = make_pbr_mat("S1_HoseGlass", "#67D7FF", roughness=0.14, metallic=0.05, transmission=0.72, alpha=0.42)
    m_stand = make_pbr_mat("S1_Stand", "#3D4C5E", roughness=0.38, metallic=0.55)

    stand = make_cyl("S1_DisplayStand", (0.50, 0.35, 0.48), 0.42, 0.96, m_stand, ink=0.012)
    turbo, wheel = build_turbo_unit("S1_HeroTurbo", (0.24, 0.35, 1.15), scale=0.78, ink=0.012)
    turbo.rotation_euler = Euler((math.radians(8), 0, math.radians(-18)), "XYZ")

    hose = make_cyl("S1_ClearHose", (0.78, 0.16, 1.19), 0.26, 0.68, m_hose_glass, rot_deg=(0, 90, -18), ink=0.0)
    spring = make_coil_spring("S1_HeroSpring", (0.76, 0.16, 1.44), radius=0.17, wire_r=0.032, height=0.44, turns=5.5, mat=m_chrome, rot_deg=(0, 90, -18), ink=0.010)

    bolt_head = make_cyl("S1_BoltHead", (0.82, -0.05, 1.66), 0.13, 0.10, m_gold_bolt, segs=6, ink=0.012)
    bolt_shaft = make_cyl("S1_BoltShaft", (0.0, 0.0, -0.16), 0.065, 0.24, m_gold_bolt, segs=16, ink=0.008)
    bolt_shaft.parent = bolt_head

    # Animate:
    kf(wheel, "rotation_euler", 1, (0, 0, 0))
    kf(wheel, "rotation_euler", 191, (math.radians(360 * 14), 0, 0))

    kf(spring, "location", 1, (0.76, 0.16, 1.44))
    kf(spring, "location", 60, (0.76, 0.16, 1.48))
    kf(spring, "location", 115, (0.76, 0.16, 1.25))
    kf(spring, "location", 150, (0.76, 0.16, 1.20))
    kf(spring, "scale", 1, (1.12, 1.12, 1.12))
    kf(spring, "scale", 145, (1.12, 1.12, 1.12))
    kf(spring, "scale", 168, (0.86, 0.86, 0.50))

    kf(bolt_head, "location", 1, (0.82, -0.05, 1.66))
    kf(bolt_head, "location", 105, (0.82, -0.05, 1.66))
    kf(bolt_head, "location", 155, (0.82, -0.05, 2.14))
    kf(bolt_head, "rotation_euler", 1, (0, 0, 0))
    kf(bolt_head, "rotation_euler", 105, (0, 0, 0))
    kf(bolt_head, "rotation_euler", 155, (0, 0, math.radians(-720)))

    arm = deda.get("Deda_Shoulder_R_Ctrl")
    if arm:
        kf(arm, "rotation_euler", 1, (0, 0, math.radians(-12)))
        kf(arm, "rotation_euler", 90, (0, 0, math.radians(18)))
        kf(arm, "rotation_euler", 160, (0, 0, math.radians(-8)))

    # Framing carefully gives clean upper 26% sky for thumbnail headline & bottom 30% clean tarmac!
    cam, tgt = add_camera("Cam_S1", (0.0, -5.45, 1.48), (0.02, 0.35, 1.24), lens=34.0)
    kf(cam, "location", 1, (0.0, -5.45, 1.48))
    kf(cam, "location", 120, (0.18, -4.45, 1.42))
    kf(cam, "location", 191, (0.42, -3.85, 1.38))
    kf(tgt, "location", 1, (0.02, 0.35, 1.24))
    kf(tgt, "location", 191, (0.58, 0.22, 1.26))

    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 2 (204 frames): 1995 FIA 34mm Metal Restrictor Ring Choking Airflow -> 300 HP
# ---------------------------------------------------------------------------
def build_shot_2(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[2]
    set_world_gradient(scene, "#FFF0D4", "#9EDFFF", "#2879DB", strength=1.55)
    add_light("KeySun", "SUN", (5, -6, 10), (50, -25, 22), 4.0, "#FFF5E4")
    add_light("SkyFill", "AREA", (0, -4, 5), (20, 0, 0), 210, "#CFE7FF", size=7.5)

    build_sky_mountains(scene, "#5B81A8")
    build_pit_curbs_and_tarmac(scene, "#505966")

    # Bright sunlit open FIA tech bay bench
    m_frame = make_pbr_mat("S2_Gantry", "#D4DCE6", roughness=0.35, metallic=0.65)
    make_box("S2_Bench", (0.30, 0.2, 0.34), (2.5, 1.2, 0.68), m_frame, ink=0.013)

    deda = import_deda(scene)
    root = deda["Deda_Root"]
    root.location = (-1.02, 0.35, 0.0)
    root.scale = (0.68, 0.68, 0.68)
    root.rotation_euler = Euler((0, 0, math.radians(26)), "XYZ")
    set_obj_hidden(deda.get("Deda_Mouth_Smile"), False)
    set_obj_hidden(deda.get("Deda_Mouth_Shock"), True)
    set_obj_hidden(deda.get("Deda_Mouth_WideGrin"), True)
    set_obj_hidden(deda.get("Deda_Prop_Crowbar"), True)
    set_obj_hidden(deda.get("Deda_Prop_Sparkle"), True)

    turbo, wheel = build_turbo_unit("S2_Turbo", (-0.08, 0.15, 1.28), scale=0.92, ink=0.014)

    # FIA Official Red/Gold 34mm Restrictor Ring dropping onto intake snout
    m_fia_ring = make_pbr_mat("S2_FIARing", "#E02424", roughness=0.22, metallic=0.82)
    m_brass = make_pbr_mat("S2_BrassInner", "#F5B82E", roughness=0.20, metallic=0.90)
    ring_outer = make_cyl("S2_RestrictorRing", (0.72, 0.15, 2.22), 0.30, 0.24, m_fia_ring, rot_deg=(0, 90, 0), ink=0.014)
    ring_inner = make_cyl("S2_RestrictorHole", (0.0, 0.0, 0.0), 0.12, 0.27, m_brass, rot_deg=(0, 0, 0), ink=0.010)
    ring_inner.parent = ring_outer

    # Cyan Airflow Arrows squeezing from wide into narrow 34mm hole
    m_air = make_pbr_mat("S2_Air", "#34D5FF", roughness=0.2, emission_hex="#1DB8FF", emission_strength=1.4)
    m_choke = make_pbr_mat("S2_ChokeGlow", "#FF4A3B", roughness=0.25, emission_hex="#FF3322", emission_strength=1.6)
    arrows = []
    for idx, z_off in enumerate((-0.24, 0.0, 0.24)):
        arr = add_air_arrow(f"S2_AirArrow_{idx}", (1.58, 0.15, 1.28 + z_off), scale=(0.40, 0.08, 0.08), mat=m_air, rot_deg=(0, 0, 180), ink=0.008)
        arrows.append(arr)

    # Red HP Choke Gauge on upper right
    m_dial = make_pbr_mat("S2_Dial", "#F8FAFC", roughness=0.3)
    m_needle = make_pbr_mat("S2_Needle", "#FF2E2E", roughness=0.2, emission_hex="#FF2E2E", emission_strength=1.2)
    dial = make_cyl("S2_Gauge", (0.85, 0.65, 1.98), 0.34, 0.08, m_dial, rot_deg=(90, 0, 0), ink=0.012)
    red_arc = make_box("S2_RedZone", (1.00, 0.60, 2.08), (0.14, 0.04, 0.22), m_choke, rot_deg=(0, 35, 0), ink=0.008)
    needle = make_box("S2_Needle", (0.85, 0.59, 1.98), (0.04, 0.04, 0.26), m_needle, rot_deg=(0, -35, 0), ink=0.008)

    # Animate: Ring drops sharply into position f=25..65, airflow arrows jam at f=70+, needle drops from 350 HP to choked 300 HP
    kf(wheel, "rotation_euler", 1, (0, 0, 0))
    kf(wheel, "rotation_euler", 65, (math.radians(360 * 8), 0, 0))
    kf(wheel, "rotation_euler", 204, (math.radians(360 * 14), 0, 0))

    kf(ring_outer, "location", 1, (0.72, 0.15, 2.22))
    kf(ring_outer, "location", 30, (0.72, 0.15, 2.08))
    kf(ring_outer, "location", 62, (0.58, 0.15, 1.28))
    kf(ring_outer, "location", 204, (0.58, 0.15, 1.28))

    for idx, arr in enumerate(arrows):
        z_base = 1.28 + (idx - 1) * 0.24
        kf(arr, "location", 1, (1.65, 0.15, z_base))
        kf(arr, "location", 62, (1.08, 0.15, 1.28 + (idx - 1) * 0.07))
        kf(arr, "location", 130, (1.52, 0.15, z_base))
        kf(arr, "location", 204, (1.02, 0.15, 1.28 + (idx - 1) * 0.07))

    kf(needle, "rotation_euler", 1, (0, math.radians(42), 0))
    kf(needle, "rotation_euler", 65, (0, math.radians(42), 0))
    kf(needle, "rotation_euler", 110, (0, math.radians(-52), 0))
    kf(needle, "rotation_euler", 204, (0, math.radians(-56), 0))

    cam, tgt = add_camera("Cam_S2", (0.06, -5.60, 1.50), (0.10, 0.25, 1.34), lens=35.0)
    kf(cam, "location", 1, (0.06, -5.60, 1.50))
    kf(cam, "location", 204, (0.22, -4.85, 1.44))

    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 3 (212 frames): X-Ray Translucent Silicone Hose + Polished Springs Slide Ring 5mm Back!
# ---------------------------------------------------------------------------
def build_shot_3(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[3]
    set_world_gradient(scene, "#FFE6B3", "#7ED4FF", "#1A6AD4", strength=1.60)
    add_light("KeySun", "SUN", (6, -6, 11), (46, -22, 26), 4.2, "#FFF4DD")
    add_light("SkyFill", "AREA", (0, -4, 5), (18, 0, 0), 230, "#D9EEFF", size=8.0)

    build_sky_mountains(scene, "#547B9E")
    build_pit_curbs_and_tarmac(scene, "#4D5560")

    # Left background: Heavy Celica dipping on suspension weight pads f=1..55
    car = build_celica_rally("S3_Celica", (-1.55, 2.85, 0.08), scale=0.68, hood_open=False, ink=0.014)
    car.rotation_euler = Euler((0, 0, math.radians(-22)), "XYZ")

    deda = import_deda(scene)
    root = deda["Deda_Root"]
    root.location = (-1.02, 0.30, 0.0)
    root.scale = (0.64, 0.64, 0.64)
    root.rotation_euler = Euler((0, 0, math.radians(24)), "XYZ")
    set_obj_hidden(deda.get("Deda_Mouth_Smile"), True)
    set_obj_hidden(deda.get("Deda_Mouth_Shock"), True)
    set_obj_hidden(deda.get("Deda_Mouth_WideGrin"), False)
    set_obj_hidden(deda.get("Deda_Prop_Crowbar"), True)
    set_obj_hidden(deda.get("Deda_Prop_Sparkle"), False)

    # Center-Right Hero X-Ray Cutaway Intake Tube showing internal Belleville / coil springs!
    m_hose_xray = make_pbr_mat("S3_HoseXRay", "#7EE3FF", roughness=0.08, metallic=0.0, transmission=0.82, alpha=0.35, ior=1.38)
    m_clamp = make_pbr_mat("S3_Clamp", "#B8C4D4", roughness=0.22, metallic=0.92)
    m_ring = make_pbr_mat("S3_SlideRing", "#E62828", roughness=0.20, metallic=0.86)
    m_chrome = make_pbr_mat("S3_Chrome", "#F5F9FF", roughness=0.06, metallic=0.98)
    m_boost = make_pbr_mat("S3_BoostAir", "#FFD83B", roughness=0.18, emission_hex="#FFC815", emission_strength=1.5)
    m_stand = make_pbr_mat("S3_Stand", "#3D4C5E", roughness=0.40, metallic=0.60)

    make_cyl("S3_StandPost", (0.04, 0.15, 0.45), 0.14, 0.90, m_stand, ink=0.011)
    turbo, wheel = build_turbo_unit("S3_Turbo", (0.06, 0.15, 1.24), scale=0.82, ink=0.013)

    # Translucent outer intake sleeve (NO Solidify ink so springs inside are razor-sharp!)
    hose = make_cyl("S3_IntakeHose", (0.98, 0.15, 1.24), 0.29, 0.98, m_hose_xray, rot_deg=(0, 90, 0), segs=36, ink=0.0)
    # Stainless outer hose clamp bands
    clamp1 = make_torus("S3_Clamp1", (0.62, 0.15, 1.24), 0.31, 0.030, m_clamp, rot_deg=(0, 90, 0), ink=0.01)
    clamp2 = make_torus("S3_Clamp2", (1.34, 0.15, 1.24), 0.31, 0.030, m_clamp, rot_deg=(0, 90, 0), ink=0.01)

    # Sliding red 34mm restrictor sleeve inside translucent hose
    slide_ring = make_cyl("S3_SlidingRing", (0.68, 0.15, 1.24), 0.22, 0.24, m_ring, rot_deg=(0, 90, 0), ink=0.012)

    # 3 Polished steel springs arranged radially behind the sliding ring inside the sleeve
    springs = []
    for k, (dy, dz) in enumerate([(0.0, 0.14), (-0.12, -0.07), (0.12, -0.07)]):
        sp = make_coil_spring(
            f"S3_HiddenSpring_{k}",
            (0.96, 0.15 + dy, 1.24 + dz),
            radius=0.065,
            wire_r=0.016,
            height=0.30,
            turns=4.5,
            mat=m_chrome,
            rot_deg=(0, 90, 0),
            ink=0.008,
        )
        springs.append(sp)

    # Golden bypass boost arrows squeezing around the opened 5mm gap at f=125..212
    bypass_top = add_air_arrow("S3_BypassTop", (1.58, 0.15, 1.46), scale=(0.35, 0.065, 0.065), mat=m_boost, rot_deg=(0, 0, 180), ink=0.008)
    bypass_bot = add_air_arrow("S3_BypassBot", (1.58, 0.15, 1.02), scale=(0.35, 0.065, 0.065), mat=m_boost, rot_deg=(0, 0, 180), ink=0.008)

    # Animate: Car bounces gently heavy f=1..50; springs compress & ring slides BACK (to +X=0.88 creating clean gleaming gap!) f=110..175
    kf(wheel, "rotation_euler", 1, (0, 0, 0))
    kf(wheel, "rotation_euler", 212, (math.radians(360 * 18), 0, 0))

    kf(car, "location", 1, (-1.55, 2.85, 0.16))
    kf(car, "location", 25, (-1.55, 2.85, 0.00))
    kf(car, "location", 55, (-1.55, 2.85, 0.04))

    kf(slide_ring, "location", 1, (0.64, 0.15, 1.24))
    kf(slide_ring, "location", 105, (0.64, 0.15, 1.24))
    kf(slide_ring, "location", 155, (0.88, 0.15, 1.24))
    kf(slide_ring, "location", 212, (0.88, 0.15, 1.24))

    for sp in springs:
        kf(sp, "scale", 1, (1.0, 1.0, 1.0))
        kf(sp, "scale", 105, (1.0, 1.0, 1.0))
        kf(sp, "scale", 155, (1.0, 1.0, 0.45))
        kf(sp, "scale", 212, (1.0, 1.0, 0.45))
        kf(sp, "location", 1, (0.94, sp.location.y, sp.location.z))
        kf(sp, "location", 105, (0.94, sp.location.y, sp.location.z))
        kf(sp, "location", 155, (1.08, sp.location.y, sp.location.z))

    for ba, zb in ((bypass_top, 1.46), (bypass_bot, 1.02)):
        kf(ba, "location", 1, (1.98, 0.15, zb))
        kf(ba, "location", 115, (1.75, 0.15, zb))
        kf(ba, "location", 175, (0.60, 0.15, zb))
        kf(ba, "location", 212, (0.38, 0.15, zb))

    cam, tgt = add_camera("Cam_S3", (0.08, -5.65, 1.48), (0.12, 0.25, 1.24), lens=35.0)
    kf(cam, "location", 1, (0.08, -5.65, 1.48))
    kf(cam, "location", 110, (0.18, -5.05, 1.42))
    kf(cam, "location", 212, (0.24, -4.75, 1.38))
    kf(tgt, "location", 1, (0.12, 0.25, 1.24))
    kf(tgt, "location", 110, (0.22, 0.18, 1.24))

    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 4 (218 frames): +25% Air & +50 HP -> Wrench Loosens Clamp -> Springs SNAP Flush!
# ---------------------------------------------------------------------------
def build_shot_4(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[4]
    set_world_gradient(scene, "#FFE9BE", "#8EDBFF", "#2072DC", strength=1.60)
    add_light("KeySun", "SUN", (6, -5, 12), (44, -20, 32), 4.2, "#FFF4DD")
    add_light("SkyFill", "AREA", (0, -4, 5), (22, 0, 0), 220, "#D6ECFF", size=8.0)

    build_sky_mountains(scene, "#587EA3")
    build_pit_curbs_and_tarmac(scene)

    deda = import_deda(scene)
    root = deda["Deda_Root"]
    root.location = (-1.02, 0.35, 0.0)
    root.scale = (0.64, 0.64, 0.64)
    root.rotation_euler = Euler((0, 0, math.radians(22)), "XYZ")
    set_obj_hidden(deda.get("Deda_Mouth_Smile"), True)
    set_obj_hidden(deda.get("Deda_Mouth_Shock"), True)
    set_obj_hidden(deda.get("Deda_Mouth_WideGrin"), False)
    set_obj_hidden(deda.get("Deda_Prop_Crowbar"), True)
    set_obj_hidden(deda.get("Deda_Prop_Sparkle"), True)

    m_stand4 = make_pbr_mat("S4_Stand", "#3D4C5E", roughness=0.40, metallic=0.60)
    make_cyl("S4_StandPost", (0.04, 0.15, 0.45), 0.14, 0.90, m_stand4, ink=0.011)
    turbo, wheel = build_turbo_unit("S4_Turbo", (0.06, 0.15, 1.24), scale=0.82, ink=0.013)

    m_hose_xray = make_pbr_mat("S4_HoseXRay", "#7EE3FF", roughness=0.08, metallic=0.0, transmission=0.80, alpha=0.35, ior=1.38)
    m_clamp = make_pbr_mat("S4_Clamp", "#CFD8E3", roughness=0.20, metallic=0.94)
    m_ring = make_pbr_mat("S4_Ring", "#E62828", roughness=0.20, metallic=0.86)
    m_chrome = make_pbr_mat("S4_Chrome", "#F5F9FF", roughness=0.06, metallic=0.98)
    m_air_roar = make_pbr_mat("S4_AirRoar", "#2AE3FF", roughness=0.16, emission_hex="#14CCFF", emission_strength=1.5)
    m_wrench_steel = make_pbr_mat("S4_Wrench", "#D5DEE8", roughness=0.18, metallic=0.95)
    m_wrench_grip = make_pbr_mat("S4_Grip", "#2268D8", roughness=0.45, metallic=0.1)

    hose = make_cyl("S4_Hose", (0.98, 0.15, 1.24), 0.29, 0.98, m_hose_xray, rot_deg=(0, 90, 0), segs=36, ink=0.0)
    clamp = make_torus("S4_Clamp", (0.62, 0.15, 1.24), 0.31, 0.034, m_clamp, rot_deg=(0, 90, 0), ink=0.011)
    clamp_bolt = make_cyl("S4_ClampBolt", (0.62, 0.15, 1.58), 0.060, 0.12, m_clamp, segs=6, ink=0.01)

    slide_ring = make_cyl("S4_SlideRing", (0.90, 0.15, 1.24), 0.22, 0.24, m_ring, rot_deg=(0, 90, 0), ink=0.012)

    springs = []
    for k, (dy, dz) in enumerate([(0.0, 0.14), (-0.12, -0.07), (0.12, -0.07)]):
        sp = make_coil_spring(
            f"S4_Spring_{k}",
            (1.08, 0.15 + dy, 1.24 + dz),
            radius=0.065,
            wire_r=0.016,
            height=0.30,
            turns=4.5,
            mat=m_chrome,
            rot_deg=(0, 90, 0),
            ink=0.008,
        )
        springs.append(sp)

    # Official Mechanic Wrench approaching from above to unscrew clamp bolt!
    wrench = bpy.data.objects.new("S4_WrenchGroup", None)
    bpy.context.scene.collection.objects.link(wrench)
    wrench.location = (0.62, 0.15, 2.35)
    w_head = make_cyl("S4_WrenchHead", (0, 0, 0), 0.10, 0.08, m_wrench_steel, ink=0.011)
    w_head.parent = wrench
    w_arm = make_box("S4_WrenchArm", (0.38, 0, 0.02), (0.72, 0.075, 0.045), m_wrench_steel, ink=0.011, bevel=0.01)
    w_arm.parent = wrench
    w_grip = make_box("S4_WrenchGrip", (0.64, 0, 0.02), (0.32, 0.10, 0.055), m_wrench_grip, ink=0.011, bevel=0.015)
    w_grip.parent = wrench

    # Roaring boost streams flowing cleanly while gap is open (f=1..125)
    air_streams = []
    for i, dz in enumerate((-0.20, 0.0, 0.20)):
        a = add_air_arrow(f"S4_RoarAir_{i}", (1.65, 0.15, 1.24 + dz), scale=(0.36, 0.065, 0.065), mat=m_air_roar, rot_deg=(0, 0, 180), ink=0.008)
        air_streams.append(a)

    # Animate:
    kf(wheel, "rotation_euler", 1, (0, 0, 0))
    kf(wheel, "rotation_euler", 145, (math.radians(360 * 16), 0, 0))
    kf(wheel, "rotation_euler", 218, (math.radians(360 * 17), 0, 0))

    for i, a in enumerate(air_streams):
        zb = 1.24 + (i - 1) * 0.20
        kf(a, "location", 1, (1.65, 0.15, zb))
        kf(a, "location", 95, (0.48, 0.15, zb))
        kf(a, "scale", 1, (1.0, 1.0, 1.0))
        kf(a, "scale", 130, (1.0, 1.0, 1.0))
        kf(a, "scale", 155, (0.01, 0.01, 0.01))

    kf(wrench, "location", 1, (0.62, 0.15, 2.55))
    kf(wrench, "location", 98, (0.62, 0.15, 2.35))
    kf(wrench, "location", 122, (0.62, 0.15, 1.68))
    kf(wrench, "location", 148, (0.62, 0.15, 1.68))
    kf(wrench, "location", 185, (0.62, 0.15, 2.25))

    kf(wrench, "rotation_euler", 1, (0, 0, 0))
    kf(wrench, "rotation_euler", 122, (0, 0, 0))
    kf(wrench, "rotation_euler", 148, (0, 0, math.radians(240)))

    kf(clamp_bolt, "location", 1, (0.62, 0.15, 1.58))
    kf(clamp_bolt, "location", 122, (0.62, 0.15, 1.58))
    kf(clamp_bolt, "location", 148, (0.62, 0.15, 1.72))

    # THE SNAP AT FRAME 148 -> 158!!
    kf(slide_ring, "location", 1, (0.90, 0.15, 1.24))
    kf(slide_ring, "location", 148, (0.90, 0.15, 1.24))
    kf(slide_ring, "location", 157, (0.64, 0.15, 1.24))
    kf(slide_ring, "location", 218, (0.64, 0.15, 1.24))

    for sp in springs:
        kf(sp, "scale", 1, (1.0, 1.0, 0.45))
        kf(sp, "scale", 148, (1.0, 1.0, 0.45))
        kf(sp, "scale", 157, (1.0, 1.0, 1.0))
        kf(sp, "location", 1, (1.08, sp.location.y, sp.location.z))
        kf(sp, "location", 148, (1.08, sp.location.y, sp.location.z))
        kf(sp, "location", 157, (0.94, sp.location.y, sp.location.z))

    cam, tgt = add_camera("Cam_S4", (0.12, -5.65, 1.48), (0.12, 0.18, 1.28), lens=35.0)
    kf(cam, "location", 1, (0.12, -5.65, 1.48))
    kf(cam, "location", 148, (0.20, -5.05, 1.44))
    kf(cam, "location", 160, (0.18, -5.15, 1.46))
    kf(cam, "location", 218, (0.14, -5.25, 1.44))

    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 5 (183 frames): Catalunya Spain Bust -> Championship Points Stripped & 1-Year Ban!
# ---------------------------------------------------------------------------
def build_shot_5(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[5]
    # Warm sunlit Spanish Rally Catalunya sky
    set_world_gradient(scene, "#FFDAA3", "#88D4FF", "#1D6AD2", strength=1.60)
    add_light("KeySun", "SUN", (7, -6, 11), (42, -25, 34), 4.4, "#FFF0D1")
    add_light("SkyFill", "AREA", (0, -4, 5), (20, 0, 0), 210, "#DCEEFF", size=8.0)

    build_sky_mountains(scene, "#9B684E")
    build_pit_curbs_and_tarmac(scene, "#63554A", "#F2A922", "#E02424")

    # Deda Mascot recoiling in shock on left
    deda = import_deda(scene)
    root = deda["Deda_Root"]
    root.location = (-0.88, 0.35, 0.0)
    root.scale = (0.68, 0.68, 0.68)
    root.rotation_euler = Euler((0, 0, math.radians(22)), "XYZ")
    set_obj_hidden(deda.get("Deda_Mouth_Smile"), True)
    set_obj_hidden(deda.get("Deda_Mouth_WideGrin"), True)
    set_obj_hidden(deda.get("Deda_Mouth_Shock"), False)
    set_obj_hidden(deda.get("Deda_Prop_Crowbar"), True)
    set_obj_hidden(deda.get("Deda_Prop_Sparkle"), True)

    # Exposed open inspection table with caught shiny coil spring + red spotlight beam
    m_bench = make_pbr_mat("S5_Table", "#D4DADF", roughness=0.4, metallic=0.45)
    m_chrome = make_pbr_mat("S5_Spring", "#F5F9FF", roughness=0.06, metallic=0.98)
    m_ban_red = make_pbr_mat("S5_BanRed", "#E01B24", roughness=0.22, emission_hex="#D6131C", emission_strength=0.45)
    m_gold_pt = make_pbr_mat("S5_GoldPoint", "#FFC928", roughness=0.16, metallic=0.92, emission_hex="#FFB300", emission_strength=0.35)
    m_gavel = make_pbr_mat("S5_GavelWood", "#7A4222", roughness=0.36, metallic=0.05)

    make_box("S5_InspectBench", (0.42, 0.25, 0.36), (1.85, 0.95, 0.72), m_bench, ink=0.014)
    caught_spring = make_coil_spring("S5_CaughtSpring", (0.16, 0.12, 0.94), radius=0.14, wire_r=0.028, height=0.42, turns=5.0, mat=m_chrome, rot_deg=(0, 82, 0), ink=0.011)

    # Golden Championship Trophy & Points Discs knocked off podium!
    podium = make_cyl("S5_Podium", (0.95, 0.40, 0.80), 0.28, 0.20, m_bench, ink=0.012)
    trophy_cup = make_cyl("S5_Trophy", (0.95, 0.40, 1.08), 0.18, 0.34, m_gold_pt, ink=0.013)
    gold_stars = []
    for i in range(4):
        st = make_cyl(f"S5_PtDisc_{i}", (0.68 + i * 0.16, 0.20, 0.96 + (i % 2) * 0.14), 0.10, 0.05, m_gold_pt, rot_deg=(90, 0, 15), segs=6, ink=0.010)
        gold_stars.append(st)

    # Giant FIA Red Ban Stamp / Shield & Gavel slamming down f=80..125!
    ban_shield = make_cyl("S5_BanShield", (0.36, -0.05, 2.75), 0.36, 0.12, m_ban_red, rot_deg=(90, 0, 0), segs=32, ink=0.015)
    ban_bar = make_box("S5_BanSlash", (0.0, 0.0, 0.068), (0.58, 0.11, 0.04), m_bench, rot_deg=(0, 0, 45), ink=0.008, bevel=0.01)
    ban_bar.parent = ban_shield

    gavel_head = make_cyl("S5_Gavel", (0.58, 0.10, 2.45), 0.13, 0.30, m_gavel, rot_deg=(0, 90, 15), ink=0.013)

    # Animate: Shield slams into center frame at f=95..112, knocking trophy + gold discs flying sideways!
    kf(ban_shield, "location", 1, (0.36, -0.05, 2.95))
    kf(ban_shield, "location", 85, (0.36, -0.05, 2.75))
    kf(ban_shield, "location", 108, (0.36, -0.05, 1.66))
    kf(ban_shield, "location", 183, (0.36, -0.05, 1.66))

    kf(gavel_head, "location", 1, (0.58, 0.10, 2.60))
    kf(gavel_head, "location", 90, (0.58, 0.10, 2.45))
    kf(gavel_head, "location", 112, (0.58, 0.10, 1.00))
    kf(gavel_head, "location", 183, (0.58, 0.10, 1.15))

    kf(trophy_cup, "location", 1, (1.02, 0.40, 1.08))
    kf(trophy_cup, "location", 106, (1.02, 0.40, 1.08))
    kf(trophy_cup, "location", 148, (1.75, 0.70, 0.25))
    kf(trophy_cup, "rotation_euler", 106, (0, 0, 0))
    kf(trophy_cup, "rotation_euler", 148, (math.radians(65), math.radians(110), 0))

    for i, st in enumerate(gold_stars):
        kf(st, "location", 1, st.location.copy())
        kf(st, "location", 106, st.location.copy())
        kf(st, "location", 155, (1.35 + i * 0.28, 0.65, 0.15))

    kf(root, "rotation_euler", 1, (0, 0, math.radians(22)))
    kf(root, "rotation_euler", 105, (0, 0, math.radians(22)))
    kf(root, "rotation_euler", 125, (math.radians(-10), 0, math.radians(32)))

    cam, tgt = add_camera("Cam_S5", (0.04, -5.75, 1.48), (0.08, 0.25, 1.30), lens=35.0)
    kf(cam, "location", 1, (0.04, -5.75, 1.48))
    kf(cam, "location", 105, (0.12, -5.15, 1.44))
    kf(cam, "location", 114, (0.12, -5.05, 1.38))
    kf(cam, "location", 183, (0.18, -5.30, 1.44))

    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 6 (128 frames): Mosley Zinger — Golden Hour Museum Pedestal + Gleaming Spring & Star
# ---------------------------------------------------------------------------
def build_shot_6(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[6]
    # Heroic Golden-Hour Sunset Sky for the classic DedaClips 3-second zinger!
    set_world_gradient(scene, "#FFD494", "#7CCFFF", "#1B66CC", strength=1.70)
    add_light("KeySun", "SUN", (5, -6, 10), (38, -28, 30), 4.6, "#FFE9BF")
    add_light("SkyFill", "AREA", (-2, -4, 4), (20, 0, 0), 210, "#DDEEFF", size=7.5)
    add_light("GoldRim", "SPOT", (1.2, 2.5, 3.2), (-38, 0, 160), 340, "#FFD888", size=2.0)

    build_sky_mountains(scene, "#587EA3")
    build_pit_curbs_and_tarmac(scene, "#4A525D", "#F5B82E", "#F8FAFC")

    deda = import_deda(scene)
    root = deda["Deda_Root"]
    root.location = (-0.68, 0.25, 0.0)
    root.scale = (0.76, 0.76, 0.76)
    root.rotation_euler = Euler((0, 0, math.radians(18)), "XYZ")
    set_obj_hidden(deda.get("Deda_Mouth_Smile"), True)
    set_obj_hidden(deda.get("Deda_Mouth_Shock"), True)
    set_obj_hidden(deda.get("Deda_Mouth_WideGrin"), False)
    set_obj_hidden(deda.get("Deda_Prop_Crowbar"), True)
    set_obj_hidden(deda.get("Deda_Prop_Sparkle"), False)

    m_marble = make_pbr_mat("S6_Marble", "#F2F4F8", roughness=0.18, metallic=0.05)
    m_brass = make_pbr_mat("S6_Brass", "#F5B82E", roughness=0.14, metallic=0.94, emission_hex="#FFB000", emission_strength=0.25)
    m_chrome = make_pbr_mat("S6_Spring", "#F8FBFF", roughness=0.05, metallic=0.99)
    m_ring = make_pbr_mat("S6_RedRing", "#DF2229", roughness=0.18, metallic=0.88)

    plinth = make_cyl("S6_Plinth", (0.68, 0.25, 0.50), 0.42, 1.00, m_marble, ink=0.013)
    brass_cap = make_cyl("S6_BrassCap", (0.68, 0.25, 1.03), 0.44, 0.08, m_brass, ink=0.012)

    # Disassembled masterpiece hovering & spinning cleanly above museum pedestal
    art_grp = bpy.data.objects.new("S6_MuseumArtifact", None)
    bpy.context.scene.collection.objects.link(art_grp)
    art_grp.location = (0.68, 0.25, 1.54)

    hero_ring = make_cyl("S6_HeroRing", (0, 0, -0.18), 0.22, 0.15, m_ring, rot_deg=(0, 90, 0), ink=0.011)
    hero_ring.parent = art_grp
    hero_spring = make_coil_spring("S6_HeroSpring", (0, 0, 0.18), radius=0.15, wire_r=0.030, height=0.38, turns=5.0, mat=m_chrome, rot_deg=(12, 0, 0), ink=0.011)
    hero_spring.parent = art_grp

    # Golden halo gear orbiting gently around the $5 masterpiece
    halo_ring = make_torus("S6_GoldenHalo", (0, 0, 0.04), 0.42, 0.024, m_brass, rot_deg=(72, 18, 0), ink=0.010)
    halo_ring.parent = art_grp

    kf(art_grp, "rotation_euler", 1, (0, 0, 0))
    kf(art_grp, "rotation_euler", 128, (0, 0, math.radians(360)))
    kf(art_grp, "location", 1, (0.68, 0.25, 1.52))
    kf(art_grp, "location", 64, (0.68, 0.25, 1.64))
    kf(art_grp, "location", 128, (0.68, 0.25, 1.52))

    arm = deda.get("Deda_Shoulder_R_Ctrl")
    if arm:
        kf(arm, "rotation_euler", 1, (0, 0, math.radians(-10)))
        kf(arm, "rotation_euler", 64, (0, 0, math.radians(28)))
        kf(arm, "rotation_euler", 128, (0, 0, math.radians(12)))

    cam, tgt = add_camera("Cam_S6", (0.02, -4.95, 1.46), (0.02, 0.25, 1.32), lens=35.0)
    kf(cam, "location", 1, (0.02, -4.95, 1.46))
    kf(cam, "location", 128, (0.14, -4.25, 1.40))

    smooth_all_fcurves()


BUILDERS = {
    1: build_shot_1,
    2: build_shot_2,
    3: build_shot_3,
    4: build_shot_4,
    5: build_shot_5,
    6: build_shot_6,
}


def build_and_lookdev(shot_id: int):
    os.makedirs(QA_DIR, exist_ok=True)
    scene = reset_scene(fps=24)
    configure_render_res(scene, mode="lookdev")
    BUILDERS[shot_id](scene)
    frame = LOOKDEV_FRAMES[shot_id]
    scene.frame_set(frame)
    out_path = os.path.join(QA_DIR, f"lookdev_shot{shot_id}.png")
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    return {"shot_id": shot_id, "frame": frame, "path": out_path}


def render_shot_chunk(shot_id: int, f_start: int, f_end: int, rebuild: bool = False):
    out_dir = os.path.join(RENDERS_DIR, f"shot{shot_id}")
    os.makedirs(out_dir, exist_ok=True)
    scene = bpy.context.scene
    if rebuild or scene.frame_end != SHOT_FRAMES[shot_id] or not any(o.name.startswith(f"S{shot_id}_") for o in scene.objects):
        scene = reset_scene(fps=24)
        configure_render_res(scene, mode="full")
        BUILDERS[shot_id](scene)
    else:
        configure_render_res(scene, mode="full")

    rendered = 0
    for f in range(f_start, min(f_end, SHOT_FRAMES[shot_id]) + 1):
        out_png = os.path.join(out_dir, f"f_{f:04d}.png")
        scene.frame_set(f)
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        rendered += 1
    return {"shot_id": shot_id, "f_start": f_start, "f_end": min(f_end, SHOT_FRAMES[shot_id]), "rendered": rendered}


def render_thumb_raw():
    os.makedirs(THUMB_DIR, exist_ok=True)
    scene = reset_scene(fps=24)
    configure_render_res(scene, mode="thumb")
    BUILDERS[1](scene)
    scene.frame_set(LOOKDEV_FRAMES[1])
    out_path = os.path.join(THUMB_DIR, "thumb_raw_cycles.png")
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    return {"thumb_path": out_path}
