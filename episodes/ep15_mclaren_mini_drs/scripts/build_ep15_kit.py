"""
Build ep15_asset_kit.blend for Episode 15 ("McLaren's $100K Self-Opening Wing", v9.0).
Combines Blender-MCP-imported Sketchfab McLaren MCL60 + Ferrari SF23 + Poly Haven 2K HDRI
+ Clean Asphalt 2K + ambientCG Carbon Fiber 2K + BoltFactory precision hardware.
"""
from __future__ import annotations

import math
from pathlib import Path
import bmesh
import bpy
import mathutils

ASSETS_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep15")
MCL_BLEND = ASSETS_DIR / "mcl60_raw.blend"
FER_BLEND = ASSETS_DIR / "sf23_raw.blend"
OUT_BLEND = ASSETS_DIR / "ep15_asset_kit.blend"
TEX_DIR = ASSETS_DIR / "textures"
METAL_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep14\textures\Metal049A")


def clean_sketchfab_mesh(obj: bpy.types.Object, weighted_normal: bool = True) -> None:
    if obj.type != "MESH" or not obj.data:
        return
    mesh = obj.data
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    try:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    except Exception:
        pass
    for poly in mesh.polygons:
        poly.use_smooth = True
    if weighted_normal and "WeightedNormal" not in obj.modifiers:
        wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
        wn.keep_sharp = True
    obj.select_set(False)


def apply_all_transforms(objs: list[bpy.types.Object]) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    if objs:
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.select_all(action="DESELECT")


