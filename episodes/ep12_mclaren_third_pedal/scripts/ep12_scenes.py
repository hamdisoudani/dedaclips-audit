import json
import math
import os
import bpy
from mathutils import Euler, Matrix, Vector

EP_DIR = r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep12_mclaren_third_pedal"
ASSET_DIR = r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep12"
KIT_BLEND = os.path.join(ASSET_DIR, "ep12_asset_kit.blend")
DEDA_BLEND = r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\blender\deda_mascot.blend"
SCHED_JSON = os.path.join(EP_DIR, "audio", "shot_schedule.json")
QA_DIR = os.path.join(EP_DIR, "qa")
RENDERS_DIR = os.path.join(EP_DIR, "renders")
THUMB_DIR = os.path.join(EP_DIR, "thumbnail")

TEX_BANNED = os.path.join(ASSET_DIR, "tex_banned.png")
TEX_BANNED_INK = os.path.join(ASSET_DIR, "tex_banned_ink.png")
TEX_60TAG = os.path.join(ASSET_DIR, "tex_60tag.png")
TEX_BLUEPRINT = os.path.join(ASSET_DIR, "tex_blueprint.png")


def _load_schedule_meta():
    if os.path.exists(SCHED_JSON):
        with open(SCHED_JSON, "r", encoding="utf-8") as f:
            doc = json.load(f)
        sf = {int(s["shot_id"]): int(s["durationFrames"]) for s in doc["shots"]}
        return sf, int(doc.get("photoShot4LocalFrame", 146)), int(doc.get("bannedShot5LocalFrame", 125))
    return {1: 155, 2: 144, 3: 139, 4: 187, 5: 181, 6: 133}, 146, 125


SHOT_FRAMES, PHOTO_LOCAL_F, BANNED_LOCAL_F = _load_schedule_meta()

LOOKDEV_SPECS = [
    ("v2_lookdev_s1_f001.png", 1, 1),
    ("v2_lookdev_s1_f080.png", 1, 80),
    ("v2_lookdev_s1_f135.png", 1, 135),
    ("v2_lookdev_s2_a.png", 2, 45),
    ("v2_lookdev_s2_b.png", 2, 115),
    ("v2_lookdev_s3.png", 3, 88),
    ("v2_lookdev_s4_a.png", 4, 55),
    ("v2_lookdev_s4_zoom.png", 4, PHOTO_LOCAL_F - 6),
    ("v2_lookdev_s5.png", 5, min(SHOT_FRAMES[5], BANNED_LOCAL_F + 12)),
    ("v2_lookdev_s6.png", 6, max(1, SHOT_FRAMES[6] - 4)),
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
    scene.timeline_markers.clear()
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
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(EP_DIR, "ep12_work_stage.blend"))
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.16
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
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.035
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
        scene.cycles.adaptive_threshold = 0.02
    else:
        scene.render.resolution_x = 1080
        scene.render.resolution_y = 1920
        scene.cycles.samples = 36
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


