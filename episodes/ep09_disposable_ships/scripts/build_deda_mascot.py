"""
Build reusable stylized-PBR + Comic-Ink 3D Deda Mascot Rig in Blender 5.3 (Cycles OptiX).
Matches @JustDedaClips channel logo & Ep 1 thumbnail identity.
Saves: C:/Users/siham/OneDrive/Desktop/DedaClips/assets/blender/deda_mascot.blend
Renders QA portrait: C:/Users/siham/OneDrive/Desktop/DedaClips/episodes/ep09_disposable_ships/qa/deda_lookdev.png
"""
from __future__ import annotations

import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Vector

OUT_BLEND = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\blender\deda_mascot.blend")
QA_PNG = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep09_disposable_ships\qa\deda_lookdev.png")


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def srgb_to_linear(hex_str: str) -> tuple[float, float, float, float]:
    h = hex_str.lstrip("#")
    vals = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in vals]
    return (lin[0], lin[1], lin[2], 1.0)


def make_principled_mat(
    name: str,
    hex_col: str,
    roughness: float = 0.4,
    metallic: float = 0.0,
    coat: float = 0.0,
    transmission: float = 0.0,
    ior: float = 1.45,
    emission_hex: str | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = srgb_to_linear(hex_col)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if "Transmission Weight" in bsdf.inputs and transmission > 0:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    bsdf.inputs["IOR"].default_value = ior
    if emission_hex and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = srgb_to_linear(emission_hex)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def make_ink_outline_mat(name: str = "Mat_InkOutline", hex_col: str = "#070B14") -> bpy.types.Material:
    """Cycles-safe Inverted-Hull ink outline:
    Solidify with use_flip_normals=True & offset=1.0 puts front-of-shell facing inward (Backfacing=1 -> Transparent)
    and back-of-shell facing camera around the silhouette (Backfacing=0 -> Ink Emission).
    Only visible to Camera Rays so it never blocks lights or casts shadows!
    """
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    lp = nt.nodes.new("ShaderNodeLightPath")

    inv_bf = nt.nodes.new("ShaderNodeMath")
    inv_bf.operation = "SUBTRACT"
    inv_bf.inputs[0].default_value = 1.0

    mult = nt.nodes.new("ShaderNodeMath")
    mult.operation = "MULTIPLY"

    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    emis = nt.nodes.new("ShaderNodeEmission")
    emis.inputs["Color"].default_value = srgb_to_linear(hex_col)
    emis.inputs["Strength"].default_value = 1.0

    mix = nt.nodes.new("ShaderNodeMixShader")

    nt.links.new(geom.outputs["Backfacing"], inv_bf.inputs[1])
    nt.links.new(inv_bf.outputs["Value"], mult.inputs[0])
    nt.links.new(lp.outputs["Is Camera Ray"], mult.inputs[1])
    nt.links.new(mult.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(emis.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def set_smooth(obj: bpy.types.Object) -> None:
    if obj.type != "MESH":
        return
    for p in obj.data.polygons:
        p.use_smooth = True


def add_ink_shell(obj: bpy.types.Object, ink_mat: bpy.types.Material, thickness: float = 0.015) -> None:
    if len(obj.data.materials) == 0:
        return
    obj.data.materials.append(ink_mat)
    mod = obj.modifiers.new(name="InkOutline", type="SOLIDIFY")
    mod.thickness = thickness
    mod.offset = 1.0
    mod.use_rim = False
    mod.use_flip_normals = True
    mod.material_offset = len(obj.data.materials) - 1


def create_uv_sphere(name: str, radius: float, segs: int, rings: int, loc: tuple[float, float, float], scale=(1, 1, 1), mat=None) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = loc
    obj.scale = scale
    set_smooth(obj)
    if mat:
        obj.data.materials.append(mat)
    return obj


def create_curve_tube(
    name: str,
    points: list[tuple[float, float, float]],
    depth: float,
    mat: bpy.types.Material,
    bevel_res: int = 4,
    cyclic: bool = False,
    radii: list[float] | None = None,
) -> bpy.types.Object:
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = depth
    curve.bevel_resolution = bevel_res
    curve.use_fill_caps = True
    spline = curve.splines.new("NURBS")
    spline.points.add(len(points) - 1)
    for idx, pt in enumerate(points):
        spline.points[idx].co = (pt[0], pt[1], pt[2], 1.0)
        if radii:
            spline.points[idx].radius = radii[idx]
    spline.use_endpoint_u = not cyclic
    spline.use_cyclic_u = cyclic
    spline.order_u = min(3, len(points))
    obj = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def build_deda_rig() -> bpy.types.Object:
    col = bpy.data.collections.new("Deda_Asset")
    bpy.context.scene.collection.children.link(col)

    def link_col(obj: bpy.types.Object):
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        col.objects.link(obj)
        return obj

    # Materials matched to dedaclips_channel_logo.jpg
    mat_skin = make_principled_mat("Mat_Deda_Skin", "#F7DCB0", roughness=0.34, coat=0.25)
    mat_suit = make_principled_mat("Mat_Deda_Suit", "#1D5FD6", roughness=0.45)
    mat_suit_dark = make_principled_mat("Mat_Deda_SuitDark", "#123C8C", roughness=0.48)
    mat_shirt = make_principled_mat("Mat_Deda_Shirt", "#F4F7FC", roughness=0.42)
    mat_tie = make_principled_mat("Mat_Deda_Tie", "#E2921A", roughness=0.32, coat=0.18)
    mat_frame = make_principled_mat("Mat_Deda_Glasses", "#D88919", roughness=0.22, metallic=0.22, coat=0.35)
    mat_lens = make_principled_mat("Mat_Deda_Lens", "#FFF5DE", roughness=0.05, transmission=0.90, ior=1.46)
    mat_sclera = make_principled_mat("Mat_Deda_EyeWhite", "#FFFFFF", roughness=0.18)
    mat_dark = make_principled_mat("Mat_Deda_InkFeatures", "#0A0E18", roughness=0.28)
    mat_button = make_principled_mat("Mat_Deda_Button", "#0F172A", roughness=0.25, metallic=0.2)
    mat_spark = make_principled_mat("Mat_Deda_Spark", "#FFD84D", roughness=0.1, emission_hex="#FFC72C", emission_strength=6.0)
    mat_pants = make_principled_mat("Mat_Deda_Pants", "#0F244D", roughness=0.50)
    mat_shoes = make_principled_mat("Mat_Deda_Shoes", "#0A0F1A", roughness=0.28, coat=0.2)
    mat_teeth = make_principled_mat("Mat_Deda_Teeth", "#F8FAFC", roughness=0.2)
    mat_mouth_in = make_principled_mat("Mat_Deda_MouthIn", "#450A0A", roughness=0.6)
    mat_crowbar_red = make_principled_mat("Mat_Crowbar_Red", "#DC2626", roughness=0.28, metallic=0.35)
    mat_crowbar_steel = make_principled_mat("Mat_Crowbar_Steel", "#E2E8F0", roughness=0.18, metallic=0.94)
    mat_ink = make_ink_outline_mat("Mat_InkOutline", "#070B14")

    # Root empty at sole of shoes (Z=0.0 is ground contact!)
    root = link_col(bpy.data.objects.new("Deda_Root", None))
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.25

    # Torso pivot above legs
    torso_ctrl = link_col(bpy.data.objects.new("Deda_Torso_Ctrl", None))
    torso_ctrl.parent = root
    torso_ctrl.location = (0, 0, 0.56)

    # Stylized Suit Legs & Rounded Shoes resting cleanly at Z=0.00!
    for side in (-1, 1):
        tag = "L" if side < 0 else "R"
        leg = link_col(create_curve_tube(
            f"Deda_Leg_{tag}",
            [(side * 0.14, 0.0, 0.62), (side * 0.145, -0.01, 0.34), (side * 0.15, -0.01, 0.09)],
            depth=0.105,
            mat=mat_pants,
            radii=[1.05, 0.96, 0.88],
        ))
        add_ink_shell(leg, mat_ink, thickness=0.011)
        leg.parent = root

        shoe = link_col(create_uv_sphere(
            f"Deda_Shoe_{tag}",
            0.125, 22, 14,
            (side * 0.15, -0.055, 0.065),
            scale=(0.82, 1.35, 0.52),
            mat=mat_shoes,
        ))
        add_ink_shell(shoe, mat_ink, thickness=0.009)
        shoe.parent = root

    # Suit Torso (smooth tailored quad blazer — flatter chest so shirt/tie/lapels sit proud)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.02, 0.36))
    torso = link_col(bpy.context.active_object)
    torso.name = "Deda_Torso"
    torso.scale = (0.68, 0.38, 0.78)
    bpy.ops.object.transform_apply(scale=True)
    bm = bmesh.new()
    bm.from_mesh(torso.data)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=3, use_grid_fill=True)
    for v in bm.verts:
        t_z = (v.co.z + 0.03) / 0.78
        if t_z < 0.35:
            w_scale = 0.88 + 0.12 * (t_z / 0.35)
        else:
            w_scale = 1.0 + 0.10 * ((t_z - 0.35) / 0.65)
        v.co.x *= w_scale
        v.co.y *= (0.94 if t_z < 0.35 else 1.0)
        r_xy = math.hypot(v.co.x / 0.36, (v.co.y - 0.02) / 0.19)
        if r_xy > 1.0:
            v.co.x /= r_xy * 0.94
            v.co.y = 0.02 + (v.co.y - 0.02) / (r_xy * 0.94)
    bm.to_mesh(torso.data)
    bm.free()
    sub = torso.modifiers.new("Subdiv", "SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    set_smooth(torso)
    torso.data.materials.append(mat_suit)
    add_ink_shell(torso, mat_ink, thickness=0.015)
    torso.parent = torso_ctrl

    # White Shirt Front V-Panel (cleanly tucked inside lapels)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.175, 0.56))
    shirt = link_col(bpy.context.active_object)
    shirt.name = "Deda_Shirt"
    shirt.scale = (0.25, 0.06, 0.40)
    bpy.ops.object.transform_apply(scale=True)
    sub_s = shirt.modifiers.new("Subdiv", "SUBSURF")
    sub_s.levels = 2
    sub_s.render_levels = 2
    set_smooth(shirt)
    shirt.data.materials.append(mat_shirt)
    shirt.parent = torso_ctrl

    # Crisp Shirt Collar Flaps
    for side in (-1, 1):
        col_flap = link_col(create_curve_tube(
            f"Deda_Collar_{'L' if side < 0 else 'R'}",
            [(side * 0.12, -0.15, 0.75), (side * 0.09, -0.22, 0.69), (side * 0.02, -0.225, 0.72)],
            depth=0.026,
            mat=mat_shirt,
            radii=[0.8, 1.0, 0.7],
        ))
        add_ink_shell(col_flap, mat_ink, thickness=0.005)
        col_flap.parent = torso_ctrl

    # Suit Lapels (local-origin curves so Y-scale doesn't push inside torso!)
    for side in (-1, 1):
        lap = link_col(create_curve_tube(
            f"Deda_Lapel_{'L' if side < 0 else 'R'}",
            [
                (side * 0.16, 0.05, 0.75),
                (side * 0.17, -0.02, 0.60),
                (side * 0.10, -0.03, 0.45),
                (side * 0.015, -0.025, 0.31),
            ],
            depth=0.044,
            mat=mat_suit,
            radii=[0.85, 1.25, 1.0, 0.65],
        ))
        lap.location = (0, -0.215, 0)
        lap.scale = (1.0, 0.48, 1.0)
        add_ink_shell(lap, mat_ink, thickness=0.008)
        lap.parent = torso_ctrl

    # Gold Necktie (Knot + Full Visible Blade in front of shirt)
    tie_knot = link_col(create_uv_sphere("Deda_TieKnot", 0.056, 20, 14, (0, -0.238, 0.675), scale=(1.05, 0.58, 0.95), mat=mat_tie))
    add_ink_shell(tie_knot, mat_ink, thickness=0.007)
    tie_knot.parent = torso_ctrl

    tie_blade = link_col(create_curve_tube(
        "Deda_TieBlade",
        [(0, 0.0, 0.64), (0, -0.015, 0.47), (0, 0.005, 0.28)],
        depth=0.052,
        mat=mat_tie,
        radii=[0.65, 1.15, 0.22],
    ))
    tie_blade.location = (0, -0.242, 0)
    tie_blade.scale = (1.15, 0.35, 1.0)
    add_ink_shell(tie_blade, mat_ink, thickness=0.008)
    tie_blade.parent = torso_ctrl

    # Buttons
    for bz in (0.23, 0.10):
        btn = link_col(create_uv_sphere(f"Deda_Button_{bz}", 0.022, 16, 10, (0, -0.205, bz), scale=(1.0, 0.4, 1.0), mat=mat_button))
        btn.parent = torso_ctrl

    # Neck
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.11, depth=0.18, location=(0, -0.02, 0.78))
    neck = link_col(bpy.context.active_object)
    neck.name = "Deda_Neck"
    set_smooth(neck)
    neck.data.materials.append(mat_skin)
    add_ink_shell(neck, mat_ink, thickness=0.009)
    neck.parent = torso_ctrl

    # Head Pivot
    head_ctrl = link_col(bpy.data.objects.new("Deda_Head_Ctrl", None))
    head_ctrl.parent = torso_ctrl
    head_ctrl.location = (0, -0.02, 1.24)

    # Signature Glossy Bald Ovoid Head
    head = link_col(create_uv_sphere("Deda_Head", 0.46, 48, 32, (0, 0, 0), scale=(1.03, 0.96, 1.09), mat=mat_skin))
    add_ink_shell(head, mat_ink, thickness=0.016)
    head.parent = head_ctrl

    # Subtle Ears
    for side in (-1, 1):
        ear = link_col(create_uv_sphere(
            f"Deda_Ear_{'L' if side < 0 else 'R'}",
            0.095, 20, 14,
            (side * 0.45, 0.02, -0.04),
            scale=(0.45, 0.72, 1.05),
            mat=mat_skin,
        ))
        add_ink_shell(ear, mat_ink, thickness=0.010)
        ear.parent = head_ctrl

    # Eyes (Sclera + Pupil + Specular Catchlight)
    for side in (-1, 1):
        tag = "L" if side < 0 else "R"
        ex = side * 0.145
        ey = -0.405
        ez = 0.025
        eye = link_col(create_uv_sphere(f"Deda_Eye_{tag}", 0.072, 24, 16, (ex, ey, ez), scale=(0.95, 0.48, 1.15), mat=mat_sclera))
        eye.parent = head_ctrl
        pupil = link_col(create_uv_sphere(f"Deda_Pupil_{tag}", 0.040, 20, 14, (ex + side * 0.005, ey - 0.025, ez), scale=(0.90, 0.45, 1.15), mat=mat_dark))
        pupil.parent = head_ctrl
        catch = link_col(create_uv_sphere(f"Deda_Catch_{tag}", 0.012, 12, 8, (ex - 0.015, ey - 0.040, ez + 0.022), scale=(1.0, 0.5, 1.0), mat=mat_sclera))
        catch.parent = head_ctrl

    # Expressive Eyebrows (Individual pivot controls)
    for side in (-1, 1):
        tag = "L" if side < 0 else "R"
        b_ctrl = link_col(bpy.data.objects.new(f"Deda_Brow_{tag}_Ctrl", None))
        b_ctrl.parent = head_ctrl
        b_ctrl.location = (side * 0.16, -0.41, 0.17)
        brow = link_col(create_curve_tube(
            f"Deda_Brow_{tag}",
            [(side * -0.095, 0.02, -0.01), (0, 0.0, 0.025), (side * 0.095, 0.02, -0.015)],
            depth=0.023,
            mat=mat_dark,
            radii=[0.7, 1.1, 0.65],
        ))
        brow.scale = (1.0, 0.65, 1.0)
        brow.parent = b_ctrl

    # Cheeky Smirk Mouth (default visible) + Shocked Mouth (hidden by default)
    mouth_smile = link_col(create_curve_tube(
        "Deda_Mouth_Smile",
        [(-0.15, -0.39, -0.16), (-0.05, -0.43, -0.195), (0.06, -0.43, -0.19), (0.17, -0.37, -0.125)],
        depth=0.015,
        mat=mat_dark,
        radii=[0.55, 1.0, 1.0, 0.65],
    ))
    mouth_smile.parent = head_ctrl

    mouth_shock = link_col(create_curve_tube(
        "Deda_Mouth_Shock",
        [(-0.08, -0.42, -0.18), (0.0, -0.43, -0.12), (0.08, -0.42, -0.18), (0.0, -0.41, -0.25)],
        depth=0.016,
        mat=mat_dark,
        cyclic=True,
    ))
    mouth_shock.parent = head_ctrl
    mouth_shock.hide_render = True
    mouth_shock.hide_viewport = True

    # Wide Cheeky Grin Mouth with white teeth (for Shot 1 & Thumbnail high-energy hook!)
    mouth_grin_grp = link_col(bpy.data.objects.new("Deda_Mouth_WideGrin", None))
    mouth_grin_grp.parent = head_ctrl
    grin_bg = link_col(create_uv_sphere("Deda_GrinBg", 0.13, 24, 16, (0, -0.395, -0.17), scale=(1.25, 0.45, 0.62), mat=mat_mouth_in))
    grin_bg.parent = mouth_grin_grp
    grin_teeth = link_col(create_uv_sphere("Deda_GrinTeeth", 0.11, 22, 12, (0, -0.415, -0.145), scale=(1.15, 0.38, 0.32), mat=mat_teeth))
    grin_teeth.parent = mouth_grin_grp
    grin_lip = link_col(create_curve_tube(
        "Deda_GrinOutline",
        [(-0.16, -0.39, -0.14), (0.0, -0.43, -0.12), (0.16, -0.39, -0.14), (0.12, -0.40, -0.23), (0.0, -0.42, -0.25), (-0.12, -0.40, -0.23)],
        depth=0.012,
        mat=mat_dark,
        cyclic=True,
    ))
    grin_lip.parent = mouth_grin_grp
    for o in [mouth_grin_grp] + list(mouth_grin_grp.children_recursive):
        o.hide_render = True
        o.hide_viewport = True

    # Iconic Amber Rectangular Glasses
    glasses_grp = link_col(bpy.data.objects.new("Deda_Glasses", None))
    glasses_grp.parent = head_ctrl
    glasses_grp.location = (0, -0.445, 0.025)

    for side in (-1, 1):
        tag = "L" if side < 0 else "R"
        cx = side * 0.162
        w, h = 0.122, 0.072
        rim_pts = [
            (cx - w, 0.012, h),
            (cx, 0.0, h + 0.008),
            (cx + w, 0.012, h),
            (cx + w, 0.012, -h),
            (cx, 0.0, -h - 0.006),
            (cx - w, 0.012, -h),
        ]
        rim = link_col(create_curve_tube(f"Deda_GlassRim_{tag}", rim_pts, depth=0.020, mat=mat_frame, cyclic=True))
        rim.scale = (1.0, 0.8, 1.0)
        add_ink_shell(rim, mat_ink, thickness=0.005)
        rim.parent = glasses_grp

        # Thin Lens Plane
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(cx, 0.01, 0))
        lens = link_col(bpy.context.active_object)
        lens.name = f"Deda_GlassLens_{tag}"
        lens.rotation_euler = (math.radians(90), 0, 0)
        lens.scale = (w * 1.92, h * 1.92, 1.0)
        lens.data.materials.append(mat_lens)
        lens.parent = glasses_grp

        # Temple Arm wrapping back to ear
        arm = link_col(create_curve_tube(
            f"Deda_GlassArm_{tag}",
            [(cx + side * w, 0.018, 0.03), (side * 0.44, 0.25, 0.02), (side * 0.47, 0.47, -0.02)],
            depth=0.014,
            mat=mat_frame,
        ))
        add_ink_shell(arm, mat_ink, thickness=0.004)
        arm.parent = glasses_grp

    # Nose Bridge
    bridge = link_col(create_curve_tube(
        "Deda_GlassBridge",
        [(-0.045, 0.0, 0.028), (0.0, -0.012, 0.036), (0.045, 0.0, 0.028)],
        depth=0.017,
        mat=mat_frame,
    ))
    add_ink_shell(bridge, mat_ink, thickness=0.004)
    bridge.parent = glasses_grp

    # Arms + Stylized Hands (seamless shoulder tucked cleanly into torso)
    def build_arm(side: int):
        tag = "L" if side < 0 else "R"
        shoulder = link_col(bpy.data.objects.new(f"Deda_Shoulder_{tag}_Ctrl", None))
        shoulder.parent = torso_ctrl
        shoulder.location = (side * 0.27, 0.0, 0.59)

        # Upper + Forearm sleeve (starts slightly inside torso for zero gap)
        sleeve = link_col(create_curve_tube(
            f"Deda_Sleeve_{tag}",
            [(side * -0.04, 0.01, 0.02), (side * 0.14, -0.02, -0.14), (side * 0.16, -0.16, -0.31), (side * 0.11, -0.24, -0.37)],
            depth=0.105,
            mat=mat_suit,
            radii=[1.10, 0.98, 0.90, 0.86],
        ))
        add_ink_shell(sleeve, mat_ink, thickness=0.011)
        sleeve.parent = shoulder

        # White shirt cuff
        cuff = link_col(create_curve_tube(
            f"Deda_Cuff_{tag}",
            [(side * 0.11, -0.23, -0.36), (side * 0.10, -0.27, -0.39)],
            depth=0.088,
            mat=mat_shirt,
        ))
        add_ink_shell(cuff, mat_ink, thickness=0.008)
        cuff.parent = shoulder

        # Hand Pivot
        hand_ctrl = link_col(bpy.data.objects.new(f"Deda_Hand_{tag}_Ctrl", None))
        hand_ctrl.parent = shoulder
        hand_ctrl.location = (side * 0.10, -0.30, -0.41)

        palm = link_col(create_uv_sphere(f"Deda_Palm_{tag}", 0.082, 20, 14, (0, 0, 0), scale=(0.95, 1.08, 0.65), mat=mat_skin))
        add_ink_shell(palm, mat_ink, thickness=0.008)
        palm.parent = hand_ctrl

        # Fingers (Thumb + 4 fingers neatly joined into palm)
        thumb = link_col(create_curve_tube(
            f"Deda_Thumb_{tag}",
            [(side * -0.055, -0.01, 0.0), (side * -0.095, -0.065, 0.015)],
            depth=0.025,
            mat=mat_skin,
            radii=[1.05, 0.85],
        ))
        add_ink_shell(thumb, mat_ink, thickness=0.005)
        thumb.parent = hand_ctrl

        for fi, fx in enumerate([-0.045, -0.015, 0.015, 0.045]):
            finger = link_col(create_curve_tube(
                f"Deda_Finger_{tag}_{fi}",
                [(fx, -0.04, 0.0), (fx, -0.115, -0.015)],
                depth=0.020,
                mat=mat_skin,
                radii=[1.05, 0.85],
            ))
            add_ink_shell(finger, mat_ink, thickness=0.004)
            finger.parent = hand_ctrl

        return shoulder, hand_ctrl

    sh_l, hand_l = build_arm(-1)
    sh_r, hand_r = build_arm(1)

    # Pose Right Arm raised forward & slightly outward (+Z swings right arm outward +X!)
    sh_r.rotation_euler = (math.radians(-62), math.radians(-10), math.radians(34))
    sh_l.rotation_euler = (math.radians(-12), math.radians(8), math.radians(-6))

    # Forged Hooked Iron & Red Crowbar prop attached to Hand_R (+Z rotates J-hook OUTWARD away from head!)
    crowbar_grp = link_col(bpy.data.objects.new("Deda_Prop_Crowbar", None))
    crowbar_grp.parent = hand_r
    crowbar_grp.location = (0.02, -0.07, 0.01)
    crowbar_grp.rotation_euler = (math.radians(12), math.radians(-10), math.radians(86))

    # Main chunky hexagonal red shaft + dramatic 150-degree J-hook bend
    bar_shaft = link_col(create_curve_tube(
        "Crowbar_Shaft",
        [(0, 0, -0.26), (0, 0, 0.34), (0, -0.06, 0.48), (0, -0.19, 0.49), (0, -0.27, 0.39)],
        depth=0.036,
        mat=mat_crowbar_red,
        radii=[0.95, 1.02, 1.08, 1.05, 0.85],
    ))
    add_ink_shell(bar_shaft, mat_ink, thickness=0.007)
    bar_shaft.parent = crowbar_grp

    # Flattened silver-steel split claw fork at hooked top + chisel pry tip at bottom
    for side in (-1, 1):
        claw = link_col(create_curve_tube(
            f"Crowbar_Claw_{side}",
            [(side * 0.016, -0.25, 0.41), (side * 0.028, -0.32, 0.31)],
            depth=0.018,
            mat=mat_crowbar_steel,
            radii=[0.95, 0.25],
        ))
        add_ink_shell(claw, mat_ink, thickness=0.005)
        claw.parent = crowbar_grp

    chisel_tip = link_col(create_curve_tube(
        "Crowbar_Chisel",
        [(0, 0.0, -0.24), (0, -0.04, -0.35)],
        depth=0.032,
        mat=mat_crowbar_steel,
        radii=[1.0, 0.35],
    ))
    chisel_tip.scale = (1.35, 0.45, 1.0)
    add_ink_shell(chisel_tip, mat_ink, thickness=0.006)
    chisel_tip.parent = crowbar_grp

    # Signature 4-point Golden Sparkle Prop (for Shot 6 finger-up pose)
    bpy.ops.mesh.primitive_circle_add(vertices=8, radius=0.09, fill_type="NGON", location=(0.0, -0.18, 0.08))
    spark = link_col(bpy.context.active_object)
    spark.name = "Deda_Prop_Sparkle"
    bm = bmesh.new()
    bm.from_mesh(spark.data)
    for idx, v in enumerate(bm.verts):
        if idx % 2 == 1:
            v.co *= 0.28
    bm.to_mesh(spark.data)
    bm.free()
    spark.rotation_euler = (math.radians(90), 0, 0)
    spark.data.materials.append(mat_spark)
    spark.parent = hand_r
    spark.hide_render = True
    spark.hide_viewport = True

    # Subtle cheeky eyebrow raise default
    brow_r = bpy.data.objects["Deda_Brow_R_Ctrl"]
    brow_r.location.z += 0.045
    brow_r.rotation_euler = (0, math.radians(-10), 0)

    return root


def configure_cycles_gpu(res_x: int = 720, res_y: int = 720, samples: int = 24) -> None:
    scene = bpy.context.scene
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
                    print(f"[Cycles] GPU={backend} ({devs[0].name})")
                    break
            except Exception:
                pass
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.transparent_max_bounces = 16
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


def render_lookdev_qa() -> None:
    scene = bpy.context.scene
    # Deep navy radial studio world
    world = bpy.data.worlds.new("LookdevWorld")
    scene.world = world
    nt = world.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = srgb_to_linear("#162133")
    bg.inputs["Strength"].default_value = 0.85

    # Warm amber key + cool rim + radial warm backlight matching logo
    def add_light(name, kind, loc, rot_deg, energy, color_hex, size=1.5):
        ld = bpy.data.lights.new(name, type=kind)
        ld.energy = energy
        ld.color = srgb_to_linear(color_hex)[:3]
        if kind == "AREA":
            ld.size = size
        elif kind == "POINT":
            ld.shadow_soft_size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return lo

    add_light("Key_Warm", "AREA", (-2.1, -2.5, 2.8), (52, 0, -36), 190.0, "#FFE5B4", 2.0)
    add_light("Fill_Cool", "AREA", (2.4, -2.1, 1.8), (68, 0, 48), 55.0, "#7DD3FC", 2.5)
    add_light("Rim_Amber", "AREA", (1.2, 1.8, 2.5), (-55, 0, 150), 165.0, "#FFB74D", 1.8)
    add_light("Back_Glow", "POINT", (0.0, 1.6, 1.75), (0, 0, 0), 220.0, "#E07A18", 0.9)

    cam_data = bpy.data.cameras.new("LookdevCam")
    cam_data.lens = 50.0
    cam = bpy.data.objects.new("LookdevCam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0.40, -4.15, 1.40)
    direction = Vector((0.0, -0.05, 1.15)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    configure_cycles_gpu(720, 720, 24)
    QA_PNG.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(QA_PNG)
    bpy.ops.render.render(write_still=True)


def main() -> None:
    clear_scene()
    build_deda_rig()
    OUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"[deda_mascot] Saved blend -> {OUT_BLEND}")
    render_lookdev_qa()
    print(f"[deda_mascot] Rendered QA -> {QA_PNG}")


if __name__ == "__main__":
    main()
