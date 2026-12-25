import math
import os
import bpy
from mathutils import Euler, Matrix, Vector

EP_DIR = r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep11_toyota_turbo_spring"
KIT_BLEND = r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep11\ep11_asset_kit.blend"
DEDA_BLEND = r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\blender\deda_mascot.blend"
QA_DIR = os.path.join(EP_DIR, "qa")
RENDERS_DIR = os.path.join(EP_DIR, "renders_v2")
THUMB_DIR = os.path.join(EP_DIR, "thumbnail")

SHOT_FRAMES = {
    1: 191,
    2: 204,
    3: 212,
    4: 218,
    5: 183,
    6: 128,
}

LOOKDEV_SPECS = [
    ("v2_lookdev_s1_f001.png", 1, 1),
    ("v2_lookdev_s1_f085.png", 1, 85),
    ("v2_lookdev_s1_f162.png", 1, 162),
    ("v2_lookdev_s2.png", 2, 110),
    ("v2_lookdev_s3.png", 3, 155),
    ("v2_lookdev_s4.png", 4, 142),
    ("v2_lookdev_s5.png", 5, 118),
    ("v2_lookdev_s6.png", 6, 68),
]


def srgb(hex_str: str):
    h = hex_str.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), 1.0)


def reset_scene(fps: int = 24):
    # Safe clear preserving MCP addon & preferences (never call read_factory_settings)
    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for bc in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.cameras,
        bpy.data.lights,
        bpy.data.materials,
        bpy.data.worlds,
        bpy.data.actions,
        bpy.data.images,
    ):
        for item in list(bc):
            try:
                bc.remove(item)
            except Exception:
                pass
    if bpy.data.filepath and os.path.normcase(os.path.abspath(bpy.data.filepath)) == os.path.normcase(os.path.abspath(KIT_BLEND)):
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(EP_DIR, "ep11_work_stage.blend"))
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.15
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
        scene.cycles.samples = 16
    elif mode == "thumb":
        scene.render.resolution_x = 1080
        scene.render.resolution_y = 1920
        scene.cycles.samples = 64
    else:
        scene.render.resolution_x = 720
        scene.render.resolution_y = 1280
        scene.cycles.samples = 16
    scene.render.resolution_percentage = 100


def make_pbr_mat(
    name: str,
    hex_color: str,
    roughness: float = 0.35,
    metallic: float = 0.0,
    emission_hex: str = None,
    emission_strength: float = 0.0,
    transmission: float = 0.0,
    alpha: float = 1.0,
    ior: float = 1.46,
    coat: float = 0.0,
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
        bsdf.inputs["Specular IOR Level"].default_value = 0.55
    if "Coat Weight" in bsdf.inputs and coat > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat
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


def append_kit_collection(scene, col_name: str):
    with bpy.data.libraries.load(KIT_BLEND, link=False) as (data_from, data_to):
        data_to.collections = [col_name]
    col = data_to.collections[0]
    scene.collection.children.link(col)
    roots = [o for o in col.objects if o.parent is None]
    all_objs = {o.name: o for o in col.objects}
    return col, roots, all_objs


def append_kit_world(scene, world_name: str, rot_z_deg: float = 0.0, strength: float = 1.45):
    with bpy.data.libraries.load(KIT_BLEND, link=False) as (data_from, data_to):
        data_to.worlds = [world_name]
    w = data_to.worlds[0]
    scene.world = w
    if w.use_nodes:
        for n in w.node_tree.nodes:
            if n.type == "MAPPING":
                n.inputs["Rotation"].default_value[2] = math.radians(rot_z_deg)
            elif n.type == "BACKGROUND":
                n.inputs["Strength"].default_value = strength
    return w


def append_kit_material(mat_name: str):
    with bpy.data.libraries.load(KIT_BLEND, link=False) as (data_from, data_to):
        data_to.materials = [mat_name]
    return data_to.materials[0]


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


def add_light(name, ltype, loc, rot_deg, energy, color_hex="#FFF8E8", size=3.0, spot_size_deg=45.0):
    ld = bpy.data.lights.new(name, type=ltype)
    ld.energy = energy
    ld.color = srgb(color_hex)[:3]
    if ltype == "SUN":
        ld.angle = math.radians(2.5)
    elif ltype == "AREA":
        ld.size = size
    elif ltype == "SPOT":
        ld.spot_size = math.radians(spot_size_deg)
        ld.spot_blend = 0.40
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


def add_camera(name, loc, target, lens=35.0, fstop=2.8):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_start = 0.03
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

    cam_data.dof.use_dof = True
    cam_data.dof.focus_object = tgt
    cam_data.dof.aperture_fstop = fstop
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


def make_ground_asphalt(scene, size=48.0, tile_scale=12.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, 0.0))
    fl = bpy.context.active_object
    fl.name = "PitAsphaltGround"
    mat = append_kit_material("Mat_AsphaltPitLane")
    if mat.use_nodes:
        for n in mat.node_tree.nodes:
            if n.type == "MAPPING":
                n.inputs["Scale"].default_value = (tile_scale, tile_scale, 1.0)
    fl.data.materials.append(mat)
    return fl


def make_box(name, loc, scale, mat, rot_deg=(0, 0, 0), bevel=0.01):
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
    return ob


def make_cyl(name, loc, radius, depth, mat, rot_deg=(0, 0, 0), segs=40, smooth=True):
    bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=radius, depth=depth, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    ob.data.materials.append(mat)
    if smooth:
        shade_smooth(ob)
    return ob


