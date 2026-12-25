"""
Episode 13 v2 Scenes: "How an F1 Team Hid 140 Pounds of Lead" (1984 Tyrrell 012 Detroit GP Scandal)
Complete visual & mechanical overhaul:
- Uses verified Sketchfab 3D models stored in ep13_asset_kit.blend:
  Asset_TyrrellF1 (1983 MP4/1 reskinned 1984 Tyrrell 012 gloss-black + royal-blue nose),
  Asset_PressureVessel, Asset_GasCylinder, Asset_ToolChest, Asset_LabGlass,
  Asset_TireStack, Asset_JerseyBarrier
- Enforces automated per-frame 3D AABB collision guard in Shot 2 (min_gap >= 0.60m)
- Puts X-ray cutaway rubber bladder & lead pellets INSIDE the Tyrrell 012 sidepod bay
- Progressive 3-stage weighbridge LCD readout in Shot 4 (476 KG -> 508 KG -> 540 KG PASS)
- True per-frame ballistic gravity + floor restitution physics for Detroit spill pellets (Shot 5)
- Varied dynamic Deda staging: Frame 0 hero lead-pellet pose, Detroit pit-wall peek, FIA bay reaction
"""
from __future__ import annotations

import json
import math
import os
import random
import bpy
from mathutils import Euler, Matrix, Vector

EP_DIR = r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep13_tyrrell_lead_tank"
ASSET_DIR_EP13 = r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep13"
EP13_KIT_BLEND = os.path.join(ASSET_DIR_EP13, "ep13_asset_kit.blend")
EP12_KIT_BLEND = r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep12\ep12_asset_kit.blend"
DEDA_BLEND = r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\blender\deda_mascot.blend"
SCHED_JSON = os.path.join(EP_DIR, "audio", "shot_schedule.json")
CAPTIONS_JSON = os.path.join(EP_DIR, "audio", "captions.json")
QA_DIR = os.path.join(EP_DIR, "qa")
RENDERS_DIR = os.path.join(EP_DIR, "renders")
THUMB_DIR = os.path.join(EP_DIR, "thumbnail")

TEX_SCALE_476 = os.path.join(ASSET_DIR_EP13, "tex_scale_476.png")
TEX_SCALE_508 = os.path.join(ASSET_DIR_EP13, "tex_scale_508.png")
TEX_SCALE_540 = os.path.join(ASSET_DIR_EP13, "tex_scale_540.png")
TEX_WATER_LABEL = os.path.join(ASSET_DIR_EP13, "tex_water_label.png")
TEX_FUEL_LAB = os.path.join(ASSET_DIR_EP13, "tex_fuel_lab_screen.png")
TEX_STANDINGS = os.path.join(ASSET_DIR_EP13, "tex_standings_1984.png")
TEX_DQ_BAR = os.path.join(ASSET_DIR_EP13, "tex_disqualified_bar.png")


def _load_schedule_meta():
    if os.path.exists(SCHED_JSON):
        with open(SCHED_JSON, "r", encoding="utf-8") as f:
            doc = json.load(f)
        shots = {int(s["shot_id"]): s for s in doc["shots"]}
        sf = {sid: int(s["durationFrames"]) for sid, s in shots.items()}
        return (
            shots,
            sf,
            int(doc.get("cutOpenShot1LocalFrame", 124)),
            int(doc.get("scaleShot3LocalFrame", 52)),
            int(doc.get("blastShot4LocalFrame", 87)),
            int(doc.get("blewShot5LocalFrame", 52)),
            int(doc.get("erasedShot6LocalFrame", 173)),
        )
    fallback_sf = {1: 206, 2: 156, 3: 154, 4: 186, 5: 170, 6: 240}
    return {}, fallback_sf, 124, 52, 87, 52, 173


(
    SHOT_META,
    SHOT_FRAMES,
    CUTOPEN_LOCAL_F,
    SCALE_LOCAL_F,
    BLAST_LOCAL_F,
    BLEW_LOCAL_F,
    ERASED_LOCAL_F,
) = _load_schedule_meta()


def _load_shot_words(shot_id: int):
    if not os.path.exists(CAPTIONS_JSON) or shot_id not in SHOT_META:
        return []
    s = SHOT_META[shot_id]
    s_ms = float(s["startSec"]) * 1000.0
    e_ms = float(s["endSec"]) * 1000.0
    with open(CAPTIONS_JSON, "r", encoding="utf-8") as f:
        caps = json.load(f)
    out = []
    for c in caps:
        sm = float(c["startMs"])
        em = float(c["endMs"])
        if sm >= s_ms - 60.0 and sm < e_ms:
            f0 = max(1, int(round(((sm - s_ms) / 1000.0) * 24.0)) + 1)
            f1 = max(f0 + 1, int(round(((em - s_ms) / 1000.0) * 24.0)) + 1)
            out.append((f0, f1, c["text"].strip().lower()))
    return out


LOOKDEV_SPECS = [
    ("v2_ld_s1_f001.png", 1, 1),
    ("v2_ld_s1_cutopen.png", 1, min(SHOT_FRAMES[1], CUTOPEN_LOCAL_F + 18)),
    ("v2_ld_s2_f001.png", 2, 1),
    ("v2_ld_s2_f048.png", 2, min(SHOT_FRAMES[2], 48)),
    ("v2_ld_s2_f096.png", 2, min(SHOT_FRAMES[2], 96)),
    ("v2_ld_s2_f140.png", 2, min(SHOT_FRAMES[2], 140)),
    ("v2_ld_s3_scale.png", 3, 24),
    ("v2_ld_s3_rig.png", 3, max(25, SHOT_FRAMES[3] - 24)),
    ("v2_ld_s4_fill.png", 4, min(SHOT_FRAMES[4], BLAST_LOCAL_F + 28)),
    ("v2_ld_s4_pass.png", 4, max(1, SHOT_FRAMES[4] - 10)),
    ("v2_ld_s5_burst.png", 5, min(SHOT_FRAMES[5], BLEW_LOCAL_F + 10)),
    ("v2_ld_s5_bounce.png", 5, min(SHOT_FRAMES[5], BLEW_LOCAL_F + 32)),
    ("v2_ld_s5_deda_peek.png", 5, min(SHOT_FRAMES[5], BLEW_LOCAL_F + 64)),
    ("v2_ld_s6_lab.png", 6, 65),
    ("v2_ld_s6_erased.png", 6, min(SHOT_FRAMES[6], ERASED_LOCAL_F + 18)),
]


def srgb(hex_str: str):
    h = hex_str.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (lin(r), lin(g), lin(b), 1.0)


def reset_scene(fps: int = 24):
    # Safe clear preserving MCP addon & preferences (never call read_factory_settings)
    if bpy.data.filepath:
        cur_p = os.path.normcase(os.path.abspath(bpy.data.filepath))
        protected = {
            os.path.normcase(os.path.abspath(EP13_KIT_BLEND)),
            os.path.normcase(os.path.abspath(EP12_KIT_BLEND)),
            os.path.normcase(os.path.abspath(DEDA_BLEND)),
        }
        if cur_p in protected:
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(EP_DIR, "ep13_work_stage.blend"))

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

    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.14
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
    scene.cycles.transmission_bounces = 5
    scene.cycles.transparent_max_bounces = 5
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


def _append_from_blend(scene, blend_path: str, col_name: str):
    with bpy.data.libraries.load(blend_path, link=False) as (data_from, data_to):
        data_to.collections = [col_name]
    col = data_to.collections[0]
    col.hide_viewport = False
    col.hide_render = False
    scene.collection.children.link(col)
    roots = [o for o in col.objects if o.parent is None]
    all_objs = {o.name: o for o in col.objects}
    for o in col.objects:
        o.hide_viewport = False
        o.hide_render = False
    return col, roots, all_objs


def append_kit_collection(scene, col_name: str):
    return _append_from_blend(scene, EP12_KIT_BLEND, col_name)


def append_ep13_asset(scene, col_name: str):
    return _append_from_blend(scene, EP13_KIT_BLEND, col_name)


def append_kit_world(scene, world_name: str, rot_z_deg: float = 0.0, strength: float = 1.45):
    with bpy.data.libraries.load(EP12_KIT_BLEND, link=False) as (data_from, data_to):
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
    with bpy.data.libraries.load(EP12_KIT_BLEND, link=False) as (data_from, data_to):
        data_to.materials = [mat_name]
    return data_to.materials[0]


def set_obj_hidden(obj, hidden: bool, frame: int = None):
    if obj is None:
        return
    obj.hide_viewport = hidden
    obj.hide_render = hidden
    if frame is not None:
        obj.keyframe_insert("hide_viewport", frame=frame)
        obj.keyframe_insert("hide_render", frame=frame)
    for ch in getattr(obj, "children_recursive", []):
        ch.hide_viewport = hidden
        ch.hide_render = hidden
        if frame is not None:
            ch.keyframe_insert("hide_viewport", frame=frame)
            ch.keyframe_insert("hide_render", frame=frame)


def shade_smooth(obj):
    if obj and obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True


def wrap_roots_in_pivot(scene, name: str, roots):
    bpy.context.view_layer.update()
    piv = bpy.data.objects.new(name, None)
    scene.collection.objects.link(piv)
    for r in roots:
        mw = r.matrix_world.copy()
        r.parent = piv
        r.matrix_world = mw
    bpy.context.view_layer.update()
    return piv


def place_on_surface(root_obj, target_z: float = 0.0):
    bpy.context.view_layer.update()
    objs = [root_obj] + list(getattr(root_obj, "children_recursive", []))
    min_z = 1e9
    found = False
    for o in objs:
        if o.type != "MESH" or o.hide_render:
            continue
        mw = o.matrix_world
        verts = o.data.vertices
        if len(verts) <= 30000:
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
                            if "hide_" in fc.data_path:
                                continue
                            for kp in fc.keyframe_points:
                                kp.interpolation = "BEZIER"
                                kp.handle_left_type = "AUTO_CLAMPED"
                                kp.handle_right_type = "AUTO_CLAMPED"
            continue
        if fcurves:
            for fc in fcurves:
                if "hide_" in fc.data_path:
                    continue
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
        ld.spot_blend = 0.42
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


def make_ground_asphalt(scene, size=84.0, tile_scale=20.0):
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


def make_tube_curve(name, pts, radius, mat, segs_u=24):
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


def spawn_asset_instance(scene, name, col_name, loc=(0, 0, 0), rot_deg=(0, 0, 0), scale=1.0, ground_z=0.0):
    _, roots, all_objs = append_ep13_asset(scene, col_name)
    piv = wrap_roots_in_pivot(scene, name, roots)
    piv.location = Vector(loc)
    piv.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    piv.scale = (scale, scale, scale)
    if ground_z is not None:
        place_on_surface(piv, ground_z)
    return piv, all_objs


def spawn_tire_stack(scene, name, loc, count=3, scale=1.0, jitter_seed=1):
    rng = random.Random(jitter_seed)
    grp = bpy.data.objects.new(name, None)
    scene.collection.objects.link(grp)
    grp.location = Vector(loc)
    cur_z = 0.0
    for i in range(count):
        tire_piv, _ = spawn_asset_instance(
            scene,
            f"{name}_T{i}",
            "Asset_TireStack",
            loc=(loc[0] + rng.uniform(-0.02, 0.02), loc[1] + rng.uniform(-0.02, 0.02), cur_z),
            rot_deg=(0, 0, rng.uniform(-35, 35)),
            scale=scale,
            ground_z=cur_z,
        )
        mw = tire_piv.matrix_world.copy()
        tire_piv.parent = grp
        tire_piv.matrix_world = mw
        cur_z += 0.215 * scale
    return grp


