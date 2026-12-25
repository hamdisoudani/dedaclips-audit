"""
Build ep18_asset_kit.blend for Episode 18 ("Why $40K Tesla Doors Got Banned").
Fixed millimeter-exact geometry:
- Clears glTF Y-up empties with CLEAR_KEEP_TRANSFORM before scaling cm->m + lifting wheels to z=0.
- DOOR_LR outer skin: X=-0.962, inner skin: X=-0.876, Y=[-1.277, -0.191], hinge=(-0.92, -0.19, 0.85)
- DOOR_LF outer skin: X=-0.941, inner skin: X=-0.770, Y=[-0.245, +0.992], hinge=(-0.92, +0.99, 0.85)
- Rotating hinge pivots around -Z swings doors cleanly OUTWARD (-X).
- Door interior cards sit cleanly INSIDE the door shell in sleek dark charcoal (#16181D).
- Pocket, rubber mat, glowing orange emergency cable, and yellow warning sticker sit on the +X inner face.
"""
from __future__ import annotations

import math
from pathlib import Path
import bpy
import mathutils

ASSETS_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep18")
GLB_PATH = ASSETS_DIR / "tesla_model_y_2026.glb"
TEX_DIR = ASSETS_DIR / "textures"
OUT_BLEND = ASSETS_DIR / "ep18_asset_kit.blend"


