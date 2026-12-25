"""
Build ep17_asset_kit.blend for Episode 17 ("How Ferrari Beat F1's Fuel Sensor").
Bright full-color v9.0 Blender 5.3 OptiX hero kit:
  - Primary Hero Car: Sketchfab Ferrari SF23 (sf23_raw.blend), high detail (decimate 0.58)
    with object-space localized engine-bay X-ray reveal shader (controlled via Value node
    'XRay_Strength' on Body_PBR_Material — car nose, wings, wheels & halo stay rich scarlet).
  - Chase Rival (Beat 3 only): Sketchfab McLaren MCL60 (mcl60_raw.blend, decimate 0.20)
  - Precision Internal Fuel-Flow Assembly inside engine bay (X=0.0, Y=0.55..1.45, Z=0.44..0.60):
      * Machined titanium fuel rail & beveled manifold blocks + BoltFactory flange bolts
      * Transparent acrylic/glass cutaway fuel tube segment
      * Internal animated Fuel Stream & Surge Bulges (Mat_Fuel_Flow, controllable green/crimson)
      * Primary FIA Sentronics Ultrasonic Sensor #1 (Mat_Scan_Cyan strobe ring)
      * 2020 Secondary Encrypted FIA Sensor #2 (Mat_Scan_Gold clamp-in ring)
  - Bright medium-grey slate concrete studio cyclorama (NO #000 black voids) + aerodynamics_workshop 2K EXR
  - Beat 3 straight-line tarmac strip + puresky 2K EXR
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
import mathutils

ASSETS_EP15 = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep15")
ASSETS_EP16 = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep16")
ASSETS_EP17 = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep17")
METAL_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep14\textures\Metal049A")
TEX_EP15 = ASSETS_EP15 / "textures"

FER_BLEND = ASSETS_EP15 / "sf23_raw.blend"
MCL_BLEND = ASSETS_EP15 / "mcl60_raw.blend"
OUT_BLEND = ASSETS_EP17 / "ep17_asset_kit.blend"


def clean_sketchfab_mesh(obj: bpy.types.Object, weighted_normal: bool = True) -> None:
    if obj.type != "MESH" or not obj.data:
        return
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    try:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    except Exception:
        pass
    for poly in obj.data.polygons:
        poly.use_smooth = True
    if weighted_normal and "WeightedNormal" not in obj.modifiers:
        wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
        wn.keep_sharp = True
    obj.select_set(False)


def decimate_object(obj: bpy.types.Object, ratio: float) -> None:
    if obj.type != "MESH" or len(obj.data.vertices) < 1500:
        return
    mod = obj.modifiers.new(name="Decimate_Opt", type="DECIMATE")
    mod.ratio = ratio
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    try:
        bpy.ops.object.modifier_apply(modifier=mod.name)
    except Exception:
        obj.modifiers.remove(mod)
    obj.select_set(False)


def apply_all_transforms(objs: list[bpy.types.Object]) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    if objs:
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.select_all(action="DESELECT")


def make_emissive_mat(name: str, color: tuple[float, float, float, float], strength: float = 6.0, rough: float = 0.2) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Emission Color"].default_value = color
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def make_pbr_tex_mat(
    name: str,
    tex_dir: Path,
    base_tint: tuple[float, float, float, float] = (0.75, 0.78, 0.82, 1.0),
    metallic: float = 0.9,
    rough_mult: float = 0.65,
    uv_scale: float = 3.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base_tint
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough_mult

    # Try locating Color/Roughness/Normal textures inside tex_dir
    if tex_dir.exists():
        imgs = {p.name.lower(): p for p in tex_dir.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".exr")}
        tc = nodes.new("ShaderNodeTexCoord")
        mp = nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
        links.new(tc.outputs["Object"], mp.inputs["Vector"])

        for k, p in imgs.items():
            if "color" in k or "albedo" in k or "diff" in k:
                ti = nodes.new("ShaderNodeTexImage")
                ti.image = bpy.data.images.load(str(p), check_existing=True)
                ti.projection = "BOX"
                ti.projection_blend = 0.25
                links.new(mp.outputs["Vector"], ti.inputs["Vector"])
                mix = nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                mix.blend_type = "MULTIPLY"
                mix.inputs["Factor"].default_value = 0.65
                mix.inputs[7].default_value = base_tint
                links.new(ti.outputs["Color"], mix.inputs[6])
                links.new(mix.outputs[2], bsdf.inputs["Base Color"])
                break
        for k, p in imgs.items():
            if "rough" in k:
                ti = nodes.new("ShaderNodeTexImage")
                ti.image = bpy.data.images.load(str(p), check_existing=True)
                ti.image.colorspace_settings.name = "Non-Color"
                ti.projection = "BOX"
                ti.projection_blend = 0.25
                links.new(mp.outputs["Vector"], ti.inputs["Vector"])
                math_n = nodes.new("ShaderNodeMath")
                math_n.operation = "MULTIPLY"
                math_n.inputs[1].default_value = rough_mult
                links.new(ti.outputs["Color"], math_n.inputs[0])
                links.new(math_n.outputs["Value"], bsdf.inputs["Roughness"])
                break
    return mat


def make_glass_tube_mat(name: str) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.86, 0.94, 1.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.04
    bsdf.inputs["IOR"].default_value = 1.49
    bsdf.inputs["Transmission Weight"].default_value = 0.92
    bsdf.inputs["Alpha"].default_value = 0.34
    mat.blend_method = "BLEND" if hasattr(mat, "blend_method") else "HASHED"
    return mat


def inject_localized_xray_shader(mat: bpy.types.Material) -> None:
    """
    Wrap Ferrari Body_PBR_Material with a smooth localized X-ray glass window over the engine bay
    (Y in [0.15..1.75], Z in [0.22..1.02], X in [-0.75..0.75]) driven by a Value node 'XRay_Strength'.
    Leaves nosecone, front/rear wings, halo & wheels 100% solid glossy scarlet!
    """
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    out = next((n for n in nodes if n.type == "OUTPUT_MATERIAL"), None)
    bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not out or not bsdf:
        print(f"WARNING: Could not wrap X-ray on {mat.name}")
        return

    # Save existing surface link into Material Output
    orig_surf = bsdf.outputs["BSDF"]

    # Create translucent Fresnel glass X-ray BSDF
    glass_trans = nodes.new("ShaderNodeBsdfTransparent")
    glass_trans.inputs["Color"].default_value = (0.94, 0.97, 1.0, 1.0)
    xray_em = nodes.new("ShaderNodeEmission")
    xray_em.inputs["Color"].default_value = (0.55, 0.85, 1.0, 1.0)
    xray_em.inputs["Strength"].default_value = 1.65

    layer_w = nodes.new("ShaderNodeLayerWeight")
    layer_w.inputs["Blend"].default_value = 0.28
    mix_xray = nodes.new("ShaderNodeMixShader")
    links.new(layer_w.outputs["Facing"], mix_xray.inputs["Fac"])
    links.new(glass_trans.outputs["BSDF"], mix_xray.inputs[1])
    links.new(xray_em.outputs["Emission"], mix_xray.inputs[2])

    # Object-space coordinate box mask centered on engine bay / fuel cell / sidepod (0.0, 0.95, 0.56)
    tc = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(tc.outputs["Object"], sep.inputs["Vector"])

    def axis_window(val_sock, center: float, half_span: float, feather: float):
        sub = nodes.new("ShaderNodeMath")
        sub.operation = "SUBTRACT"
        sub.inputs[1].default_value = center
        links.new(val_sock, sub.inputs[0])
        ab = nodes.new("ShaderNodeMath")
        ab.operation = "ABSOLUTE"
        links.new(sub.outputs["Value"], ab.inputs[0])
        mr = nodes.new("ShaderNodeMapRange")
        mr.clamp = True
        mr.inputs["From Min"].default_value = half_span - feather
        mr.inputs["From Max"].default_value = half_span
        mr.inputs["To Min"].default_value = 1.0
        mr.inputs["To Max"].default_value = 0.0
        links.new(ab.outputs["Value"], mr.inputs["Value"])
        return mr.outputs["Result"]

    # Engine cover / sidepod fuel rail zone: X=[-0.72..+0.72], Y=[0.18..1.72], Z=[0.26..0.98]
    wx = axis_window(sep.outputs["X"], 0.0, 0.72, 0.22)
    wy = axis_window(sep.outputs["Y"], 0.96, 0.78, 0.22)
    wz = axis_window(sep.outputs["Z"], 0.58, 0.40, 0.14)

    mul_xy = nodes.new("ShaderNodeMath")
    mul_xy.operation = "MULTIPLY"
    links.new(wx, mul_xy.inputs[0])
    links.new(wy, mul_xy.inputs[1])
    mul_xyz = nodes.new("ShaderNodeMath")
    mul_xyz.operation = "MULTIPLY"
    links.new(mul_xy.outputs["Value"], mul_xyz.inputs[0])
    links.new(wz, mul_xyz.inputs[1])

    xray_val = nodes.new("ShaderNodeValue")
    xray_val.name = "XRay_Strength"
    xray_val.label = "XRay_Strength"
    xray_val.outputs[0].default_value = 0.0

    fac_mul = nodes.new("ShaderNodeMath")
    fac_mul.operation = "MULTIPLY"
    links.new(mul_xyz.outputs["Value"], fac_mul.inputs[0])
    links.new(xray_val.outputs[0], fac_mul.inputs[1])

    final_mix = nodes.new("ShaderNodeMixShader")
    links.new(fac_mul.outputs["Value"], final_mix.inputs["Fac"])
    links.new(orig_surf, final_mix.inputs[1])
    links.new(mix_xray.outputs["Shader"], final_mix.inputs[2])
    links.new(final_mix.outputs["Shader"], out.inputs["Surface"])

    # Slight extra specular gloss polish on Ferrari scarlet paint
    bsdf.inputs["Coat Weight"].default_value = 0.65
    bsdf.inputs["Coat Roughness"].default_value = 0.08
    print(f"Injected localized engine-bay X-ray window into {mat.name}")


def add_hex_bolt(col: bpy.types.Collection, name: str, loc: tuple[float, float, float], rot_euler: tuple[float, float, float], scale: float, mat) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.011 * scale, depth=0.010 * scale, location=loc, rotation=rot_euler)
    b = bpy.context.active_object
    b.name = name
    bev = b.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.0015 * scale
    bev.segments = 2
    b.data.materials.append(mat)
    for c in list(b.users_collection):
        c.objects.unlink(b)
    col.objects.link(b)
    return b


def build_fuel_sensor_assembly(col_fuel: bpy.types.Collection) -> None:
    """
    Precision internal CAD fuel flow assembly positioned cleanly inside the Ferrari SF23
    engine bay / right-center fuel rail cavity:
      center line runs along Y (from Y=0.38 fuel tank outlet -> Y=1.52 engine injector plenum)
      at X=0.0, Z=0.56 (highly legible from both top-3/4 and right-side X-ray cameras!).
    """
    mat_titanium = make_pbr_tex_mat("Mat_Fuel_Titanium", METAL_DIR, base_tint=(0.74, 0.77, 0.82, 1.0), metallic=0.95, rough_mult=0.45, uv_scale=4.0)
    mat_anod_dark = make_pbr_tex_mat("Mat_Sensor_Anodized", METAL_DIR, base_tint=(0.14, 0.17, 0.22, 1.0), metallic=0.90, rough_mult=0.38, uv_scale=4.0)
    mat_anod_gold = make_pbr_tex_mat("Mat_Sensor_Gold", METAL_DIR, base_tint=(0.92, 0.68, 0.18, 1.0), metallic=0.94, rough_mult=0.30, uv_scale=4.0)
    mat_glass = make_glass_tube_mat("Mat_Fuel_Glass")
    mat_cyan = make_emissive_mat("Mat_Scan_Cyan", (0.0, 0.90, 1.0, 1.0), strength=10.0)
    mat_gold_em = make_emissive_mat("Mat_Scan_Gold", (1.0, 0.76, 0.12, 1.0), strength=10.0)
    mat_fuel_em = make_emissive_mat("Mat_Fuel_Flow", (0.08, 0.98, 0.42, 1.0), strength=7.5)
    mat_bolt = make_pbr_tex_mat("Mat_Bolt_Chrome", METAL_DIR, base_tint=(0.88, 0.90, 0.94, 1.0), metallic=1.0, rough_mult=0.22, uv_scale=6.0)

    fuel_root = bpy.data.objects.new("FuelAssembly_Root", None)
    fuel_root.location = (0.0, 0.0, 0.0)
    col_fuel.objects.link(fuel_root)

    axis_y_rot = (math.radians(90.0), 0.0, 0.0)
    cz = 0.565

    def link_parent(obj, name: str, mat=None):
        obj.name = name
        if mat:
            obj.data.materials.append(mat)
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        col_fuel.objects.link(obj)
        obj.parent = fuel_root
        return obj

    # 1. Rear & Front machined titanium fuel manifolds (connecting tank -> glass pipe -> injector plenum)
    for tag, y0 in [("Rear", 0.36), ("Front", 1.54)]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.068, depth=0.14, location=(0.0, y0, cz), rotation=axis_y_rot)
        m = link_parent(bpy.context.active_object, f"Fuel_Manifold_{tag}", mat_titanium)
        bev = m.modifiers.new("Bevel", "BEVEL"); bev.width = 0.008; bev.segments = 3
        # Flange ring + 6 hex bolts
        y_fl = y0 + (0.075 if tag == "Rear" else -0.075)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.095, depth=0.028, location=(0.0, y_fl, cz), rotation=axis_y_rot)
        fl = link_parent(bpy.context.active_object, f"Fuel_Flange_{tag}", mat_anod_dark)
        bv2 = fl.modifiers.new("Bevel", "BEVEL"); bv2.width = 0.004; bv2.segments = 2
        for k in range(6):
            ang = k * (math.pi / 3.0)
            bx = 0.078 * math.cos(ang)
            bz = cz + 0.078 * math.sin(ang)
            b = add_hex_bolt(col_fuel, f"Bolt_{tag}_{k}", (bx, y_fl + (0.016 if tag == "Rear" else -0.016), bz), axis_y_rot, 1.35, mat_bolt)
            b.parent = fuel_root

    # 2. Carbon/titanium structural tie rails (top & bottom spine)
    for side_x in (-0.115, 0.115):
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.014, depth=1.18, location=(side_x, 0.95, cz), rotation=axis_y_rot)
        rail = link_parent(bpy.context.active_object, f"Fuel_TieRail_{'L' if side_x < 0 else 'R'}", mat_titanium)

    # 3. Transparent acrylic/glass cutaway fuel pipe (length 1.10m)
    bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=0.056, depth=1.10, location=(0.0, 0.95, cz), rotation=axis_y_rot)
    pipe = link_parent(bpy.context.active_object, "Fuel_Glass_Pipe", mat_glass)

    # 4. Internal continuous baseline Fuel Stream core (emerald legal -> amber/crimson over-flow)
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.032, depth=1.08, location=(0.0, 0.95, cz), rotation=axis_y_rot)
    stream = link_parent(bpy.context.active_object, "Fuel_Core_Stream", mat_fuel_em)

    # 5. Five animated Fuel Surge Bulges (hidden during legal flow; pulse between cyan strobe blinks in Beat 6!)
    for i in range(5):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.050, location=(0.0, 0.52 + i * 0.21, cz))
        sp = link_parent(bpy.context.active_object, f"Fuel_Surge_Pulse_{i}", mat_fuel_em)
        sp.scale = (1.0, 1.55, 1.0)

    # 6. Primary FIA Sentronics Ultrasonic Sensor #1 (Y = 0.78)
    s1_root = bpy.data.objects.new("Sensor_FIA_Primary", None)
    s1_root.location = (0.0, 0.78, cz)
    col_fuel.objects.link(s1_root)
    s1_root.parent = fuel_root

    bpy.ops.mesh.primitive_torus_add(major_segments=40, minor_segments=16, major_radius=0.088, minor_radius=0.030, location=(0.0, 0.0, 0.0), rotation=axis_y_rot)
    s1_body = bpy.context.active_object
    s1_body.name = "Sensor1_Billet_Ring"
    s1_body.data.materials.append(mat_anod_dark)
    for c in list(s1_body.users_collection): c.objects.unlink(s1_body)
    col_fuel.objects.link(s1_body); s1_body.parent = s1_root

    # Ultrasonic top electronics pod (beveled machined chamfer cylinder)
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.062, depth=0.075, location=(0.0, 0.0, 0.115), rotation=(0.0, 0.0, math.radians(22.5)))
    s1_pod = bpy.context.active_object
    s1_pod.name = "Sensor1_Electronics_Pod"
    bev = s1_pod.modifiers.new("Bevel", "BEVEL"); bev.width = 0.006; bev.segments = 3
    s1_pod.data.materials.append(mat_titanium)
    for c in list(s1_pod.users_collection): c.objects.unlink(s1_pod)
    col_fuel.objects.link(s1_pod); s1_pod.parent = s1_root

    # Glowing cyan strobe ring inside Sensor #1 (pulses ON/OFF cleanly!)
    bpy.ops.mesh.primitive_torus_add(major_segments=40, minor_segments=12, major_radius=0.060, minor_radius=0.011, location=(0.0, 0.0, 0.0), rotation=axis_y_rot)
    s1_scan = bpy.context.active_object
    s1_scan.name = "Sensor1_Cyan_ScanRing"
    s1_scan.data.materials.append(mat_cyan)
    for c in list(s1_scan.users_collection): c.objects.unlink(s1_scan)
    col_fuel.objects.link(s1_scan); s1_scan.parent = s1_root

    # Subtle glowing ultrasonic scan disc plane across pipe
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.055, depth=0.010, location=(0.0, 0.0, 0.0), rotation=axis_y_rot)
    s1_disc = bpy.context.active_object
    s1_disc.name = "Sensor1_Scan_Disc"
    s1_disc.data.materials.append(mat_cyan)
    for c in list(s1_disc.users_collection): c.objects.unlink(s1_disc)
    col_fuel.objects.link(s1_disc); s1_disc.parent = s1_root

    # 7. Secondary 2020 Encrypted FIA Sensor #2 (Y = 1.18, drops down and clamps in Beat 9!)
    s2_root = bpy.data.objects.new("Sensor_FIA_Secondary", None)
    s2_root.location = (0.0, 1.18, cz)
    col_fuel.objects.link(s2_root)
    s2_root.parent = fuel_root

    bpy.ops.mesh.primitive_torus_add(major_segments=40, minor_segments=16, major_radius=0.088, minor_radius=0.030, location=(0.0, 0.0, 0.0), rotation=axis_y_rot)
    s2_body = bpy.context.active_object
    s2_body.name = "Sensor2_Gold_Housing"
    s2_body.data.materials.append(mat_anod_gold)
    for c in list(s2_body.users_collection): c.objects.unlink(s2_body)
    col_fuel.objects.link(s2_body); s2_body.parent = s2_root

    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.062, depth=0.075, location=(0.0, 0.0, 0.115), rotation=(0.0, 0.0, math.radians(22.5)))
    s2_pod = bpy.context.active_object
    s2_pod.name = "Sensor2_Encrypted_Pod"
    bev2 = s2_pod.modifiers.new("Bevel", "BEVEL"); bev2.width = 0.006; bev2.segments = 3
    s2_pod.data.materials.append(mat_anod_dark)
    for c in list(s2_pod.users_collection): c.objects.unlink(s2_pod)
    col_fuel.objects.link(s2_pod); s2_pod.parent = s2_root

    bpy.ops.mesh.primitive_torus_add(major_segments=40, minor_segments=12, major_radius=0.060, minor_radius=0.011, location=(0.0, 0.0, 0.0), rotation=axis_y_rot)
    s2_scan = bpy.context.active_object
    s2_scan.name = "Sensor2_Gold_ScanRing"
    s2_scan.data.materials.append(mat_gold_em)
    for c in list(s2_scan.users_collection): c.objects.unlink(s2_scan)
    col_fuel.objects.link(s2_scan); s2_scan.parent = s2_root


def build_environments(col_studio: bpy.types.Collection, col_track: bpy.types.Collection) -> None:
    """Bright slate workshop cyclorama (RGB 0.24..0.32) + Beat 3 straight-line asphalt strip."""
    # Studio curved floor & bright medium-slate seamless sweep
    bpy.ops.mesh.primitive_plane_add(size=42.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "Studio_Floor"
    mat_floor = make_pbr_tex_mat("Mat_Studio_Floor", TEX_EP15 / "clean_asphalt", base_tint=(0.30, 0.32, 0.36, 1.0), metallic=0.08, rough_mult=0.52, uv_scale=8.0)
    floor.data.materials.append(mat_floor)
    for c in list(floor.users_collection): c.objects.unlink(floor)
    col_studio.objects.link(floor)

    # Curved vertical seamless sweep rising softly behind the car
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=16.5, depth=14.0, location=(0.0, 0.0, 6.9))
    cyc = bpy.context.active_object
    cyc.name = "Studio_Cyclorama"
    bm = bmesh.new()
    bm.from_mesh(cyc.data)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(cyc.data)
    bm.free()
    mat_cyc = bpy.data.materials.new("Mat_Studio_Cyc")
    bsdf = mat_cyc.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.28, 0.31, 0.37, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.88
    cyc.data.materials.append(mat_cyc)
    for c in list(cyc.users_collection): c.objects.unlink(cyc)
    col_studio.objects.link(cyc)

    # Track Strip for Beat 3 high-speed drag pass
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 2.0, 0.002))
    road = bpy.context.active_object
    road.name = "Track_Asphalt"
    road.scale = (14.0, 38.0, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    mat_road = make_pbr_tex_mat("Mat_Track_Asphalt", TEX_EP15 / "clean_asphalt", base_tint=(0.24, 0.25, 0.27, 1.0), metallic=0.0, rough_mult=0.80, uv_scale=12.0)
    road.data.materials.append(mat_road)
    for c in list(road.users_collection): c.objects.unlink(road)
    col_track.objects.link(road)

    # Crisp red/white rumble kerbs flanking track
    mat_kerb_r = bpy.data.materials.new("Mat_Kerb_Red")
    mat_kerb_r.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.78, 0.06, 0.08, 1.0)
    mat_kerb_w = bpy.data.materials.new("Mat_Kerb_White")
    mat_kerb_w.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.90, 0.90, 0.92, 1.0)
    for side in (-1.0, 1.0):
        for i in range(18):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 3.85, -14.0 + i * 2.0, 0.03))
            k = bpy.context.active_object
            k.name = f"Kerb_{'L' if side < 0 else 'R'}_{i}"
            k.scale = (0.65, 1.96, 0.06)
            bpy.ops.object.transform_apply(scale=True)
            k.data.materials.append(mat_kerb_r if i % 2 == 0 else mat_kerb_w)
            for c in list(k.users_collection): c.objects.unlink(k)
            col_track.objects.link(k)


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    col_fer = bpy.data.collections.new("Hero_Ferrari")
    col_mcl = bpy.data.collections.new("Rival_McLaren")
    col_fuel = bpy.data.collections.new("FuelAssembly")
    col_studio = bpy.data.collections.new("Env_Studio")
    col_track = bpy.data.collections.new("Env_Track")
    for c in (col_fer, col_mcl, col_fuel, col_studio, col_track):
        scene.collection.children.link(c)

    # 1. Load Hero Ferrari SF23 (high-detail 0.58 decimation, clean normals, X-ray window shader)
    with bpy.data.libraries.load(str(FER_BLEND), link=False) as (df, dt):
        dt.objects = [o for o in df.objects]
    fer_meshes = []
    fer_wrappers = []
    for o in dt.objects:
        if o is None:
            continue
        col_fer.objects.link(o)
        o.name = f"FER_{o.name}"
        if o.type == "MESH":
            fer_meshes.append(o)
        else:
            fer_wrappers.append(o)
    bpy.context.view_layer.update()
    for o in fer_meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    for w in fer_wrappers:
        bpy.data.objects.remove(w, do_unlink=True)
    apply_all_transforms(fer_meshes)

    for o in fer_meshes:
        decimate_object(o, 0.58)
        clean_sketchfab_mesh(o, weighted_normal=True)

    fer_mat = bpy.data.materials.get("Body_PBR_Material")
    if fer_mat:
        inject_localized_xray_shader(fer_mat)

    fer_root = bpy.data.objects.new("Asset_FerrariSF23", None)
    col_fer.objects.link(fer_root)
    for o in fer_meshes:
        o.parent = fer_root

    # 2. Load Rival McLaren MCL60 for Beat 3 high-speed drag pass
    with bpy.data.libraries.load(str(MCL_BLEND), link=False) as (df, dt):
        dt.objects = [o for o in df.objects]
    mcl_meshes = []
    mcl_wrappers = []
    for o in dt.objects:
        if o is None:
            continue
        col_mcl.objects.link(o)
        o.name = f"MCL_{o.name}"
        if o.type == "MESH":
            mcl_meshes.append(o)
        else:
            mcl_wrappers.append(o)
    bpy.context.view_layer.update()
    for o in mcl_meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    for w in mcl_wrappers:
        bpy.data.objects.remove(w, do_unlink=True)
    apply_all_transforms(mcl_meshes)
    for o in mcl_meshes:
        decimate_object(o, 0.22)
        clean_sketchfab_mesh(o, weighted_normal=True)
    mcl_root = bpy.data.objects.new("Asset_RivalMCL", None)
    col_mcl.objects.link(mcl_root)
    for o in mcl_meshes:
        o.parent = mcl_root
    mcl_root.location = (0.85, 6.2, 0.0)

    # 3. Precision internal fuel assembly + bright workshop & track environments
    build_fuel_sensor_assembly(col_fuel)
    build_environments(col_studio, col_track)

    # 4. World lighting (aerodynamics_workshop 2K EXR, warm key + cool rim)
    world = bpy.data.worlds.new("Ep17_World")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.65
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    hdri_p = TEX_EP15 / "aerodynamics_workshop_2k.exr"
    if hdri_p.exists():
        env.image = bpy.data.images.load(str(hdri_p), check_existing=True)
    out_w = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out_w.inputs["Surface"])

    def add_area(name: str, loc, rot_deg, energy: float, size: float, color):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        scene.collection.objects.link(lo)

    add_area("Key_Warm", (-4.2, -3.5, 4.6), (48, 0, -40), 720.0, 3.2, (1.0, 0.96, 0.90))
    add_area("Fill_Cool", (4.8, -1.8, 3.4), (58, 0, 108), 380.0, 3.8, (0.86, 0.92, 1.0))
    add_area("Rim_Back", (1.2, 5.2, 3.6), (-52, 0, 165), 540.0, 2.8, (1.0, 0.95, 0.92))

    # Default camera placeholder
    cam_d = bpy.data.cameras.new("Cam_Main")
    cam_d.lens = 35.0
    cam_o = bpy.data.objects.new("Cam_Main", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    ASSETS_EP17.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"SAVED KIT: {OUT_BLEND}")


if __name__ == "__main__":
    main()