def assert_no_car_overlap(scene, car_a, car_b, frames, min_gap=0.55):
    """Hard automated 3D bounding-box non-intersection guard across motion keyframes."""
    def world_xy_bounds(root_obj):
        min_x = 1e9; max_x = -1e9
        min_y = 1e9; max_y = -1e9
        for o in [root_obj] + list(getattr(root_obj, "children_recursive", [])):
            if o.type == "MESH" and not o.hide_render:
                mw = o.matrix_world
                for c in o.bound_box:
                    p = mw @ Vector(c)
                    min_x = min(min_x, p.x); max_x = max(max_x, p.x)
                    min_y = min(min_y, p.y); max_y = max(max_y, p.y)
        return min_x, max_x, min_y, max_y

    worst_gap = 1e9
    worst_f = None
    for f in frames:
        scene.frame_set(f)
        bpy.context.view_layer.update()
        ax0, ax1, ay0, ay1 = world_xy_bounds(car_a)
        bx0, bx1, by0, by1 = world_xy_bounds(car_b)
        gx = max(0.0, max(ax0 - bx1, bx0 - ax1))
        gy = max(0.0, max(ay0 - by1, by0 - ay1))
        gap = math.hypot(gx, gy)
        if gap < worst_gap:
            worst_gap = gap
            worst_f = f
        if gap < min_gap:
            raise RuntimeError(
                f"CAR COLLISION DETECTED at frame {f}: gap={gap:.3f}m < min_gap={min_gap:.3f}m "
                f"| A_X=[{ax0:.2f},{ax1:.2f}] B_X=[{bx0:.2f},{bx1:.2f}]"
            )
    print(f"[AABB_GUARD] OK: min_gap={worst_gap:.3f}m at frame {worst_f} (>= {min_gap:.3f}m)")
    return worst_gap


# ---------------------------------------------------------------------------
# DEDA CHARACTER v2 — PIXAR SHADING + TALKING MOUTH + VARIED ACTING
# ---------------------------------------------------------------------------
def _upgrade_deda_shaders(objs):
    m_skin = bpy.data.materials.get("Mat_Deda_Skin")
    if m_skin and m_skin.use_nodes:
        bsdf = m_skin.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = srgb("#FAD6B0")
            bsdf.inputs["Roughness"].default_value = 0.36
            if "Subsurface Weight" in bsdf.inputs:
                bsdf.inputs["Subsurface Weight"].default_value = 0.42
            if "Subsurface Radius" in bsdf.inputs:
                bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.36, 0.22)
            if "Subsurface Scale" in bsdf.inputs:
                bsdf.inputs["Subsurface Scale"].default_value = 0.04
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = 0.10

    m_suit = bpy.data.materials.get("Mat_Deda_Suit")
    if m_suit and m_suit.use_nodes:
        nt = m_suit.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = srgb("#1B5EE8")
            bsdf.inputs["Roughness"].default_value = 0.52
            if "Sheen Weight" in bsdf.inputs:
                bsdf.inputs["Sheen Weight"].default_value = 0.65
            if "Sheen Roughness" in bsdf.inputs:
                bsdf.inputs["Sheen Roughness"].default_value = 0.45
            tc = nt.nodes.new("ShaderNodeTexCoord")
            ns = nt.nodes.new("ShaderNodeTexNoise")
            ns.inputs["Scale"].default_value = 240.0
            ns.inputs["Detail"].default_value = 4.0
            bmp = nt.nodes.new("ShaderNodeBump")
            bmp.inputs["Strength"].default_value = 0.06
            bmp.inputs["Distance"].default_value = 0.002
            nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
            nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"])
            nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

    m_tie = bpy.data.materials.get("Mat_Deda_Tie")
    if m_tie and m_tie.use_nodes:
        bsdf = m_tie.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = srgb("#EA9E22")
            bsdf.inputs["Metallic"].default_value = 0.16
            bsdf.inputs["Roughness"].default_value = 0.30
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = 0.20

    m_gl = bpy.data.materials.get("Mat_Deda_Glasses")
    if m_gl and m_gl.use_nodes:
        bsdf = m_gl.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = srgb("#D88E22")
            bsdf.inputs["Metallic"].default_value = 0.72
            bsdf.inputs["Roughness"].default_value = 0.24

    m_lens = bpy.data.materials.get("Mat_Deda_Lens")
    if m_lens and m_lens.use_nodes:
        bsdf = m_lens.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = srgb("#EAF5FF")
            bsdf.inputs["Roughness"].default_value = 0.04
            if "Transmission Weight" in bsdf.inputs:
                bsdf.inputs["Transmission Weight"].default_value = 0.90
            if "IOR" in bsdf.inputs:
                bsdf.inputs["IOR"].default_value = 1.48
            if "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = 0.22

    m_ink = bpy.data.materials.get("Mat_InkOutline")
    if m_ink and m_ink.use_nodes:
        bsdf = m_ink.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = srgb("#16121A")
            bsdf.inputs["Roughness"].default_value = 0.85
    for ob in objs.values():
        if ob is None or not hasattr(ob, "modifiers"):
            continue
        for m in ob.modifiers:
            if m.type == "SOLIDIFY":
                m.thickness *= 0.42


def import_deda_v2(scene):
    with bpy.data.libraries.load(DEDA_BLEND, link=False) as (data_from, data_to):
        data_to.objects = [n for n in data_from.objects if n.startswith("Deda_")]
    objs = {}
    for ob in data_to.objects:
        if ob is not None:
            scene.collection.objects.link(ob)
            objs[ob.name] = ob

    _upgrade_deda_shaders(objs)

    head_ctrl = objs.get("Deda_Head_Ctrl")
    if head_ctrl is not None:
        m_in = bpy.data.materials.get("Mat_Deda_MouthIn") or make_pbr_mat("Deda_TalkIn", "#2A080D", roughness=0.45)
        m_teeth = bpy.data.materials.get("Mat_Deda_Teeth") or make_pbr_mat("Deda_TalkTeethMat", "#FFFDF8", roughness=0.22)
        m_rim = bpy.data.materials.get("Mat_Deda_InkFeatures") or make_pbr_mat("Deda_TalkRimMat", "#18141E", roughness=0.55)

        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1.0, location=(0, 0, 0))
        talk = bpy.context.active_object
        talk.name = "Deda_Mouth_Talk"
        shade_smooth(talk)
        talk.data.materials.append(m_in)
        talk.parent = head_ctrl
        talk.location = Vector((0.0, -0.405, -0.152))
        talk.scale = Vector((0.112, 0.046, 0.068))

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
        teeth = bpy.context.active_object
        teeth.name = "Deda_TalkTeeth"
        teeth.scale = Vector((1.22, 0.42, 0.34))
        bpy.ops.object.transform_apply(scale=True)
        b = teeth.modifiers.new("Bevel", "BEVEL")
        b.width = 0.06
        b.segments = 2
        teeth.data.materials.append(m_teeth)
        teeth.parent = talk
        teeth.location = Vector((0.0, -0.45, 0.42))

        bpy.ops.mesh.primitive_torus_add(major_segments=24, minor_segments=10, major_radius=1.02, minor_radius=0.14, location=(0, 0, 0), rotation=(math.radians(90), 0, 0))
        lip = bpy.context.active_object
        lip.name = "Deda_TalkLipRim"
        shade_smooth(lip)
        lip.data.materials.append(m_rim)
        lip.parent = talk
        lip.location = Vector((0.0, -0.35, 0.0))

        objs["Deda_Mouth_Talk"] = talk
        objs["Deda_TalkTeeth"] = teeth
        objs["Deda_TalkLipRim"] = lip
        set_obj_hidden(talk, True)

    return objs