def separate_rear_wing_flap(obj: bpy.types.Object, y_min: float, y_max: float, z_min: float, new_name: str) -> bpy.types.Object | None:
    """Separate the twin-skin upper DRS flap islands (len 861 & 635) cleanly into their own mesh."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    visited = set()
    flap_verts = set()
    for v in bm.verts:
        if v.index in visited:
            continue
        wv = obj.matrix_world @ v.co
        if wv.y < y_min or wv.z < z_min:
            continue
        stack = [v]
        comp = []
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in visited:
                    visited.add(ov.index)
                    stack.append(ov)
        wpts = [obj.matrix_world @ c.co for c in comp]
        xs = [p.x for p in wpts]
        ys = [p.y for p in wpts]
        zs = [p.z for p in wpts]
        # Match spanning upper DRS flap (full width across X ~[-0.65, +0.65], sitting at top Z)
        if min(xs) < -0.45 and max(xs) > 0.45 and y_min <= min(ys) and max(ys) <= y_max and min(zs) >= z_min:
            for c in comp:
                flap_verts.add(c.index)
    bm.free()

    if not flap_verts:
        print(f"WARNING: No rear wing flap islands found in {obj.name}")
        return None

    # Duplicate mesh, keep only flap_verts on copy, delete flap_verts from original
    flap_obj = obj.copy()
    flap_obj.data = obj.data.copy()
    flap_obj.name = new_name
    obj.users_collection[0].objects.link(flap_obj)

    bm_flap = bmesh.new()
    bm_flap.from_mesh(flap_obj.data)
    bm_flap.verts.ensure_lookup_table()
    to_del_flap = [v for v in bm_flap.verts if v.index not in flap_verts]
    bmesh.ops.delete(bm_flap, geom=to_del_flap, context="VERTS")
    bm_flap.to_mesh(flap_obj.data)
    bm_flap.free()

    bm_orig = bmesh.new()
    bm_orig.from_mesh(obj.data)
    bm_orig.verts.ensure_lookup_table()
    to_del_orig = [v for v in bm_orig.verts if v.index in flap_verts]
    bmesh.ops.delete(bm_orig, geom=to_del_orig, context="VERTS")
    bm_orig.to_mesh(obj.data)
    bm_orig.free()

    print(f"Separated {new_name}: {len(flap_obj.data.vertices)} verts")
    return flap_obj


def add_mini_drs_shapekey(flap_obj: bpy.types.Object) -> None:
    """Create Basis + MiniDRS_Open shape key flexing ONLY outer corners (|X| > 0.115) upward into a Mini-DRS slot gap."""
    flap_obj.shape_key_add(name="Basis", from_mix=False)
    sk = flap_obj.shape_key_add(name="MiniDRS_Open", from_mix=False)

    hinge_y, hinge_z = 2.215, 1.025
    for i, v in enumerate(flap_obj.data.vertices):
        x, y, z = v.co.x, v.co.y, v.co.z
        ax = abs(x)
        if ax <= 0.115:
            w_x = 0.0
        else:
            t = min(1.0, (ax - 0.115) / 0.44)
            w_x = t * t * (3.0 - 2.0 * t)  # smoothstep

        # Vector from upper trailing hinge (Y=2.215, Z=1.025)
        dy = y - hinge_y
        dz = z - hinge_z
        # Lift entire outer flap section upward (+Z by +0.058*w_x) + pitch leading lip (-32 deg) & rearward (+0.025*w_x)
        # so BOTH rear and rear-3/4 views clearly see ~55-60mm light-filled outer Mini-DRS gaps while center stays locked!
        ang = math.radians(-32.0) * w_x
        ry = dy * math.cos(ang) - dz * math.sin(ang)
        rz = dy * math.sin(ang) + dz * math.cos(ang)
        new_y = hinge_y + ry + 0.025 * w_x
        new_z = hinge_z + rz + 0.058 * w_x
        sk.data[i].co = (x, new_y, new_z)
    print("Added MiniDRS_Open shape key to", flap_obj.name)


def decimate_object(obj: bpy.types.Object, ratio: float) -> None:
    if obj.type != "MESH" or len(obj.data.polygons) < 4000:
        return
    mod = obj.modifiers.new(name="Decimate", type="DECIMATE")
    mod.ratio = ratio
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)


def make_pbr_tex_mat(name: str, folder: Path, base_tint=(1, 1, 1, 1), metallic=0.0, rough_mult=1.0, uv_scale=4.0):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    def find_img(keys):
        if not folder.exists():
            return None
        for p in folder.iterdir():
            if p.suffix.lower() in (".jpg", ".png") and any(k in p.name.lower() for k in keys):
                return bpy.data.images.load(str(p), check_existing=True)
        return None

    col_img = find_img(["color", "diffuse"])
    if col_img:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = col_img
        tex.projection = "BOX"
        tex.projection_blend = 0.2
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs["B"].default_value = base_tint
        nt.links.new(tex.outputs["Color"], mix.inputs["A"])
        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = base_tint

    r_img = find_img(["rough"])
    if r_img:
        r_img.colorspace_settings.name = "Non-Color"
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = r_img
        tex.projection = "BOX"
        tex.projection_blend = 0.2
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
        m_node = nt.nodes.new("ShaderNodeMath")
        m_node.operation = "MULTIPLY"
        m_node.inputs[1].default_value = rough_mult
        nt.links.new(tex.outputs["Color"], m_node.inputs[0])
        nt.links.new(m_node.outputs["Value"], bsdf.inputs["Roughness"])

    n_img = find_img(["norgl", "normalgl", "normal"])
    if n_img:
        n_img.colorspace_settings.name = "Non-Color"
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = n_img
        tex.projection = "BOX"
        tex.projection_blend = 0.2
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
        nrm = nt.nodes.new("ShaderNodeNormalMap")
        nrm.inputs["Strength"].default_value = 0.55
        nt.links.new(tex.outputs["Color"], nrm.inputs["Color"])
        nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_emissive_mat(name: str, color: tuple[float, float, float, float], strength: float = 4.0, rough: float = 0.2):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Emission Color"].default_value = color
    bsdf.inputs["Emission Strength"].default_value = strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def add_bolt(name: str, col: bpy.types.Collection, loc, rot=(0, 0, 0), scale=0.012, mat=None):
    bpy.ops.mesh.bolt_add(
        align="WORLD",
        location=loc,
        rotation=rot,
        bf_Model_Type="bf_Model_Bolt",
        bf_Head_Type="bf_Head_Hex",
        bf_Bit_Type="bf_Bit_None",
        bf_Shank_Length=0.5,
        bf_Thread_Length=1.0,
    )
    b = bpy.context.active_object
    b.name = name
    b.scale = (scale, scale, scale)
    bpy.ops.object.transform_apply(scale=True)
    for c in list(b.users_collection):
        c.objects.unlink(b)
    col.objects.link(b)
    if mat:
        b.data.materials.append(mat)
    return b


def build_machined_fia_rigs(col_props: bpy.types.Collection, mat_metal, mat_anodized, mat_cyan, mat_green, mat_amber, mat_carbon) -> None:
    """Build precision beveled + BoltFactory-fastened FIA hydraulic load rams, brake rotors, and FIA wing camera."""
    # 1. FIA Hydraulic Load-Test Rams (Beat 4 & Beat 6) — positioned over McLaren rear wing (Y=1.95..2.15, Z=1.03+)
    ram_root = bpy.data.objects.new("Prop_FIA_LoadRig", None)
    col_props.objects.link(ram_root)

    # Overhead machined gantry crossbeam (beveled, non-cube detail)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 2.08, 1.38))
    beam = bpy.context.active_object
    beam.name = "FIA_Gantry_Beam"
    beam.scale = (1.16, 0.085, 0.075)
    bpy.ops.object.transform_apply(scale=True)
    bev = beam.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.008; bev.segments = 3; bev.harden_normals = True
    beam.data.materials.append(mat_metal)
    beam.parent = ram_root
    for c in list(beam.users_collection): c.objects.unlink(beam)
    col_props.objects.link(beam)

    # Twin hydraulic actuators pressing at X=-0.34 (mainplane 1,000 N) and X=+0.34 (upper flap 500 N)
    # Twin hydraulic actuators pressing flush onto wing surfaces (X=-0.30 mainplane & X=+0.30 upper flap)
    for side, x_pos, y_pos, z_pad in [("L", -0.30, 1.98, 0.895), ("R", 0.30, 2.13, 0.985)]:
        # Outer anodized housing cylinder
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.038, depth=0.26, location=(x_pos, y_pos, 1.26))
        cyl = bpy.context.active_object
        cyl.name = f"FIA_Ram_Housing_{side}"
        b = cyl.modifiers.new("Bevel", "BEVEL"); b.width = 0.004; b.segments = 2
        cyl.data.materials.append(mat_anodized)
        cyl.parent = ram_root
        for c in list(cyl.users_collection): c.objects.unlink(cyl)
        col_props.objects.link(cyl)

        # Machined steel load-cell collar
        bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.044, depth=0.036, location=(x_pos, y_pos, 1.13))
        collar = bpy.context.active_object
        collar.name = f"FIA_Ram_Collar_{side}"
        cb = collar.modifiers.new("Bevel", "BEVEL"); cb.width = 0.003; cb.segments = 2
        collar.data.materials.append(mat_metal)
        collar.parent = ram_root
        for c in list(collar.users_collection): c.objects.unlink(collar)
        col_props.objects.link(collar)

        # Chrome piston rod extending all the way down into clevis saddle
        rod_h = max(0.14, 1.14 - z_pad)
        bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.019, depth=rod_h, location=(x_pos, y_pos, z_pad + rod_h * 0.5))
        rod = bpy.context.active_object
        rod.name = f"FIA_Ram_Piston_{side}"
        rod.data.materials.append(mat_metal)
        rod.parent = ram_root
        for c in list(rod.users_collection): c.objects.unlink(rod)
        col_props.objects.link(rod)

        # Chamfered steel clevis load saddle seated flush on the wing
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x_pos, y_pos, z_pad + 0.012))
        pad = bpy.context.active_object
        pad.name = f"FIA_Ram_Pad_{side}"
        pad.scale = (0.13, 0.070, 0.020)
        bpy.ops.object.transform_apply(scale=True)
        pb = pad.modifiers.new("Bevel", "BEVEL"); pb.width = 0.005; pb.segments = 3
        pad.data.materials.append(mat_metal)
        pad.parent = ram_root
        for c in list(pad.users_collection): c.objects.unlink(pad)
        col_props.objects.link(pad)

        # BoltFactory flange bolts securing cylinder to beam
        for bx in (-0.042, 0.042):
            bt = add_bolt(f"FIA_Ram_Bolt_{side}_{bx:.2f}", col_props, (x_pos + bx, y_pos, 1.38), scale=0.008, mat=mat_metal)
            bt.parent = ram_root

    # 2. Incandescent Rear Carbon Brake Discs + Steel Hub Bell + Caliper (Beat 8) — centered inside rear wheels (~X=±0.73, Y=1.545, Z=0.355)
    for side, x_pos in [("L", -0.73), ("R", 0.73)]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.178, depth=0.040, location=(x_pos, 1.545, 0.355), rotation=(0.0, math.pi * 0.5, 0.0))
        rotor = bpy.context.active_object
        rotor.name = f"Prop_Brake_Rotor_{side}"
        rb = rotor.modifiers.new("Bevel", "BEVEL"); rb.width = 0.003; rb.segments = 2
        mat_rotor = make_emissive_mat(f"Mat_BrakeRotor_{side}", (1.0, 0.22, 0.01, 1.0), strength=13.0, rough=0.35)
        rotor.data.materials.append(mat_rotor)
        for c in list(rotor.users_collection): c.objects.unlink(rotor)
        col_props.objects.link(rotor)

        # Dark machined steel center hub bell (preserves world transform cleanly on parenting!)
        bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.105, depth=0.068, location=(x_pos, 1.545, 0.355), rotation=(0.0, math.pi * 0.5, 0.0))
        hub = bpy.context.active_object
        hub.name = f"Prop_Brake_Hub_{side}"
        hb = hub.modifiers.new("Bevel", "BEVEL"); hb.width = 0.004; hb.segments = 2
        hub.data.materials.append(mat_carbon)
        mw_h = hub.matrix_world.copy()
        hub.parent = rotor
        hub.matrix_world = mw_h
        for c in list(hub.users_collection): c.objects.unlink(hub)
        col_props.objects.link(hub)

        # Machined billet brake caliper straddling upper-front edge
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x_pos, 1.43, 0.455))
        cal = bpy.context.active_object
        cal.name = f"Prop_Brake_Caliper_{side}"
        cal.scale = (0.068, 0.11, 0.095)
        bpy.ops.object.transform_apply(scale=True)
        cb2 = cal.modifiers.new("Bevel", "BEVEL"); cb2.width = 0.006; cb2.segments = 2
        cal.data.materials.append(mat_metal)
        mw_c = cal.matrix_world.copy()
        cal.parent = rotor
        cal.matrix_world = mw_c
        for c in list(cal.users_collection): c.objects.unlink(cal)
        col_props.objects.link(cal)

    # 3. FIA Diagnostic Camera Pod + Mounting Strut + Lens + Tally LED + Black-Ringed Yellow Tracking Dots (Beats 5 & 10)
    cam_pod = bpy.data.objects.new("Prop_FIA_CamPod", None)
    col_props.objects.link(cam_pod)

    # Vertical carbon mounting strut anchoring cam pod onto left engine-cover shoulder (no floating!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.26, 1.44, 0.99))
    strut = bpy.context.active_object
    strut.name = "FIA_Cam_Strut"
    strut.scale = (0.022, 0.048, 0.18)
    bpy.ops.object.transform_apply(scale=True)
    sb = strut.modifiers.new("Bevel", "BEVEL"); sb.width = 0.003; sb.segments = 2
    strut.data.materials.append(mat_carbon)
    strut.parent = cam_pod
    for c in list(strut.users_collection): c.objects.unlink(strut)
    col_props.objects.link(strut)

    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.032, depth=0.18, location=(-0.26, 1.44, 1.08), rotation=(math.pi * 0.5, 0.0, math.radians(-14.0)))
    body = bpy.context.active_object
    body.name = "FIA_Cam_Housing"
    cb = body.modifiers.new("Bevel", "BEVEL"); cb.width = 0.005; cb.segments = 2
    body.data.materials.append(mat_carbon)
    body.parent = cam_pod
    for c in list(body.users_collection): c.objects.unlink(body)
    col_props.objects.link(body)

    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.023, depth=0.020, location=(-0.24, 1.53, 1.08), rotation=(math.pi * 0.5, 0.0, math.radians(-14.0)))
    lens = bpy.context.active_object
    lens.name = "FIA_Cam_Lens"
    lens.data.materials.append(mat_cyan)
    lens.parent = cam_pod
    for c in list(lens.users_collection): c.objects.unlink(lens)
    col_props.objects.link(lens)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.011, location=(-0.215, 1.52, 1.102))
    led = bpy.context.active_object
    led.name = "FIA_Cam_TallyLED"
    led.data.materials.append(make_emissive_mat("Mat_TallyRed", (1.0, 0.12, 0.08, 1.0), strength=18.0))
    led.parent = cam_pod
    for c in list(led.users_collection): c.objects.unlink(led)
    col_props.objects.link(led)

    # High-contrast black-ringed yellow FIA target dots flush atop closed upper flap surface (Beat 10)
    mat_dot_blk = make_emissive_mat("Mat_FIA_DotBlack", (0.02, 0.02, 0.02, 1.0), strength=0.0, rough=0.65)
    mat_dot_y = make_emissive_mat("Mat_FIA_DotYellow", (1.0, 0.88, 0.05, 1.0), strength=3.6, rough=0.25)
    for idx, x_pos in enumerate((-0.44, -0.22, 0.22, 0.44)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.032, depth=0.006, location=(x_pos, 2.132, 1.031), rotation=(math.radians(38.0), 0.0, 0.0))
        ring_blk = bpy.context.active_object
        ring_blk.name = f"FIA_TrackDot_{idx}"
        ring_blk.data.materials.append(mat_dot_blk)
        for c in list(ring_blk.users_collection): c.objects.unlink(ring_blk)
        col_props.objects.link(ring_blk)

        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.020, depth=0.008, location=(0.0, 0.0, 0.0))
        dot = bpy.context.active_object
        dot.name = f"FIA_TrackDotInner_{idx}"
        dot.data.materials.append(mat_dot_y)
        dot.parent = ring_blk
        dot.location = (0.0, 0.0, 0.002)
        dot.rotation_euler = (0.0, 0.0, 0.0)
        for c in list(dot.users_collection): c.objects.unlink(dot)
        col_props.objects.link(dot)

    # 4. Beat 6 Dark Carbon Cutaway Bay + Non-Overlapping 0/45 Carbon-Weave Ply Cutaway Macro Insert (X=0.16..0.50)
    ply_root = bpy.data.objects.new("Prop_CarbonPly_Layers", None)
    col_props.objects.link(ply_root)

    # Recessed dark-carbon cutaway tray seated cleanly atop the closed upper-right wing flap skin (Z=1.026..1.040)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.33, 2.155, 1.025), rotation=(math.radians(38.0), 0.0, 0.0))
    tray_rim = bpy.context.active_object
    tray_rim.name = "Prop_Cutaway_Rim"
    tray_rim.scale = (0.35, 0.110, 0.018)
    bpy.ops.object.transform_apply(scale=True)
    tb = tray_rim.modifiers.new("Bevel", "BEVEL"); tb.width = 0.004; tb.segments = 2
    tray_rim.data.materials.append(mat_cyan)
    tray_rim.parent = ply_root
    for c in list(tray_rim.users_collection): c.objects.unlink(tray_rim)
    col_props.objects.link(tray_rim)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.33, 2.156, 1.029), rotation=(math.radians(38.0), 0.0, 0.0))
    tray_bg = bpy.context.active_object
    tray_bg.name = "Prop_Cutaway_DarkPocket"
    tray_bg.scale = (0.33, 0.095, 0.016)
    bpy.ops.object.transform_apply(scale=True)
    tray_bg.data.materials.append(mat_dot_blk)
    tray_bg.parent = ply_root
    for c in list(tray_bg.users_collection): c.objects.unlink(tray_bg)
    col_props.objects.link(tray_bg)

    # Zone A (inner X=0.18..0.30): 5 rigid 0-deg spanwise green structural fibers seated cleanly atop dark pocket
    for k in range(5):
        frac = (k - 2) * 0.015
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.0026, depth=0.12, location=(0.24, 2.150 + frac * 0.65, 1.039 + frac * 0.78), rotation=(0.0, math.pi * 0.5, 0.0))
        st = bpy.context.active_object
        st.name = f"Ply_0deg_{k}"
        st.data.materials.append(mat_green)
        st.parent = ply_root
        for c in list(st.users_collection): c.objects.unlink(st)
        col_props.objects.link(st)
    # Zone B (outer X=0.33..0.48): diagonal 45-deg compliant cyan weave fibers seated cleanly atop dark pocket
    for k in range(6):
        x0 = 0.34 + k * 0.026
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.0026, depth=0.068, location=(x0, 2.155, 1.041), rotation=(math.radians(38.0), math.radians(40.0), 0.0))
        dg = bpy.context.active_object
        dg.name = f"Ply_45deg_{k}"
        dg.data.materials.append(mat_cyan)
        dg.parent = ply_root
        for c in list(dg.users_collection): c.objects.unlink(dg)
        col_props.objects.link(dg)


def build_aero_ribbons(col_fx: bpy.types.Collection, mat_flow_cyan, mat_flow_red) -> None:
    """Create smooth aerodynamic streamline ribbons (Recipe E) over McLaren rear wing + slot gap + Ferrari wake."""
    # McLaren upper-wing & slot-gap aero ribbons (raised Z=0.97..1.04 so glowing cyan streams shoot cleanly THROUGH lifted outer gap)
    paths = [
        ("Aero_Upper_L", [(-0.42, 0.85, 1.05), (-0.42, 1.55, 1.12), (-0.42, 2.10, 1.16), (-0.42, 2.75, 1.16)], mat_flow_cyan),
        ("Aero_Upper_C", [(0.00, 0.90, 1.08), (0.00, 1.60, 1.14), (0.00, 2.12, 1.18), (0.00, 2.75, 1.18)], mat_flow_cyan),
        ("Aero_Upper_R", [(0.42, 0.85, 1.05), (0.42, 1.55, 1.12), (0.42, 2.10, 1.16), (0.42, 2.75, 1.16)], mat_flow_cyan),
        ("Aero_SlotGap_L1", [(-0.48, 1.72, 0.925), (-0.48, 2.02, 0.972), (-0.48, 2.22, 1.005), (-0.48, 2.85, 1.040)], mat_flow_cyan),
        ("Aero_SlotGap_L2", [(-0.34, 1.72, 0.920), (-0.34, 2.02, 0.968), (-0.34, 2.22, 0.998), (-0.34, 2.85, 1.032)], mat_flow_cyan),
        ("Aero_SlotGap_R1", [(0.34, 1.72, 0.920), (0.34, 2.02, 0.968), (0.34, 2.22, 0.998), (0.34, 2.85, 1.032)], mat_flow_cyan),
        ("Aero_SlotGap_R2", [(0.48, 1.72, 0.925), (0.48, 2.02, 0.972), (0.48, 2.22, 1.005), (0.48, 2.85, 1.040)], mat_flow_cyan),
        ("Aero_Ferrari_DRS", [(-0.42, 8.20, 0.90), (-0.42, 9.10, 0.92), (-0.42, 9.80, 0.93), (-0.42, 10.60, 0.92)], mat_flow_red),
    ]
    for name, pts, mat in paths:
        curve = bpy.data.curves.new(name + "_Curve", type="CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = 0.0075
        curve.bevel_resolution = 3
        curve.extrude = 0.012
        sp = curve.splines.new("NURBS")
        sp.points.add(len(pts) - 1)
        for idx, pt in enumerate(pts):
            sp.points[idx].co = (pt[0], pt[1], pt[2], 1.0)
        sp.use_endpoint_u = True
        obj = bpy.data.objects.new(name, curve)
        col_fx.objects.link(obj)
        obj.data.materials.append(mat)


def main() -> None:
    bpy.ops.wm.read_homefile(use_empty=True)

    col_mcl = bpy.data.collections.new("McLaren_Hero")
    col_fer = bpy.data.collections.new("Ferrari_Rival")
    col_props = bpy.data.collections.new("FIA_Props")
    col_fx = bpy.data.collections.new("Aero_FX")
    for c in (col_mcl, col_fer, col_props, col_fx):
        bpy.context.scene.collection.children.link(c)

    # 1. Append McLaren MCL60 objects from mcl60_raw.blend
    with bpy.data.libraries.load(str(MCL_BLEND), link=False) as (data_from, data_to):
        data_to.objects = [o for o in data_from.objects]
    mcl_meshes = []
    mcl_wrappers = []
    for o in data_to.objects:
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

    # Separate McLaren Upper DRS Flap from MCL_Object_4 (X spanning [-0.62..+0.62], Y in [2.05..2.24], Z >= 0.895)
    mcl_obj4 = bpy.data.objects["MCL_Object_4"]
    mcl_flap = separate_rear_wing_flap(mcl_obj4, y_min=2.05, y_max=2.24, z_min=0.895, new_name="Hero_McLaren_DRS_Flap")
    if mcl_flap:
        add_mini_drs_shapekey(mcl_flap)
        clean_sketchfab_mesh(mcl_flap, weighted_normal=True)

    # Decimate heavy non-rear-wing McLaren chunks BEFORE WeightedNormal
    for o in mcl_meshes:
        if o.name in ("MCL_Object_5", "MCL_Object_6", "MCL_Object_7", "MCL_Object_8", "MCL_Object_9"):
            decimate_object(o, 0.34)
        elif o.name == "MCL_Object_4":
            decimate_object(o, 0.65)
        elif o.name == "MCL_Object_10":
            decimate_object(o, 0.55)
        clean_sketchfab_mesh(o, weighted_normal=True)

    # 2. Append Ferrari SF23 objects from sf23_raw.blend, ground at Y = +6.95m behind McLaren (both face -Y)
    with bpy.data.libraries.load(str(FER_BLEND), link=False) as (data_from, data_to):
        data_to.objects = [o for o in data_from.objects]
    fer_meshes = []
    fer_wrappers = []
    for o in data_to.objects:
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

    fer_obj9 = bpy.data.objects["FER_Object_9"]
    fer_flap = separate_rear_wing_flap(fer_obj9, y_min=2.54, y_max=2.72, z_min=0.77, new_name="Ferrari_DRS_Flap")
    if fer_flap:
        # Lift Ferrari DRS flap visibly wide open (+Z around upper trailing hinge Y=2.685, Z=0.905)
        bm = bmesh.new()
        bm.from_mesh(fer_flap.data)
        pivot = mathutils.Vector((0.0, 2.685, 0.905))
        rot = mathutils.Matrix.Rotation(math.radians(-46.0), 4, "X")
        for v in bm.verts:
            v.co = pivot + (rot @ (v.co - pivot))
        bm.to_mesh(fer_flap.data)
        bm.free()
        clean_sketchfab_mesh(fer_flap, weighted_normal=True)

    for o in fer_meshes:
        decimate_object(o, 0.14)
        clean_sketchfab_mesh(o, weighted_normal=True)

    # Shift Ferrari 6.95m behind McLaren (+Y) and 0.42m left (-X) for overtaking chase silhouette
    fer_root = bpy.data.objects.new("Asset_FerrariSF23", None)
    col_fer.objects.link(fer_root)
    for o in fer_meshes + ([fer_flap] if fer_flap else []):
        o.parent = fer_root
    fer_root.location = (-0.42, 6.95, 0.0)
    bpy.context.view_layer.update()

    # Verify exact world bboxes of both flaps (Basis & MiniDRS_Open=1.0)
    def print_wbb(label, obj):
        pts = [obj.matrix_world @ mathutils.Vector(c) for c in obj.bound_box]
        print(f"BBOX {label}: X=[{min(p.x for p in pts):.3f},{max(p.x for p in pts):.3f}] Y=[{min(p.y for p in pts):.3f},{max(p.y for p in pts):.3f}] Z=[{min(p.z for p in pts):.3f},{max(p.z for p in pts):.3f}]")

    if mcl_flap:
        mcl_flap.data.shape_keys.key_blocks["MiniDRS_Open"].value = 0.0
        bpy.context.view_layer.update()
        print_wbb("McLaren_Flap_Basis", mcl_flap)
        mcl_flap.data.shape_keys.key_blocks["MiniDRS_Open"].value = 1.0
        bpy.context.view_layer.update()
        print_wbb("McLaren_Flap_Open1", mcl_flap)
        mcl_flap.data.shape_keys.key_blocks["MiniDRS_Open"].value = 0.0
    if fer_flap:
        print_wbb("Ferrari_DRS_Flap_Open", fer_flap)

    # 3. Materials & Precision FIA Props + Aero Flow Ribbons
    mat_carbon = make_pbr_tex_mat("Mat_Ep15_Carbon", TEX_DIR / "carbon_2k", base_tint=(0.14, 0.15, 0.17, 1.0), metallic=0.05, rough_mult=0.75, uv_scale=8.0)
    mat_metal = make_pbr_tex_mat("Mat_Ep15_BrushedMetal", METAL_DIR, base_tint=(0.76, 0.79, 0.84, 1.0), metallic=0.94, rough_mult=0.65, uv_scale=3.0)
    mat_anodized = make_pbr_tex_mat("Mat_Ep15_Anodized", METAL_DIR, base_tint=(0.16, 0.24, 0.34, 1.0), metallic=0.88, rough_mult=0.55, uv_scale=3.0)
    mat_cyan = make_emissive_mat("Mat_Aero_Cyan", (0.0, 0.88, 1.0, 1.0), strength=6.5, rough=0.18)
    mat_green = make_emissive_mat("Mat_Test_Green", (0.08, 0.95, 0.42, 1.0), strength=3.2, rough=0.25)
    mat_amber = make_emissive_mat("Mat_Warn_Amber", (1.0, 0.48, 0.04, 1.0), strength=5.0, rough=0.22)
    mat_red = make_emissive_mat("Mat_DRS_Red", (1.0, 0.16, 0.08, 1.0), strength=5.5, rough=0.20)

    build_machined_fia_rigs(col_props, mat_metal, mat_anodized, mat_cyan, mat_green, mat_amber, mat_carbon)
    build_aero_ribbons(col_fx, mat_cyan, mat_red)

    # Load clean_asphalt 2K images so they pack into the blend file
    asph_dir = TEX_DIR / "clean_asphalt"
    if asph_dir.exists():
        for p in asph_dir.iterdir():
            if p.suffix.lower() in (".jpg", ".png"):
                bpy.data.images.load(str(p), check_existing=True)

    # Ensure all images <= 2048px and pack
    for img in bpy.data.images:
        if img.size[0] > 2048 or img.size[1] > 2048:
            sc = 2048.0 / max(img.size[0], img.size[1])
            img.scale(int(round(img.size[0] * sc)), int(round(img.size[1] * sc)))
    bpy.ops.file.pack_all()

    total_mcl = sum(len(o.data.polygons) for o in col_mcl.objects if o.type == "MESH")
    total_fer = sum(len(o.data.polygons) for o in col_fer.objects if o.type == "MESH")
    print(f"EP15_KIT_READY | McLaren={total_mcl} polys | Ferrari={total_fer} polys | Objects={len(bpy.data.objects)}")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))


if __name__ == "__main__":
    main()