def make_carbon_twill_mat(name: str):
    """Procedural 2x2 diagonal carbon-fiber twill shader with subtle weave roughness & bump."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (95.0, 95.0, 95.0)
    mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(45.0))
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    chk = nt.nodes.new("ShaderNodeTexChecker")
    chk.inputs["Scale"].default_value = 1.0
    chk.inputs["Color1"].default_value = srgb("#0E1218")
    chk.inputs["Color2"].default_value = srgb("#202733")
    nt.links.new(mp.outputs["Vector"], chk.inputs["Vector"])
    nt.links.new(chk.outputs["Color"], bsdf.inputs["Base Color"])

    # Vary roughness subtly per weave thread
    mix_r = nt.nodes.new("ShaderNodeMix")
    mix_r.data_type = "FLOAT"
    mix_r.inputs["A"].default_value = 0.22
    mix_r.inputs["B"].default_value = 0.36
    nt.links.new(chk.outputs["Fac"], mix_r.inputs["Factor"])
    nt.links.new(mix_r.outputs["Result"], bsdf.inputs["Roughness"])

    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.14
    bmp.inputs["Distance"].default_value = 0.002
    nt.links.new(chk.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Metallic"].default_value = 0.12
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.48
        bsdf.inputs["Coat Roughness"].default_value = 0.12
    return mat


def make_image_mat(name: str, img_path: str, roughness: float = 0.35, metallic: float = 0.0, emission_strength: float = 0.0, use_alpha: bool = False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(img_path, check_existing=True)
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if use_alpha:
        nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    if emission_strength > 0.0 and "Emission Color" in bsdf.inputs:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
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


def append_kit_world(scene, world_name: str, rot_z_deg: float = 0.0, strength: float = 1.50):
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


def wrap_roots_in_pivot(scene, name: str, roots):
    piv = bpy.data.objects.new(name, None)
    scene.collection.objects.link(piv)
    for r in roots:
        mw = r.matrix_world.copy()
        r.parent = piv
        r.matrix_world = mw
    return piv


def place_on_surface(root_obj, target_z: float = 0.0):
    """Ground any single mesh or hierarchy strictly flush to target_z in world space."""
    bpy.context.view_layer.update()
    objs = [root_obj] + list(getattr(root_obj, "children_recursive", []))
    min_z = 1e9
    found = False
    for o in objs:
        if o.type != "MESH" or o.hide_render:
            continue
        mw = o.matrix_world
        verts = o.data.vertices
        if len(verts) <= 40000:
            for v in verts:
                wz = (mw @ v.co).z
                if wz < min_z:
                    min_z = wz
                found = True
        else:
            for c in o.bound_box:
                wz = (mw @ Vector(c)).z
                if wz < min_z:
                    min_z = wz
                found = True
    if found:
        root_obj.location.z += target_z - min_z
        bpy.context.view_layer.update()
    return target_z


def normalize_to_height(root_obj, target_height: float, target_xy=None, surface_z: float = 0.0):
    bpy.context.view_layer.update()
    objs = [root_obj] + list(getattr(root_obj, "children_recursive", []))
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type == "MESH" and not o.hide_render:
            for c in o.bound_box:
                w = o.matrix_world @ Vector(c)
                mins.x = min(mins.x, w.x); maxs.x = max(maxs.x, w.x)
                mins.y = min(mins.y, w.y); maxs.y = max(maxs.y, w.y)
                mins.z = min(mins.z, w.z); maxs.z = max(maxs.z, w.z)
    cur_h = max(1e-5, maxs.z - mins.z)
    sf = target_height / cur_h
    root_obj.scale = (root_obj.scale.x * sf, root_obj.scale.y * sf, root_obj.scale.z * sf)
    bpy.context.view_layer.update()
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type == "MESH" and not o.hide_render:
            for c in o.bound_box:
                w = o.matrix_world @ Vector(c)
                mins.x = min(mins.x, w.x); maxs.x = max(maxs.x, w.x)
                mins.y = min(mins.y, w.y); maxs.y = max(maxs.y, w.y)
                mins.z = min(mins.z, w.z); maxs.z = max(maxs.z, w.z)
    if target_xy is not None:
        cx = 0.5 * (mins.x + maxs.x)
        cy = 0.5 * (mins.y + maxs.y)
        root_obj.location.x += target_xy[0] - cx
        root_obj.location.y += target_xy[1] - cy
    root_obj.location.z += surface_z - mins.z
    bpy.context.view_layer.update()
    return mins, maxs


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


def add_camera(name, loc, target, lens=35.0, fstop=3.2):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_start = 0.02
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


def animate_camera_curve(scene, name: str, waypoints, default_fstop: float = 3.2, bind_frame: int = None):
    _, cam_loc0, tgt_loc0, lens0, fst0 = waypoints[0]
    cam, tgt = add_camera(name, cam_loc0, tgt_loc0, lens=lens0, fstop=(fst0 if fst0 is not None else default_fstop))
    for f, cl, tl, ln, fst in waypoints:
        kf(cam, "location", f, cl)
        kf(tgt, "location", f, tl)
        kf(cam.data, "lens", f, ln)
        kf(cam.data.dof, "aperture_fstop", f, fst if fst is not None else default_fstop)
    if bind_frame is not None:
        mk = scene.timeline_markers.new(f"{name}_Cut_{bind_frame}", frame=bind_frame)
        mk.camera = cam
    return cam, tgt


def make_ground_asphalt(scene, size=72.0, tile_scale=18.0):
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


def make_box(name, loc, scale, mat, rot_deg=(0, 0, 0), bevel=0.008):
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


def make_uv_plane(name, loc, size_xy, mat, rot_deg=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (size_xy[0], size_xy[1], 1.0)
    ob.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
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
    ob = bpy.context.active_object
    ob.name = name
    ob.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    ob.data.materials.append(mat)
    shade_smooth(ob)
    return ob


def make_tube_curve(name, pts, radius, mat, segs_u=24, z_scale=1.0):
    curve_data = bpy.data.curves.new(name + "_Curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 5
    curve_data.resolution_u = segs_u
    curve_data.use_fill_caps = True
    spline = curve_data.splines.new("NURBS")
    spline.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        spline.points[i].co = (p[0], p[1], p[2], 1.0)
    spline.use_endpoint_u = True
    spline.order_u = min(4, len(pts))
    ob = bpy.data.objects.new(name, curve_data)
    bpy.context.scene.collection.objects.link(ob)
    if z_scale != 1.0:
        ob.scale = (1.0, 1.0, z_scale)
    ob.data.materials.append(mat)
    return ob


def make_flat_ribbon(name, pts, width, mat, z_height=0.006, segs=36):
    """Flat asphalt-flush ribbon strip lying smoothly on tarmac (NEVER a thick pole skewering cars!)."""
    # Sample NURBS-smooth polyline using Catmull/Bernstein subdivision
    vec_pts = [Vector((p[0], p[1], 0.0)) for p in pts]
    sampled = []
    for k in range(segs + 1):
        t = k / segs
        # De Casteljau evaluation for any number of control points -> ultra-smooth curve!
        tmp = list(vec_pts)
        while len(tmp) > 1:
            tmp = [tmp[j].lerp(tmp[j + 1], t) for j in range(len(tmp) - 1)]
        sampled.append(tmp[0])

    verts = []
    faces = []
    hw = width * 0.5
    for i, p in enumerate(sampled):
        if i == 0:
            tang = (sampled[1] - sampled[0]).normalized()
        elif i == len(sampled) - 1:
            tang = (sampled[-1] - sampled[-2]).normalized()
        else:
            tang = (sampled[i + 1] - sampled[i - 1]).normalized()
        perp = Vector((-tang.y, tang.x, 0.0)) * hw
        v_l = p + perp
        v_r = p - perp
        verts.append((v_l.x, v_l.y, z_height))
        verts.append((v_r.x, v_r.y, z_height))
    for i in range(len(sampled) - 1):
        b = i * 2
        faces.append((b, b + 1, b + 3, b + 2))
    mesh = bpy.data.meshes.new(name + "_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob


def make_racing_curb(scene, prefix, pts, width=0.50, sub_steps=6):
    dense = []
    for i in range(len(pts) - 1):
        p0, p1 = Vector(pts[i]), Vector(pts[i + 1])
        for s in range(sub_steps):
            dense.append(p0.lerp(p1, s / sub_steps))
    dense.append(Vector(pts[-1]))

    m_red = make_pbr_mat(prefix + "_CurbRed", "#D81E24", roughness=0.58)
    m_white = make_pbr_mat(prefix + "_CurbWhite", "#F2F4F8", roughness=0.55)
    grp = bpy.data.objects.new(prefix + "_Curbs", None)
    scene.collection.objects.link(grp)
    for i in range(len(dense) - 1):
        p0, p1 = dense[i], dense[i + 1]
        mid = 0.5 * (p0 + p1)
        seg = p1 - p0
        ln = seg.length
        ang = math.degrees(math.atan2(seg.y, seg.x))
        b = make_box(
            f"{prefix}_Curb_{i}",
            (mid.x, mid.y, 0.012),
            (ln * 1.02, width, 0.024),
            m_red if i % 2 == 0 else m_white,
            rot_deg=(0, 0, ang),
            bevel=0.004,
        )
        b.parent = grp
    return grp


# ---------------------------------------------------------------------------
# REAL KIT RIGS & UPGRADED MECHANICAL SUB-ASSEMBLIES
# ---------------------------------------------------------------------------
def build_real_mclaren(scene, prefix, loc, rot_z_deg=0.0, scale=1.0, ground_z=0.0):
    _, roots, all_objs = append_kit_collection(scene, "Asset_McLarenF1")
    piv = wrap_roots_in_pivot(scene, prefix + "_McLaren", roots)
    piv.location = Vector(loc)
    piv.rotation_euler = Euler((0, 0, math.radians(rot_z_deg)), "XYZ")
    piv.scale = (scale, scale, scale)
    if ground_z is not None:
        place_on_surface(piv, ground_z)
    return piv, all_objs


def animate_mclaren_wheels(scene, prefix, mc_piv, all_objs, roll_keys):
    """Spin McLaren rear & front wheels cleanly around their true axle centers without wobbling."""
    bpy.context.view_layer.update()
    piv_inv = mc_piv.matrix_world.inverted()
    wheel_pivots = []
    for wname in ("Object_10", "Object_27"):
        w = all_objs.get(wname)
        if w is None or w.type != "MESH":
            continue
        pts = [piv_inv @ (w.matrix_world @ Vector(c)) for c in w.bound_box]
        cy = 0.5 * (min(p.y for p in pts) + max(p.y for p in pts))
        cz = 0.5 * (min(p.z for p in pts) + max(p.z for p in pts))
        ax = bpy.data.objects.new(f"{prefix}_{wname}_Axle", None)
        scene.collection.objects.link(ax)
        ax.parent = mc_piv
        ax.location = Vector((0.0, cy, cz))
        bpy.context.view_layer.update()
        mw = w.matrix_world.copy()
        w.parent = ax
        w.matrix_world = mw
        wheel_pivots.append(ax)
    for ax in wheel_pivots:
        for f, deg in roll_keys:
            # Nose faces -Y: +deg around +X rolls wheel forward cleanly!
            ax.rotation_euler = Euler((math.radians(deg), 0.0, 0.0), "XYZ")
            ax.keyframe_insert("rotation_euler", frame=f)
    return wheel_pivots


def build_real_brake(
    scene,
    prefix,
    loc,
    rot_deg=(0, 0, 0),
    caliper_orbit_deg=-145.0,
    scale=1.0,
    glow_keys=None,
    spin_keys=None,
    add_glow_light=True,
    with_upright=True,
):
    """
    Center-lock F1 Brembo Brake Assembly:
      - Covers 6 truck lug holes with machined dark-titanium center-lock hub bell + gold hex nut!
      - True 6-stop Blackbody incandescent carbon rotor shader (dark carbon -> cherry -> blazing orange-gold streaks!)
      - Returns exact world position `caliper_port_world` on the brass caliper banjo fitting so lines NEVER hit the rotor!
    """
    _, roots, all_objs = append_kit_collection(scene, "Asset_BrakeAssembly")
    piv = wrap_roots_in_pivot(scene, prefix + "_BrakePiv", roots)

    rotor_obj = None
    caliper_obj = None
    for o in all_objs.values():
        if o.type == "MESH":
            for m in o.data.materials:
                if m and "14541540" in m.name:
                    rotor_obj = o
                elif m and "15277357" in m.name:
                    caliper_obj = o

    holder = bpy.data.objects.new(prefix + "_BrakeHolder", None)
    scene.collection.objects.link(holder)
    holder.location = Vector(loc)
    holder.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    holder.scale = (scale, scale, scale)

    orient = bpy.data.objects.new(prefix + "_CalOrbit", None)
    scene.collection.objects.link(orient)
    orient.parent = holder
    orient.rotation_euler = Euler((0.0, math.radians(caliper_orbit_deg), 0.0), "XYZ")

    bpy.context.view_layer.update()
    piv.parent = orient
    piv_inv = piv.matrix_world.inverted()
    if rotor_obj:
        r_pts_piv = [piv_inv @ (rotor_obj.matrix_world @ Vector(c)) for c in rotor_obj.bound_box]
        rc = Vector((
            0.5 * (min(p.x for p in r_pts_piv) + max(p.x for p in r_pts_piv)),
            0.5 * (min(p.y for p in r_pts_piv) + max(p.y for p in r_pts_piv)),
            0.5 * (min(p.z for p in r_pts_piv) + max(p.z for p in r_pts_piv)),
        ))
    else:
        rc = Vector((0.0, 0.0, 0.196))
    piv.location = -rc

    # 1. Stationary rear machined dark carbon upright knuckle behind rotor (+Y)
    m_knuckle = make_pbr_mat(prefix + "_Knuckle", "#1E242C", roughness=0.32, metallic=0.82)
    m_hub = make_pbr_mat(prefix + "_HubBell", "#262D38", roughness=0.22, metallic=0.92)
    m_nut = make_pbr_mat(prefix + "_GoldHexNut", "#E5AD24", roughness=0.16, metallic=0.95)
    m_brass = make_pbr_mat(prefix + "_BanjoBrass", "#EDB830", roughness=0.18, metallic=0.92)

    if with_upright:
        knuckle = make_cyl(prefix + "_UprightKnuckle", (0.0, 0.052, 0.0), 0.112, 0.036, m_knuckle, rot_deg=(90, 0, 0), segs=32)
        knuckle.parent = holder

    # 2. Spin pivot at exact geometric rotor center rc, carrying center-lock F1 hub bell + gold hex nut!
    rot_spin = bpy.data.objects.new(prefix + "_RotorSpin", None)
    scene.collection.objects.link(rot_spin)
    rot_spin.parent = piv
    rot_spin.location = rc
    bpy.context.view_layer.update()
    if rotor_obj:
        mw = rotor_obj.matrix_world.copy()
        rotor_obj.parent = rot_spin
        rotor_obj.matrix_world = mw

    # Center-lock F1 hub bell & hex nut cleanly covering the 6 street lug holes
    bell = make_cyl(prefix + "_F1HubBell", (0.0, -0.008, 0.0), 0.105, 0.062, m_hub, rot_deg=(90, 0, 0), segs=36)
    bell.parent = rot_spin
    flange = make_torus(prefix + "_F1HubFlange", (0.0, -0.036, 0.0), 0.098, 0.007, m_hub, rot_deg=(90, 0, 0))
    flange.parent = rot_spin
    hex_nut = make_cyl(prefix + "_F1HexNut", (0.0, -0.036, 0.0), 0.044, 0.036, m_nut, rot_deg=(90, 0, 0), segs=6, smooth=False)
    hex_nut.parent = rot_spin

    if spin_keys:
        for f, ang_deg in spin_keys:
            rot_spin.rotation_euler = Euler((0.0, math.radians(ang_deg), 0.0), "XYZ")
            rot_spin.keyframe_insert("rotation_euler", frame=f)

    # 3. 6-Stop Blackbody Incandescent Carbon-Carbon Rotor Shader (dark carbon -> deep cherry -> hot orange-gold!)
    if rotor_obj and rotor_obj.data.materials:
        mat = rotor_obj.data.materials[0].copy()
        mat.name = prefix + "_BlackbodyRotorMat"
        rotor_obj.data.materials[0] = mat
        nt = mat.node_tree
        nt.nodes.clear()

        out_node = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        bmin = Vector((min(v[0] for v in rotor_obj.bound_box), min(v[1] for v in rotor_obj.bound_box), min(v[2] for v in rotor_obj.bound_box)))
        bmax = Vector((max(v[0] for v in rotor_obj.bound_box), max(v[1] for v in rotor_obj.bound_box), max(v[2] for v in rotor_obj.bound_box)))
        spans = bmax - bmin
        center_l = 0.5 * (bmin + bmax)
        axis_names = ("X", "Y", "Z")
        thin_idx = min(range(3), key=lambda idx: spans[idx])
        planar_idxs = [idx for idx in range(3) if idx != thin_idx]
        r_max_l = max(0.05, 0.25 * (spans[planar_idxs[0]] + spans[planar_idxs[1]]))

        sub_vec = [center_l[0], center_l[1], center_l[2]]
        sub_vec[thin_idx] = 0.0
        sub = nt.nodes.new("ShaderNodeVectorMath")
        sub.operation = "SUBTRACT"
        sub.inputs[1].default_value = tuple(sub_vec)
        nt.links.new(tex_coord.outputs["Object"], sub.inputs[0])

        sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
        comb_p = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(sub.outputs["Vector"], sep_p.inputs["Vector"])
        for p_idx in planar_idxs:
            an = axis_names[p_idx]
            nt.links.new(sep_p.outputs[an], comb_p.inputs[an])
        comb_p.inputs[axis_names[thin_idx]].default_value = 0.0

        vec_len = nt.nodes.new("ShaderNodeVectorMath")
        vec_len.operation = "LENGTH"
        nt.links.new(comb_p.outputs["Vector"], vec_len.inputs[0])

        div = nt.nodes.new("ShaderNodeMath")
        div.operation = "DIVIDE"
        div.inputs[1].default_value = r_max_l
        nt.links.new(vec_len.outputs["Value"], div.inputs[0])

        # Radial groove texture for realistic brushed carbon-carbon hot friction streaks
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "RINGS"
        wave.rings_direction = "SPHERICAL"
        wave.inputs["Scale"].default_value = 24.0
        wave.inputs["Distortion"].default_value = 1.6
        nt.links.new(comb_p.outputs["Vector"], wave.inputs["Vector"])

        # Roughness variation + micro groove bump
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = 0.10
        bmp.inputs["Distance"].default_value = 0.002
        nt.links.new(wave.outputs["Fac"], bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

        # Base dark carbon-carbon rotor material
        bsdf.inputs["Base Color"].default_value = srgb("#121417")
        bsdf.inputs["Metallic"].default_value = 0.48
        bsdf.inputs["Roughness"].default_value = 0.40

        # 6-stop Blackbody emission ColorRamp across normalized radius r / r_max
        cr_col = nt.nodes.new("ShaderNodeValToRGB")
        cr_col.color_ramp.elements[0].position = 0.48
        cr_col.color_ramp.elements[0].color = srgb("#08090B")
        cr_col.color_ramp.elements[1].position = 1.00
        cr_col.color_ramp.elements[1].color = srgb("#2A0300")
        for pos, hx in ((0.56, "#7A0800"), (0.68, "#FF2400"), (0.79, "#FF9A10"), (0.93, "#B81400")):
            el = cr_col.color_ramp.elements.new(pos)
            el.color = srgb(hx)
        nt.links.new(div.outputs["Value"], cr_col.inputs["Fac"])
        if "Emission Color" in bsdf.inputs:
            nt.links.new(cr_col.outputs["Color"], bsdf.inputs["Emission Color"])

        # Radial strength profile: 0 inner hat -> 1.0 hot mid-band -> fades slightly at extreme rim, modulated by rings
        cr_str = nt.nodes.new("ShaderNodeValToRGB")
        cr_str.color_ramp.elements[0].position = 0.50
        cr_str.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        el_mid = cr_str.color_ramp.elements.new(0.76)
        el_mid.color = (1.0, 1.0, 1.0, 1.0)
        cr_str.color_ramp.elements[2].position = 1.00
        cr_str.color_ramp.elements[2].color = (0.25, 0.25, 0.25, 1.0)
        nt.links.new(div.outputs["Value"], cr_str.inputs["Fac"])

        # Modulate strength smoothly 0.78..1.18 with rings
        map_w = nt.nodes.new("ShaderNodeMix")
        map_w.data_type = "FLOAT"
        map_w.inputs["A"].default_value = 0.78
        map_w.inputs["B"].default_value = 1.18
        nt.links.new(wave.outputs["Fac"], map_w.inputs["Factor"])

        mul_ring = nt.nodes.new("ShaderNodeMath")
        mul_ring.operation = "MULTIPLY"
        nt.links.new(cr_str.outputs["Color"], mul_ring.inputs[0])
        nt.links.new(map_w.outputs["Result"], mul_ring.inputs[1])

        peak_val = nt.nodes.new("ShaderNodeValue")
        peak_val.outputs[0].default_value = 0.0
        mul_em = nt.nodes.new("ShaderNodeMath")
        mul_em.operation = "MULTIPLY"
        nt.links.new(mul_ring.outputs["Value"], mul_em.inputs[0])
        nt.links.new(peak_val.outputs[0], mul_em.inputs[1])
        nt.links.new(mul_em.outputs["Value"], bsdf.inputs["Emission Strength"])

        if glow_keys:
            for f, str_val in glow_keys:
                eff = min(8.2, float(str_val) * 0.56)
                peak_val.outputs[0].default_value = eff
                peak_val.outputs[0].keyframe_insert("default_value", frame=f)

    # 4. Crisp glossy Brembo red caliper + exact brass banjo hydraulic fitting at caliper edge!
    bpy.context.view_layer.update()
    caliper_port_world = Vector(loc) + Vector((-0.14 * scale, 0.0, 0.14 * scale))
    if caliper_obj:
        for m in caliper_obj.data.materials:
            if m and m.use_nodes:
                bs = m.node_tree.nodes.get("Principled BSDF")
                if bs:
                    bs.inputs["Base Color"].default_value = srgb("#DE1820")
                    bs.inputs["Metallic"].default_value = 0.35
                    bs.inputs["Roughness"].default_value = 0.22
                    if "Coat Weight" in bs.inputs:
                        bs.inputs["Coat Weight"].default_value = 0.65
        # Caliper port placed cleanly at caliper's top/inner edge in world space
        c_pts = [caliper_obj.matrix_world @ Vector(c) for c in caliper_obj.bound_box]
        cal_center = sum(c_pts, Vector((0, 0, 0))) / len(c_pts)
        # Inner-top shoulder towards center of disc slightly + towards camera/inlet
        dir_in = (holder.matrix_world.translation - cal_center)
        if dir_in.length > 1e-4:
            dir_in.normalize()
        caliper_port_world = cal_center + Vector((0.0, -0.015 * scale, 0.045 * scale)) + dir_in * (0.018 * scale)
        banjo_blk = make_box(prefix + "_BanjoBlock", caliper_port_world, (0.028 * scale, 0.028 * scale, 0.026 * scale), m_brass, bevel=0.003)
        banjo_bolt = make_cyl(prefix + "_BanjoBolt", caliper_port_world + Vector((0, -0.014 * scale, 0)), 0.009 * scale, 0.016 * scale, m_hub, rot_deg=(90, 0, 0), segs=6, smooth=False)
        mw_b = banjo_blk.matrix_world.copy()
        banjo_blk.parent = orient
        banjo_blk.matrix_world = mw_b
        mw_bo = banjo_bolt.matrix_world.copy()
        banjo_bolt.parent = orient
        banjo_bolt.matrix_world = mw_bo

    if add_glow_light:
        glow_pt = add_light(prefix + "_RotorHeatLight", "POINT", (0, 0, 0), (0, 0, 0), 6.0, "#FF5208", size=0.14)
        glow_pt.parent = holder
        glow_pt.location = Vector((0.0, -0.18, 0.0))
        if glow_keys:
            for f, str_val in glow_keys:
                glow_pt.data.energy = max(0.0, min(18.0, float(str_val) * 1.1) * scale)
                glow_pt.data.keyframe_insert("energy", frame=f)

    return holder, orient, rot_spin, caliper_port_world, all_objs


def build_cockpit_footwell(
    scene,
    prefix: str,
    loc=(0, 0, 0),
    rot_deg=(0, 0, 0),
    scale=1.0,
    with_tub=True,
    with_boot=False,
    pedal3_press_keys=None,
    throttle_press_keys=None,
    line_pulse_keys=None,
    pipe_dest_world=None,
    wall_grommet=False,
    grommet_wall_x=0.29,
):
    """
    2x2 Carbon-twill F1 footwell cutaway with 3 floor-hinged pedals:
      - Unobstructed raised gold $60 header tab ABOVE boot toe press zone!
      - Articulated racing boot + ankle & Nomex lower-leg cuff
      - Carbon upper dash cowling & suede steering rim (never a headless rod!)
      - Option to terminate `hyd_pipe` cleanly at exact world `pipe_dest_world` (Brembo caliper banjo!)
    """
    rig = bpy.data.objects.new(prefix + "_FootwellRig", None)
    scene.collection.objects.link(rig)
    rig.location = Vector(loc)
    rig.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    rig.scale = (scale, scale, scale)

    m_carbon = make_carbon_twill_mat(prefix + "_CarbonTwill")
    m_alu = make_pbr_mat(prefix + "_Alu", "#D8E1EC", roughness=0.20, metallic=0.92)
    m_grip = make_pbr_mat(prefix + "_PedalGrip", "#1C232D", roughness=0.50, metallic=0.60)
    m_steel = make_pbr_mat(prefix + "_Steel", "#3B4552", roughness=0.28, metallic=0.85)
    m_brass = make_pbr_mat(prefix + "_Brass", "#E8AE2B", roughness=0.18, metallic=0.92)
    m_suede = make_pbr_mat(prefix + "_SteerSuede", "#14181F", roughness=0.78)
    m_gold_hi = make_pbr_mat(
        prefix + "_SecretPedalGold", "#FFBE26", roughness=0.16, metallic=0.88,
        emission_hex="#FF9E14", emission_strength=0.45,
    )
    m_tag60 = make_image_mat(prefix + "_Tag60", TEX_60TAG, roughness=0.25, emission_strength=0.22)
    m_pipe = make_pbr_mat(
        prefix + "_HydPipe", "#E81C24", roughness=0.22, metallic=0.25,
        emission_hex="#FF2A18", emission_strength=1.4,
    )
    m_mclaren_red = make_pbr_mat(prefix + "_TubRed", "#E02226", roughness=0.22, coat=0.7)
    m_mclaren_white = make_pbr_mat(prefix + "_TubWhite", "#F2F4F8", roughness=0.22, coat=0.7)

    if with_tub:
        # Floor starts strictly at Z_local = 0.0 -> 0.05 (so placing rig at Z=0 sits flush on ground!)
        floor = make_box(prefix + "_Floor", (0.0, 0.05, 0.025), (0.62, 0.84, 0.05), m_carbon, bevel=0.008)
        floor.parent = rig
        bulk = make_box(prefix + "_Bulkhead", (0.0, 0.28, 0.25), (0.58, 0.05, 0.42), m_carbon, bevel=0.01)
        bulk.parent = rig
        wall_l = make_box(prefix + "_WallL", (-0.29, 0.04, 0.19), (0.05, 0.78, 0.34), m_mclaren_white, bevel=0.01)
        wall_l.parent = rig
        trim_l = make_box(prefix + "_TrimL", (-0.29, -0.06, 0.37), (0.055, 0.48, 0.045), m_mclaren_red, bevel=0.006)
        trim_l.parent = rig
        wall_r_h = 0.20 if wall_grommet else 0.34
        wall_r = make_box(prefix + "_WallR", (0.29, 0.04, 0.02 + wall_r_h * 0.5), (0.05, 0.78, wall_r_h), m_mclaren_white, bevel=0.01)
        wall_r.parent = rig
        trim_r = make_box(prefix + "_TrimR", (0.29, -0.06, 0.045 + wall_r_h), (0.055, 0.48, 0.045), m_mclaren_red, bevel=0.006)
        trim_r.parent = rig

        # Upper F1 carbon dash cowling + steering column + suede F1 steering wheel raised cleanly above $60 header!
        cowl = make_box(prefix + "_DashCowl", (0.0, 0.16, 0.49), (0.56, 0.28, 0.06), m_carbon, rot_deg=(12, 0, 0), bevel=0.014)
        cowl.parent = rig
        col_shaft = make_cyl(prefix + "_SteerCol", (0.0, 0.05, 0.46), 0.020, 0.26, m_steel, rot_deg=(76, 0, 0), segs=24)
        col_shaft.parent = rig
        steer_rim = make_torus(prefix + "_SteerRim", (0.0, -0.08, 0.44), 0.112, 0.016, m_suede, rot_deg=(76, 0, 0))
        steer_rim.parent = rig
        steer_hub = make_cyl(prefix + "_SteerHub", (0.0, -0.075, 0.44), 0.036, 0.032, m_carbon, rot_deg=(76, 0, 0), segs=24)
        steer_hub.parent = rig

    z_base = 0.05 if with_tub else 0.0
    pedals = {}
    pedal_specs = [
        ("SecretPedal3", -0.135, 0.098, 0.20, m_gold_hi, True),
        ("MainBrake2", 0.00, 0.088, 0.20, m_alu, False),
        ("Throttle1", 0.135, 0.072, 0.26, m_alu, False),
    ]
    for pname, px, pw, ph, pmat, is_secret in pedal_specs:
        clevis = make_box(f"{prefix}_{pname}_Clevis", (px, 0.0, z_base + 0.026), (pw * 0.68, 0.085, 0.052), m_steel, bevel=0.004)
        clevis.parent = rig
        pin = make_cyl(f"{prefix}_{pname}_Pin", (px, 0.0, z_base + 0.038), 0.011, pw * 0.85, m_brass, rot_deg=(0, 90, 0), segs=18)
        pin.parent = rig

        hinge = bpy.data.objects.new(f"{prefix}_{pname}_Hinge", None)
        scene.collection.objects.link(hinge)
        hinge.parent = rig
        hinge.location = Vector((px, 0.0, z_base + 0.038))

        stem = make_box(f"{prefix}_{pname}_Stem", (0.0, 0.0, ph * 0.48), (pw * 0.32, 0.018, ph), pmat, bevel=0.003)
        stem.parent = hinge
        plate = make_box(f"{prefix}_{pname}_Plate", (0.0, -0.012, ph * 0.72), (pw, 0.016, ph * 0.56), pmat, bevel=0.004)
        plate.parent = hinge

        # Horizontal machined grip ribs on pedal face (below $60 header for pedal 3!)
        for gz in (ph * 0.54, ph * 0.66, ph * 0.78):
            rib = make_box(f"{prefix}_{pname}_Rib_{gz:.3f}", (0.0, -0.021, gz), (pw * 0.78, 0.005, 0.010), m_grip, bevel=0.001)
            rib.parent = hinge

        mcyl = make_cyl(f"{prefix}_{pname}_MasterCyl", (px, 0.165, z_base + 0.052), 0.020, 0.12, m_brass if is_secret else m_steel, rot_deg=(90, 0, 0), segs=20)
        mcyl.parent = rig
        pushrod = make_cyl(f"{prefix}_{pname}_Pushrod", (0.0, 0.075, z_base + 0.052), 0.008, 0.15, m_steel, rot_deg=(90, 0, 0), segs=14)
        pushrod.parent = hinge

        if is_secret:
            # Raised gold top header tab cleanly ABOVE boot press zone so "$60" is 100% readable!
            hdr = make_box(f"{prefix}_HeaderTab", (0.0, -0.012, ph * 1.15), (pw * 1.06, 0.016, ph * 0.36), m_gold_hi, bevel=0.004)
            hdr.parent = hinge
            tag = make_uv_plane(f"{prefix}_Tag60Plane", (0.0, -0.022, ph * 1.15), (pw * 0.96, ph * 0.28), m_tag60, rot_deg=(90, 0, 0))
            tag.parent = hinge

        pedals[pname] = hinge

    # Articulated racing boot + Nomex ankle/lower-leg shaft pressing ONLY lower contact pad (z~0.11)!
    boot_piv = None
    if with_boot:
        m_boot = make_pbr_mat(prefix + "_Boot", "#1A2029", roughness=0.48, coat=0.25)
        m_sole = make_pbr_mat(prefix + "_Sole", "#D81E24", roughness=0.45)
        m_suit = make_pbr_mat(prefix + "_NomexSuit", "#1E3A78", roughness=0.72)
        boot_piv = bpy.data.objects.new(prefix + "_BootPiv", None)
        scene.collection.objects.link(boot_piv)
        boot_piv.parent = rig
        boot_piv.location = Vector((-0.135, -0.055, z_base + 0.075))
        sole = make_box(prefix + "_BootSole", (0.0, -0.045, 0.042), (0.072, 0.022, 0.14), m_sole, rot_deg=(36, 0, 0), bevel=0.005)
        sole.parent = boot_piv
        shoe = make_box(prefix + "_BootUpper", (0.0, -0.088, 0.028), (0.074, 0.085, 0.12), m_boot, rot_deg=(36, 0, 0), bevel=0.016)
        shoe.parent = boot_piv
        leg = make_cyl(prefix + "_DriverLeg", (0.0, -0.22, 0.085), 0.044, 0.34, m_suit, rot_deg=(72, 0, 0), segs=24)
        leg.parent = boot_piv

    # Compute destination in rig local space if pipe_dest_world provided!
    bpy.context.view_layer.update()
    if pipe_dest_world is not None:
        dest_local = rig.matrix_world.inverted() @ Vector(pipe_dest_world)
        dest_t = (dest_local.x, dest_local.y, dest_local.z)
    else:
        dest_t = (0.35, 0.55, z_base + 0.05)

    # Smooth path out of SecretPedal3 master cylinder (through brass bulkhead grommet if enabled!)
    if wall_grommet:
        gz = z_base + 0.068
        grom = make_cyl(prefix + "_WallGrommet", (grommet_wall_x, 0.18, gz), 0.028, 0.075, m_brass, rot_deg=(0, 90, 0), segs=18)
        grom.parent = rig
        ring_g = make_torus(prefix + "_GrommetSeal", (grommet_wall_x + 0.028, 0.18, gz), 0.020, 0.008, m_grip, rot_deg=(0, 90, 0))
        ring_g.parent = rig
        pipe_pts = [
            (-0.135, 0.22, z_base + 0.052),
            (-0.02, 0.22, z_base + 0.055),
            (0.18, 0.19, gz),
            (grommet_wall_x + 0.05, 0.18, gz),
            (0.55 * (grommet_wall_x + dest_t[0]), 0.5 * (0.18 + dest_t[1]), 0.5 * (gz + dest_t[2])),
            dest_t,
        ]
    else:
        pipe_pts = [
            (-0.135, 0.22, z_base + 0.052),
            (-0.135, 0.31, z_base + 0.045),
            (0.35 * dest_t[0], 0.35 * 0.31 + 0.65 * dest_t[1], 0.4 * (z_base + 0.045) + 0.6 * dest_t[2]),
            dest_t,
        ]
    hyd_pipe = make_tube_curve(prefix + "_HydraulicLine", pipe_pts, 0.012, m_pipe)
    hyd_pipe.parent = rig

    if pedal3_press_keys:
        p3 = pedals["SecretPedal3"]
        for f, deg in pedal3_press_keys:
            p3.rotation_euler = Euler((math.radians(-deg), 0.0, 0.0), "XYZ")
            p3.keyframe_insert("rotation_euler", frame=f)
            if boot_piv is not None:
                boot_piv.location = Vector((-0.135, -0.055 + 0.0020 * deg, z_base + 0.075))
                boot_piv.rotation_euler = Euler((math.radians(-deg * 0.85), 0.0, 0.0), "XYZ")
                boot_piv.keyframe_insert("location", frame=f)
                boot_piv.keyframe_insert("rotation_euler", frame=f)

    if throttle_press_keys:
        pt = pedals["Throttle1"]
        for f, deg in throttle_press_keys:
            pt.rotation_euler = Euler((math.radians(-deg), 0.0, 0.0), "XYZ")
            pt.keyframe_insert("rotation_euler", frame=f)

    if line_pulse_keys and m_pipe.use_nodes:
        bs = m_pipe.node_tree.nodes.get("Principled BSDF")
        for f, str_val in line_pulse_keys:
            bs.inputs["Emission Strength"].default_value = str_val
            bs.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)

    return rig, pedals, hyd_pipe, [rig.matrix_world @ Vector(pt) for pt in pipe_pts]


def build_press_camera_rig(scene, prefix, loc, rot_z_deg=0.0, scale=1.15, monopod_height=0.86):
    """Real Poly Haven Leica Press Camera scaled realistically (1.15x) on anodized monopod."""
    _, roots, all_objs = append_kit_collection(scene, "Asset_PressCamera")
    piv = wrap_roots_in_pivot(scene, prefix + "_PressCamBody", roots)
    set_obj_hidden(all_objs.get("Camera_01_strap"), True)

    rig = bpy.data.objects.new(prefix + "_PressRig", None)
    scene.collection.objects.link(rig)
    rig.location = Vector(loc)
    rig.rotation_euler = Euler((0, 0, math.radians(rot_z_deg)), "XYZ")

    m_post = make_pbr_mat(prefix + "_MonoMat", "#181E26", roughness=0.32, metallic=0.82)
    m_ring = make_pbr_mat(prefix + "_LensRing", "#D9A426", roughness=0.20, metallic=0.90)
    pole = make_cyl(prefix + "_Monopod", (0.0, 0.0, monopod_height * 0.5), 0.022, monopod_height, m_post, segs=24)
    pole.parent = rig
    foot = make_cyl(prefix + "_MonoFoot", (0.0, 0.0, 0.018), 0.12, 0.036, m_post, segs=28)
    foot.parent = rig
    head = make_box(prefix + "_Head", (0.0, 0.0, monopod_height + 0.02), (0.09, 0.08, 0.04), m_post, bevel=0.005)
    head.parent = rig

    head_top_z = monopod_height + 0.04
    piv.parent = rig
    piv.scale = (scale, scale, scale)
    piv.location = Vector((0.0, 0.0, head_top_z))
    bpy.context.view_layer.update()
    place_on_surface(piv, head_top_z)

    tele = make_cyl(prefix + "_TeleBarrel", (0.0, -0.09 * scale, head_top_z + 0.045 * scale), 0.034 * scale, 0.15 * scale, m_post, rot_deg=(90, 0, 0), segs=32)
    tele.parent = rig
    tele_ring = make_cyl(prefix + "_TeleRing", (0.0, -0.14 * scale, head_top_z + 0.045 * scale), 0.036 * scale, 0.014 * scale, m_ring, rot_deg=(90, 0, 0), segs=32)
    tele_ring.parent = rig
    return rig, piv


def build_clean_workbench(scene, prefix, loc=(0.44, 0.14, 0.0)):
    m_wood = make_pbr_mat(prefix + "_BenchWood", "#7A5230", roughness=0.42, coat=0.25)
    m_frame = make_pbr_mat(prefix + "_BenchSteel", "#1D242E", roughness=0.28, metallic=0.86)
    piv = bpy.data.objects.new(prefix + "_Bench", None)
    scene.collection.objects.link(piv)
    piv.location = Vector(loc)

    top_z = 0.820
    top = make_box(prefix + "_BenchTop", (0, 0, top_z - 0.025), (1.36, 0.64, 0.05), m_wood, bevel=0.008)
    top.parent = piv
    apron = make_box(prefix + "_BenchApron", (0, 0, top_z - 0.08), (1.28, 0.56, 0.06), m_frame, bevel=0.004)
    apron.parent = piv
    for lx in (-0.58, 0.58):
        for ly in (-0.24, 0.24):
            leg = make_box(f"{prefix}_Leg_{lx:.2f}_{ly:.2f}", (lx, ly, (top_z - 0.05) * 0.5), (0.055, 0.055, top_z - 0.05), m_frame, bevel=0.004)
            leg.parent = piv
    shelf = make_box(prefix + "_BenchShelf", (0, 0, 0.22), (1.22, 0.50, 0.03), m_frame, bevel=0.004)
    shelf.parent = piv
    return piv, top_z


def build_real_trophy(scene, prefix, loc, target_height=0.54, surface_z=0.0):
    _, roots, _ = append_kit_collection(scene, "Asset_Trophy")
    piv = wrap_roots_in_pivot(scene, prefix + "_Trophy", roots)
    piv.rotation_euler = Euler((math.radians(-90), 0.0, 0.0), "XYZ")
    normalize_to_height(piv, target_height=target_height, target_xy=(loc[0], loc[1]), surface_z=surface_z)
    return piv


def build_ban_stamp(scene, prefix, loc, scale=1.0):
    """Hardwood + taller legible brass FIA BANNED stamp."""
    m_wood = make_pbr_mat(prefix + "_StampWood", "#4A2714", roughness=0.40)
    m_brass = make_pbr_mat(prefix + "_StampBrass", "#E2AF32", roughness=0.20, metallic=0.90)
    m_face = make_image_mat(prefix + "_BannedTex", TEX_BANNED, roughness=0.22, emission_strength=0.18)

    piv = bpy.data.objects.new(prefix + "_BanStamp", None)
    scene.collection.objects.link(piv)
    piv.location = Vector(loc)
    piv.scale = (scale, scale, scale)

    base = make_box(prefix + "_StampBlock", (0, 0, 0.055), (0.32, 0.16, 0.11), m_brass, bevel=0.007)
    base.parent = piv
    collar = make_cyl(prefix + "_StampCollar", (0, 0, 0.13), 0.044, 0.05, m_brass, segs=24)
    collar.parent = piv
    handle = make_cyl(prefix + "_StampHandle", (0, 0, 0.24), 0.038, 0.18, m_wood, segs=24)
    handle.parent = piv
    knob = make_cyl(prefix + "_StampKnob", (0, 0, 0.34), 0.056, 0.06, m_wood, segs=24)
    knob.parent = piv
    # Taller front label so BANNED reads razor-sharp from camera distance!
    face_front = make_uv_plane(prefix + "_StampLabel", (0, -0.082, 0.055), (0.28, 0.095), m_face, rot_deg=(90, 0, 0))
    face_front.parent = piv
    return piv, m_face


# ---------------------------------------------------------------------------
# SHOT 1: 3-BEAT 0-5s VIRAL HOOK (Frame 0 = 1:1 Thumbnail with $60 PEDAL + McLaren + Brembo!)
# ---------------------------------------------------------------------------
def build_shot_1(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[1]
    # Rotate World_TrackCurve toward pure blue open sky so upper 24% thumbnail zone is 100% pure blue sky!
    append_kit_world(scene, "World_TrackCurve", rot_z_deg=142.0, strength=1.45)
    add_light("KeySun", "SUN", (5, -7, 10), (42, -20, 24), 3.6, "#FFF2DA")
    add_light("FillSky", "AREA", (-4, -3, 4.5), (32, 0, -25), 65, "#D4ECFF", size=6.0)
    make_ground_asphalt(scene, size=76.0, tile_scale=18.0)

    make_racing_curb(scene, "S1", [(-3.8, 3.2, 0), (-1.4, 2.3, 0), (1.0, 2.0, 0), (3.4, 2.3, 0), (5.6, 3.0, 0)], width=0.48, sub_steps=6)

    # --- BEAT 1 STAGE (Frame 1 = 1:1 Thumbnail): Real McLaren in midground + Grounded Foreground Cutaway ($60 Pedal -> Pipe -> Molten Brembo!) ---
    build_real_mclaren(scene, "S1_Hero", loc=(-0.30, 2.25, 0.0), rot_z_deg=-130.0, scale=0.90, ground_z=0.0)

    m_rail1 = make_pbr_mat("S1_B1Rail", "#1B212A", roughness=0.30, metallic=0.82)
    make_box("S1_B1BaseRail", (0.04, -0.45, 0.045), (1.28, 0.56, 0.09), m_rail1, bevel=0.01)
    make_box("S1_B1BrakeUpright", (0.40, -0.30, 0.19), (0.14, 0.12, 0.24), m_rail1, bevel=0.008)

    # Center-lock Brembo on right (+0.39, -0.45, z=0.31) with red caliper orbited top-left (-145 deg) to face pipe!
    _, _, _, b1_port, _ = build_real_brake(
        scene, "S1_B1",
        loc=(0.39, -0.45, 0.31),
        rot_deg=(0, 0, -10),
        caliper_orbit_deg=-145.0,
        scale=0.98,
        glow_keys=[(1, 11.5), (54, 14.0)],
        spin_keys=[(1, 0), (54, -220)],
    )
    # Open 3-pedal cutaway on left (-0.30, -0.46, z=0.09) showing gleaming unobstructed gold $60 3rd pedal wired to Brembo caliper!
    build_cockpit_footwell(
        scene, "S1_B1Foot",
        loc=(-0.30, -0.46, 0.09),
        rot_deg=(0, 0, 8),
        scale=0.68,
        with_tub=True,
        with_boot=False,
        pipe_dest_world=b1_port,
        line_pulse_keys=[(1, 4.2), (54, 5.8)],
        wall_grommet=True,
    )

    # --- BEAT 2 STAGE (isolated X=+10.0, STRICTLY grounded flush Z=0.0!) ---
    b2_rig, _, _, _ = build_cockpit_footwell(
        scene, "S1_B2",
        loc=(10.0, 0.0, 0.0),
        rot_deg=(0, 0, 0),
        scale=1.0,
        with_tub=True,
        with_boot=True,
        pedal3_press_keys=[(54, 0.0), (62, 0.0), (90, 22.0), (108, 22.0)],
        throttle_press_keys=[(54, 16.0), (108, 16.0)],
        line_pulse_keys=[(54, 1.5), (66, 4.5), (108, 6.5)],
    )
    place_on_surface(b2_rig, 0.0)

    # --- BEAT 3 STAGE (isolated X=+20.0, STRICTLY grounded flush Z=0.0, pedestal strictly BEHIND rotor!) ---
    make_box("S1_B3Pedestal", (20.0, 0.18, 0.14), (0.36, 0.14, 0.28), m_rail1, bevel=0.01)
    _, _, _, b3_port, _ = build_real_brake(
        scene, "S1_B3",
        loc=(20.0, 0.0, 0.36),
        rot_deg=(0, 0, -10),
        caliper_orbit_deg=-145.0,
        scale=1.48,
        glow_keys=[(104, 2.0), (118, 9.5), (155, 14.5)],
        spin_keys=[(104, 0), (155, -240)],
    )
    m_line_b3 = make_pbr_mat("S1_B3Line", "#E61D25", roughness=0.22, emission_hex="#FF2E16", emission_strength=4.5)
    make_tube_curve(
        "S1_B3Line",
        [(19.38, -0.32, 0.10), (19.62, -0.18, 0.28), (b3_port.x - 0.09, b3_port.y - 0.04, b3_port.z + 0.04), tuple(b3_port)],
        0.015, m_line_b3,
    )

    animate_camera_curve(
        scene, "Cam_S1_B1",
        [
            (1, (-0.06, -3.55, 0.86), (-0.02, 0.25, 0.48), 32.0, 3.8),
            (28, (-0.14, -2.85, 0.72), (-0.12, -0.05, 0.38), 37.0, 3.2),
            (54, (-0.22, -1.95, 0.56), (-0.26, -0.35, 0.28), 44.0, 2.8),
        ],
        bind_frame=1,
    )
    animate_camera_curve(
        scene, "Cam_S1_B2",
        [
            (55, (9.62, -1.32, 0.68), (9.96, 0.04, 0.22), 34.0, 2.8),
            (82, (9.68, -1.16, 0.58), (9.94, 0.04, 0.22), 38.0, 2.6),
            (106, (9.74, -1.02, 0.50), (9.92, 0.08, 0.20), 42.0, 2.5),
        ],
        bind_frame=55,
    )
    animate_camera_curve(
        scene, "Cam_S1_B3",
        [
            (107, (19.65, -1.78, 0.54), (19.96, 0.0, 0.36), 36.0, 2.8),
            (132, (19.78, -1.56, 0.48), (19.98, 0.0, 0.36), 42.0, 2.6),
            (155, (19.88, -1.38, 0.44), (20.00, 0.0, 0.36), 46.0, 2.4),
        ],
        bind_frame=107,
    )
    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 2 (144f): 1997 CORNERING PHYSICS — Inside-Right Apex + Flat Ribbons + Wide Understeer (NO Deda!)
# ---------------------------------------------------------------------------
def build_shot_2(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[2]
    append_kit_world(scene, "World_TrackCurve", rot_z_deg=72.0, strength=1.50)
    add_light("KeySun", "SUN", (6, -6, 11), (44, -22, 28), 3.6, "#FFF3DC")
    add_light("RimSky", "AREA", (-4, 4, 5), (-28, 0, 145), 90, "#D4ECFF", size=6.0)
    make_ground_asphalt(scene, size=88.0, tile_scale=22.0)

    # Right-hand turn: INSIDE APEX CURB cleanly shifted +0.25m right so car has realistic clearance!
    make_racing_curb(scene, "S2_In", [(1.70, -2.8, 0), (1.65, -0.4, 0), (2.15, 1.6, 0), (3.45, 3.1, 0), (5.15, 4.1, 0)], width=0.52, sub_steps=6)
    make_racing_curb(scene, "S2_Out", [(-2.45, 0.4, 0), (-2.35, 2.5, 0), (-1.45, 4.6, 0), (0.35, 6.2, 0)], width=0.52, sub_steps=6)

    # Flat asphalt-flush ribbons at Z=0.006 (ZERO 3D skewering of bodywork!)
    m_apex = make_pbr_mat("S2_IdealApex", "#28E69A", roughness=0.25, emission_hex="#18D882", emission_strength=2.2)
    m_under = make_pbr_mat("S2_Understeer", "#FF3020", roughness=0.20, emission_hex="#FF2214", emission_strength=4.2)

    make_flat_ribbon("S2_ApexRibbon", [(0.35, -3.5, 0), (0.55, -0.6, 0), (1.35, 1.5, 0), (3.25, 2.7, 0)], width=0.22, mat=m_apex, z_height=0.006)
    make_flat_ribbon("S2_UnderRibbon", [(0.35, -3.5, 0), (0.20, -0.6, 0), (-0.45, 2.1, 0), (-1.75, 4.5, 0)], width=0.28, mat=m_under, z_height=0.008)

    mc2, mc2_objs = build_real_mclaren(scene, "S2_Car", loc=(0.35, -3.5, 0.0), rot_z_deg=176.0, scale=0.88, ground_z=0.0)
    # Remember: Car nose faces -Y, so heading vector (dx, dy) corresponds to rot_z = atan2(dx, -dy)!
    # Charging +Y from (0.35, -3.5) -> (0.22, -0.8) -> (-0.42, 1.8) -> (-1.55, 4.2): nose drifts nose-wide toward left exit!
    path_pts = [
        (1, (0.35, -3.6, 0.0), 178.0),
        (45, (0.22, -1.1, 0.0), 172.0),
        (82, (-0.12, 1.1, 0.0), 160.0),   # nose fails to turn right, slides straight/wide!
        (115, (-0.75, 2.7, 0.0), 148.0),
        (144, (-1.55, 4.1, 0.0), 140.0),
    ]
    for f, p, rz in path_pts:
        kf(mc2, "location", f, p)
        kf(mc2, "rotation_euler", f, (0, 0, math.radians(rz)))

    # Spin all 4 McLaren wheels forward cleanly along track!
    animate_mclaren_wheels(scene, "S2", mc2, mc2_objs, [(1, 0.0), (144, 1400.0)])

    animate_camera_curve(
        scene, "Cam_S2",
        [
            (1, (-3.6, -5.8, 4.2), (0.4, -1.0, 0.35), 29.0, 4.2),
            (48, (-3.8, -3.4, 3.4), (0.2, 0.4, 0.35), 31.0, 3.8),
            (96, (-3.4, -1.2, 2.7), (-0.1, 1.8, 0.35), 33.0, 3.5),
            (144, (-2.8, 0.6, 2.2), (-0.5, 3.1, 0.35), 35.0, 3.2),
        ],
    )
    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 3 (139f): SECRET 3RD PEDAL CUTAWAY — Continuous Sweep Through Brass Grommet Into Caliper Banjo!
# ---------------------------------------------------------------------------
def build_shot_3(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[3]
    append_kit_world(scene, "World_PitLane", rot_z_deg=20.0, strength=1.48)
    add_light("KeySun", "SUN", (4, -6, 9), (44, -20, 22), 3.6, "#FFF4E0")
    add_light("SoftRim", "AREA", (-2.5, 2.5, 3.0), (-28, 0, 145), 75, "#CFE8FF", size=4.5)
    make_ground_asphalt(scene, size=56.0, tile_scale=14.0)

    m_rail = make_pbr_mat("S3_Rail", "#1B212A", roughness=0.30, metallic=0.82)
    make_box("S3_BaseRail", (0.0, 0.05, 0.07), (1.95, 0.68, 0.14), m_rail, bevel=0.01)
    make_box("S3_BrakeUpright", (0.68, 0.18, 0.28), (0.18, 0.12, 0.40), m_rail, bevel=0.01)

    _, _, _, s3_port, _ = build_real_brake(
        scene, "S3_Brake",
        loc=(0.66, 0.02, 0.44),
        rot_deg=(0, 0, -10),
        caliper_orbit_deg=-145.0,
        scale=1.35,
        glow_keys=[(1, 0.5), (56, 1.5), (90, 12.5), (139, 14.5)],
        spin_keys=[(1, 0), (139, -320)],
    )

    _, _, _, p_pts = build_cockpit_footwell(
        scene, "S3",
        loc=(-0.60, 0.02, 0.14),
        rot_deg=(0, 0, 0),
        scale=0.95,
        with_tub=True,
        with_boot=True,
        pedal3_press_keys=[(1, 0.0), (22, 0.0), (50, 22.0), (139, 22.0)],
        throttle_press_keys=[(1, 14.0), (139, 14.0)],
        line_pulse_keys=[(1, 1.2), (35, 2.8), (68, 6.2), (139, 7.5)],
        pipe_dest_world=s3_port,
        wall_grommet=True,
    )

    # Traveling bright pressure pulse orb tracing the exact pipe points from pedal -> brass grommet -> caliper banjo!
    m_pulse = make_pbr_mat("S3_Pulse", "#FFD038", roughness=0.1, emission_hex="#FF4814", emission_strength=10.0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.032, location=p_pts[0])
    pulse = bpy.context.active_object
    pulse.name = "S3_HydPulse"
    pulse.data.materials.append(m_pulse)
    kf(pulse, "location", 1, p_pts[0]); kf(pulse, "scale", 1, (0.01, 0.01, 0.01))
    kf(pulse, "location", 44, p_pts[0]); kf(pulse, "scale", 44, (0.01, 0.01, 0.01))
    kf(pulse, "location", 50, p_pts[2]); kf(pulse, "scale", 50, (1.0, 1.0, 1.0))
    kf(pulse, "location", 68, p_pts[4]); kf(pulse, "scale", 68, (1.1, 1.1, 1.1))
    kf(pulse, "location", 84, p_pts[-1]); kf(pulse, "scale", 84, (1.0, 1.0, 1.0))
    kf(pulse, "location", 92, p_pts[-1]); kf(pulse, "scale", 92, (0.01, 0.01, 0.01))

    animate_camera_curve(
        scene, "Cam_S3",
        [
            (1, (-0.75, -1.98, 0.72), (-0.54, 0.02, 0.30), 33.0, 2.8),
            (44, (-0.48, -1.94, 0.66), (-0.38, 0.02, 0.28), 34.0, 2.8),
            (84, (0.04, -2.28, 0.64), (0.06, 0.04, 0.34), 33.0, 3.0),
            (114, (0.48, -1.86, 0.56), (0.58, 0.02, 0.42), 38.0, 2.8),
            (139, (0.64, -1.62, 0.50), (0.64, 0.02, 0.43), 42.0, 2.6),
        ],
    )
    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 4 (187f): DARREN HEATH PHOTOGRAPHER REVEAL
#   Part A (1..PHOTO_LOCAL_F-1): Realistic 1.15x Leica + Forward-driving McLaren + 85mm zoom ONTO GLOWING REAR ROTOR!
#   Part B (PHOTO_LOCAL_F..end, synced on "photographed"): Straight inside cockpit pedals!
# ---------------------------------------------------------------------------
def build_shot_4(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[4]
    append_kit_world(scene, "World_TrackCurve", rot_z_deg=55.0, strength=1.50)
    add_light("KeySun", "SUN", (6, -7, 10), (42, -20, 24), 3.6, "#FFF4DD")
    add_light("FillSky", "AREA", (-3, -4, 4.5), (25, 0, -25), 75, "#D4ECFF", size=6.0)
    make_ground_asphalt(scene, size=88.0, tile_scale=20.0)

    make_racing_curb(scene, "S4_Edge", [(-3.0, 2.8, 0), (-0.5, 2.5, 0), (2.0, 2.2, 0), (4.5, 1.9, 0)], width=0.45, sub_steps=6)

    # Lower-left realistic 1.15x Leica over-the-shoulder aimed toward track (never blocks center frame!)
    build_press_camera_rig(scene, "S4", loc=(-0.56, -1.62, 0.0), rot_z_deg=142.0, scale=1.15, monopod_height=0.86)

    # Forward-driving McLaren F1 car: heading vector (-1.55, 2.25) -> (+1.55, 1.45), dx=+3.10, dy=-0.80 => atan2(3.10, +0.80) = +75.5 deg!
    # At rot_z=+75.5 deg, nose (-Y) points forward-right (+X/-Y), and car's RIGHT side (-X_local) faces -Y (CAMERA)!
    p_start = Vector((-1.55, 2.25, 0.0))
    p_end = Vector((1.55, 1.45, 0.0))
    d_vec = p_end - p_start
    heading_deg = math.degrees(math.atan2(d_vec.x, -d_vec.y))

    mc4, mc4_objs = build_real_mclaren(scene, "S4_Car", loc=p_start, rot_z_deg=heading_deg, scale=0.88, ground_z=0.0)
    # Glowing center-lock rear rotor inside CAMERA-FACING right-rear wheel (-0.86, 1.64, 0.34) pushed slightly wider & brighter so fiery orange glows unmistakably through wheel spokes!
    b4, _, _, _, _ = build_real_brake(
        scene, "S4_RearGlow",
        loc=(-0.90, 1.64, 0.34),
        rot_deg=(0, 0, -90),
        caliper_orbit_deg=-130.0,
        scale=1.34,
        glow_keys=[(1, 14.0), (PHOTO_LOCAL_F, 15.0)],
        spin_keys=None,
        with_upright=False,
    )
    b4.parent = mc4

    p_mid1 = p_start.lerp(p_end, 0.38)
    p_mid2 = p_start.lerp(p_end, 0.72)
    for f, p in [
        (1, p_start),
        (55, p_mid1),
        (105, p_mid2),
        (PHOTO_LOCAL_F - 1, p_end),
    ]:
        kf(mc4, "location", f, p)
        kf(mc4, "rotation_euler", f, (0, 0, math.radians(heading_deg)))

    animate_mclaren_wheels(scene, "S4", mc4, mc4_objs, [(1, 0.0), (PHOTO_LOCAL_F - 1, 1150.0)])

    # Compute exact world position of b4 (the glowing rear wheel/rotor!) at waypoints so Cam_S4_A zooms ONTO IT!
    def rotor_world_at(car_loc):
        rz = math.radians(heading_deg)
        off = Vector((-0.86 * 0.88, 1.64 * 0.88, 0.34 * 0.88))
        rot_m = Matrix.Rotation(rz, 3, "Z")
        return car_loc + (rot_m @ off)

    rw_55 = rotor_world_at(p_mid1)
    rw_105 = rotor_world_at(p_mid2)
    rw_end = rotor_world_at(p_end)

    # Part B open cockpit at X=+15.0 (synced to PHOTO_LOCAL_F = 146!)
    build_cockpit_footwell(
        scene, "S4_Cockpit",
        loc=(15.0, 0.0, 0.0),
        rot_deg=(0, 0, 0),
        scale=1.05,
        with_tub=True,
        with_boot=False,
        pedal3_press_keys=[(PHOTO_LOCAL_F - 1, 8.0), (PHOTO_LOCAL_F + 20, 18.0), (SHOT_FRAMES[4], 18.0)],
        throttle_press_keys=[(PHOTO_LOCAL_F - 1, 14.0), (SHOT_FRAMES[4], 14.0)],
        line_pulse_keys=[(PHOTO_LOCAL_F - 1, 4.5), (SHOT_FRAMES[4], 6.5)],
    )

    animate_camera_curve(
        scene, "Cam_S4_A",
        [
            # Start seeing realistic Leica over-the-shoulder + oncoming McLaren, then zoom 85mm straight onto glowing rear rotor!
            (1, (-0.72, -2.65, 1.08), (-0.32, -0.45, 0.78), 32.0, 4.8),
            (55, (-0.42, -2.42, 0.98), rw_55, 38.0, 4.2),
            (105, (-0.08, -1.88, 0.74), rw_105, 58.0, 3.2),
            (PHOTO_LOCAL_F - 1, (0.22, -1.28, 0.56), rw_end, 85.0, 2.8),
        ],
        bind_frame=1,
    )
    animate_camera_curve(
        scene, "Cam_S4_B",
        [
            (PHOTO_LOCAL_F, (15.00, -1.32, 0.96), (15.00, 0.04, 0.24), 46.0, 2.8),
            (PHOTO_LOCAL_F + 20, (15.00, -1.16, 0.86), (15.00, 0.04, 0.22), 54.0, 2.6),
            (SHOT_FRAMES[4], (15.00, -1.02, 0.80), (15.00, 0.04, 0.22), 62.0, 2.4),
        ],
        bind_frame=PHOTO_LOCAL_F,
    )
    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 5 (181f): FERRARI PROTEST & 1998 FIA BAN — Off-screen Stamp -> Crisp Impact + Unclipped Deda
# ---------------------------------------------------------------------------
def build_shot_5(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[5]
    append_kit_world(scene, "World_PitLane", rot_z_deg=25.0, strength=1.52)
    add_light("KeySun", "SUN", (6, -7, 10), (40, -24, 30), 3.8, "#FFEFD2")
    make_ground_asphalt(scene, size=64.0, tile_scale=15.0)

    # Shifted cleanly back-right so no nose pokes under workbench legs!
    build_real_mclaren(scene, "S5_Car", loc=(1.15, 4.55, 0.0), rot_z_deg=-134.0, scale=0.88, ground_z=0.0)

    _, table_top_z = build_clean_workbench(scene, "S5", loc=(0.44, 0.14, 0.0))

    # Upgraded F1 brake-steer schematic blueprint flush on table top
    m_bp = make_image_mat("S5_BlueprintMat", TEX_BLUEPRINT, roughness=0.45)
    make_uv_plane("S5_Blueprint", (0.42, 0.08, table_top_z + 0.003), (0.62, 0.43), m_bp, rot_deg=(0, 0, -4))

    # Red BANNED ink decal lying flat on blueprint (hidden until exact BANNED_LOCAL_F impact!)
    m_ink = make_image_mat("S5_BannedInkMat", TEX_BANNED_INK, roughness=0.35, use_alpha=True)
    ink_decal = make_uv_plane("S5_BannedInkDecal", (0.42, 0.06, table_top_z + 0.006), (0.34, 0.17), m_ink, rot_deg=(0, 0, 8))
    for f, sc in [(1, 0.001), (BANNED_LOCAL_F - 1, 0.001), (BANNED_LOCAL_F + 2, 1.05), (BANNED_LOCAL_F + 6, 1.0), (SHOT_FRAMES[5], 1.0)]:
        kf(ink_decal, "scale", f, (sc, sc, 1.0))

    # Mini center-lock Brembo caliper + mini 3-pedal rig piped straight into caliper port!
    b5, _, _, b5_port, _ = build_real_brake(
        scene, "S5_TblBrake",
        loc=(0.86, 0.18, table_top_z),
        rot_deg=(0, 0, -14),
        caliper_orbit_deg=-145.0,
        scale=0.68,
        glow_keys=[(1, 2.5), (BANNED_LOCAL_F - 4, 4.0), (SHOT_FRAMES[5], 0.2)],
        add_glow_light=False,
        with_upright=False,
    )
    place_on_surface(b5, table_top_z)

    foot_tbl, _, _, _ = build_cockpit_footwell(
        scene, "S5_TblPedal",
        loc=(0.04, 0.18, table_top_z),
        rot_deg=(0, 0, 8),
        scale=0.50,
        with_tub=False,
        with_boot=False,
        pipe_dest_world=b5_port,
        line_pulse_keys=[(1, 2.2), (BANNED_LOCAL_F, 3.2), (SHOT_FRAMES[5], 0.2)],
    )
    place_on_surface(foot_tbl, table_top_z)

    # Stamp stays 100% ABOVE camera frustum (Z=3.25m) until 7 frames before BANNED_LOCAL_F!
    stamp, _ = build_ban_stamp(scene, "S5", loc=(0.42, 0.06, 3.25), scale=0.92)
    stamp_z_land = table_top_z + 0.004
    t_drop = max(2, BANNED_LOCAL_F - 7)
    for f, lz, rz in [
        (1, 3.25, -8),
        (t_drop, 3.05, -6),
        (BANNED_LOCAL_F, stamp_z_land, 0),
        (BANNED_LOCAL_F + 5, stamp_z_land + 0.032, 0),
        (BANNED_LOCAL_F + 10, stamp_z_land, 0),
        (SHOT_FRAMES[5], stamp_z_land, 0),
    ]:
        kf(stamp, "location", f, (0.42, 0.06, lz))
        kf(stamp, "rotation_euler", f, (0, 0, math.radians(rz)))

    # Deda in front/left of workbench with >= 45px left margin & ZERO sleeve/table intersection!
    deda = import_deda(scene)
    d_root = deda["Deda_Root"]
    d_root.location = Vector((-0.52, -0.32, 0.0))
    d_root.scale = (0.58, 0.58, 0.58)
    d_root.rotation_euler = Euler((0, 0, math.radians(22)), "XYZ")
    place_on_surface(d_root, 0.0)
    set_obj_hidden(deda.get("Deda_Mouth_Smile"), True)
    set_obj_hidden(deda.get("Deda_Mouth_WideGrin"), True)
    set_obj_hidden(deda.get("Deda_Mouth_Shock"), False)
    set_obj_hidden(deda.get("Deda_Prop_Crowbar"), True)
    set_obj_hidden(deda.get("Deda_Prop_Sparkle"), True)

    kf(d_root, "rotation_euler", 1, (0, 0, math.radians(18)))
    kf(d_root, "rotation_euler", 60, (0, 0, math.radians(26)))
    kf(d_root, "rotation_euler", BANNED_LOCAL_F - 2, (0, 0, math.radians(24)))
    kf(d_root, "rotation_euler", BANNED_LOCAL_F + 10, (math.radians(-6), 0, math.radians(32)))

    animate_camera_curve(
        scene, "Cam_S5",
        [
            (1, (-0.10, -4.85, 1.26), (0.04, 0.14, 0.94), 31.0, 3.6),
            (65, (0.04, -4.45, 1.22), (0.08, 0.12, 0.94), 33.0, 3.2),
            (BANNED_LOCAL_F + 6, (0.06, -4.18, 1.18), (0.08, 0.10, 0.93), 35.0, 3.0),
            (SHOT_FRAMES[5], (0.08, -4.25, 1.20), (0.06, 0.10, 0.94), 35.0, 3.0),
        ],
    )
    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 6: 1998 CHAMPIONSHIP ZINGER — Unclipped Deda + Upright Trophy + $60 Pedal
# ---------------------------------------------------------------------------
def build_shot_6(scene):
    scene.frame_start = 1
    scene.frame_end = SHOT_FRAMES[6]
    append_kit_world(scene, "World_TrackStraight", rot_z_deg=25.0, strength=1.58)
    add_light("KeySun", "SUN", (4, -6, 9), (38, -26, 28), 3.9, "#FFE7BC")
    add_light("GoldRim", "SPOT", (1.2, 2.0, 2.8), (-35, 0, 150), 220, "#FFD580", size=1.5)
    make_ground_asphalt(scene, size=68.0, tile_scale=16.0)

    build_real_mclaren(scene, "S6_HeroCar", loc=(0.75, 3.65, 0.0), rot_z_deg=-134.0, scale=0.90, ground_z=0.0)

    m_slate = make_pbr_mat("S6_Slate", "#1B212A", roughness=0.28, metallic=0.35)
    m_brass = make_pbr_mat("S6_Brass", "#F5B82E", roughness=0.14, metallic=0.95)
    make_cyl("S6_Plinth", (0.44, 0.04, 0.405), 0.36, 0.81, m_slate, segs=48)
    make_cyl("S6_BrassRim", (0.44, 0.04, 0.825), 0.38, 0.03, m_brass, segs=48)
    plinth_top_z = 0.840

    build_real_trophy(scene, "S6", loc=(0.54, 0.08, plinth_top_z), target_height=0.54, surface_z=plinth_top_z)

    m_gold_p = make_pbr_mat("S6_GoldPedal", "#FFBE26", roughness=0.16, metallic=0.88, emission_hex="#FF9E14", emission_strength=0.38)
    m_tag60 = make_image_mat("S6_Tag60", TEX_60TAG, roughness=0.25, emission_strength=0.22)
    make_box("S6_PedalMount", (0.24, -0.06, plinth_top_z + 0.02), (0.13, 0.10, 0.04), m_slate, rot_deg=(0, 0, -18), bevel=0.004)
    make_box("S6_PedalPlate", (0.24, -0.06, plinth_top_z + 0.13), (0.09, 0.018, 0.18), m_gold_p, rot_deg=(10, 0, -18), bevel=0.004)
    make_uv_plane("S6_PedalTag", (0.232, -0.080, plinth_top_z + 0.16), (0.082, 0.042), m_tag60, rot_deg=(100, 0, -18))

    # Deda moved comfortably inward (-0.38) with >= 50px margin so head/ear NEVER crop at final frame!
    deda = import_deda(scene)
    d_root = deda["Deda_Root"]
    d_root.location = Vector((-0.38, 0.02, 0.0))
    d_root.scale = (0.60, 0.60, 0.60)
    d_root.rotation_euler = Euler((0, 0, math.radians(18)), "XYZ")
    place_on_surface(d_root, 0.0)
    set_obj_hidden(deda.get("Deda_Mouth_Smile"), True)
    set_obj_hidden(deda.get("Deda_Mouth_Shock"), True)
    set_obj_hidden(deda.get("Deda_Mouth_WideGrin"), False)
    set_obj_hidden(deda.get("Deda_Prop_Crowbar"), True)
    set_obj_hidden(deda.get("Deda_Prop_Sparkle"), False)

    arm = deda.get("Deda_Shoulder_R_Ctrl")
    if arm:
        kf(arm, "rotation_euler", 1, (0, 0, math.radians(-10)))
        kf(arm, "rotation_euler", 66, (0, 0, math.radians(26)))
        kf(arm, "rotation_euler", SHOT_FRAMES[6], (0, 0, math.radians(18)))

    animate_camera_curve(
        scene, "Cam_S6",
        [
            (1, (-0.10, -4.35, 1.08), (0.02, 0.08, 0.96), 32.0, 3.2),
            (66, (0.00, -4.05, 1.12), (0.02, 0.08, 0.98), 34.0, 3.0),
            (SHOT_FRAMES[6], (0.04, -3.78, 1.16), (0.02, 0.08, 0.98), 36.0, 2.8),
        ],
    )
    smooth_all_fcurves()


BUILDERS = {
    1: build_shot_1,
    2: build_shot_2,
    3: build_shot_3,
    4: build_shot_4,
    5: build_shot_5,
    6: build_shot_6,
}


def render_ep12_lookdevs(specs=None):
    os.makedirs(QA_DIR, exist_ok=True)
    target_specs = specs or LOOKDEV_SPECS
    results = []
    cur_shot = None
    scene = None
    for fname, shot_id, frame in target_specs:
        if cur_shot != shot_id:
            scene = reset_scene(fps=24)
            configure_render_res(scene, mode="lookdev")
            BUILDERS[shot_id](scene)
            cur_shot = shot_id
        scene.frame_set(frame)
        bound_cam = None
        best_mf = -1
        for mk in scene.timeline_markers:
            if mk.camera is not None and mk.frame <= frame and mk.frame >= best_mf:
                best_mf = mk.frame
                bound_cam = mk.camera
        if bound_cam is not None:
            scene.camera = bound_cam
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
        bound_cam = None
        best_mf = -1
        for mk in scene.timeline_markers:
            if mk.camera is not None and mk.frame <= f and mk.frame >= best_mf:
                best_mf = mk.frame
                bound_cam = mk.camera
        if bound_cam is not None:
            scene.camera = bound_cam
        scene.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        rendered += 1
    return {"shot_id": shot_id, "f_start": f_start, "f_end": min(f_end, SHOT_FRAMES[shot_id]), "rendered": rendered}


def render_thumb_raw():
    os.makedirs(THUMB_DIR, exist_ok=True)
    scene = reset_scene(fps=24)
    configure_render_res(scene, mode="thumb")
    BUILDERS[1](scene)
    scene.frame_set(1)
    bound_cam = None
    best_mf = -1
    for mk in scene.timeline_markers:
        if mk.camera is not None and mk.frame <= 1 and mk.frame >= best_mf:
            best_mf = mk.frame
            bound_cam = mk.camera
    if bound_cam is not None:
        scene.camera = bound_cam
    out_path = os.path.join(THUMB_DIR, "thumb_raw_cycles.png")
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    return {"thumb_path": out_path}