def animate_deda_performance(
    deda,
    shot_id: int,
    frame_end: int,
    base_yaw_deg: float = 16.0,
    pose_keys=None,
    gaze_keys=None,
    brow_keys=None,
    reaction_frames=None,
    shock_window=None,
    widegrin_window=None,
    smile_first_frames: int = 3,
):
    d_root = deda.get("Deda_Root")
    torso = deda.get("Deda_Torso_Ctrl")
    head = deda.get("Deda_Head_Ctrl")
    sh_l = deda.get("Deda_Shoulder_L_Ctrl")
    sh_r = deda.get("Deda_Shoulder_R_Ctrl")
    hand_l = deda.get("Deda_Hand_L_Ctrl")
    hand_r = deda.get("Deda_Hand_R_Ctrl")
    br_l = deda.get("Deda_Brow_L_Ctrl")
    br_r = deda.get("Deda_Brow_R_Ctrl")

    set_obj_hidden(deda.get("Deda_Prop_Crowbar"), True, frame=1)
    set_obj_hidden(deda.get("Deda_Prop_Sparkle"), True, frame=1)
    if deda.get("Deda_Prop_Sparkle") is not None:
        set_obj_hidden(deda.get("Deda_Prop_Sparkle"), True, frame=frame_end)

    if torso is not None:
        base_tz = 0.56
        pop_frames = sorted(set(reaction_frames or []))
        f = 1
        cycle = 0
        while f <= frame_end:
            near_pop = any(abs(f - pf) <= 4 for pf in pop_frames)
            if not near_pop:
                bob = 0.011 if cycle % 2 == 0 else -0.008
                sc = (1.015, 1.015, 0.985) if cycle % 2 == 0 else (0.988, 0.988, 1.018)
                kf(torso, "location", f, (0.0, 0.0, base_tz + bob))
                kf(torso, "scale", f, sc)
            f += 18
            cycle += 1
        for pf in pop_frames:
            if pf > 4:
                kf(torso, "location", pf - 3, (0.0, 0.0, base_tz - 0.025))
                kf(torso, "scale", pf - 3, (1.06, 1.06, 0.92))
            kf(torso, "location", pf, (0.0, 0.0, base_tz + 0.036))
            kf(torso, "scale", pf, (0.95, 0.95, 1.08))
            if pf + 5 <= frame_end:
                kf(torso, "location", pf + 5, (0.0, 0.0, base_tz))
                kf(torso, "scale", pf + 5, (1.0, 1.0, 1.0))

    blink_parts = []
    for nm in ("Deda_Eye_L", "Deda_Eye_R", "Deda_Pupil_L", "Deda_Pupil_R", "Deda_Catch_L", "Deda_Catch_R"):
        o = deda.get(nm)
        if o is not None:
            blink_parts.append((o, tuple(o.scale)))

    blink_frames = [bf for bf in range(36, frame_end - 4, 62)]
    for o, rest_sc in blink_parts:
        kf(o, "scale", 1, rest_sc)
        for bf in blink_frames:
            kf(o, "scale", bf - 2, rest_sc)
            kf(o, "scale", bf, (rest_sc[0], rest_sc[1], rest_sc[2] * 0.06))
            kf(o, "scale", bf + 2, rest_sc)
        kf(o, "scale", frame_end, rest_sc)

    gaze_objs = []
    for nm in ("Deda_Pupil_L", "Deda_Pupil_R", "Deda_Catch_L", "Deda_Catch_R"):
        o = deda.get(nm)
        if o is not None:
            gaze_objs.append((o, tuple(o.location)))
    g_keys = gaze_keys or [(1, (0.0, 0.0)), (frame_end, (0.0, 0.0))]
    for o, rloc in gaze_objs:
        for gf, (dx, dz) in g_keys:
            if 1 <= gf <= frame_end:
                kf(o, "location", gf, (rloc[0] + dx, rloc[1], rloc[2] + dz))

    if br_l is not None and br_r is not None:
        bl_rest = (-0.16, -0.41, 0.17)
        br_rest = (0.16, -0.41, 0.215)
        b_keys = brow_keys or [(1, "SMIRK"), (frame_end, "SMIRK")]
        for bf, mood in b_keys:
            if not (1 <= bf <= frame_end):
                continue
            if mood == "SHOCK":
                kf(br_l, "location", bf, (bl_rest[0], bl_rest[1], bl_rest[2] + 0.070))
                kf(br_l, "rotation_euler", bf, (0.0, math.radians(-12), 0.0))
                kf(br_r, "location", bf, (br_rest[0], br_rest[1], br_rest[2] + 0.055))
                kf(br_r, "rotation_euler", bf, (0.0, math.radians(12), 0.0))
            elif mood == "CURIOUS":
                kf(br_l, "location", bf, (bl_rest[0], bl_rest[1], bl_rest[2] + 0.028))
                kf(br_l, "rotation_euler", bf, (0.0, math.radians(-8), 0.0))
                kf(br_r, "location", bf, (br_rest[0], br_rest[1], br_rest[2] + 0.045))
                kf(br_r, "rotation_euler", bf, (0.0, math.radians(6), 0.0))
            else:
                kf(br_l, "location", bf, (bl_rest[0], bl_rest[1], bl_rest[2] - 0.012))
                kf(br_l, "rotation_euler", bf, (0.0, math.radians(9), 0.0))
                kf(br_r, "location", bf, (br_rest[0], br_rest[1], br_rest[2] + 0.030))
                kf(br_r, "rotation_euler", bf, (0.0, math.radians(-6), 0.0))

    POSE_LIB = {
        "HOLD_PELLET_HERO": {
            "yaw_off": 4.0,
            "head": (2.0, -4.0, -10.0),
            "sh_l": (-22.0, 14.0, -10.0),
            "hl": (-14.0, 0.0, 8.0),
            "sh_r": (-76.0, -18.0, 26.0),
            "hr": (-28.0, 0.0, -18.0),
        },
        "POINT_PROP": {
            "yaw_off": 4.0,
            "head": (2.0, -4.0, -8.0),
            "sh_l": (-18.0, 12.0, -8.0),
            "hl": (-10.0, 0.0, 8.0),
            "sh_r": (-58.0, -14.0, 42.0),
            "hr": (-18.0, 0.0, -15.0),
        },
        "POINT_LEFT_PROP": {
            "yaw_off": -4.0,
            "head": (2.0, 4.0, 10.0),
            "sh_l": (-62.0, 16.0, -38.0),
            "hl": (-18.0, 0.0, 15.0),
            "sh_r": (-18.0, -12.0, 8.0),
            "hr": (-10.0, 0.0, -8.0),
        },
        "SHRUG_SMIRK": {
            "yaw_off": -2.0,
            "head": (-3.0, -6.0, 6.0),
            "sh_l": (-46.0, 14.0, -28.0),
            "hl": (-22.0, 0.0, 18.0),
            "sh_r": (-46.0, -14.0, 28.0),
            "hr": (-22.0, 0.0, -18.0),
        },
        "BOTH_HANDS_SHOCK": {
            "yaw_off": 4.0,
            "head": (-10.0, 3.0, -6.0),
            "sh_l": (-68.0, 18.0, -44.0),
            "hl": (-28.0, 0.0, 24.0),
            "sh_r": (-68.0, -18.0, 44.0),
            "hr": (-28.0, 0.0, -24.0),
        },
        "PIT_WALL_PEEK": {
            "yaw_off": 0.0,
            "head": (8.0, 2.0, -6.0),
            "sh_l": (-56.0, 22.0, -32.0),
            "hl": (-35.0, 0.0, 14.0),
            "sh_r": (-56.0, -22.0, 32.0),
            "hr": (-35.0, 0.0, -14.0),
        },
        "OBSERVE": {
            "yaw_off": 2.0,
            "head": (3.0, 2.0, -10.0),
            "sh_l": (-24.0, 10.0, -10.0),
            "hl": (-8.0, 0.0, 8.0),
            "sh_r": (-34.0, -12.0, 22.0),
            "hr": (-10.0, 0.0, -10.0),
        },
    }
    p_keys = pose_keys or [(1, "POINT_PROP"), (frame_end, "POINT_PROP")]
    for pf, pname in p_keys:
        if not (1 <= pf <= frame_end):
            continue
        ps = POSE_LIB.get(pname, POSE_LIB["OBSERVE"])
        if d_root is not None:
            kf(d_root, "rotation_euler", pf, (0.0, 0.0, math.radians(base_yaw_deg + ps["yaw_off"])))
        if head is not None:
            kf(head, "rotation_euler", pf, tuple(math.radians(v) for v in ps["head"]))
        if sh_l is not None:
            kf(sh_l, "rotation_euler", pf, tuple(math.radians(v) for v in ps["sh_l"]))
        if sh_r is not None:
            kf(sh_r, "rotation_euler", pf, tuple(math.radians(v) for v in ps["sh_r"]))
        if hand_l is not None:
            kf(hand_l, "rotation_euler", pf, tuple(math.radians(v) for v in ps["hl"]))
        if hand_r is not None:
            kf(hand_r, "rotation_euler", pf, tuple(math.radians(v) for v in ps["hr"]))

    m_talk = deda.get("Deda_Mouth_Talk")
    m_smile = deda.get("Deda_Mouth_Smile")
    m_shock = deda.get("Deda_Mouth_Shock")
    m_wide = deda.get("Deda_Mouth_WideGrin")
    shot_words = _load_shot_words(shot_id)

    def mouth_mode_at(f):
        if shot_id == 1 and f <= smile_first_frames:
            return "SMILE"
        if shock_window and shock_window[0] <= f <= shock_window[1]:
            return "SHOCK"
        if widegrin_window and widegrin_window[0] <= f <= widegrin_window[1]:
            return "WIDE"
        for wf0, wf1, _ in shot_words:
            if wf0 <= f <= wf1:
                return "TALK"
        return "SMILE"

    prev_mode = None
    for f in range(1, frame_end + 1):
        mode = mouth_mode_at(f)
        if mode != prev_mode:
            set_obj_hidden(m_talk, mode != "TALK", frame=f)
            set_obj_hidden(m_smile, mode != "SMILE", frame=f)
            set_obj_hidden(m_shock, mode != "SHOCK", frame=f)
            set_obj_hidden(m_wide, mode != "WIDE", frame=f)
            prev_mode = mode

    if m_talk is not None:
        kf(m_talk, "scale", 1, (0.112, 0.046, 0.024))
        for wf0, wf1, word_txt in shot_words:
            wmid = max(wf0 + 1, (wf0 + wf1) // 2)
            open_z = 0.080 if len(word_txt) <= 5 else 0.098
            kf(m_talk, "scale", wf0, (0.112, 0.046, 0.028))
            kf(m_talk, "scale", wmid, (0.114, 0.048, open_z))
            if wf1 > wmid + 1:
                kf(m_talk, "scale", wf1, (0.112, 0.046, 0.026))
        kf(m_talk, "scale", frame_end, (0.112, 0.046, 0.024))


# ---------------------------------------------------------------------------
# 1984 TYRRELL 012 (SKETCHFAB MP4/1 RESKIN) & CRIMSON TURBO RIVAL
# ---------------------------------------------------------------------------
def _make_tyrrell_body_mat(name: str):
    """Deep gloss-black 1984 Tyrrell 012 body with crisp royal-blue nose & white pinstripe."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    # On Asset_TyrrellF1 (rotated 180° in pivot), Generated Y near 0.0..0.27 is the FRONT wing/nosecone
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements.new(0.24)
    cr.elements[0].position = 0.21
    cr.elements[0].color = srgb("#124CE0")  # Tyrrell royal blue nosecone & front wing
    cr.elements[1].position = 0.24
    cr.elements[1].color = srgb("#F0F4FA")  # Crisp white pinstripe
    cr.elements[2].position = 0.28
    cr.elements[2].color = srgb("#0E1218")  # Deep gloss black Tyrrell 012 monocoque
    nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.16
    bsdf.inputs["Metallic"].default_value = 0.24
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.72
        bsdf.inputs["Coat Roughness"].default_value = 0.06
    return mat


def _make_mclaren_tyrrell_body_mat(name: str):
    """Variant for ep12_asset_kit Asset_McLarenF1 if used as fallback or Rival."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements.new(0.26)
    cr.elements[0].position = 0.22
    cr.elements[0].color = srgb("#124CE0")
    cr.elements[1].position = 0.26
    cr.elements[1].color = srgb("#F0F4FA")
    cr.elements[2].position = 0.30
    cr.elements[2].color = srgb("#0E1218")
    nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.16
    bsdf.inputs["Metallic"].default_value = 0.24
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.72
    return mat


def build_tyrrell_car(scene, prefix, loc=(0, 0, 0), rot_z_deg=0.0, scale=1.0, ground_z=0.0):
    """High-detail 1983-84 Sketchfab F1 chassis reskinned in 1984 Tyrrell 012 black/royal-blue."""
    _, roots, all_objs = append_ep13_asset(scene, "Asset_TyrrellF1")
    piv = wrap_roots_in_pivot(scene, prefix + "_Tyrrell", roots)

    m_body = _make_tyrrell_body_mat(prefix + "_TyrrellBodyMat")
    m_blue_trim = make_pbr_mat(prefix + "_BlueTrim", "#124CE0", roughness=0.18, metallic=0.22, coat=0.65)
    for ob in all_objs.values():
        if ob.type == "MESH":
            mats_lower = [m.name.lower() if m else "" for m in ob.data.materials]
            if any("car_chassis" in ml for ml in mats_lower):
                ob.data = ob.data.copy()
                ob.data.materials.clear()
                ob.data.materials.append(m_body)
            elif any("branco" in ml for ml in mats_lower):
                ob.data = ob.data.copy()
                ob.data.materials.clear()
                ob.data.materials.append(m_blue_trim)

    piv.location = Vector(loc)
    piv.rotation_euler = Euler((0, 0, math.radians(rot_z_deg)), "XYZ")
    piv.scale = (scale, scale, scale)
    if ground_z is not None:
        place_on_surface(piv, ground_z)
    return piv, all_objs


def build_rival_turbo_car(scene, prefix, loc=(0, 0, 0), rot_z_deg=0.0, scale=1.0, ground_z=0.0):
    """Distinct Crimson Turbo Rival using ep12 Asset_McLarenF1 geometry + vibrant Ferrari-red body."""
    _, roots, all_objs = append_kit_collection(scene, "Asset_McLarenF1")
    piv = wrap_roots_in_pivot(scene, prefix + "_Rival", roots)
    m_red = make_pbr_mat(prefix + "_RivalRedMat", "#C41814", roughness=0.16, metallic=0.18, coat=0.70)
    for ob in all_objs.values():
        if ob.type == "MESH" and any(m and "body_mat" in m.name for m in ob.data.materials):
            ob.data = ob.data.copy()
            ob.data.materials.clear()
            ob.data.materials.append(m_red)
    piv.location = Vector(loc)
    piv.rotation_euler = Euler((0, 0, math.radians(rot_z_deg)), "XYZ")
    piv.scale = (scale, scale, scale)
    if ground_z is not None:
        place_on_surface(piv, ground_z)
    return piv, all_objs


def animate_tyrrell_wheels(scene, prefix, car_piv, all_objs, roll_keys):
    bpy.context.view_layer.update()
    piv_inv = car_piv.matrix_world.inverted()

    front_names = ("Object_46_Front", "Object_43_Front", "Object_41_Front", "Object_48", "Object_49", "Object_50", "Object_51")
    rear_names = ("Object_46_Rear", "Object_43_Rear", "Object_41_Rear", "Object_42", "Object_44", "Object_45")

    axles = []
    for tag, names in (("Front", front_names), ("Rear", rear_names)):
        grp_objs = [all_objs[n] for n in names if n in all_objs]
        if not grp_objs:
            continue
        ys = []
        zs = []
        for ob in grp_objs:
            for c in ob.bound_box:
                p = piv_inv @ (ob.matrix_world @ Vector(c))
                ys.append(p.y)
                zs.append(p.z)
        cy = 0.5 * (min(ys) + max(ys))
        cz = 0.5 * (min(zs) + max(zs))
        ax = bpy.data.objects.new(f"{prefix}_{tag}Axle", None)
        scene.collection.objects.link(ax)
        ax.parent = car_piv
        ax.location = Vector((0.0, cy, cz))
        bpy.context.view_layer.update()
        for ob in grp_objs:
            mw = ob.matrix_world.copy()
            ob.parent = ax
            ob.matrix_world = mw
        axles.append(ax)

    for ax in axles:
        for f, deg in roll_keys:
            # Tire forward (+Y) rolling spins around local -X (since nose points +Y)
            ax.rotation_euler = Euler((math.radians(-deg), 0.0, 0.0), "XYZ")
            ax.keyframe_insert("rotation_euler", frame=f)
    return axles


def animate_rival_wheels(scene, prefix, car_piv, all_objs, roll_keys):
    bpy.context.view_layer.update()
    piv_inv = car_piv.matrix_world.inverted()
    wheel_pivots = []
    for ob in all_objs.values():
        if ob.type == "MESH" and (ob.name.startswith("Object_10") or ob.name.startswith("Object_27")):
            pts = [piv_inv @ (ob.matrix_world @ Vector(c)) for c in ob.bound_box]
            cy = 0.5 * (min(p.y for p in pts) + max(p.y for p in pts))
            cz = 0.5 * (min(p.z for p in pts) + max(p.z for p in pts))
            ax = bpy.data.objects.new(f"{prefix}_{ob.name}_Axle", None)
            scene.collection.objects.link(ax)
            ax.parent = car_piv
            ax.location = Vector((0.0, cy, cz))
            bpy.context.view_layer.update()
            mw = ob.matrix_world.copy()
            ob.parent = ax
            ob.matrix_world = mw
            wheel_pivots.append(ax)
    for ax in wheel_pivots:
        for f, deg in roll_keys:
            ax.rotation_euler = Euler((math.radians(deg), 0.0, 0.0), "XYZ")
            ax.keyframe_insert("rotation_euler", frame=f)
    return wheel_pivots


# ---------------------------------------------------------------------------
# HERO CUTAWAY & PROPS (INSIDE-CHASSIS BLADDER, WEIGHBRIDGE, PRESSURE RIG)
# ---------------------------------------------------------------------------
def build_scale_display(scene, prefix, loc, rot_z_deg=0.0, scale=1.0, stages=None, surface_z=0.0):
    """
    Standalone FIA Weighbridge Display Console + Floor Pad.
    `stages` = list of (frame, img_path) supporting multi-step weight climb (e.g. 476 -> 508 -> 540 KG).
    """
    rig = bpy.data.objects.new(prefix + "_ScaleRig", None)
    scene.collection.objects.link(rig)
    rig.location = Vector(loc)
    rig.rotation_euler = Euler((0, 0, math.radians(rot_z_deg)), "XYZ")
    rig.scale = (scale, scale, scale)

    m_steel = make_pbr_mat(prefix + "_Steel", "#1D2430", roughness=0.28, metallic=0.86)
    m_alu = make_pbr_mat(prefix + "_Alu", "#B8C4D4", roughness=0.22, metallic=0.92)
    m_yellow = make_pbr_mat(prefix + "_Caution", "#E8B418", roughness=0.35, metallic=0.20)

    base = make_box(prefix + "_PadBase", (0, 0, 0.045), (0.86, 0.62, 0.09), m_steel, bevel=0.010)
    base.parent = rig
    top = make_box(prefix + "_PadPlate", (0, 0, 0.10), (0.78, 0.54, 0.024), m_alu, bevel=0.005)
    top.parent = rig
    post = make_cyl(prefix + "_PedestalPost", (0, -0.25, 0.25), 0.032, 0.42, m_steel, segs=24)
    post.parent = rig
    trim = make_box(prefix + "_FrontTrim", (0, -0.315, 0.045), (0.84, 0.02, 0.05), m_yellow, bevel=0.003)
    trim.parent = rig

    housing = make_box(prefix + "_LCDHousing", (0.0, -0.31, 0.46), (0.64, 0.06, 0.275), m_steel, rot_deg=(-22, 0, 0), bevel=0.009)
    housing.parent = rig

    stage_list = stages or [(1, TEX_SCALE_540)]
    planes = []
    for idx, (sf, img_path) in enumerate(stage_list):
        m_scr = make_image_mat(f"{prefix}_ScrMat_{idx}", img_path, roughness=0.16, emission_strength=1.35)
        pl = make_uv_plane(f"{prefix}_LCD_{idx}", (0.0, -0.345 - idx * 0.0004, 0.474), (0.59, 0.242), m_scr, rot_deg=(68, 0, 0))
        pl.parent = rig
        planes.append((sf, pl))

    if len(planes) > 1:
        for i, (sf, pl) in enumerate(planes):
            next_sf = planes[i + 1][0] if i + 1 < len(planes) else None
            set_obj_hidden(pl, i != 0, frame=1)
            if sf > 1:
                set_obj_hidden(pl, False, frame=sf)
            if next_sf is not None:
                set_obj_hidden(pl, True, frame=next_sf)

    if surface_z is not None:
        place_on_surface(rig, surface_z)
    return rig, planes


def build_chassis_cutaway_bladder(
    scene,
    prefix,
    parent_car,
    local_loc=(-0.60, -0.22, 0.34),
    local_rot_deg=(0, 0, 0),
    scale=1.0,
    n_pellets=95,
    pellet_anim=None,
    bulge_keys=None,
    slice_open_frame=None,
    water_fill_keys=None,
    frame_end=200,
):
    """
    Integrated X-ray cutaway bay INSIDE the Tyrrell 012 sidepod!
    Machined aluminum inspection window bezel + bulging translucent neoprene bladder +
    100+ gleaming metallic lead pellets + animated water core + interior micro light.
    """
    bay = bpy.data.objects.new(prefix + "_SidepodCutaway", None)
    scene.collection.objects.link(bay)
    bay.parent = parent_car
    bay.location = Vector(local_loc)
    bay.rotation_euler = Euler([math.radians(a) for a in local_rot_deg], "XYZ")
    bay.scale = (scale, scale, scale)

    m_frame = make_pbr_mat(prefix + "_BayFrame", "#1F2632", roughness=0.24, metallic=0.88)
    m_alu = make_pbr_mat(prefix + "_BayAlu", "#BAC6D6", roughness=0.18, metallic=0.92)
    m_brass = make_pbr_mat(prefix + "_BayBrass", "#DEA62A", roughness=0.20, metallic=0.90)
    m_rubber = make_pbr_mat(prefix + "_BladderRubber", "#18202B", roughness=0.42, transmission=0.45, alpha=0.38, ior=1.36)
    m_water = make_pbr_mat(prefix + "_WaterCoreMat", "#28DCFF", roughness=0.03, transmission=0.72, emission_hex="#18C6FF", emission_strength=0.22, alpha=0.20)
    m_glass = make_pbr_mat(prefix + "_GlassPane", "#F0FAFF", roughness=0.01, transmission=0.94, alpha=0.12, ior=1.06)
    m_lead = make_pbr_mat(prefix + "_LeadShotMat", "#8492A8", roughness=0.15, metallic=0.96, coat=0.42)
    m_lbl = make_image_mat(prefix + "_LblMat", TEX_WATER_LABEL, roughness=0.24, emission_strength=0.18)

    # Outer carbon-steel cutaway cradle recessed cleanly on the sidepod flank
    back_plate = make_box(prefix + "_BackPlate", (0.04, 0.0, 0.0), (0.04, 0.66, 0.38), m_frame, bevel=0.008)
    back_plate.parent = bay
    bot_tray = make_box(prefix + "_Tray", (-0.06, 0.0, -0.18), (0.24, 0.68, 0.035), m_alu, bevel=0.006)
    bot_tray.parent = bay
    top_bar = make_box(prefix + "_TopRim", (-0.06, 0.0, 0.18), (0.24, 0.68, 0.035), m_alu, bevel=0.006)
    top_bar.parent = bay
    for sy in (-0.32, 0.32):
        post = make_box(f"{prefix}_Post_{sy:+.2f}", (-0.06, sy, 0.0), (0.24, 0.04, 0.34), m_frame, bevel=0.006)
        post.parent = bay

    # Brass inflow filler neck at top of bay + clear inspection front glass window
    inlet = make_cyl(prefix + "_InletPort", (-0.06, 0.16, 0.22), 0.042, 0.07, m_brass, segs=24)
    inlet.parent = bay

    pane = make_box(prefix + "_FrontGlass", (-0.17, 0.0, 0.0), (0.012, 0.60, 0.32), m_glass, bevel=0.002)
    pane.parent = bay

    lbl_plaque = make_uv_plane(prefix + "_WaterLbl", (-0.182, 0.0, 0.135), (0.34, 0.105), m_lbl, rot_deg=(90, 0, -90))
    lbl_plaque.parent = bay

    # Translucent rubber bladder + inner cyan water sack (physically bulges as lead fills!)
    bladder_piv = bpy.data.objects.new(prefix + "_BladderPiv", None)
    scene.collection.objects.link(bladder_piv)
    bladder_piv.parent = bay
    bladder_piv.location = Vector((-0.05, 0.0, -0.02))

    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=16, radius=1.0, location=(0, 0, 0))
    bladder = bpy.context.active_object
    bladder.name = prefix + "_RubberBladder"
    shade_smooth(bladder)
    bladder.scale = (0.11, 0.26, 0.145)
    bpy.ops.object.transform_apply(scale=True)
    bladder.data.materials.append(m_rubber)
    bladder.parent = bladder_piv

    water_core = make_cyl(prefix + "_BladderWater", (0.0, 0.0, -0.01), 0.105, 0.44, m_water, rot_deg=(90, 0, 0), segs=28)
    water_core.parent = bladder_piv
    water_core.scale = (0.88, 0.88, 1.0)

    if bulge_keys:
        for f, sc in bulge_keys:
            kf(bladder_piv, "scale", f, sc)
    if water_fill_keys:
        for f, sc in water_fill_keys:
            kf(water_core, "scale", f, sc)

    # Interior cyan-white illumination so the lead pellets shimmer inside the F1 body!
    bay_lt_data = bpy.data.lights.new(prefix + "_BayLight", type="POINT")
    bay_lt_data.energy = 16.0
    bay_lt_data.color = srgb("#EAF8FF")[:3]
    bay_lt_data.shadow_soft_size = 0.18
    bay_lt = bpy.data.objects.new(prefix + "_BayLight", bay_lt_data)
    scene.collection.objects.link(bay_lt)
    bay_lt.parent = bay
    bay_lt.location = Vector((-0.26, 0.0, 0.12))

    # Instanced gleaming metallic lead shot pellets
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.021, location=(0, 0, 0))
    proto = bpy.context.active_object
    proto.name = prefix + "_PelletProto"
    shade_smooth(proto)
    proto.data.materials.append(m_lead)
    pellet_mesh = proto.data
    bpy.data.objects.remove(proto, do_unlink=True)

    rng = random.Random(1984 + len(prefix))
    pellets = []
    for i in range(n_pellets):
        py = rng.uniform(-0.21, 0.21)
        px = rng.uniform(-0.075, 0.055)
        layer = i // 18
        pz_rest = -0.13 + layer * 0.030 + rng.uniform(-0.006, 0.008)
        ob = bpy.data.objects.new(f"{prefix}_Pellet_{i:03d}", pellet_mesh)
        scene.collection.objects.link(ob)
        ob.parent = bladder_piv
        ob.location = Vector((px, py, pz_rest))
        pellets.append((ob, (px, py, pz_rest)))

    if pellet_anim is not None:
        f_start, f_land = pellet_anim
        span = max(8, f_land - f_start)
        for idx, (ob, (px, py, pz_rest)) in enumerate(pellets):
            fs = max(1, int(round(f_start + (idx / max(1, n_pellets)) * span * 0.72)))
            fl = min(frame_end - 2, fs + 12 + int(rng.uniform(0, 6)))
            set_obj_hidden(ob, True, frame=1)
            set_obj_hidden(ob, False, frame=fs)
            # Drop smoothly down from inlet port
            kf(ob, "location", fs, (-0.01, 0.14, 0.20))
            kf(ob, "location", fs + 5, (px * 0.6, py * 0.7 + 0.05, 0.05))
            kf(ob, "location", fl, (px, py, pz_rest))
            kf(ob, "location", frame_end, (px, py, pz_rest))

    if slice_open_frame is not None:
        # On Beat 2 ("cut open their water tank"): front glass hides & outer pellets tumble forward into tray!
        set_obj_hidden(pane, False, frame=1)
        set_obj_hidden(pane, True, frame=slice_open_frame)
        set_obj_hidden(lbl_plaque, False, frame=1)
        set_obj_hidden(lbl_plaque, True, frame=slice_open_frame)
        for idx, (ob, (px, py, pz_rest)) in enumerate(pellets):
            kf(ob, "location", slice_open_frame - 2, (px, py, pz_rest))
            if idx % 3 == 0:
                spill_x = px - rng.uniform(0.06, 0.12)
                spill_z = -0.15 + rng.uniform(0.0, 0.025)
                kf(ob, "location", slice_open_frame + 10, (spill_x, py * 1.1, spill_z))
                kf(ob, "location", frame_end, (spill_x, py * 1.1, spill_z))
            else:
                kf(ob, "location", frame_end, (px, py, pz_rest))

    return bay, bladder_piv, pellets