def make_torus(name, loc, major_r, minor_r, mat, rot_deg=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(
        major_segments=44,
        minor_segments=16,
        major_radius=major_r,
        minor_radius=minor_r,
        location=loc,
    )
    ob = bpy.data.objects.get(bpy.context.active_object.name)
    ob.name = name
    ob.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    ob.data.materials.append(mat)
    shade_smooth(ob)
    return ob


def make_open_tube_arc(name, loc, radius=0.118, length=0.38, thickness=0.014, arc_deg=210.0, rot_deg=(0, 90, 0), start_deg=-15.0, mat=None):
    # Open half-shell cutaway sleeve facing camera so internal springs & red collar stay 100% crisp!
    segs = 32
    verts = []
    faces = []
    half_len = length * 0.5
    r_in = radius - thickness
    r_out = radius
    a0 = math.radians(start_deg)
    a1 = math.radians(start_deg + arc_deg)

    for i in range(segs + 1):
        t = i / segs
        ang = a0 + (a1 - a0) * t
        ca, sa = math.cos(ang), math.sin(ang)
        verts.append((r_in * ca, r_in * sa, -half_len))
        verts.append((r_out * ca, r_out * sa, -half_len))
        verts.append((r_out * ca, r_out * sa, half_len))
        verts.append((r_in * ca, r_in * sa, half_len))

    for i in range(segs):
        b = i * 4
        n = (i + 1) * 4
        faces.append((b + 1, n + 1, n + 2, b + 2))  # outer wall
        faces.append((b + 0, b + 3, n + 3, n + 0))  # inner wall
        faces.append((b + 0, n + 0, n + 1, b + 1))  # bottom cap
        faces.append((b + 3, b + 2, n + 2, n + 3))  # top cap
    # Cut end faces
    faces.append((0, 1, 2, 3))
    last = segs * 4
    faces.append((last + 3, last + 2, last + 1, last + 0))

    mesh = bpy.data.meshes.new(name + "_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    if mat:
        ob.data.materials.append(mat)
    shade_smooth(ob)
    return ob


def make_coil_spring(name, loc, radius=0.04, wire_r=0.009, height=0.14, turns=5.5, mat=None, rot_deg=(0, 90, 0)):
    curve_data = bpy.data.curves.new(name + "_Curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = wire_r
    curve_data.bevel_resolution = 5
    curve_data.use_fill_caps = True
    spline = curve_data.splines.new("POLY")
    steps = int(turns * 28)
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
    return ob


def make_hollow_collar(name, loc, outer_r=0.098, inner_r=0.044, length=0.11, mat_outer=None, mat_inner=None, rot_deg=(0, 90, 0)):
    # Precision machined 34mm restrictor collar with visible concentric bore!
    grp = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(grp)
    grp.location = loc
    grp.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")

    outer = make_open_tube_arc(
        name + "_Outer", (0, 0, 0), radius=outer_r, length=length,
        thickness=(outer_r - inner_r), arc_deg=360.0, rot_deg=(0, 0, 0), mat=mat_outer
    )
    outer.parent = grp
    if mat_inner:
        bore_lip = make_torus(name + "_BoreLip", (0, 0, -length * 0.48), inner_r + 0.008, 0.009, mat_inner, rot_deg=(0, 0, 0))
        bore_lip.parent = grp
    return grp


def add_flow_arrow(name, loc, scale=(0.24, 0.032, 0.032), mat=None, rot_deg=(0, 0, 180)):
    grp = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(grp)
    grp.location = loc
    grp.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")

    shaft = make_cyl(name + "_Shaft", (-scale[0] * 0.5, 0, 0), scale[1] * 0.55, scale[0] * 1.15, mat, rot_deg=(0, 90, 0), segs=18)
    shaft.parent = grp
    bpy.ops.mesh.primitive_cone_add(vertices=18, radius1=scale[1] * 1.35, depth=scale[0] * 0.65, location=(scale[0] * 0.28, 0, 0))
    tip = bpy.context.active_object
    tip.name = name + "_Tip"
    tip.rotation_euler = Euler((0, math.radians(90), 0), "XYZ")
    tip.data.materials.append(mat)
    shade_smooth(tip)
    tip.parent = grp
    return grp


def wrap_roots_in_pivot(scene, name: str, roots):
    # Parent roots to an identity pivot so asset baked scale (e.g. target_size)
    # is preserved cleanly, then scale/rotate/position the pivot afterwards.
    piv = bpy.data.objects.new(name, None)
    scene.collection.objects.link(piv)
    for r in roots:
        r.parent = piv
    return piv


def build_real_celica(scene, loc, rot_z_deg=0.0, scale=1.0, hood_lift_deg=0.0, apply_castrol_stripes=True):
    _, roots, all_objs = append_kit_collection(scene, "Asset_Celica_ST205")
    cel_root = all_objs.get("Celica_Root") or roots[0]
    cel_root.location = Vector(loc)
    cel_root.rotation_euler = Euler((0, 0, math.radians(rot_z_deg)), "XYZ")
    cel_root.scale = (scale, scale, scale)

    hood = all_objs.get("MOTORHOOD_96")
    hood_hinge = bpy.data.objects.new("Celica_HoodHinge", None)
    scene.collection.objects.link(hood_hinge)
    hood_hinge.parent = cel_root
    hood_hinge.location = Vector((0.0, -0.78, 0.89))
    if hood is not None:
        bpy.context.view_layer.update()
        mw = hood.matrix_world.copy()
        hood.parent = hood_hinge
        hood.matrix_world = mw
        hood_hinge.rotation_euler = Euler((math.radians(hood_lift_deg), 0, 0), "XYZ")

    return cel_root, hood_hinge, all_objs


def build_real_turbo_rig(scene, prefix, loc, rig_scale=1.65, rot_z_deg=-90.0):
    # Real CAD Turbocharger oriented cleanly so compressor inlet sits at local +X = +0.16 * rig_scale!
    _, roots, all_objs = append_kit_collection(scene, "Asset_Turbo")
    turbo_root = all_objs.get("Turbo_Root") or roots[0]

    rig = bpy.data.objects.new(prefix + "_Rig", None)
    scene.collection.objects.link(rig)
    rig.location = Vector(loc)
    rig.scale = (rig_scale, rig_scale, rig_scale)

    # Raw turbo snout faces +Y at X=-0.0015, Y=+0.200, Z=+0.1415.
    # Rotate Turbo_Root -90 deg around Z so snout faces +X, centered on local Y=0, Z=0!
    turbo_holder = bpy.data.objects.new(prefix + "_TurboHolder", None)
    scene.collection.objects.link(turbo_holder)
    turbo_holder.parent = rig
    turbo_holder.rotation_euler = Euler((0, 0, math.radians(rot_z_deg)), "XYZ")

    bpy.context.view_layer.update()
    turbo_root.parent = turbo_holder
    turbo_root.location = Vector((0.0015, 0.0, -0.1415))

    # Build open 180-deg cutaway blue silicone intake sleeve extending along +X from X=0.195 -> 0.56
    m_silicone = make_pbr_mat(prefix + "_Silicone", "#0E77C9", roughness=0.22, metallic=0.05, coat=0.6)
    m_clamp = make_pbr_mat(prefix + "_Clamp", "#D8E2EE", roughness=0.18, metallic=0.95)
    m_ring = make_pbr_mat(prefix + "_FIARing", "#DF2026", roughness=0.22, metallic=0.82)
    m_brass = make_pbr_mat(prefix + "_BrassBore", "#F5B82E", roughness=0.18, metallic=0.92)
    m_chrome = make_pbr_mat(prefix + "_ChromeSpring", "#F4F8FF", roughness=0.06, metallic=0.99)

    # Open front window facing camera (-Y) so springs + red sliding collar are crystal-clear!
    # With rot_deg=(0,90,0), local +Y remains world +Y (back wall).
    # start_deg=-15 -> arc_deg=210 covers -15..+195 (+Y half), leaving -Y wide open!
    hose = make_open_tube_arc(
        prefix + "_CutawayHose", (0.37, 0.0, 0.0),
        radius=0.118, length=0.36, thickness=0.015,
        arc_deg=210.0, rot_deg=(0, 90, 0), start_deg=-15.0, mat=m_silicone,
    )
    hose.parent = rig

    clamp_band = make_open_tube_arc(
        prefix + "_ClampBand", (0.225, 0.0, 0.0),
        radius=0.128, length=0.026, thickness=0.010,
        arc_deg=230.0, rot_deg=(0, 90, 0), start_deg=-25.0, mat=m_clamp,
    )
    clamp_band.parent = rig
    clamp_bolt = make_cyl(prefix + "_ClampBolt", (0.225, 0.0, 0.142), 0.022, 0.044, m_clamp, rot_deg=(0, 0, 0), segs=6)
    clamp_bolt.parent = rig

    # Sliding FIA 34mm restrictor collar inside cutaway sleeve (flush at X=0.235, slid back to X=0.315!)
    collar = make_hollow_collar(
        prefix + "_RestrictorCollar", (0.235, 0.0, 0.0),
        outer_r=0.098, inner_r=0.044, length=0.088,
        mat_outer=m_ring, mat_inner=m_brass, rot_deg=(0, 90, 0),
    )
    collar.parent = rig

    # 3 Polished helical chrome springs tucked visibly inside cutaway rear behind collar
    springs = []
    for k, (dy, dz) in enumerate([(0.0, 0.052), (-0.045, -0.032), (0.045, -0.032)]):
        sp = make_coil_spring(
            f"{prefix}_Spring_{k}", (0.375, dy, dz),
            radius=0.026, wire_r=0.0068, height=0.145, turns=5.5,
            mat=m_chrome, rot_deg=(0, 90, 0),
        )
        sp.parent = rig
        springs.append(sp)

    impeller = all_objs.get("Cylinder.024_Material.001_0")
    return rig, collar, springs, clamp_bolt, impeller, all_objs


def build_real_wrench(scene, loc, scale=1.55):
    _, roots, _ = append_kit_collection(scene, "Asset_Wrench")
    piv = wrap_roots_in_pivot(scene, "Wrench_Pivot", roots)
    piv.location = Vector(loc)
    piv.scale = (scale, scale, scale)
    # Poly Haven wrench spans Z[-0.049..+0.205]; pitch +90Y puts handle along +X cleanly!
    piv.rotation_euler = Euler((0, math.radians(90), 0), "XYZ")
    return piv


def build_real_bench_and_vice(scene, table_loc=(0.0, 0.0, 0.0), vice_on_table=True):
    _, t_roots, _ = append_kit_collection(scene, "Asset_Table")
    table_grp = wrap_roots_in_pivot(scene, "Table_Group", t_roots)
    table_grp.location = Vector(table_loc)

    vice_grp = None
    if vice_on_table:
        _, v_roots, _ = append_kit_collection(scene, "Asset_Vice")
        vice_grp = wrap_roots_in_pivot(scene, "Vice_Group", v_roots)
        vice_grp.location = Vector((table_loc[0] - 0.18, table_loc[1] + 0.02, table_loc[2] + 0.90))
        vice_grp.scale = (1.15, 1.15, 1.15)
        vice_grp.rotation_euler = Euler((0, 0, math.radians(90)), "XYZ")
    return table_grp, vice_grp


def build_real_trophy(scene, loc, scale=0.88):
    _, roots, _ = append_kit_collection(scene, "Asset_Trophy")
    piv = wrap_roots_in_pivot(scene, "Trophy_Pivot", roots)
    # Sketchfab Trophy min_Z is -0.090; offset root Z=+0.090 inside pivot so base sits flush at pivot Z=0!
    for r in roots:
        r.location.z += 0.090
    piv.location = Vector(loc)
    piv.scale = (scale, scale, scale)
    return piv


# ---------------------------------------------------------------------------
# SHOT 1 (191f): 3-BEAT 0-5s VIRAL HOOK
#   Beat 1 (1..44, includes Frame 1 = 1:1 Thumbnail!): Sunlit WRC Garage with
#          REAL Toyota Celica ST205, lifted hood, Deda grinning, & macro Turbo+Spring
#   Beat 2 (45..110): Camera dives smoothly into cutaway intake under boost surge!
#   Beat 3 (111..191): Poly Haven wrench cranking clamp bolt -> springs SNAP flush!
# ---------------------------------------------------------------------------
def build_shot_1(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[1]
    append_kit_world(scene, "World_Garage", rot_z_deg=25.0, strength=1.55)
    add_light("KeySun", "SUN", (4, -6, 9), (42, -18, 22), 3.6, "#FFF2DC")
    add_light("RimSky", "AREA", (-3, 4, 4), (-30, 0, 145), 140, "#CFE8FF", size=5.0)
    make_ground_asphalt(scene, size=48.0, tile_scale=14.0)

    # Background workshop barrel depth accent
    _, b_roots, _ = append_kit_collection(scene, "Asset_Barrel")
    for br in b_roots:
        br.location = Vector((-1.95, 3.65, 0.0))

    # Real Toyota Celica ST205 cleanly parked behind Deda with liftable hood popping open!
    cel_root, hood_hinge, _ = build_real_celica(
        scene, loc=(-0.92, 2.85, 0.0), rot_z_deg=32.0, scale=0.88, hood_lift_deg=36.0
    )

    # DedaMascot standing completely clear in front on tarmac pointing right toward cutaway turbo!
    deda = import_deda(scene)
    d_root = deda["Deda_Root"]
    d_root.location = Vector((-0.66, -0.05, 0.0))
    d_root.scale = (0.62, 0.62, 0.62)
    d_root.rotation_euler = Euler((0, 0, math.radians(24)), "XYZ")
    set_obj_hidden(deda.get("Deda_Mouth_Smile"), True)
    set_obj_hidden(deda.get("Deda_Mouth_Shock"), True)
    set_obj_hidden(deda.get("Deda_Mouth_WideGrin"), False)
    set_obj_hidden(deda.get("Deda_Prop_Crowbar"), True)
    set_obj_hidden(deda.get("Deda_Prop_Sparkle"), True)

    # Hero Cutaway Turbo Rig mounted cleanly on machined steel inspection post right center
    m_post = make_pbr_mat("S1_SteelPost", "#26313E", roughness=0.35, metallic=0.75)
    make_cyl("S1_StandBase", (0.24, 0.05, 0.42), 0.14, 0.84, m_post, segs=32)
    make_cyl("S1_StandFoot", (0.24, 0.05, 0.03), 0.34, 0.06, m_post, segs=36)

    rig, collar, springs, clamp_bolt, impeller, _ = build_real_turbo_rig(
        scene, "S1", loc=(0.20, 0.05, 0.96), rig_scale=1.50, rot_z_deg=-90.0
    )

    # Real Poly Haven Adjustable Wrench: stays hidden above frame top until Beat 3 (f=105),
    # then descends squarely onto bolt (X=0.538, Z=1.173) so Frame 1/Thumbnail sky is clean!
    wrench = build_real_wrench(scene, loc=(0.56, 0.05, 3.10), scale=1.75)

    # Glowing boost airflow arrows rushing through cutaway in Beat 2
    m_boost = make_pbr_mat("S1_BoostFlow", "#38E2FF", roughness=0.16, emission_hex="#1FCBFF", emission_strength=2.2)
    flow_a = add_flow_arrow("S1_FlowA", (1.25, 0.05, 1.04), scale=(0.24, 0.028, 0.028), mat=m_boost)
    flow_b = add_flow_arrow("S1_FlowB", (1.25, 0.05, 0.88), scale=(0.24, 0.028, 0.028), mat=m_boost)

    # --- KEYFRAME CHOREOGRAPHY (Beats 1 -> 2 -> 3) ---
    kf(hood_hinge, "rotation_euler", 1, (math.radians(34), 0, 0))
    kf(hood_hinge, "rotation_euler", 42, (math.radians(42), 0, 0))

    arm_r = deda.get("Deda_Shoulder_R_Ctrl")
    if arm_r:
        kf(arm_r, "rotation_euler", 1, (0, 0, math.radians(15)))
        kf(arm_r, "rotation_euler", 36, (0, 0, math.radians(-18)))

    # Collar open under boost in Beat 2 (f=45..110), then SNAPS FLUSH in Beat 3 (f=154..162)!
    kf(collar, "location", 1, (0.235, 0.0, 0.0))
    kf(collar, "location", 35, (0.235, 0.0, 0.0))
    kf(collar, "location", 78, (0.312, 0.0, 0.0))
    kf(collar, "location", 153, (0.312, 0.0, 0.0))
    kf(collar, "location", 162, (0.235, 0.0, 0.0))
    kf(collar, "location", 191, (0.235, 0.0, 0.0))

    for sp in springs:
        kf(sp, "scale", 1, (1.0, 1.0, 1.0))
        kf(sp, "scale", 35, (1.0, 1.0, 1.0))
        kf(sp, "scale", 78, (1.0, 1.0, 0.45))
        kf(sp, "scale", 153, (1.0, 1.0, 0.45))
        kf(sp, "scale", 162, (1.0, 1.0, 1.0))
        kf(sp, "location", 1, (0.375, sp.location.y, sp.location.z))
        kf(sp, "location", 35, (0.375, sp.location.y, sp.location.z))
        kf(sp, "location", 78, (0.415, sp.location.y, sp.location.z))
        kf(sp, "location", 153, (0.415, sp.location.y, sp.location.z))
        kf(sp, "location", 162, (0.375, sp.location.y, sp.location.z))

    for fa, z_b in ((flow_a, 1.04), (flow_b, 0.88)):
        kf(fa, "location", 1, (1.45, 0.05, z_b))
        kf(fa, "location", 42, (1.28, 0.05, z_b))
        kf(fa, "location", 95, (0.68, 0.05, z_b))
        kf(fa, "location", 145, (0.55, 0.05, z_b))
        kf(fa, "scale", 1, (0.01, 0.01, 0.01))
        kf(fa, "scale", 42, (1.0, 1.0, 1.0))
        kf(fa, "scale", 145, (1.0, 1.0, 1.0))
        kf(fa, "scale", 158, (0.01, 0.01, 0.01))

    # Beat 3 Wrench stays out of Frame 1/Thumbnail sky, swoops onto bolt at f=105..128 & sweeps -15 -> -165 deg!
    kf(wrench, "location", 1, (0.56, 0.05, 3.15))
    kf(wrench, "location", 96, (0.56, 0.05, 2.85))
    kf(wrench, "location", 108, (0.56, 0.05, 1.58))
    kf(wrench, "location", 128, (0.56, 0.05, 1.17))
    kf(wrench, "location", 156, (0.56, 0.05, 1.21))
    kf(wrench, "location", 191, (0.56, 0.05, 1.48))

    kf(wrench, "rotation_euler", 1, (0, math.radians(90), math.radians(-15)))
    kf(wrench, "rotation_euler", 128, (0, math.radians(90), math.radians(-15)))
    kf(wrench, "rotation_euler", 156, (0, math.radians(90), math.radians(-165)))

    kf(clamp_bolt, "location", 1, (0.225, 0.0, 0.142))
    kf(clamp_bolt, "location", 128, (0.225, 0.0, 0.142))
    kf(clamp_bolt, "location", 156, (0.225, 0.0, 0.175))

    # 3-Beat Camera Choreography (Frame 1 bright clean upper background for Thumbnail!)
    cam, tgt = add_camera("Cam_S1", (-0.08, -3.75, 1.12), (-0.04, 0.45, 0.92), lens=34.0, fstop=3.2)
    kf(cam, "location", 1, (-0.08, -3.75, 1.12))
    kf(cam, "location", 38, (0.12, -3.05, 1.08))
    kf(cam, "location", 78, (0.48, -2.42, 1.04))
    kf(cam, "location", 125, (0.54, -2.28, 1.06))
    kf(cam, "location", 162, (0.50, -2.32, 1.04))
    kf(cam, "location", 191, (0.44, -2.42, 1.06))

    kf(tgt, "location", 1, (-0.04, 0.45, 0.92))
    kf(tgt, "location", 38, (0.24, 0.20, 0.94))
    kf(tgt, "location", 78, (0.48, 0.05, 0.98))
    kf(tgt, "location", 191, (0.46, 0.05, 0.98))

    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 2 (204f): FULL-SCREEN MACRO CUTAWAY — FIA 34mm Restrictor Choking Engine (NO Deda)
# ---------------------------------------------------------------------------
def build_shot_2(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[2]
    append_kit_world(scene, "World_Workshop", rot_z_deg=110.0, strength=1.45)
    add_light("KeySun", "SUN", (4, -5, 8), (48, -22, 18), 3.4, "#FFF6E8")
    add_light("TopSoft", "AREA", (0, -1.5, 3.2), (18, 0, 0), 120, "#D8ECFF", size=3.5)
    make_ground_asphalt(scene, size=40.0, tile_scale=12.0)

    build_real_bench_and_vice(scene, table_loc=(0.0, 0.0, 0.0), vice_on_table=True)
    rig, collar, springs, _, _, _ = build_real_turbo_rig(
        scene, "S2", loc=(-0.18, 0.02, 1.12), rig_scale=1.55, rot_z_deg=-90.0
    )
    # Hide internal springs during Shot 2 so viewer sees official strict 34mm restrictor choke first!
    for sp in springs:
        set_obj_hidden(sp, True)

    # Choked cyan -> fiery orange air streams slamming against 34mm narrow bore
    m_air = make_pbr_mat("S2_Air", "#34D8FF", roughness=0.16, emission_hex="#18C5FF", emission_strength=2.2)
    m_choke = make_pbr_mat("S2_Choke", "#FF522E", roughness=0.18, emission_hex="#FF3814", emission_strength=2.4)
    arrows = []
    for i, dz in enumerate((-0.11, 0.0, 0.11)):
        arr = add_flow_arrow(f"S2_Air_{i}", (1.15, 0.02, 1.12 + dz), scale=(0.24, 0.026, 0.026), mat=m_air)
        arrows.append(arr)
    choke_ring = make_torus("S2_ChokeHeat", (0.28, 0.02, 1.12), 0.14, 0.018, m_choke, rot_deg=(0, 90, 0))

    # Restrictor collar drops into position from right/above f=20..65 & locks tight
    kf(collar, "location", 1, (0.48, 0.0, 0.35))
    kf(collar, "location", 25, (0.42, 0.0, 0.22))
    kf(collar, "location", 62, (0.235, 0.0, 0.0))
    kf(collar, "location", 204, (0.235, 0.0, 0.0))

    kf(choke_ring, "scale", 1, (0.01, 0.01, 0.01))
    kf(choke_ring, "scale", 62, (0.01, 0.01, 0.01))
    kf(choke_ring, "scale", 95, (1.15, 1.15, 1.15))
    kf(choke_ring, "scale", 150, (0.95, 0.95, 0.95))
    kf(choke_ring, "scale", 204, (1.12, 1.12, 1.12))

    for i, arr in enumerate(arrows):
        zb = 1.12 + (i - 1) * 0.11
        kf(arr, "location", 1, (1.20, 0.02, zb))
        kf(arr, "location", 62, (0.58, 0.02, 1.12 + (i - 1) * 0.03))
        kf(arr, "location", 130, (0.92, 0.02, zb))
        kf(arr, "location", 204, (0.54, 0.02, 1.12 + (i - 1) * 0.03))

    cam, tgt = add_camera("Cam_S2", (0.04, -2.95, 1.24), (0.18, 0.02, 1.12), lens=38.0, fstop=2.8)
    kf(cam, "location", 1, (0.04, -2.95, 1.24))
    kf(cam, "location", 100, (0.20, -2.55, 1.20))
    kf(cam, "location", 204, (0.28, -2.35, 1.16))

    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 3 (212f): FULL-SCREEN CELICA DIVE-IN -> X-RAY SPRINGS + 5mm SLIDE (NO Deda)
# ---------------------------------------------------------------------------
def build_shot_3(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[3]
    append_kit_world(scene, "World_Garage", rot_z_deg=25.0, strength=1.55)
    add_light("KeySun", "SUN", (5, -6, 9), (44, -20, 26), 3.6, "#FFF3DD")
    make_ground_asphalt(scene, size=48.0, tile_scale=14.0)

    # Real Celica ST205 sitting heavy on pit lane at background left, then camera sweeps right into cutaway!
    cel_root, _, _ = build_real_celica(
        scene, loc=(-1.35, 2.25, 0.0), rot_z_deg=26.0, scale=0.88, hood_lift_deg=32.0
    )

    m_stand = make_pbr_mat("S3_Stand", "#2A3542", roughness=0.32, metallic=0.82)
    make_cyl("S3_Post", (0.25, 0.0, 0.50), 0.12, 1.00, m_stand, segs=32)

    rig, collar, springs, _, _, _ = build_real_turbo_rig(
        scene, "S3", loc=(0.20, 0.0, 1.10), rig_scale=1.60, rot_z_deg=-90.0
    )

    # Surging gold bypass boost arrows pushing through 5mm gap at f=115..212
    m_gold = make_pbr_mat("S3_BoostGold", "#FFD43B", roughness=0.14, emission_hex="#FFB814", emission_strength=2.4)
    bypass_top = add_flow_arrow("S3_BypassTop", (1.25, 0.0, 1.25), scale=(0.24, 0.025, 0.025), mat=m_gold)
    bypass_bot = add_flow_arrow("S3_BypassBot", (1.25, 0.0, 0.95), scale=(0.24, 0.025, 0.025), mat=m_gold)

    # Celica subtly compresses on heavy springs f=1..45
    kf(cel_root, "location", 1, (-1.35, 2.25, 0.08))
    kf(cel_root, "location", 25, (-1.35, 2.25, -0.02))
    kf(cel_root, "location", 48, (-1.35, 2.25, 0.00))

    # At full boost (f=105..170), collar slides 5mm back & springs compress visibly!
    kf(collar, "location", 1, (0.235, 0.0, 0.0))
    kf(collar, "location", 105, (0.235, 0.0, 0.0))
    kf(collar, "location", 162, (0.318, 0.0, 0.0))
    kf(collar, "location", 212, (0.318, 0.0, 0.0))

    for sp in springs:
        kf(sp, "scale", 1, (1.0, 1.0, 1.0))
        kf(sp, "scale", 105, (1.0, 1.0, 1.0))
        kf(sp, "scale", 162, (1.0, 1.0, 0.42))
        kf(sp, "scale", 212, (1.0, 1.0, 0.42))
        kf(sp, "location", 1, (0.375, sp.location.y, sp.location.z))
        kf(sp, "location", 105, (0.375, sp.location.y, sp.location.z))
        kf(sp, "location", 162, (0.418, sp.location.y, sp.location.z))

    for ba, zb in ((bypass_top, 1.25), (bypass_bot, 0.95)):
        kf(ba, "location", 1, (1.55, 0.0, zb))
        kf(ba, "location", 112, (1.25, 0.0, zb))
        kf(ba, "location", 172, (0.48, 0.0, zb))
        kf(ba, "location", 212, (0.32, 0.0, zb))

    cam, tgt = add_camera("Cam_S3", (-0.85, -3.55, 1.15), (-0.75, 1.45, 0.85), lens=38.0, fstop=2.8)
    kf(cam, "location", 1, (-0.85, -3.55, 1.15))
    kf(cam, "location", 55, (0.25, -2.55, 1.14))
    kf(cam, "location", 125, (0.44, -2.38, 1.12))
    kf(cam, "location", 212, (0.50, -2.28, 1.10))

    kf(tgt, "location", 1, (-0.75, 1.45, 0.85))
    kf(tgt, "location", 55, (0.42, 0.0, 1.08))
    kf(tgt, "location", 212, (0.48, 0.0, 1.10))

    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 4 (218f): FULL-SCREEN MACRO WRENCH -> VANISHING SNAP (NO Deda)
# ---------------------------------------------------------------------------
def build_shot_4(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[4]
    append_kit_world(scene, "World_Workshop", rot_z_deg=130.0, strength=1.50)
    add_light("KeySun", "SUN", (4, -5, 9), (42, -24, 28), 3.6, "#FFF4DF")
    make_ground_asphalt(scene, size=40.0, tile_scale=12.0)

    build_real_bench_and_vice(scene, table_loc=(0.0, 0.0, 0.0), vice_on_table=True)
    rig, collar, springs, clamp_bolt, _, _ = build_real_turbo_rig(
        scene, "S4", loc=(-0.18, 0.02, 1.12), rig_scale=1.60, rot_z_deg=-90.0
    )
    wrench = build_real_wrench(scene, loc=(0.22, 0.02, 1.95), scale=1.75)

    # Roaring dual-layer cyan/gold air streams pouring through open 5mm gap (f=1..145)
    m_roar = make_pbr_mat("S4_RoarAir", "#2EE6FF", roughness=0.14, emission_hex="#14CCFF", emission_strength=2.5)
    streams = []
    for i, dz in enumerate((-0.14, 0.0, 0.14)):
        st = add_flow_arrow(f"S4_Roar_{i}", (1.15, 0.02, 1.12 + dz), scale=(0.24, 0.026, 0.026), mat=m_roar)
        streams.append(st)

    for i, st in enumerate(streams):
        zb = 1.12 + (i - 1) * 0.14
        kf(st, "location", 1, (1.20, 0.02, zb))
        kf(st, "location", 110, (0.34, 0.02, zb))
        kf(st, "scale", 1, (1.0, 1.0, 1.0))
        kf(st, "scale", 142, (1.0, 1.0, 1.0))
        kf(st, "scale", 155, (0.01, 0.01, 0.01))

    # Wrench descends onto clamp bolt Z=1.35 & rotates -15 -> -175 deg visibly across camera!
    kf(wrench, "location", 1, (0.22, 0.02, 2.35))
    kf(wrench, "location", 98, (0.22, 0.02, 1.85))
    kf(wrench, "location", 122, (0.22, 0.02, 1.35))
    kf(wrench, "location", 148, (0.22, 0.02, 1.39))
    kf(wrench, "location", 185, (0.22, 0.02, 1.72))

    kf(wrench, "rotation_euler", 1, (0, math.radians(90), math.radians(-15)))
    kf(wrench, "rotation_euler", 122, (0, math.radians(90), math.radians(-15)))
    kf(wrench, "rotation_euler", 148, (0, math.radians(90), math.radians(-175)))

    kf(clamp_bolt, "location", 1, (0.225, 0.0, 0.142))
    kf(clamp_bolt, "location", 122, (0.225, 0.0, 0.142))
    kf(clamp_bolt, "location", 148, (0.225, 0.0, 0.178))

    # VANISHING SNAP AT f=149..157!!
    kf(collar, "location", 1, (0.318, 0.0, 0.0))
    kf(collar, "location", 148, (0.318, 0.0, 0.0))
    kf(collar, "location", 156, (0.235, 0.0, 0.0))
    kf(collar, "location", 218, (0.235, 0.0, 0.0))

    for sp in springs:
        kf(sp, "scale", 1, (1.0, 1.0, 0.42))
        kf(sp, "scale", 148, (1.0, 1.0, 0.42))
        kf(sp, "scale", 156, (1.0, 1.0, 1.0))
        kf(sp, "location", 1, (0.418, sp.location.y, sp.location.z))
        kf(sp, "location", 148, (0.418, sp.location.y, sp.location.z))
        kf(sp, "location", 156, (0.375, sp.location.y, sp.location.z))

    cam, tgt = add_camera("Cam_S4", (0.16, -2.65, 1.22), (0.18, 0.02, 1.14), lens=38.0, fstop=2.8)
    kf(cam, "location", 1, (0.16, -2.65, 1.22))
    kf(cam, "location", 148, (0.22, -2.35, 1.20))
    kf(cam, "location", 160, (0.18, -2.42, 1.18))
    kf(cam, "location", 218, (0.12, -2.48, 1.16))

    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 5 (183f): CATALUNYA SPAIN BUST — Real Celica, Real Table, Real Trophy, Deda Shock!
# ---------------------------------------------------------------------------
def build_shot_5(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[5]
    append_kit_world(scene, "World_SpainRally", rot_z_deg=35.0, strength=1.55)
    add_light("KeySun", "SUN", (6, -7, 10), (40, -24, 30), 3.8, "#FFEFD2")
    make_ground_asphalt(scene, size=48.0, tile_scale=14.0)

    # Real Celica parked on sunlit Spanish stage behind inspection bench
    build_real_celica(scene, loc=(-1.15, 3.60, 0.0), rot_z_deg=42.0, scale=0.88, hood_lift_deg=40.0)
    build_real_bench_and_vice(scene, table_loc=(0.28, 0.15, 0.0), vice_on_table=False)

    deda = import_deda(scene)
    d_root = deda["Deda_Root"]
    d_root.location = Vector((-0.66, -0.05, 0.0))
    d_root.scale = (0.62, 0.62, 0.62)
    d_root.rotation_euler = Euler((0, 0, math.radians(24)), "XYZ")
    set_obj_hidden(deda.get("Deda_Mouth_Smile"), True)
    set_obj_hidden(deda.get("Deda_Mouth_WideGrin"), True)
    set_obj_hidden(deda.get("Deda_Mouth_Shock"), False)
    set_obj_hidden(deda.get("Deda_Prop_Crowbar"), True)
    set_obj_hidden(deda.get("Deda_Prop_Sparkle"), True)

    # Exposed caught shiny spring & red 34mm collar on wooden benchtop (Z=0.83)
    m_chrome = make_pbr_mat("S5_Spring", "#F4F8FF", roughness=0.06, metallic=0.99)
    m_ring = make_pbr_mat("S5_RedRing", "#DF2026", roughness=0.22, metallic=0.82)
    m_ban = make_pbr_mat("S5_BanRed", "#D91A22", roughness=0.20, metallic=0.35, emission_hex="#C01218", emission_strength=0.35)
    m_white = make_pbr_mat("S5_WhiteBar", "#F4F6FA", roughness=0.25, metallic=0.1)

    caught_spring = make_coil_spring("S5_CaughtSpring", (0.12, 0.02, 0.91), radius=0.068, wire_r=0.015, height=0.28, turns=5.5, mat=m_chrome, rot_deg=(0, 82, 0))
    caught_collar = make_hollow_collar("S5_CaughtCollar", (-0.12, 0.06, 0.92), outer_r=0.092, inner_r=0.042, length=0.09, mat_outer=m_ring, rot_deg=(0, 90, 12))

    # Real Golden Racing Trophy sitting flush on benchtop Z=0.83, knocked off at Ban Slam!
    trophy = build_real_trophy(scene, loc=(0.66, 0.14, 0.83), scale=0.92)

    # Sleek Metallic FIA Ban Seal slamming down above bench
    ban_disc = make_cyl("S5_BanSeal", (0.28, -0.06, 2.35), 0.26, 0.07, m_ban, rot_deg=(90, 0, 0), segs=40)
    ban_slash = make_box("S5_BanBar", (0.0, 0.0, 0.042), (0.40, 0.080, 0.028), m_white, rot_deg=(0, 0, 45), bevel=0.006)
    ban_slash.parent = ban_disc

    kf(ban_disc, "location", 1, (0.28, -0.06, 2.55))
    kf(ban_disc, "location", 85, (0.28, -0.06, 2.40))
    kf(ban_disc, "location", 108, (0.28, -0.06, 1.38))
    kf(ban_disc, "location", 183, (0.28, -0.06, 1.38))

    # Trophy knocks off right side of benchtop f=106..158!
    kf(trophy, "location", 1, (0.66, 0.14, 0.83))
    kf(trophy, "location", 106, (0.66, 0.14, 0.83))
    kf(trophy, "location", 155, (1.28, 0.25, 0.14))
    kf(trophy, "rotation_euler", 1, (0, 0, 0))
    kf(trophy, "rotation_euler", 106, (0, 0, 0))
    kf(trophy, "rotation_euler", 155, (math.radians(32), math.radians(78), math.radians(-20)))

    kf(d_root, "rotation_euler", 1, (0, 0, math.radians(24)))
    kf(d_root, "rotation_euler", 106, (0, 0, math.radians(24)))
    kf(d_root, "rotation_euler", 125, (math.radians(-8), 0, math.radians(34)))

    cam, tgt = add_camera("Cam_S5", (-0.06, -4.35, 1.15), (0.02, 0.25, 0.98), lens=35.0, fstop=3.2)
    kf(cam, "location", 1, (-0.06, -4.35, 1.15))
    kf(cam, "location", 108, (0.02, -3.85, 1.12))
    kf(cam, "location", 183, (0.06, -4.02, 1.12))

    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 6 (128f): GOLDEN HOUR MUSEUM MASTERPIECE ZINGER (Real Turbo + Spring + Deda)
# ---------------------------------------------------------------------------
def build_shot_6(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[6]
    append_kit_world(scene, "World_Garage", rot_z_deg=25.0, strength=1.55)
    add_light("KeySun", "SUN", (4, -6, 9), (38, -26, 28), 3.8, "#FFE6BA")
    add_light("GoldRim", "SPOT", (0.8, 1.8, 2.5), (-35, 0, 155), 220, "#FFD580", size=1.5)
    make_ground_asphalt(scene, size=48.0, tile_scale=14.0)

    deda = import_deda(scene)
    d_root = deda["Deda_Root"]
    d_root.location = Vector((-0.52, 0.05, 0.0))
    d_root.scale = (0.64, 0.64, 0.64)
    d_root.rotation_euler = Euler((0, 0, math.radians(20)), "XYZ")
    set_obj_hidden(deda.get("Deda_Mouth_Smile"), True)
    set_obj_hidden(deda.get("Deda_Mouth_Shock"), True)
    set_obj_hidden(deda.get("Deda_Mouth_WideGrin"), False)
    set_obj_hidden(deda.get("Deda_Prop_Crowbar"), True)
    set_obj_hidden(deda.get("Deda_Prop_Sparkle"), False)

    # Dark Slate & Brushed Brass Museum Showcase Pedestal
    m_slate = make_pbr_mat("S6_Slate", "#1E252E", roughness=0.28, metallic=0.35)
    m_brass = make_pbr_mat("S6_Brass", "#F5B82E", roughness=0.14, metallic=0.95)
    m_chrome = make_pbr_mat("S6_Chrome", "#F8FBFF", roughness=0.05, metallic=0.99)
    m_ring = make_pbr_mat("S6_RedRing", "#E02229", roughness=0.18, metallic=0.88)

    make_cyl("S6_Plinth", (0.48, 0.05, 0.42), 0.34, 0.84, m_slate, segs=48)
    make_cyl("S6_BrassRim", (0.48, 0.05, 0.86), 0.36, 0.05, m_brass, segs=48)

    # Rotating Exploded Hero Artifact: Real CAD Turbo + Gleaming $5 Chrome Spring + Red Collar + Brass Ring
    showcase = bpy.data.objects.new("S6_ShowcaseSpin", None)
    scene.collection.objects.link(showcase)
    showcase.location = Vector((0.48, 0.05, 1.24))

    _, t_roots, t_objs = append_kit_collection(scene, "Asset_Turbo")
    t_root = t_objs.get("Turbo_Root") or t_roots[0]
    t_holder = bpy.data.objects.new("S6_TurboHolder", None)
    scene.collection.objects.link(t_holder)
    t_holder.parent = showcase
    t_holder.scale = (0.72, 0.72, 0.72)
    t_holder.location = Vector((0.0, 0.0, -0.18))
    bpy.context.view_layer.update()
    t_root.parent = t_holder
    t_root.location = Vector((0.0, 0.0, 0.0))

    hero_spring = make_coil_spring("S6_HeroSpring", (0.0, 0.0, 0.18), radius=0.085, wire_r=0.019, height=0.22, turns=5.5, mat=m_chrome, rot_deg=(12, 0, 0))
    hero_spring.parent = showcase
    hero_collar = make_hollow_collar("S6_HeroCollar", (0.0, 0.0, 0.02), outer_r=0.11, inner_r=0.048, length=0.09, mat_outer=m_ring, mat_inner=m_brass, rot_deg=(0, 0, 0))
    hero_collar.parent = showcase
    brass_halo = make_torus("S6_Halo", (0.0, 0.0, 0.08), 0.31, 0.014, m_brass, rot_deg=(72, 16, 0))
    brass_halo.parent = showcase

    kf(showcase, "rotation_euler", 1, (0, 0, 0))
    kf(showcase, "rotation_euler", 128, (0, 0, math.radians(360)))
    kf(showcase, "location", 1, (0.48, 0.05, 1.22))
    kf(showcase, "location", 64, (0.48, 0.05, 1.30))
    kf(showcase, "location", 128, (0.48, 0.05, 1.22))

    arm = deda.get("Deda_Shoulder_R_Ctrl")
    if arm:
        kf(arm, "rotation_euler", 1, (0, 0, math.radians(-8)))
        kf(arm, "rotation_euler", 64, (0, 0, math.radians(24)))

    cam, tgt = add_camera("Cam_S6", (0.0, -3.55, 1.12), (0.0, 0.05, 1.00), lens=35.0, fstop=2.8)
    kf(cam, "location", 1, (0.0, -3.55, 1.12))
    kf(cam, "location", 128, (0.08, -2.95, 1.08))

    smooth_all_fcurves()


BUILDERS = {
    1: build_shot_1,
    2: build_shot_2,
    3: build_shot_3,
    4: build_shot_4,
    5: build_shot_5,
    6: build_shot_6,
}


def render_v2_lookdevs():
    os.makedirs(QA_DIR, exist_ok=True)
    results = []
    cur_shot = None
    scene = None
    for fname, shot_id, frame in LOOKDEV_SPECS:
        if cur_shot != shot_id:
            scene = reset_scene(fps=24)
            configure_render_res(scene, mode="lookdev")
            BUILDERS[shot_id](scene)
            cur_shot = shot_id
        scene.frame_set(frame)
        out = os.path.join(QA_DIR, fname)
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        results.append({"file": fname, "shot_id": shot_id, "frame": frame, "path": out})
    return results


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
    # Exact 1:1 continuity with Shot 1 Frame 1 (Frame 0 in Remotion)!
    scene.frame_set(1)
    out_path = os.path.join(THUMB_DIR, "thumb_raw_cycles_v2.png")
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    return {"thumb_path": out_path}