def make_bsdf_mat(name: str, color=(0.8, 0.8, 0.8, 1.0), metallic=0.0, roughness=0.35,
                  coat=0.0, emission=None, em_strength=0.0, alpha=1.0, trans=0.0) -> bpy.types.Material:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.05
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = trans
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = em_strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_image_mat(name: str, img_path: Path, roughness=0.32, em_strength=0.30) -> bpy.types.Material:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(img_path), check_existing=True)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs and em_strength > 0:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = em_strength
    bsdf.inputs["Roughness"].default_value = roughness
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_xray_paint_mat(name: str = "Mat_Door_XRay") -> bpy.types.Material:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    red = nt.nodes.new("ShaderNodeBsdfPrincipled")
    red.inputs["Base Color"].default_value = (0.58, 0.008, 0.016, 1.0)
    red.inputs["Metallic"].default_value = 0.72
    red.inputs["Roughness"].default_value = 0.13
    if "Coat Weight" in red.inputs:
        red.inputs["Coat Weight"].default_value = 1.0
        red.inputs["Coat Roughness"].default_value = 0.03
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    trans.inputs["Color"].default_value = (0.94, 0.97, 1.0, 1.0)
    glow = nt.nodes.new("ShaderNodeEmission")
    glow.inputs["Color"].default_value = (0.18, 0.78, 1.0, 1.0)
    glow.inputs["Strength"].default_value = 2.8
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.28
    xray_mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lw.outputs["Facing"], xray_mix.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], xray_mix.inputs[1])
    nt.links.new(glow.outputs["Emission"], xray_mix.inputs[2])
    main_mix = nt.nodes.new("ShaderNodeMixShader")
    main_mix.name = "XRayMix"
    main_mix.inputs["Fac"].default_value = 0.0
    nt.links.new(red.outputs["BSDF"], main_mix.inputs[1])
    nt.links.new(xray_mix.outputs["Shader"], main_mix.inputs[2])
    nt.links.new(main_mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def clean_mesh(obj: bpy.types.Object) -> None:
    if obj.type != "MESH" or not obj.data:
        return
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    try:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    except Exception:
        pass
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.select_set(False)


def add_box(name: str, size: tuple[float, float, float], loc: tuple[float, float, float],
            mat: bpy.types.Material, parent: bpy.types.Object | None = None, bevel: float = 0.008) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel > 0:
        bv = obj.modifiers.new("Bevel", "BEVEL")
        bv.width = bevel
        bv.segments = 2
    obj.data.materials.append(mat)
    if parent:
        mw = obj.matrix_world.copy()
        obj.parent = parent
        obj.matrix_world = mw
    return obj


def add_curve_wire(name: str, points: list[tuple[float, float, float]], radius: float,
                   mat: bpy.types.Material, parent: bpy.types.Object | None = None) -> bpy.types.Object:
    cd = bpy.data.curves.new(name + "_Crv", "CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = radius
    cd.bevel_resolution = 6
    sp = cd.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for i, (x, y, z) in enumerate(points):
        sp.points[i].co = (x, y, z, 1.0)
    obj = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    if parent:
        mw = obj.matrix_world.copy()
        obj.parent = parent
        obj.matrix_world = mw
    return obj


def add_uv_plane(name: str, size_x: float, size_y: float, loc: tuple[float, float, float],
                 rot_euler: tuple[float, float, float], mat: bpy.types.Material,
                 parent: bpy.types.Object | None = None) -> bpy.types.Object:
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc, rotation=rot_euler)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (size_x, size_y, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    obj.data.materials.append(mat)
    if parent:
        mw = obj.matrix_world.copy()
        obj.parent = parent
        obj.matrix_world = mw
    return obj


def build_showroom() -> None:
    m_floor = bpy.data.materials.new("Mat_Showroom_Floor")
    nt = m_floor.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (12.0, 12.0, 1.0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(TEX_DIR / "tex_showroom_floor.png"), check_existing=True)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.22
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.55
        bsdf.inputs["Coat Roughness"].default_value = 0.12
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bpy.ops.mesh.primitive_plane_add(size=52.0, location=(0.0, 0.0, 0.0))
    fl = bpy.context.active_object
    fl.name = "Showroom_Floor"
    fl.data.materials.append(m_floor)

    m_wall = make_bsdf_mat("Mat_Showroom_Wall", (0.87, 0.90, 0.94, 1.0), metallic=0.04, roughness=0.42)
    m_pillar = make_bsdf_mat("Mat_Showroom_Pillar", (0.28, 0.32, 0.38, 1.0), metallic=0.68, roughness=0.26)
    m_softbox = make_bsdf_mat("Mat_Softbox_Emit", (1.0, 1.0, 1.0, 1.0), emission=(1.0, 1.0, 1.0, 1.0), em_strength=13.0)
    m_strip = make_bsdf_mat("Mat_Strip_Emit", (1.0, 0.98, 0.95, 1.0), emission=(1.0, 0.97, 0.92, 1.0), em_strength=9.0)

    for nm, sz, lc in [
        ("Wall_Back", (42.0, 0.3, 8.5), (0.0, 11.8, 4.25)),
        ("Wall_Rear", (42.0, 0.3, 8.5), (0.0, -11.8, 4.25)),
        ("Wall_Right", (0.3, 24.0, 8.5), (10.8, 0.0, 4.25)),
        ("Wall_Left", (0.3, 24.0, 8.5), (-10.8, 0.0, 4.25)),
        ("Ceiling", (24.0, 24.0, 0.3), (0.0, 0.0, 6.2)),
    ]:
        add_box(nm, sz, lc, m_wall, bevel=0.0)

    for x in (-6.6, 6.6):
        for y in (-7.5, -2.5, 2.5, 7.5):
            add_box(f"Pillar_{x}_{y}", (0.36, 0.36, 6.2), (x, y, 3.1), m_pillar, bevel=0.02)

    for idx, y in enumerate((-3.2, 0.0, 3.2)):
        add_box(f"Softbox_Top_{idx}", (4.4, 0.95, 0.08), (0.0, y, 5.15), m_softbox, bevel=0.01)
    for idx, y in enumerate((-2.0, 2.0)):
        add_box(f"Softbox_SideL_{idx}", (0.12, 3.4, 1.6), (-5.4, y, 2.35), m_strip, bevel=0.01)

    # Aligned GB 48001-2026 sign + bezel frame (lifted slightly so roof never covers text!)
    m_gb = make_image_mat("Mat_GB_Sign", TEX_DIR / "tex_gb_sign.png", roughness=0.22, em_strength=0.45)
    frame = add_box("Sign_GB48001_Frame", (3.76, 0.09, 1.94), (3.1, 5.5, 3.05), m_pillar, bevel=0.02)
    sign_face = add_uv_plane("Sign_GB48001", 3.58, 1.78, (3.1, 5.445, 3.05), (math.radians(90), 0.0, 0.0), m_gb)
    mw = sign_face.matrix_world.copy()
    sign_face.parent = frame
    sign_face.matrix_world = mw
    frame.rotation_euler = (0.0, 0.0, math.radians(-22))

    # Crisp 3-point Area Lights
    bpy.ops.object.light_add(type="AREA", location=(-4.2, -2.5, 3.9))
    l1 = bpy.context.active_object
    l1.name = "Key_Light"
    l1.data.energy = 720.0
    l1.data.shape = "RECTANGLE"
    l1.data.size = 4.0
    l1.data.size_y = 1.6
    l1.data.color = (1.0, 0.99, 0.97)
    l1.rotation_euler = (math.radians(52), 0.0, math.radians(-58))

    bpy.ops.object.light_add(type="AREA", location=(4.2, 3.5, 3.2))
    l2 = bpy.context.active_object
    l2.name = "Rim_Light"
    l2.data.energy = 450.0
    l2.data.shape = "RECTANGLE"
    l2.data.size = 4.2
    l2.data.size_y = 1.2
    l2.data.color = (0.86, 0.93, 1.0)
    l2.rotation_euler = (math.radians(60), 0.0, math.radians(135))

    bpy.ops.object.light_add(type="AREA", location=(0.0, -5.0, 2.4))
    l3 = bpy.context.active_object
    l3.name = "Back_Fill"
    l3.data.energy = 280.0
    l3.data.size = 5.0
    l3.data.color = (0.95, 0.97, 1.0)
    l3.rotation_euler = (math.radians(72), 0.0, 0.0)


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    world = bpy.data.worlds.new("World_Showroom")
    bpy.context.scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.78, 0.82, 0.88, 1.0)
        bg.inputs["Strength"].default_value = 0.72

    build_showroom()

    # Import 2026 Tesla Model Y Juniper GLB & FLATTEN all glTF parent empties cleanly!
    bpy.ops.import_scene.gltf(filepath=str(GLB_PATH))
    bpy.ops.object.select_all(action="DESELECT")
    car_meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and not any(k in o.name for k in ("Showroom", "Wall_", "Ceiling", "Pillar_", "Softbox_", "Sign_"))]
    for o in car_meshes:
        o.select_set(True)
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    for o in list(bpy.context.scene.objects):
        if o.type == "EMPTY":
            bpy.data.objects.remove(o, do_unlink=True)
    # Convert cm -> meters & lift wheels squarely onto z=0.00, THEN apply transforms cleanly!
    for o in car_meshes:
        o.location = (o.location.x * 0.01, o.location.y * 0.01, o.location.z * 0.01 + 0.72)
        o.scale = (o.scale.x * 0.01, o.scale.y * 0.01, o.scale.z * 0.01)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    for o in car_meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = car_meshes[0]
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.select_all(action="DESELECT")

    # Materials
    m_red = make_bsdf_mat("Mat_Tesla_UltraRed", (0.58, 0.008, 0.016, 1.0), metallic=0.72, roughness=0.13, coat=1.0)
    m_xray = make_xray_paint_mat("Mat_Door_XRay")
    m_glass = make_bsdf_mat("Mat_Tesla_Glass", (0.05, 0.08, 0.11, 1.0), metallic=0.08, roughness=0.04, coat=1.0, alpha=0.45, trans=0.52)
    m_black = make_bsdf_mat("Mat_Tesla_TrimBlack", (0.038, 0.042, 0.050, 1.0), metallic=0.35, roughness=0.28)
    m_rubber = make_bsdf_mat("Mat_Tire_Rubber", (0.03, 0.033, 0.038, 1.0), metallic=0.0, roughness=0.72)
    m_alloy = make_bsdf_mat("Mat_Wheel_Alloy", (0.60, 0.63, 0.68, 1.0), metallic=0.92, roughness=0.20)
    m_lb_front = make_bsdf_mat("Mat_LightBar_Front", (1.0, 1.0, 1.0, 1.0), emission=(0.96, 0.98, 1.0, 1.0), em_strength=16.0)
    m_lb_rear = make_bsdf_mat("Mat_LightBar_Rear", (1.0, 0.05, 0.05, 1.0), emission=(1.0, 0.08, 0.06, 1.0), em_strength=14.0)

    m_handle = make_bsdf_mat("Mat_Flush_Handle", (0.05, 0.055, 0.065, 1.0), metallic=0.85, roughness=0.18,
                             emission=(0.0, 0.85, 1.0, 1.0), em_strength=3.0)
    m_wire = make_bsdf_mat("Mat_12V_Wire", (0.0, 0.78, 1.0, 1.0), metallic=0.25, roughness=0.20,
                           emission=(0.0, 0.88, 1.0, 1.0), em_strength=6.5)
    m_cable_org = make_bsdf_mat("Mat_Emergency_Cable", (1.0, 0.36, 0.02, 1.0), metallic=0.55, roughness=0.22,
                                emission=(1.0, 0.44, 0.04, 1.0), em_strength=9.5)
    m_lever_grn = make_bsdf_mat("Mat_Front_Lever_Green", (0.06, 0.92, 0.36, 1.0), metallic=0.30, roughness=0.20,
                                emission=(0.08, 1.0, 0.38, 1.0), em_strength=6.5)
    m_mat_blk = make_bsdf_mat("Mat_Rubber_Pocket_Mat", (0.055, 0.060, 0.072, 1.0), metallic=0.05, roughness=0.72)
    m_card = make_bsdf_mat("Mat_Door_Interior", (0.085, 0.092, 0.108, 1.0), metallic=0.08, roughness=0.46)
    m_pocket = make_bsdf_mat("Mat_Pocket_Recess", (0.04, 0.045, 0.055, 1.0), metallic=0.08, roughness=0.55)
    m_latch = make_bsdf_mat("Mat_Solenoid_Latch", (0.72, 0.76, 0.82, 1.0), metallic=0.92, roughness=0.18,
                            emission=(0.0, 0.76, 1.0, 1.0), em_strength=2.2)
    m_sticker = make_image_mat("Mat_Emergency_Sticker", TEX_DIR / "tex_emergency_sticker.png", roughness=0.24, em_strength=0.65)
    m_bat_lbl = make_image_mat("Mat_12V_Label", TEX_DIR / "tex_12v_label.png", roughness=0.24, em_strength=0.65)
    m_scan = make_bsdf_mat("Mat_Ban_ScanPlane", (1.0, 0.12, 0.10, 1.0), emission=(1.0, 0.10, 0.10, 1.0),
                           em_strength=4.5, alpha=0.26, trans=0.74)

    for obj in car_meshes:
        clean_mesh(obj)
        nm = obj.name.lower()
        for slot in obj.material_slots:
            mn = (slot.material.name if slot.material else "").lower()
            if "paint" in mn:
                slot.material = m_xray if ("door_lr" in nm) else m_red
            elif "glass" in mn and "headlight" not in mn:
                slot.material = m_glass
            elif "rubber" in mn:
                slot.material = m_rubber
            elif "iron" in mn:
                slot.material = m_alloy
            elif "front_white_light" in mn or "light_bar_front" in nm or "headlight" in nm:
                slot.material = m_lb_front
            elif "back_red_light" in mn or "light_bar_rear" in nm or "tail_led" in nm:
                slot.material = m_lb_rear
            elif "black" in mn:
                slot.material = m_black

    # Clean world-aligned hinge pivots for Left Front & Left Rear doors!
    door_lf = bpy.data.objects["door_lf_dummy_mesh"]
    door_lr = bpy.data.objects["door_lr_dummy_mesh"]

    piv_lf = bpy.data.objects.new("Door_LF_Hinge", None)
    piv_lf.location = (-0.91, 0.99, 0.85)
    bpy.context.collection.objects.link(piv_lf)
    bpy.context.view_layer.update()
    mw = door_lf.matrix_world.copy()
    door_lf.parent = piv_lf
    door_lf.matrix_world = mw

    piv_lr = bpy.data.objects.new("Door_LR_Hinge", None)
    piv_lr.location = (-0.92, -0.19, 0.85)
    bpy.context.collection.objects.link(piv_lr)
    bpy.context.view_layer.update()
    mw = door_lr.matrix_world.copy()
    door_lr.parent = piv_lr
    door_lr.matrix_world = mw

    # --- REAR LEFT DOOR RIG (flush outer skin=-0.962, inner skin=-0.876, Y=[-1.277,-0.191]) ---
    # Exterior flush handle sitting right ON outer skin!
    add_box("Handle_LR", (0.024, 0.21, 0.044), (-0.958, -0.96, 1.00), m_handle, parent=piv_lr, bevel=0.008)
    # Dark charcoal interior trim backing tucked cleanly INSIDE outer door skin (X=-0.875..-0.835)
    add_box("DoorCard_LR", (0.040, 0.88, 0.56), (-0.855, -0.74, 0.72), m_card, parent=piv_lr, bevel=0.012)
    # Sleek sculpted armrest + electronic push button on INNER +X face (X=-0.82)
    add_box("Armrest_LR", (0.065, 0.52, 0.055), (-0.815, -0.68, 0.86), m_pocket, parent=piv_lr, bevel=0.014)
    add_box("Btn_LR", (0.030, 0.072, 0.024), (-0.805, -0.52, 0.895), m_handle, parent=piv_lr, bevel=0.006)
    # Solenoid electric latch inside rear edge of door (X=-0.90)
    add_box("Latch_LR", (0.055, 0.13, 0.12), (-0.90, -1.14, 0.94), m_latch, parent=piv_lr, bevel=0.01)
    # 12V wire running INSIDE door cavity (X=-0.905) from hinge -> button -> solenoid latch
    add_curve_wire("Wire_12V_LR", [
        (-0.91, -0.22, 0.82),
        (-0.905, -0.42, 0.87),
        (-0.885, -0.52, 0.90),
        (-0.90, -0.82, 0.95),
        (-0.90, -1.12, 0.94),
    ], 0.011, m_wire, parent=piv_lr)

    # Car-side 12V battery & wire (tucked cleanly inside front left fender line, never floating outside!)
    add_box("Battery_12V", (0.34, 0.24, 0.18), (-0.52, 1.56, 0.72), m_black, bevel=0.012)
    add_uv_plane("Battery_12V_Label", 0.30, 0.15, (-0.52, 1.56, 0.815), (0.0, 0.0, math.radians(-90)), m_bat_lbl)
    add_curve_wire("Wire_12V_Car", [
        (-0.56, 1.44, 0.72),
        (-0.82, 1.12, 0.68),
        (-0.86, 0.38, 0.66),
        (-0.90, -0.20, 0.80),
    ], 0.012, m_wire)

    # REAR DOOR POCKET on INNER +X face (visible cleanly when rear door swings open -58°!)
    add_box("Pocket_LR_Bottom", (0.11, 0.48, 0.032), (-0.79, -0.74, 0.50), m_pocket, parent=piv_lr, bevel=0.008)
    add_box("Pocket_LR_Wall", (0.024, 0.48, 0.17), (-0.738, -0.74, 0.575), m_card, parent=piv_lr, bevel=0.006)
    # Bright glowing ORANGE braided emergency escape cable + pull ring inside pocket bottom!
    add_curve_wire("Cable_LR", [
        (-0.89, -1.12, 0.91),
        (-0.84, -0.96, 0.68),
        (-0.79, -0.82, 0.59),
        (-0.785, -0.66, 0.615),
    ], 0.011, m_cable_org, parent=piv_lr)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.044, minor_radius=0.011, location=(-0.782, -0.64, 0.625),
                                     rotation=(0.0, math.radians(15), 0.0))
    ring = bpy.context.active_object
    ring.name = "Cable_Ring_LR"
    ring.data.materials.append(m_cable_org)
    mw = ring.matrix_world.copy()
    ring.parent = piv_lr
    ring.matrix_world = mw

    # Liftable black rubber pocket mat lying FLAT inside the pocket over the orange cable!
    mat_piv = bpy.data.objects.new("Mat_LR_Pivot", None)
    mat_piv.location = (-0.79, -0.94, 0.585)
    bpy.context.collection.objects.link(mat_piv)
    bpy.context.view_layer.update()
    mw = mat_piv.matrix_world.copy()
    mat_piv.parent = piv_lr
    mat_piv.matrix_world = mw
    add_box("Mat_LR", (0.095, 0.42, 0.014), (-0.79, -0.74, 0.585), m_mat_blk, parent=mat_piv, bevel=0.004)

    # Yellow/black emergency warning sticker mounted squarely on INNER +X door card RIGHT next to pocket (100% unobstructed!)
    sticker = add_uv_plane("Sticker_LR", 0.36, 0.18, (-0.822, -0.70, 0.76),
                           (math.radians(90), 0.0, math.radians(90)), m_sticker, parent=piv_lr)
    sticker.scale = (0.001, 0.001, 0.001)

    # Separate animated drop-down rear window glass slab (matching door_lr Y=[-1.10,-0.34])
    add_box("Glass_Drop_LR", (0.014, 0.68, 0.40), (-0.86, -0.72, 1.24), m_glass, parent=piv_lr, bevel=0.003)

    # --- FRONT LEFT DOOR RIG (outer skin=-0.941, inner=-0.770, Y=[-0.245,+0.992]) ---
    add_box("Handle_LF", (0.024, 0.21, 0.044), (-0.942, 0.02, 0.99), m_handle, parent=piv_lf, bevel=0.008)
    add_box("DoorCard_LF", (0.040, 0.94, 0.56), (-0.845, 0.34, 0.72), m_card, parent=piv_lf, bevel=0.012)
    add_box("Armrest_LF", (0.068, 0.54, 0.055), (-0.805, 0.32, 0.86), m_pocket, parent=piv_lf, bevel=0.014)
    add_box("Switches_LF", (0.042, 0.18, 0.028), (-0.798, 0.26, 0.896), m_black, parent=piv_lf, bevel=0.005)
    # Bright glowing GREEN manual mechanical lever right beside the window switches (facing +X!)
    add_box("Lever_LF", (0.046, 0.145, 0.040), (-0.792, 0.46, 0.922), m_lever_grn, parent=piv_lf, bevel=0.008)

    # --- FULL-CAR GHOST RECALL FLEET (Beat 6: 2.98M recall scale!) ---
    m_ghost = make_bsdf_mat("Mat_Ghost_Recall", (0.78, 0.83, 0.90, 1.0), metallic=0.35, roughness=0.25,
                            alpha=0.32, trans=0.30, emission=(0.55, 0.74, 1.0, 1.0), em_strength=0.35)
    copy_src = [bpy.data.objects[n] for n in ("body_mesh", "door_lf_dummy_mesh", "door_rf_dummy_mesh", "door_lr_dummy_mesh", "door_rr_dummy_mesh", "bonnet_dummy_mesh", "boot_dummy_mesh", "wheels_mesh", "wheels.001_mesh")]
    for gi, (gx, gy) in enumerate([(-2.8, 2.2), (2.8, 2.2), (-2.8, -3.2), (2.8, -3.2), (0.0, -5.6)]):
        groot = bpy.data.objects.new(f"Ghost_Y_{gi}", None)
        bpy.context.collection.objects.link(groot)
        for src in copy_src:
            cp = src.copy()
            cp.data = src.data.copy()
            cp.parent = groot
            cp.matrix_world = src.matrix_world.copy()
            cp.data.materials.clear()
            cp.data.materials.append(m_ghost)
            bpy.context.collection.objects.link(cp)
        groot.location = (gx, gy, 0.0)
        groot.hide_render = True
        groot.hide_viewport = True
        for ch in groot.children:
            ch.hide_render = True
            ch.hide_viewport = True

    # --- GB 48001-2026 RED SCAN PLANE (Beat 8) ---
    scan = add_box("ScanPlane_Ban", (0.032, 3.3, 2.15), (-1.18, -0.35, 1.15), m_scan, bevel=0.0)
    scan.hide_render = True
    scan.hide_viewport = True

    # Cycles OptiX + AgX - Punchy + Motion Blur
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPTIX"
    sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    sc.cycles.samples = 24
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.035
    sc.cycles.max_bounces = 6
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 4
    sc.cycles.transmission_bounces = 4
    sc.cycles.transparent_max_bounces = 6
    sc.render.resolution_x = 1080
    sc.render.resolution_y = 1920
    sc.render.fps = 24
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.35
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    sc.view_settings.exposure = -0.05

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"SAVED CLEAN KIT: {OUT_BLEND}")


if __name__ == "__main__":
    main()