# ---------------------------------------------------------------------------
# SHOT 1 — HOOK DETROIT PARADOX (FRAME 0 = 1:1 THUMBNAIL + BEAT 2 CUT-OPEN)
# ---------------------------------------------------------------------------
def build_shot_1(scene):
    # Pure crisp sky across upper y=11%..24% headline zone
    append_kit_world(scene, "World_TrackCurve", rot_z_deg=38.0, strength=1.40)
    add_light("S1_Sun", "SUN", (6, -6, 12), (48, 8, -32), 2.5, "#FFF4DD")
    add_light("S1_Key", "AREA", (-2.6, -4.4, 2.8), (58, 0, -28), 320.0, "#FFF9EE", size=3.4)
    add_light("S1_Rim", "AREA", (2.8, 3.6, 2.6), (118, 0, 148), 220.0, "#D8ECFF", size=3.0)

    make_ground_asphalt(scene, size=76.0, tile_scale=18.0)

    # Detroit Street Circuit Concrete Barriers & Tire Stacks cleanly framing mid-background (below sky horizon)
    for bi, by in enumerate((-3.2, 0.0, 3.2, 6.4, 9.6)):
        spawn_asset_instance(scene, f"S1_BarL_{bi}", "Asset_JerseyBarrier", loc=(-3.4, by + 2.2, 0.0), rot_deg=(0, 0, 76), scale=0.88, ground_z=0.0)
    spawn_tire_stack(scene, "S1_Tires", (-2.55, 2.85, 0.0), count=3, scale=0.85, jitter_seed=11)

    # Hero 1984 Tyrrell 012 staged 3/4 angled right-of-center exposing its cutaway sidepod directly to camera!
    tyrrell, _ = build_tyrrell_car(scene, "S1", loc=(0.44, 1.55, 0.0), rot_z_deg=56.0, scale=0.90, ground_z=0.0)

    bay, bladder_piv, _ = build_chassis_cutaway_bladder(
        scene,
        "S1",
        tyrrell,
        local_loc=(-0.62, -0.18, 0.36),
        local_rot_deg=(0, 0, 0),
        scale=1.18,
        n_pellets=105,
        bulge_keys=[(1, (1.0, 1.0, 1.0)), (CUTOPEN_LOCAL_F - 4, (1.0, 1.0, 1.0)), (CUTOPEN_LOCAL_F + 14, (1.10, 1.06, 1.08)), (SHOT_FRAMES[1], (1.10, 1.06, 1.08))],
        slice_open_frame=max(40, CUTOPEN_LOCAL_F - 4),
        frame_end=SHOT_FRAMES[1],
    )

    # Grounded FIA 540 KG PASS Weighbridge foreground right-center beside the Tyrrell's nose/flank
    build_scale_display(
        scene,
        "S1",
        loc=(0.40, 0.08, 0.0),
        rot_z_deg=-22.0,
        scale=0.86,
        stages=[(1, TEX_SCALE_540)],
        surface_z=0.0,
    )

    # Hero Deda v2 foreground-left holding a gleaming oversized lead ball above the cutaway!
    deda = import_deda_v2(scene)
    d_root = deda["Deda_Root"]
    d_root.location = Vector((-0.52, -0.18, 0.0))
    d_root.scale = (0.56, 0.56, 0.56)
    place_on_surface(d_root, 0.0)

    m_hero_lead = make_pbr_mat("S1_HeroLeadPellet", "#8E9CB4", roughness=0.14, metallic=0.96, coat=0.45)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.072, location=(0, 0, 0))
    hero_pellet = bpy.context.active_object
    hero_pellet.name = "S1_DedaHeroPellet"
    shade_smooth(hero_pellet)
    hero_pellet.data.materials.append(m_hero_lead)
    hand_r = deda.get("Deda_Hand_R_Ctrl")
    if hand_r is not None:
        hero_pellet.parent = hand_r
        hero_pellet.location = Vector((-0.02, -0.18, 0.02))

    animate_deda_performance(
        deda,
        shot_id=1,
        frame_end=SHOT_FRAMES[1],
        base_yaw_deg=18.0,
        pose_keys=[
            (1, "HOLD_PELLET_HERO"),
            (55, "POINT_PROP"),
            (CUTOPEN_LOCAL_F, "BOTH_HANDS_SHOCK"),
            (SHOT_FRAMES[1], "BOTH_HANDS_SHOCK"),
        ],
        gaze_keys=[
            (1, (0.016, 0.0)),
            (48, (0.032, -0.008)),
            (CUTOPEN_LOCAL_F, (0.032, -0.010)),
            (CUTOPEN_LOCAL_F + 20, (0.0, 0.0)),
        ],
        brow_keys=[
            (1, "SMIRK"),
            (48, "CURIOUS"),
            (CUTOPEN_LOCAL_F, "SHOCK"),
        ],
        reaction_frames=[CUTOPEN_LOCAL_F],
        shock_window=(CUTOPEN_LOCAL_F, SHOT_FRAMES[1]),
        smile_first_frames=3,
    )

    cut_b2 = max(48, CUTOPEN_LOCAL_F - 8)
    # Beat 1: Crisp 1:1 Thumbnail / Frame 0 with clear sky horizon above y=24% (y>=460)
    animate_camera_curve(
        scene, "Cam_S1_B1",
        [
            (1, (-0.02, -3.95, 1.02), (0.00, 0.72, 0.76), 30.0, 4.0),
            (cut_b2 - 1, (-0.06, -3.55, 0.96), (0.08, 0.86, 0.68), 33.0, 3.6),
        ],
        bind_frame=1,
    )

    # Beat 2: Tight macro cutaway push straight onto the sliced-open sidepod bladder spilling lead shot!
    bpy.context.view_layer.update()
    bay_w = bay.matrix_world.translation.copy()
    animate_camera_curve(
        scene, "Cam_S1_B2",
        [
            (cut_b2, (bay_w.x - 1.35, bay_w.y - 1.15, bay_w.z + 0.34), (bay_w.x, bay_w.y, bay_w.z - 0.02), 38.0, 2.8),
            (SHOT_FRAMES[1], (bay_w.x - 1.02, bay_w.y - 0.85, bay_w.z + 0.24), (bay_w.x, bay_w.y + 0.02, bay_w.z - 0.04), 44.0, 2.5),
        ],
        bind_frame=cut_b2,
    )
    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 2 — UNDERWEIGHT V8 VS TURBOS (ZERO DEDA, WIDE 3.55m LANES, AABB GUARD)
# ---------------------------------------------------------------------------
def build_shot_2(scene):
    append_kit_world(scene, "World_TrackStraight", rot_z_deg=25.0, strength=1.45)
    add_light("S2_Sun", "SUN", (-6, -4, 14), (44, -12, 22), 2.7, "#FFF3DC")
    add_light("S2_Fill", "AREA", (0.0, -5.0, 6.0), (22, 0, 0), 260.0, "#DDEEFF", size=8.0)

    make_ground_asphalt(scene, size=96.0, tile_scale=24.0)

    # Wide 10.6m sunlit Detroit street circuit with tiled Sketchfab Jersey Barriers & Painted Curbs
    m_line = make_pbr_mat("S2_WhiteLine", "#EAEEF5", roughness=0.52)
    make_box("S2_EdgeL", (-4.15, 2.0, 0.004), (0.14, 48.0, 0.008), m_line, bevel=0.0)
    make_box("S2_EdgeR", (4.15, 2.0, 0.004), (0.14, 48.0, 0.008), m_line, bevel=0.0)
    for dy in range(-18, 28, 4):
        make_box(f"S2_Dash_{dy}", (0.0, float(dy), 0.004), (0.10, 1.8, 0.008), m_line, bevel=0.0)

    make_racing_curb(scene, "S2_CurbL", [(-4.48, -18.0, 0.0), (-4.48, 26.0, 0.0)], width=0.55, sub_steps=18)
    make_racing_curb(scene, "S2_CurbR", [(4.48, -18.0, 0.0), (4.48, 26.0, 0.0)], width=0.55, sub_steps=18)

    for idx, y_pos in enumerate((-12.96, -9.72, -6.48, -3.24, 0.0, 3.24, 6.48, 9.72, 12.96, 16.20, 19.44)):
        spawn_asset_instance(scene, f"S2_BarL_{idx}", "Asset_JerseyBarrier", loc=(-5.15, y_pos, 0.0), rot_deg=(0, 0, 90), scale=1.0, ground_z=0.0)
        spawn_asset_instance(scene, f"S2_BarR_{idx}", "Asset_JerseyBarrier", loc=(5.15, y_pos, 0.0), rot_deg=(0, 0, -90), scale=1.0, ground_z=0.0)

    spawn_tire_stack(scene, "S2_TiresL", (-4.55, 7.5, 0.0), count=3, scale=0.95, jitter_seed=21)
    spawn_tire_stack(scene, "S2_TiresR", (4.55, 11.2, 0.0), count=3, scale=0.95, jitter_seed=22)

    dur = SHOT_FRAMES[2]

    # Left Lane (x = -1.85m): Heavy Red Turbo Rival driving +Y (-1.2 -> +5.2m)
    rival, rival_objs = build_rival_turbo_car(scene, "S2", loc=(-1.85, -1.20, 0.0), rot_z_deg=0.0, scale=0.90, ground_z=0.0)
    rz0 = rival.location.z
    kf(rival, "location", 1, (-1.85, -1.20, rz0))
    kf(rival, "location", dur, (-1.85, 5.40, rz0))
    animate_rival_wheels(scene, "S2_Rival", rival, rival_objs, [(1, 0.0), (dur, 1260.0)])

    # Subtle glowing twin turbo exhaust flares behind rival rear wing
    m_exh = make_pbr_mat("S2_TurboGlow", "#FF4A08", emission_hex="#FF5A08", emission_strength=10.0)
    for ex_x in (-0.18, 0.18):
        fl = make_cyl(f"S2_RivalFlame_{ex_x:+.2f}", (ex_x, -2.02, 0.34), 0.038, 0.36, m_exh, rot_deg=(90, 0, 0), segs=16)
        fl.parent = rival

    # Right Lane (x = +1.70m -> 3.55m center-to-center -> >= 1.50m clear gap between tires!):
    # Featherweight 1984 Tyrrell 012 rockets past from behind (-7.2 -> +8.8m)
    tyrrell, tyr_objs = build_tyrrell_car(scene, "S2", loc=(1.70, -7.20, 0.0), rot_z_deg=0.0, scale=0.90, ground_z=0.0)
    tz0 = tyrrell.location.z
    kf(tyrrell, "location", 1, (1.70, -7.20, tz0))
    kf(tyrrell, "location", dur, (1.70, 8.80, tz0))
    # Subtle rear acceleration squat (+1.0° pitch)
    kf(tyrrell, "rotation_euler", 1, (math.radians(1.0), 0.0, 0.0))
    kf(tyrrell, "rotation_euler", dur, (math.radians(0.6), 0.0, 0.0))
    animate_tyrrell_wheels(scene, "S2_Tyrrell", tyrrell, tyr_objs, [(1, 0.0), (dur, 2650.0)])

    # MANDATORY automated per-frame 3D bounding-box non-collision guard!
    assert_no_car_overlap(scene, tyrrell, rival, range(1, dur + 1, 4), min_gap=0.60)

    # Dynamic tracking crane camera sweeping alongside both cars so gap & speed read cleanly!
    animate_camera_curve(
        scene, "Cam_S2",
        [
            (1, (0.35, -9.80, 1.38), (-0.10, -2.50, 0.45), 30.0, 4.5),
            (dur // 2, (-0.10, -4.50, 1.48), (-0.05, 1.80, 0.46), 34.0, 4.2),
            (dur, (0.15, 0.80, 1.44), (0.05, 6.20, 0.48), 36.0, 4.0),
        ],
    )
    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 3 — PIT-STOP LOOPHOLE (SKETCHFAB PRESSURE VESSEL + 476 KG FAIL SCALE)
# ---------------------------------------------------------------------------
def build_shot_3(scene):
    append_kit_world(scene, "World_TrackCurve", rot_z_deg=22.0, strength=1.42)
    add_light("S3_Sun", "SUN", (6, -5, 11), (52, 10, -28), 2.5, "#FFF4DD")
    add_light("S3_Key", "AREA", (-2.2, -3.8, 3.2), (56, 0, -22), 380.0, "#F8FBFF", size=4.0)
    add_light("S3_SkyFill", "AREA", (0.0, -2.0, 5.0), (15, 0, 0), 340.0, "#E4F1FF", size=6.0)
    add_light("S3_Rim", "AREA", (2.8, 3.2, 2.5), (120, 0, 150), 220.0, "#D8ECFF", size=2.8)

    make_ground_asphalt(scene, size=72.0, tile_scale=18.0)

    # Pit-lane background: horizontal concrete pit wall, stacked tires, red mechanic tool chest
    for bi, bx in enumerate((-3.24, 0.0, 3.24)):
        spawn_asset_instance(scene, f"S3_PitWall_{bi}", "Asset_JerseyBarrier", loc=(bx, 3.15, 0.0), rot_deg=(0, 0, 0), scale=0.90, ground_z=0.0)
    spawn_tire_stack(scene, "S3_Tires", (-2.05, 2.35, 0.0), count=4, scale=0.85, jitter_seed=31)
    spawn_asset_instance(scene, "S3_ToolChest", "Asset_ToolChest", loc=(2.05, 2.25, 0.0), rot_deg=(0, 0, -24), scale=0.95, ground_z=0.0)

    # Tyrrell 012 staged clearly right-back so it never crowds foreground scale or pressure vessel
    tyrrell, _ = build_tyrrell_car(scene, "S3", loc=(1.05, 0.95, 0.0), rot_z_deg=56.0, scale=0.86, ground_z=0.0)

    dur = SHOT_FRAMES[3]
    # Weighbridge displaying 476 KG FAIL foreground right
    build_scale_display(
        scene,
        "S3",
        loc=(0.56, -0.82, 0.0),
        rot_z_deg=-14.0,
        scale=0.80,
        stages=[(1, TEX_SCALE_476)],
        surface_z=0.0,
    )

    # Real Sketchfab Pressurized Water-Dump Rig foreground left (PressureVessel + GasCylinder + Brass Manifold + Translucent Hose)
    spawn_asset_instance(scene, "S3_PressureVessel", "Asset_PressureVessel", loc=(-0.74, -0.35, 0.0), rot_deg=(0, 0, 22), scale=0.92, ground_z=0.0)
    _, cyl_objs = spawn_asset_instance(scene, "S3_NitrogenCyl", "Asset_GasCylinder", loc=(-1.36, 0.05, 0.0), rot_deg=(0, 0, 155), scale=0.92, ground_z=0.0)
    m_cyl_steel = make_pbr_mat("S3_CylSteel", "#18202C", roughness=0.26, metallic=0.80, coat=0.25)
    for ob in cyl_objs.values():
        if ob.type == "MESH" and not any(m and any(k in m.name.lower() for k in ("gold", "brass", "copper")) for m in ob.data.materials):
            ob.data = ob.data.copy()
            ob.data.materials.clear()
            ob.data.materials.append(m_cyl_steel)

    m_brass = make_pbr_mat("S3_Brass", "#DEA62A", roughness=0.20, metallic=0.90)
    m_sight = make_pbr_mat("S3_SightFlow", "#1FE0FF", roughness=0.08, transmission=0.62, emission_hex="#18C8FF", emission_strength=2.4)
    m_gauge = make_pbr_mat("S3_GaugeFace", "#F4F6FA", roughness=0.22, emission_strength=0.14)
    m_needle = make_pbr_mat("S3_Needle", "#E5221A", roughness=0.28, emission_hex="#FF2E24", emission_strength=0.9)
    m_steel = make_pbr_mat("S3_Steel", "#1E2530", roughness=0.28, metallic=0.86)
    m_lbl = make_image_mat("S3_RigLblMat", TEX_WATER_LABEL, roughness=0.24, emission_strength=0.18)

    # Pressure Gauge + Plaque mounted cleanly facing camera on S3_PressureVessel
    make_cyl("S3_Dial", (-0.64, -0.82, 0.82), 0.095, 0.03, m_gauge, rot_deg=(82, 0, 12), segs=28)
    make_torus("S3_DialRim", (-0.64, -0.83, 0.82), 0.095, 0.012, m_brass, rot_deg=(82, 0, 12))
    needle_piv = bpy.data.objects.new("S3_NeedlePiv", None)
    scene.collection.objects.link(needle_piv)
    needle_piv.location = Vector((-0.64, -0.84, 0.82))
    needle_piv.rotation_euler = Euler((math.radians(-8), 0, math.radians(12)), "XYZ")
    needle_bar = make_box("S3_NeedleBar", (0, 0, 0.036), (0.010, 0.010, 0.072), m_needle, bevel=0.002)
    needle_bar.parent = needle_piv
    lock_f = max(40, SCALE_LOCAL_F + 24)
    kf(needle_bar, "rotation_euler", 1, (0, math.radians(-115), 0))
    kf(needle_bar, "rotation_euler", lock_f, (0, math.radians(-110), 0))
    kf(needle_bar, "rotation_euler", min(dur, lock_f + 22), (0, math.radians(85), 0))
    kf(needle_bar, "rotation_euler", dur, (0, math.radians(98), 0))

    make_box("S3_LblBack", (-0.64, -0.80, 0.56), (0.42, 0.02, 0.16), m_steel, rot_deg=(0, 0, 12), bevel=0.005)
    make_uv_plane("S3_LblFace", (-0.638, -0.813, 0.56), (0.40, 0.145), m_lbl, rot_deg=(90, 0, 12))

    # Translucent pressurized hose seated cleanly inside brass fitting on top of Pressure Vessel -> Tyrrell sidepod port!
    make_cyl("S3_PVTopBrass", (-0.74, -0.35, 0.87), 0.048, 0.14, m_brass, segs=24)
    port_world = tyrrell.matrix_world @ Vector((-0.62, -0.18, 0.42))
    make_tube_curve(
        "S3_PitHose",
        [(-0.74, -0.35, 0.90), (-0.42, -0.40, 1.06), (0.14, -0.18, 0.78), tuple(port_world)],
        0.026,
        m_sight,
    )
    make_cyl("S3_BrassCoupler", tuple(port_world), 0.048, 0.11, m_brass, rot_deg=(0, 90, 56), segs=24)

    # Camera starts on 476 KG FAIL weighbridge + Tyrrell nose, then cranes smoothly left across hose to the pressurized vessel rig!
    animate_camera_curve(
        scene, "Cam_S3",
        [
            (1, (0.36, -3.55, 0.92), (0.42, -0.45, 0.46), 33.0, 3.4),
            (max(30, SCALE_LOCAL_F + 14), (0.04, -3.85, 1.12), (0.08, -0.25, 0.54), 30.0, 3.6),
            (dur - 16, (-0.38, -3.65, 1.16), (-0.28, -0.25, 0.62), 31.0, 3.6),
            (dur, (-0.42, -3.50, 1.14), (-0.32, -0.25, 0.62), 32.0, 3.4),
        ],
    )
    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 4 — INSIDE CHASSIS X-RAY CUTAWAY + BULGING BLADDER + COUNTING SCALE
# ---------------------------------------------------------------------------
def build_shot_4(scene):
    append_kit_world(scene, "World_PitLane", rot_z_deg=22.0, strength=1.35)
    add_light("S4_Sun", "SUN", (6, -6, 12), (46, 10, -24), 2.3, "#FFF5E2")
    add_light("S4_MacroKey", "AREA", (-1.8, -2.4, 2.2), (55, 0, -34), 260.0, "#FFFFFF", size=2.4)
    add_light("S4_PelletRim", "AREA", (1.6, 1.8, 1.9), (125, 0, 140), 210.0, "#D4ECFF", size=2.2)

    make_ground_asphalt(scene, size=68.0, tile_scale=18.0)
    spawn_asset_instance(scene, "S4_PitWall", "Asset_JerseyBarrier", loc=(0.0, 2.8, 0.0), rot_deg=(0, 0, 0), scale=0.90, ground_z=0.0)
    spawn_tire_stack(scene, "S4_Tires", (-1.8, 1.8, 0.0), count=3, scale=0.85, jitter_seed=41)

    tyrrell, _ = build_tyrrell_car(scene, "S4", loc=(0.24, 0.25, 0.0), rot_z_deg=72.0, scale=0.94, ground_z=0.0)

    dur = SHOT_FRAMES[4]
    f_blast = max(14, BLAST_LOCAL_F - 24)
    f_mid = min(dur - 40, f_blast + 42)
    f_pass = min(dur - 22, f_blast + 74)

    bay, bladder_piv, _ = build_chassis_cutaway_bladder(
        scene,
        "S4",
        tyrrell,
        local_loc=(-0.64, -0.16, 0.38),
        local_rot_deg=(0, 0, 0),
        scale=1.28,
        n_pellets=145,
        pellet_anim=(f_blast, f_pass),
        bulge_keys=[
            (1, (0.76, 0.80, 0.72)),
            (f_blast, (0.76, 0.80, 0.72)),
            (f_mid, (0.98, 0.96, 0.96)),
            (f_pass, (1.14, 1.06, 1.12)),
            (dur, (1.14, 1.06, 1.12)),
        ],
        water_fill_keys=[
            (1, (0.85, 0.85, 0.30)),
            (f_blast, (0.85, 0.85, 0.45)),
            (f_pass, (0.92, 0.92, 1.0)),
            (dur, (0.92, 0.92, 1.0)),
        ],
        frame_end=dur,
    )

    # Transparent hose plugged straight into top brass inlet of Tyrrell sidepod cutaway
    bpy.context.view_layer.update()
    bay_w = bay.matrix_world.translation.copy()
    inlet_w = bay.matrix_world @ Vector((-0.06, 0.16, 0.24))
    m_sight = make_pbr_mat("S4_SightFlow", "#1FE0FF", roughness=0.08, transmission=0.62, emission_hex="#18C8FF", emission_strength=2.6)
    make_tube_curve(
        "S4_InflowHose",
        [(inlet_w.x - 1.10, inlet_w.y - 0.15, inlet_w.z + 0.55), (inlet_w.x - 0.45, inlet_w.y - 0.08, inlet_w.z + 0.36), (inlet_w.x - 0.10, inlet_w.y + 0.02, inlet_w.z + 0.14), tuple(inlet_w)],
        0.028,
        m_sight,
    )

    # 3-stage counting digital FIA weighbridge cleanly centered below/right of cutaway with 100% full-width visibility!
    scale_loc = (bay_w.x + 0.06, bay_w.y - 0.62, 0.0)
    build_scale_display(
        scene,
        "S4",
        loc=scale_loc,
        rot_z_deg=-4.0,
        scale=0.68,
        stages=[(1, TEX_SCALE_476), (f_mid, TEX_SCALE_508), (f_pass, TEX_SCALE_540)],
        surface_z=0.0,
    )

    mid_tgt = (0.5 * (bay_w.x + scale_loc[0]) + 0.04, 0.5 * (bay_w.y + scale_loc[1]), 0.44)
    animate_camera_curve(
        scene, "Cam_S4",
        [
            (1, (mid_tgt[0] - 0.16, mid_tgt[1] - 2.35, 0.96), mid_tgt, 29.0, 3.2),
            (f_mid, (mid_tgt[0] - 0.08, mid_tgt[1] - 2.15, 0.88), (bay_w.x + 0.04, bay_w.y - 0.22, 0.44), 31.0, 2.8),
            (dur, (mid_tgt[0] - 0.04, mid_tgt[1] - 2.05, 0.84), (bay_w.x + 0.05, bay_w.y - 0.24, 0.42), 32.0, 2.6),
        ],
    )
    smooth_all_fcurves()


# ---------------------------------------------------------------------------
# SHOT 5 — DETROIT VENT OVERFLOW (PER-FRAME BALLISTIC BOUNCE + DEDA PEEK)
# ---------------------------------------------------------------------------
def build_shot_5(scene):
    append_kit_world(scene, "World_PitLane", rot_z_deg=20.0, strength=1.42)
    add_light("S5_Sun", "SUN", (6, -5, 11), (48, 8, -26), 2.4, "#FFF4DD")
    add_light("S5_Key", "AREA", (-2.0, -3.5, 2.6), (55, 0, -25), 290.0, "#FFFFFF", size=3.0)
    add_light("S5_Rim", "AREA", (2.6, 3.0, 2.4), (118, 0, 148), 210.0, "#FFE2BC", size=2.8)

    make_ground_asphalt(scene, size=76.0, tile_scale=18.0)

    # Horizontal Concrete Pit Wall along background y = +1.65m + painted yellow pit-box divider
    for bi, bx in enumerate((-3.24, 0.0, 3.24)):
        spawn_asset_instance(scene, f"S5_PitWall_{bi}", "Asset_JerseyBarrier", loc=(bx, 1.75, 0.0), rot_deg=(0, 0, 0), scale=0.90, ground_z=0.0)

    m_yline = make_pbr_mat("S5_YellowBoxLine", "#F5B818", roughness=0.48)
    make_box("S5_PitDivider", (0.04, -0.25, 0.005), (0.09, 3.8, 0.010), m_yline, bevel=0.0)

    # Rival Pit Box (left side, x < 0): Metal Tool Chest + Stacked Tires
    spawn_asset_instance(scene, "S5_RivalChest", "Asset_ToolChest", loc=(-1.25, 0.72, 0.0), rot_deg=(0, 0, -22), scale=0.94, ground_z=0.0)
    spawn_tire_stack(scene, "S5_RivalTires", (-1.45, -0.58, 0.0), count=3, scale=0.86, jitter_seed=51)

    # Tyrrell 012 (right pit box, clearly visible flank/rear angled toward left rival pit box)
    build_tyrrell_car(scene, "S5", loc=(1.18, -0.05, 0.0), rot_z_deg=-68.0, scale=0.88, ground_z=0.0)

    # Brass Rear Overflow Vent Port on Tyrrell facing -X (rival pit box)
    m_brass = make_pbr_mat("S5_Brass", "#DEA62A", roughness=0.20, metallic=0.90)
    vent_pos = Vector((0.32, -0.18, 0.42))
    make_cyl("S5_VentNozzle", tuple(vent_pos), 0.044, 0.14, m_brass, rot_deg=(0, 90, 6), segs=24)

    dur = SHOT_FRAMES[5]
    f_burst = max(20, BLEW_LOCAL_F)

    # 1. Per-frame Ballistic Water Droplets (44 glossy cyan spheres)
    m_drop = make_pbr_mat("S5_WaterDropMat", "#4AE8FF", roughness=0.05, transmission=0.70, emission_hex="#20C8FF", emission_strength=0.45, alpha=0.42)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=8, radius=0.018, location=(0, 0, 0))
    d_proto = bpy.context.active_object
    d_proto.data.materials.append(m_drop)
    shade_smooth(d_proto)
    drop_mesh = d_proto.data
    bpy.data.objects.remove(d_proto, do_unlink=True)

    rng = random.Random(19840624)
    for k in range(44):
        ob = bpy.data.objects.new(f"S5_Drop_{k:02d}", drop_mesh)
        scene.collection.objects.link(ob)
        t0_f = f_burst + (k % 12) * 1.4
        vx = -rng.uniform(2.1, 4.2)
        vy = rng.uniform(-0.80, 0.70)
        vz = rng.uniform(0.65, 2.2)
        set_obj_hidden(ob, True, frame=1)
        f_on = max(2, int(round(t0_f)))
        set_obj_hidden(ob, False, frame=f_on)
        hidden_end = False
        for f in range(f_on, min(dur, f_on + 24) + 1):
            t = max(0.0, (f - t0_f) / 24.0)
            px = vent_pos.x + vx * t
            py = vent_pos.y + vy * t
            pz = vent_pos.z + vz * t - 4.905 * (t ** 2)
            if pz <= 0.012:
                set_obj_hidden(ob, True, frame=f)
                hidden_end = True
                break
            ob.location = Vector((px, py, pz))
            ob.keyframe_insert("location", frame=f)
        if not hidden_end:
            set_obj_hidden(ob, True, frame=min(dur, f_on + 25))

    # 2. True Per-Frame Gravity + Concrete Bounce Physics for 125 Metallic Lead Pellets!
    m_lead = make_pbr_mat("S5_LeadPelletMat", "#8E9CB4", roughness=0.14, metallic=0.96, coat=0.42)
    pel_r = 0.022
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=pel_r, location=(0, 0, 0))
    p_proto = bpy.context.active_object
    p_proto.data.materials.append(m_lead)
    shade_smooth(p_proto)
    pel_mesh = p_proto.data
    bpy.data.objects.remove(p_proto, do_unlink=True)

    dt = 1.0 / 24.0
    g = 9.81
    for i in range(125):
        ob = bpy.data.objects.new(f"S5_LeadPellet_{i:03d}", pel_mesh)
        scene.collection.objects.link(ob)
        emit_f = f_burst + int((i / 125.0) * 34.0)
        pos = vent_pos + Vector((0.0, rng.uniform(-0.04, 0.04), rng.uniform(-0.03, 0.03)))
        vel = Vector((-rng.uniform(1.9, 4.4), rng.uniform(-1.10, 0.90), rng.uniform(0.35, 2.30)))
        set_obj_hidden(ob, True, frame=1)
        set_obj_hidden(ob, False, frame=emit_f)
        ob.location = pos.copy()
        ob.keyframe_insert("location", frame=emit_f)

        for f in range(emit_f + 1, dur + 1):
            for _ in range(2):
                sdt = dt * 0.5
                vel.z -= g * sdt
                pos += vel * sdt
                if pos.z < pel_r:
                    pos.z = pel_r
                    if vel.z < -0.25:
                        vel.z = -vel.z * rng.uniform(0.40, 0.52)
                        vel.x *= 0.80
                        vel.y *= 0.80
                    else:
                        vel.z = 0.0
                        vel.x *= 0.88
                        vel.y *= 0.88
            ob.location = pos.copy()
            ob.keyframe_insert("location", frame=f)

    # Beat 1 Camera: Shows Tyrrell rear vent clearly on right + bouncing lead pellets flying across yellow line into rival pit box!
    cut_peek = min(dur - 40, f_burst + 46)
    animate_camera_curve(
        scene, "Cam_S5_Main",
        [
            (1, (0.04, -3.55, 0.96), (-0.18, 0.05, 0.34), 29.0, 3.6),
            (f_burst, (-0.18, -3.35, 0.88), (-0.28, -0.05, 0.30), 30.0, 3.4),
            (cut_peek - 1, (-0.42, -3.10, 0.78), (-0.52, -0.10, 0.24), 31.0, 3.0),
        ],
        bind_frame=1,
    )

    # Beat 2: Put Deda FAR OFF-STAGE (-28, -0.22, 0) until cut_peek so ZERO mouth/sparkle ghosts appear in Beat 1!
    # In Beat 2, stage Deda cleanly at (-1.12, -0.22) with compact SHRUG_SMIRK arms (max x=-0.91m >= 13cm clear of Tyrrell wing)!
    deda = import_deda_v2(scene)
    d_root = deda["Deda_Root"]
    d_root.scale = (0.58, 0.58, 0.58)
    d_root.location = Vector((-1.12, -0.22, 0.0))
    place_on_surface(d_root, 0.0)
    ground_z_deda = d_root.location.z
    kf(d_root, "location", 1, (-28.0, -0.22, ground_z_deda))
    kf(d_root, "location", cut_peek - 1, (-28.0, -0.22, ground_z_deda))
    kf(d_root, "location", cut_peek, (-1.12, -0.22, ground_z_deda))
    kf(d_root, "location", dur, (-1.12, -0.22, ground_z_deda))

    animate_deda_performance(
        deda,
        shot_id=5,
        frame_end=dur,
        base_yaw_deg=12.0,
        pose_keys=[
            (cut_peek, "SHRUG_SMIRK"),
            (dur, "SHRUG_SMIRK"),
        ],
        gaze_keys=[
            (cut_peek, (-0.014, -0.016)),
            (min(dur, cut_peek + 18), (0.0, 0.0)),
        ],
        brow_keys=[(cut_peek, "SHOCK"), (dur, "SHOCK")],
        reaction_frames=[cut_peek + 3],
        shock_window=(cut_peek, dur),
    )

    animate_camera_curve(
        scene, "Cam_S5_DedaPeek",
        [
            (cut_peek, (-1.24, -2.52, 0.98), (-1.12, -0.20, 0.56), 36.0, 3.2),
            (dur, (-1.22, -2.38, 0.96), (-1.12, -0.20, 0.54), 38.0, 3.0),
        ],
        bind_frame=cut_peek,
    )
    smooth_all_fcurves()
    # Snap Deda_Root move to CONSTANT interpolation so Deda teleports cleanly on cut_peek without sliding across Beat 1!
    if d_root.animation_data and d_root.animation_data.action:
        act = d_root.animation_data.action
        bags = []
        if hasattr(act, "layers"):
            for lyr in act.layers:
                for st in lyr.strips:
                    bags.extend(getattr(st, "channelbags", []))
        elif hasattr(act, "fcurves"):
            bags = [act]
        for bag in bags:
            for fc in bag.fcurves:
                if fc.data_path == "location":
                    for kp in fc.keyframe_points:
                        kp.interpolation = "CONSTANT"


# ---------------------------------------------------------------------------
# SHOT 6 — FIA PARC FERMÉ BAY + LAB GLASS 27.5% FUEL + DISQUALIFIED 0 PTS
# ---------------------------------------------------------------------------
def build_shot_6(scene):
    append_kit_world(scene, "World_PitLane", rot_z_deg=26.0, strength=1.42)
    add_light("S6_Sun", "SUN", (5, -6, 11), (48, 6, -24), 2.3, "#FFF5E4")
    add_light("S6_Key", "AREA", (2.2, -3.6, 2.8), (54, 0, 24), 310.0, "#FFFFFF", size=3.2)
    add_light("S6_Rim", "AREA", (-2.4, 3.4, 2.5), (120, 0, -148), 210.0, "#D8ECFF", size=2.8)

    make_ground_asphalt(scene, size=74.0, tile_scale=18.0)

    # Horizontal FIA Parc Fermé Garage Bay background
    spawn_asset_instance(scene, "S6_BayWallL", "Asset_JerseyBarrier", loc=(-2.8, 3.8, 0.0), rot_deg=(0, 0, 0), scale=0.92, ground_z=0.0)
    spawn_asset_instance(scene, "S6_BayWallR", "Asset_JerseyBarrier", loc=(1.8, 3.8, 0.0), rot_deg=(0, 0, 0), scale=0.92, ground_z=0.0)
    spawn_asset_instance(scene, "S6_ToolChest", "Asset_ToolChest", loc=(-1.45, 2.55, 0.0), rot_deg=(0, 0, 22), scale=0.92, ground_z=0.0)
    build_tyrrell_car(scene, "S6", loc=(0.85, 3.10, 0.0), rot_z_deg=-124.0, scale=0.84, ground_z=0.0)

    # Sleek Brushed-Stainless FIA Scrutineering Table cleanly left of Deda (right edge x=+0.16 -> 0.52m clearance!)
    m_stainless = make_pbr_mat("S6_Stainless", "#B6C2D2", roughness=0.22, metallic=0.90)
    m_dark_frame = make_pbr_mat("S6_DarkFrame", "#1A212C", roughness=0.28, metallic=0.86)
    table_piv = bpy.data.objects.new("S6_FIATable", None)
    scene.collection.objects.link(table_piv)
    table_cx, table_cy = -0.46, 0.08
    table_top_z = 0.84

    top = make_box("S6_TableTop", (table_cx, table_cy, table_top_z - 0.025), (1.24, 0.72, 0.05), m_stainless, bevel=0.008)
    top.parent = table_piv
    for lx in (-0.55, 0.55):
        for ly in (-0.29, 0.29):
            leg = make_box(f"S6_Leg_{lx:.2f}_{ly:.2f}", (table_cx + lx, table_cy + ly, (table_top_z - 0.05) * 0.5), (0.048, 0.048, table_top_z - 0.05), m_dark_frame, bevel=0.004)
            leg.parent = table_piv

    # 1. Left side of stainless table: Sketchfab Lab Glassware + Hero 27.5% Fuel Cylinder + FIA Lab Spectrometer Screen
    spawn_asset_instance(scene, "S6_LabGlassPack", "Asset_LabGlass", loc=(table_cx - 0.30, table_cy + 0.16, table_top_z), rot_deg=(0, 0, -8), scale=0.56, ground_z=table_top_z)

    m_glass = make_pbr_mat("S6_CylGlass", "#F4FAFF", roughness=0.02, transmission=0.92, alpha=0.14, ior=1.08)
    m_water = make_pbr_mat("S6_CylWater", "#24D8FF", roughness=0.04, transmission=0.72, emission_hex="#14B8FF", emission_strength=0.30, alpha=0.26)
    m_fuel = make_pbr_mat("S6_CylFuel", "#FF9A10", roughness=0.06, transmission=0.45, emission_hex="#FF7800", emission_strength=3.2, alpha=0.35)

    cyl_x, cyl_y = table_cx - 0.50, table_cy - 0.14
    make_cyl("S6_HeroCylFoot", (cyl_x, cyl_y, table_top_z + 0.012), 0.084, 0.024, m_dark_frame, segs=32)
    make_cyl("S6_HeroCylGlass", (cyl_x, cyl_y, table_top_z + 0.21), 0.060, 0.38, m_glass, segs=36)
    make_cyl("S6_HeroCylWater", (cyl_x, cyl_y, table_top_z + 0.14), 0.052, 0.23, m_water, segs=32)
    make_cyl("S6_HeroCylFuel", (cyl_x, cyl_y, table_top_z + 0.30), 0.052, 0.090, m_fuel, segs=32)

    m_lab_scr = make_image_mat("S6_LabScrMat", TEX_FUEL_LAB, roughness=0.18, emission_strength=1.25)
    make_box("S6_LabMonBack", (table_cx - 0.26, table_cy + 0.18, table_top_z + 0.21), (0.52, 0.036, 0.28), m_dark_frame, rot_deg=(-12, 0, 10), bevel=0.006)
    make_uv_plane("S6_LabMonScr", (table_cx - 0.255, table_cy + 0.156, table_top_z + 0.21), (0.48, 0.24), m_lab_scr, rot_deg=(78, 0, 10))

    # 2. Sliced-open rubber bladder spilling lead pellets center-front of table
    m_rubber = make_pbr_mat("S6_CutBladderMat", "#141820", roughness=0.58)
    m_lead = make_pbr_mat("S6_TableLeadMat", "#8E9CB4", roughness=0.14, metallic=0.96, coat=0.42)
    make_cyl("S6_CutBladder", (table_cx - 0.04, table_cy - 0.20, table_top_z + 0.022), 0.13, 0.044, m_rubber, segs=24)
    rng_p = random.Random(198409)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=8, radius=0.016, location=(0, 0, 0))
    p_pro = bpy.context.active_object
    p_pro.data.materials.append(m_lead)
    shade_smooth(p_pro)
    pm = p_pro.data
    bpy.data.objects.remove(p_pro, do_unlink=True)
    for k in range(36):
        ob = bpy.data.objects.new(f"S6_TablePellet_{k:02d}", pm)
        scene.collection.objects.link(ob)
        ob.location = Vector((table_cx - 0.04 + rng_p.uniform(-0.12, 0.12), table_cy - 0.20 + rng_p.uniform(-0.09, 0.09), table_top_z + 0.02 + rng_p.uniform(0.0, 0.026)))

    # 3. Right side of stainless table: Official 1984 Constructors Board + Crimson DISQUALIFIED • 0 PTS Slash IN FRONT!
    board_cx, board_cy, board_cz = table_cx + 0.30, table_cy - 0.04, table_top_z + 0.22
    m_st = make_image_mat("S6_StandingsMat", TEX_STANDINGS, roughness=0.35, emission_strength=0.22)
    make_box("S6_BoardFrame", (board_cx, board_cy + 0.015, board_cz), (0.60, 0.026, 0.43), m_dark_frame, rot_deg=(-18, 0, -10), bevel=0.006)
    make_uv_plane("S6_StandingsBoard", (board_cx, board_cy - 0.002, board_cz), (0.56, 0.40), m_st, rot_deg=(72, 0, -10))

    # Row 5 bottom-leaning Y offset = -0.028m due to 18 deg forward tilt; place dq_loc well in front (-0.054m)!
    dq_loc = (board_cx, board_cy - 0.056, board_cz - 0.086)
    m_dq = make_image_mat("S6_DQBarMat", TEX_DQ_BAR, roughness=0.28, emission_strength=0.45, use_alpha=True)
    dq_plane = make_uv_plane("S6_DQSlash", dq_loc, (0.58, 0.18), m_dq, rot_deg=(72, -3, -10))
    dur = SHOT_FRAMES[6]
    set_obj_hidden(dq_plane, True, frame=1)
    set_obj_hidden(dq_plane, False, frame=ERASED_LOCAL_F)
    kf(dq_plane, "scale", 1, (0.01, 0.01, 1.0))
    kf(dq_plane, "scale", ERASED_LOCAL_F - 1, (0.01, 0.01, 1.0))
    kf(dq_plane, "scale", ERASED_LOCAL_F + 3, (1.12, 1.12, 1.0))
    kf(dq_plane, "scale", ERASED_LOCAL_F + 7, (1.0, 1.0, 1.0))
    kf(dq_plane, "scale", dur, (1.0, 1.0, 1.0))

    # Deda v2 cleanly on the RIGHT side (x = +0.76, >= 50px right margin, completely off-crop during Beat 1!)
    deda = import_deda_v2(scene)
    d_root = deda["Deda_Root"]
    d_root.location = Vector((0.76, -0.20, 0.0))
    d_root.scale = (0.56, 0.56, 0.56)
    place_on_surface(d_root, 0.0)
    animate_deda_performance(
        deda,
        shot_id=6,
        frame_end=dur,
        base_yaw_deg=-22.0,
        pose_keys=[
            (1, "OBSERVE"),
            (max(20, ERASED_LOCAL_F - 24), "OBSERVE"),
            (max(24, ERASED_LOCAL_F - 14), "SHRUG_SMIRK"),
            (ERASED_LOCAL_F + 4, "BOTH_HANDS_SHOCK"),
            (dur, "BOTH_HANDS_SHOCK"),
        ],
        gaze_keys=[
            (1, (-0.028, -0.008)),
            (85, (0.0, 0.0)),
            (ERASED_LOCAL_F + 2, (-0.026, -0.008)),
            (min(dur, ERASED_LOCAL_F + 22), (0.0, 0.0)),
        ],
        brow_keys=[
            (1, "CURIOUS"),
            (max(24, ERASED_LOCAL_F - 14), "SMIRK"),
            (ERASED_LOCAL_F + 2, "SHOCK"),
        ],
        reaction_frames=[ERASED_LOCAL_F + 2],
        shock_window=(ERASED_LOCAL_F + 2, dur),
    )

    animate_camera_curve(
        scene, "Cam_S6",
        [
            (1, (-0.42, -3.55, 1.24), (-0.34, 0.08, 0.96), 31.5, 3.6),
            (max(45, ERASED_LOCAL_F - 65), (-0.48, -2.75, 1.18), (-0.56, 0.05, 1.00), 34.5, 3.0),
            (ERASED_LOCAL_F + 8, (0.14, -4.32, 1.25), (0.14, 0.02, 0.94), 28.5, 3.4),
            (dur, (0.12, -4.38, 1.26), (0.14, 0.02, 0.95), 28.5, 3.4),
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


def render_ep13_lookdevs(specs=None):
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
        scene.frame_end = SHOT_FRAMES[shot_id]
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
