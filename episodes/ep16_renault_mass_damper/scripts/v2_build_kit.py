"""
Build Unified @t4ctix Blender 5.3 Kit for Ep 16 v2:
  c:/Users/siham/OneDrive/Desktop/DedaClips/assets/3d/ep16/ep16_v2_kit.blend
Executed inside live Blender 5.3 via MCP execute_blender_code (or headless blender -b -P).
- Normalizes imported Sketchfab Car_R26 (2006 Renault R26) and Car_F2006 (2006 Ferrari F2006)
  to face +Y, centered X=0, lowest wheel resting cleanly on Z=0.0.
- Applies unified @t4ctix materials:
  - Mat_R26_WireframeSweep: obsidian metallic clearcoat + World-Y white-hot CAD wireframe reveal
    controlled by node group value Sweep_Y (no MANIFOLD Booleans!).
  - Mat_F2006_DarkCrimson: ultra-dark satin crimson-black with sharp clearcoat highlights.
  - Mat_Tyre_Rubber / Mat_Wheel_Accent / Mat_Carbon_Dark.
- Builds MassDamper_Assembly inside the exact measured R26 nosecone cavity:
  - Slotted dark steel housing + glowing white-gold 9kg tungsten core + twin helical springs
    + external animated white CAD airflow ribbons + 3D front-tyre kerb blocks.
- Builds PointsGraph_3D (2006 championship lead curve +25 -> Aug 22 Ban -> 0 TIED).
- Configures Floor_ShadowCatcher, 3-point sculptural lighting, Cycles OPTIX 24 spp, AgX Punchy,
  and Blender 5.3 alpha-preserving Bloom compositor.
- Renders 4 1080x1920 lookdev stills and measures sec/frame.
"""
import math
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

KIT_PATH = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep16\ep16_v2_kit.blend")
V2_QA = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep16_renault_mass_damper\v2_qa")
KIT_PATH.parent.mkdir(parents=True, exist_ok=True)
V2_QA.mkdir(parents=True, exist_ok=True)


def world_bounds(col):
    pts = []
    for o in col.objects:
        if o.type == "MESH" and not o.hide_render:
            mw = o.matrix_world
            for v in o.data.vertices:
                pts.append(mw @ v.co)
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    return (min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs))


def normalize_car(col_name: str, root_prefix: str):
    col = bpy.data.collections.get(col_name)
    if not col:
        raise RuntimeError(f"Missing collection {col_name}")
    # Hide static duplicate blur discs/shields so wheels & bodywork stay razor-sharp
    for o in col.objects:
        n_low = o.name.lower()
        mat_names = "".join(m.name.lower() for m in o.data.materials if m) if o.type == "MESH" else ""
        if "blur" in n_low or "blur" in mat_names or "placeholder" in mat_names or "fershield" in mat_names:
            o.hide_viewport = True
            o.hide_render = True

    roots = [o for o in col.objects if o.parent is None]
    if not roots:
        raise RuntimeError(f"No root empty in {col_name}")
    root = roots[0]

    # Preserve Sketchfab's GLTF Y-up -> Z-up rotation (-90 deg X) + 180 deg Z so nose faces +Y!
    root.rotation_mode = "XYZ"
    root.rotation_euler = Euler((-math.pi / 2.0, 0.0, math.pi), "XYZ")
    root.location = Vector((0.0, 0.0, 0.0))
    bpy.context.view_layer.update()

    xb, yb, zb = world_bounds(col)
    # Self-verify orientation: must be ~4.6m long along Y and ~1.1m tall along Z
    if (zb[1] - zb[0]) > 2.0 or (yb[1] - yb[0]) < 3.5:
        root.rotation_euler = Euler((0.0, 0.0, math.pi), "XYZ")
        bpy.context.view_layer.update()
        xb, yb, zb = world_bounds(col)
    # Verify front nose (+Y) has lower Z than rear wing (-Y); if reversed, flip Z by 180 deg
    pts_front = [o.matrix_world @ v.co for o in col.objects if o.type == "MESH" and not o.hide_render for v in o.data.vertices]
    max_z_pos_y = max(p.z for p in pts_front if p.y > yb[1] - 0.4)
    max_z_neg_y = max(p.z for p in pts_front if p.y < yb[0] + 0.4)
    if max_z_pos_y > max_z_neg_y:
        root.rotation_euler.z += math.pi
        bpy.context.view_layer.update()
        xb, yb, zb = world_bounds(col)

    cx = 0.5 * (xb[0] + xb[1])
    cy = 0.5 * (yb[0] + yb[1])
    root.location = Vector((-cx, -cy, -zb[0]))
    bpy.context.view_layer.update()

    xb, yb, zb = world_bounds(col)
    print(f"Normalized {col_name}: X=[{xb[0]:.3f},{xb[1]:.3f}] Y=[{yb[0]:.3f},{yb[1]:.3f}] Z=[{zb[0]:.3f},{zb[1]:.3f}]")
    return root, xb, yb, zb


def make_principled(name: str, base_color, metallic=0.0, roughness=0.35, coat=0.0, coat_r=0.08, spec=0.5):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = coat_r
    bsdf.inputs["Specular IOR Level"].default_value = spec
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_emission(name: str, color, strength=4.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1.0)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_wireframe_sweep_material():
    """Obsidian metallic clearcoat + world-Y white-hot CAD wireframe reveal controlled by node Sweep_Y."""
    mat = bpy.data.materials.get("Mat_R26_WireframeSweep") or bpy.data.materials.new("Mat_R26_WireframeSweep")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])

    # Global Sweep_Y control node (set keyframe/value in Python per shot; default 10.0 = solid obsidian)
    val_sweep = nt.nodes.new("ShaderNodeValue")
    val_sweep.name = "Sweep_Y"
    val_sweep.label = "Sweep_Y"
    val_sweep.outputs[0].default_value = 10.0

    # Smooth 0.04m transition across Sweep_Y:
    # For Y < Sweep_Y -> solid obsidian (fac=0)
    # For Y > Sweep_Y -> glowing white wireframe over transparent (fac=1)
    add_lo = nt.nodes.new("ShaderNodeMath")
    add_lo.operation = "SUBTRACT"
    add_lo.inputs[1].default_value = 0.025
    nt.links.new(val_sweep.outputs[0], add_lo.inputs[0])

    add_hi = nt.nodes.new("ShaderNodeMath")
    add_hi.operation = "ADD"
    add_hi.inputs[1].default_value = 0.025
    nt.links.new(val_sweep.outputs[0], add_hi.inputs[0])

    map_cut = nt.nodes.new("ShaderNodeMapRange")
    map_cut.clamp = True
    nt.links.new(sep.outputs["Y"], map_cut.inputs["Value"])
    nt.links.new(add_lo.outputs[0], map_cut.inputs["From Min"])
    nt.links.new(add_hi.outputs[0], map_cut.inputs["From Max"])

    # Bright white scan-plane laser line right at Sweep_Y (width ~0.022m)
    sub_beam = nt.nodes.new("ShaderNodeMath")
    sub_beam.operation = "SUBTRACT"
    nt.links.new(sep.outputs["Y"], sub_beam.inputs[0])
    nt.links.new(val_sweep.outputs[0], sub_beam.inputs[1])
    abs_beam = nt.nodes.new("ShaderNodeMath")
    abs_beam.operation = "ABSOLUTE"
    nt.links.new(sub_beam.outputs[0], abs_beam.inputs[0])
    map_beam = nt.nodes.new("ShaderNodeMapRange")
    map_beam.clamp = True
    map_beam.inputs["From Min"].default_value = 0.0
    map_beam.inputs["From Max"].default_value = 0.018
    map_beam.inputs["To Min"].default_value = 1.0
    map_beam.inputs["To Max"].default_value = 0.0
    nt.links.new(abs_beam.outputs[0], map_beam.inputs["Value"])

    # Solid obsidian shader with Layer Weight subtle dark steel rim
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.30
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.012, 0.012, 0.016, 1.0)
    ramp.color_ramp.elements[1].color = (0.075, 0.078, 0.090, 1.0)
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])

    bsdf_solid = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf_solid.inputs["Metallic"].default_value = 0.82
    bsdf_solid.inputs["Roughness"].default_value = 0.22
    bsdf_solid.inputs["Coat Weight"].default_value = 0.92
    bsdf_solid.inputs["Coat Roughness"].default_value = 0.05
    nt.links.new(ramp.outputs["Color"], bsdf_solid.inputs["Base Color"])

    # Wireframe + Transparent shader for revealed zone
    wire = nt.nodes.new("ShaderNodeWireframe")
    wire.use_pixel_size = False
    wire.inputs["Size"].default_value = 0.0022
    em_wire = nt.nodes.new("ShaderNodeEmission")
    em_wire.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    em_wire.inputs["Strength"].default_value = 7.0
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix_wire = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(wire.outputs["Fac"], mix_wire.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix_wire.inputs[1])
    nt.links.new(em_wire.outputs["Emission"], mix_wire.inputs[2])

    # Mix Solid vs Wireframe across Sweep_Y
    mix_sweep = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(map_cut.outputs["Result"], mix_sweep.inputs["Fac"])
    nt.links.new(bsdf_solid.outputs["BSDF"], mix_sweep.inputs[1])
    nt.links.new(mix_wire.outputs["Shader"], mix_sweep.inputs[2])

    # Add blazing white scan beam line at Sweep_Y
    em_beam = nt.nodes.new("ShaderNodeEmission")
    em_beam.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    em_beam.inputs["Strength"].default_value = 14.0
    mix_beam = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(map_beam.outputs["Result"], mix_beam.inputs["Fac"])
    nt.links.new(mix_sweep.outputs["Shader"], mix_beam.inputs[1])
    nt.links.new(em_beam.outputs["Emission"], mix_beam.inputs[2])

    nt.links.new(mix_beam.outputs["Shader"], out.inputs["Surface"])
    return mat


def make_ferrari_dark_crimson():
    mat = bpy.data.materials.get("Mat_F2006_DarkCrimson") or bpy.data.materials.new("Mat_F2006_DarkCrimson")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.25
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.042, 0.001, 0.002, 1.0)
    ramp.color_ramp.elements[1].color = (0.145, 0.005, 0.008, 1.0)
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.14
    bsdf.inputs["Roughness"].default_value = 0.24
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.05
    bsdf.inputs["Specular IOR Level"].default_value = 0.55
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def decimate_heavy_meshes(col_name: str):
    col = bpy.data.collections[col_name]
    for o in col.objects:
        if o.type == "MESH" and not o.hide_render:
            bpy.context.view_layer.objects.active = o
            o.select_set(True)
            try:
                bpy.ops.mesh.customdata_custom_splitnormals_clear()
            except Exception:
                pass
            o.select_set(False)
            for p in o.data.polygons:
                p.use_smooth = True
            if len(o.data.polygons) > 25000:
                mod = o.modifiers.new(name="DecimateFast", type="DECIMATE")
                mod.ratio = 0.42
                bpy.context.view_layer.objects.active = o
                o.select_set(True)
                bpy.ops.object.modifier_apply(modifier=mod.name)
                o.select_set(False)


R26_GROUPS = {
    "tyre": {"Object_11", "Object_22", "Object_23", "Object_24", "Object_25"},
    "hub": {"Object_14", "Object_16", "Object_20", "Object_21", "Object_26", "Object_31"},
    "carbon": {"Object_6", "Object_13", "Object_15", "Object_17", "Object_29", "Object_30", "Object_32"},
    "light": {"Object_8", "Object_9"},
    "body": {"Object_4", "Object_5", "Object_7", "Object_10", "Object_12", "Object_27", "Object_28", "Object_33"},
}

F2006_GROUPS = {
    "tyre": {"Object_17.001", "Object_25.001", "Object_26.001", "Object_27.001", "Object_28.001"},
    "hub": {"Object_11.001", "Object_22.001", "Object_24.001"},
    "carbon": {"Object_6.001", "Object_10.001", "Object_12.001", "Object_19.001", "Object_20.001", "Object_33.001", "Object_35"},
    "light": {"Object_14.001", "Object_16.001"},
    "body": {"Object_4.001", "Object_5.001", "Object_7.001", "Object_8.001", "Object_9.001", "Object_15.001", "Object_18.001", "Object_34", "Object_36"},
}


def apply_car_materials(col_name: str, body_mat, tyre_mat, carbon_mat, hub_mat, white_em):
    col = bpy.data.collections[col_name]
    groups = R26_GROUPS if col_name == "Car_R26" else F2006_GROUPS
    mat_map = {
        "tyre": tyre_mat,
        "hub": hub_mat,
        "carbon": carbon_mat,
        "light": white_em,
        "body": body_mat,
    }
    for o in col.objects:
        if o.type != "MESH" or o.hide_render:
            continue
        target_mat = body_mat
        for kind, names in groups.items():
            if o.name in names:
                target_mat = mat_map[kind]
                break
        for idx in range(len(o.material_slots)):
            o.material_slots[idx].material = target_mat
        if len(o.material_slots) == 0:
            o.data.materials.append(target_mat)


def measure_r26_nose_cavity():
    """Measure exact center inside the R26 nosecone (~1.15m..1.65m Y) after normalization."""
    col = bpy.data.collections["Car_R26"]
    pts = []
    for o in col.objects:
        if o.type == "MESH" and not o.hide_render:
            mstr = "".join(m.name for m in o.data.materials if m)
            if "WireframeSweep" in mstr or "Carbon" in mstr:
                mw = o.matrix_world
                for v in o.data.vertices:
                    p = mw @ v.co
                    if 1.15 <= p.y <= 1.75 and abs(p.x) < 0.22 and p.z > 0.12:
                        pts.append(p)
    # Measure Z center strictly inside narrow nose tip band (abs(X)<0.10, Y=[1.45..1.95])
    pts_tip = [p for p in pts if abs(p.x) < 0.10 and 1.45 <= p.y <= 1.95 and 0.16 <= p.z <= 0.50]
    if pts_tip:
        cy = 1.68
        cz = 0.5 * (min(p.z for p in pts_tip) + max(p.z for p in pts_tip))
        print(f"Measured R26 narrow nose tip (Y=[1.45..1.95]): Z=[{min(p.z for p in pts_tip):.3f}, {max(p.z for p in pts_tip):.3f}] -> center=(0, {cy:.3f}, {cz:.3f})")
    else:
        cy, cz = 1.68, 0.30
    return Vector((0.0, cy, cz))


def create_helix_spring(name: str, col, radius: float, height: float, turns: float, wire_r: float, mat):
    """Build procedural 3D helical spring mesh with origin at bottom Z=0 -> height."""
    curve_data = bpy.data.curves.new(name + "_curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = wire_r
    curve_data.bevel_resolution = 4
    sp = curve_data.splines.new("POLY")
    steps = int(turns * 24) + 1
    sp.points.add(steps - 1)
    for i in range(steps):
        u = i / (steps - 1)
        ang = u * turns * 2.0 * math.pi
        sp.points[i].co = (radius * math.cos(ang), radius * math.sin(ang), u * height, 1.0)
    obj = bpy.data.objects.new(name, curve_data)
    col.objects.link(obj)
    obj.data.materials.append(mat)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.view_layer.objects.active
    obj.select_set(False)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def build_mass_damper_assembly(center: Vector, mat_gold, mat_steel, mat_white_em, mat_kerb_dark, mat_kerb_white):
    col = bpy.data.collections.get("MassDamper_Assembly")
    if col:
        for o in list(col.objects):
            bpy.data.objects.remove(o, do_unlink=True)
    else:
        col = bpy.data.collections.new("MassDamper_Assembly")
        bpy.context.scene.collection.children.link(col)

    # Empty parent at nose cavity center so everything animates cleanly together
    ctrl = bpy.data.objects.new("MD_Root", None)
    ctrl.location = center
    col.objects.link(ctrl)

    # 1. Outer slotted steel housing ring (top & bottom collars + 4 vertical rails so inside stays visible!)
    for tag, dz in [("MD_Cap_Top", 0.088), ("MD_Cap_Bot", -0.088)]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.048, depth=0.015, location=(0, 0, dz))
        cap = bpy.context.active_object
        cap.name = tag
        for c in list(cap.users_collection):
            c.objects.unlink(cap)
        col.objects.link(cap)
        cap.parent = ctrl
        cap.data.materials.append(mat_steel)

    for idx, ang_deg in enumerate((45, 135, 225, 315)):
        ang = math.radians(ang_deg)
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=12, radius=0.0045, depth=0.175,
            location=(0.044 * math.cos(ang), 0.044 * math.sin(ang), 0.0)
        )
        rail = bpy.context.active_object
        rail.name = f"MD_Rail_{idx}"
        for c in list(rail.users_collection):
            c.objects.unlink(rail)
        col.objects.link(rail)
        rail.parent = ctrl
        rail.data.materials.append(mat_steel)

    # 2. Glowing white-gold 9kg tungsten slug (animated locally Z in [-0.036, +0.036])
    bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.036, depth=0.064, location=(0, 0, 0))
    slug = bpy.context.active_object
    slug.name = "MD_Tungsten_9kg"
    for c in list(slug.users_collection):
        c.objects.unlink(slug)
    col.objects.link(slug)
    slug.parent = ctrl
    slug.data.materials.append(mat_gold)

    # White emissive accent rings on tungsten core top/bottom so motion pops inside wireframe
    for rtag, rdz in [("MD_Ring_Top", 0.030), ("MD_Ring_Bot", -0.030)]:
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.0365, minor_radius=0.0030,
            major_segments=32, minor_segments=10, location=(0, 0, rdz)
        )
        ring = bpy.context.active_object
        ring.name = rtag
        for c in list(ring.users_collection):
            c.objects.unlink(ring)
        col.objects.link(ring)
        ring.parent = slug
        ring.data.materials.append(mat_white_em)

    # 3. Twin procedural helical springs (height normalized = 1.0, Z=[0..1], scale_z driven cleanly!)
    sp_bot = create_helix_spring("MD_Spring_Bot", col, radius=0.024, height=1.0, turns=4.5, wire_r=0.0035, mat=mat_white_em)
    sp_bot.parent = ctrl
    sp_bot.location = Vector((0, 0, -0.080))
    sp_bot.scale = Vector((1.0, 1.0, 0.048))

    sp_top = create_helix_spring("MD_Spring_Top", col, radius=0.024, height=1.0, turns=4.5, wire_r=0.0035, mat=mat_white_em)
    sp_top.parent = ctrl
    sp_top.location = Vector((0, 0, 0.080))
    sp_top.scale = Vector((1.0, 1.0, -0.048))

    # 4. External white CAD airflow splines strictly OUTSIDE sealed nosecone
    flow_mat = bpy.data.materials.get("Mat_Airflow_Pulse") or bpy.data.materials.new("Mat_Airflow_Pulse")
    flow_mat.use_nodes = True
    fnt = flow_mat.node_tree
    fnt.nodes.clear()
    fout = fnt.nodes.new("ShaderNodeOutputMaterial")
    geom_f = fnt.nodes.new("ShaderNodeNewGeometry")
    sep_uv = fnt.nodes.new("ShaderNodeSeparateXYZ")
    fnt.links.new(geom_f.outputs["Position"], sep_uv.inputs["Vector"])
    val_flow = fnt.nodes.new("ShaderNodeValue")
    val_flow.name = "Flow_Phase"
    val_flow.outputs[0].default_value = 0.0
    add_p = fnt.nodes.new("ShaderNodeMath")
    add_p.operation = "ADD"
    fnt.links.new(sep_uv.outputs["Y"], add_p.inputs[0])
    fnt.links.new(val_flow.outputs[0], add_p.inputs[1])
    wave = fnt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 1.4
    fnt.links.new(add_p.outputs[0], wave.inputs["Vector"])
    ramp_f = fnt.nodes.new("ShaderNodeValToRGB")
    ramp_f.color_ramp.elements[0].position = 0.35
    ramp_f.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp_f.color_ramp.elements[1].position = 0.65
    ramp_f.color_ramp.elements[1].color = (1, 1, 1, 1)
    fnt.links.new(wave.outputs["Fac"], ramp_f.inputs["Fac"])
    em_f = fnt.nodes.new("ShaderNodeEmission")
    em_f.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    em_f.inputs["Strength"].default_value = 5.5
    tr_f = fnt.nodes.new("ShaderNodeBsdfTransparent")
    mix_f = fnt.nodes.new("ShaderNodeMixShader")
    fnt.links.new(ramp_f.outputs["Color"], mix_f.inputs["Fac"])
    fnt.links.new(tr_f.outputs["BSDF"], mix_f.inputs[1])
    fnt.links.new(em_f.outputs["Emission"], mix_f.inputs[2])
    fnt.links.new(mix_f.outputs["Shader"], fout.inputs["Surface"])

    # 6 clean symmetric flow lines above & lateral to nosecone
    flow_offsets = [
        (0.06, 0.08), (-0.06, 0.08),
        (0.18, 0.04), (-0.18, 0.04),
        (0.28, -0.04), (-0.28, -0.04),
    ]
    for i, (dx, dz_lift) in enumerate(flow_offsets):
        cd = bpy.data.curves.new(f"Airflow_{i}_curve", type="CURVE")
        cd.dimensions = "3D"
        cd.bevel_depth = 0.0045
        sp = cd.splines.new("NURBS")
        pts = [
            (dx * 0.7, 2.50, 0.24 + dz_lift),
            (dx * 0.9, 1.95, 0.42 + dz_lift),
            (dx * 1.15, 1.45, 0.56 + dz_lift),
            (dx * 1.45, 0.85, 0.64 + dz_lift),
            (dx * 1.80, 0.15, 0.70 + dz_lift),
        ]
        sp.points.add(len(pts) - 1)
        for j, (px, py, pz) in enumerate(pts):
            sp.points[j].co = (px, py, pz, 1.0)
        sp.use_endpoint_u = True
        fo = bpy.data.objects.new(f"Airflow_Ribbon_{i}", cd)
        col.objects.link(fo)
        fo.data.materials.append(flow_mat)

    # 5. Clean 3D Kerb blocks under R26 front tyres (Y=1.20..2.10, X=-0.92 & +0.92)
    for side_x in (-0.78, 0.78):
        for k in range(6):
            yk = 0.65 + k * 0.30
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side_x, yk, 0.014))
            blk = bpy.context.active_object
            blk.name = f"Kerb_{'L' if side_x < 0 else 'R'}_{k}"
            blk.scale = (0.28, 0.27, 0.028)
            for c in list(blk.users_collection):
                c.objects.unlink(blk)
            col.objects.link(blk)
            blk.data.materials.append(mat_white_em if k % 2 == 0 else mat_kerb_dark)

    print("Built MassDamper_Assembly + Kerb blocks + External Airflow splines.")
    return col


def build_points_graph_3d(mat_obsidian, mat_white_em, mat_dark_crimson):
    """Build 3D 2006 Championship Points Gap Curve (+25 peak -> Aug 22 Ban -> 0 TIED -> +13)."""
    col = bpy.data.collections.get("PointsGraph_3D")
    if col:
        for o in list(col.objects):
            bpy.data.objects.remove(o, do_unlink=True)
    else:
        col = bpy.data.collections.new("PointsGraph_3D")
        bpy.context.scene.collection.children.link(col)

    # Points data (X=race progression -2.4..+2.4, Z=height representing gap pts +0..+25 -> 0 -> +13)
    # (x, z) tuples in meters: dramatic readable 3D chart!
    pts = [
        (-2.4, 0.20), (-2.0, 0.55), (-1.6, 0.78), (-1.2, 1.05),
        (-0.8, 1.45), (-0.4, 1.68), (0.0, 1.52),  # Peak +25 around Canada/Silverstone
        (0.25, 1.40),  # Aug 22 Ban marker
        (0.60, 0.85), (0.95, 0.40), (1.35, 0.06),  # Plunge to 0 PTS TIED (China Rd 16)
        (1.85, 0.65), (2.35, 0.92),  # Comeback Suzuka/Brazil (+13 Champion!)
    ]

    # Build solid obsidian ribbon mesh under curve (extruded from Z=0 to curve Z, thick 0.14m in Y)
    bm = bmesh.new()
    thick = 0.07
    prev_pair = None
    for x, z in pts:
        v_bf = bm.verts.new((x, -thick, 0.0))
        v_bb = bm.verts.new((x, thick, 0.0))
        v_tf = bm.verts.new((x, -thick, max(0.03, z)))
        v_tb = bm.verts.new((x, thick, max(0.03, z)))
        cur_pair = (v_bf, v_bb, v_tf, v_tb)
        if prev_pair is not None:
            p_bf, p_bb, p_tf, p_tb = prev_pair
            bm.faces.new((p_bf, v_bf, v_tf, p_tf))  # front
            bm.faces.new((v_bb, p_bb, p_tb, v_tb))  # back
            bm.faces.new((p_tf, v_tf, v_tb, p_tb))  # top
            bm.faces.new((p_bb, v_bb, v_bf, p_bf))  # bottom
        else:
            bm.faces.new((v_bf, v_bb, v_tb, v_tf))  # start cap
        prev_pair = cur_pair
    bm.faces.new((prev_pair[0], prev_pair[2], prev_pair[3], prev_pair[1]))  # end cap
    bm.normal_update()
    mesh = bpy.data.meshes.new("Graph_Ribbon_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj_rib = bpy.data.objects.new("Graph_Ribbon_3D", mesh)
    col.objects.link(obj_rib)
    obj_rib.data.materials.append(mat_obsidian)

    # Glowing white ridge tube on top edge of curve
    cd = bpy.data.curves.new("Graph_TopLine", type="CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = 0.022
    sp = cd.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for i, (x, z) in enumerate(pts):
        sp.points[i].co = (x, -0.075, max(0.04, z), 1.0)
    top_line = bpy.data.objects.new("Graph_TopWhiteLine", cd)
    col.objects.link(top_line)
    top_line.data.materials.append(mat_white_em)

    # Bright white/crimson vertical AUG 22 BAN divider slab at X=0.25
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.25, 0.0, 0.95))
    ban_slab = bpy.context.active_object
    ban_slab.name = "Graph_BanMarker"
    ban_slab.scale = (0.025, 0.24, 1.90)
    for c in list(ban_slab.users_collection):
        c.objects.unlink(ban_slab)
    col.objects.link(ban_slab)
    ban_slab.data.materials.append(mat_white_em)

    # Thin black floor grid baseline bars
    for gx in [-2.0, -1.0, 0.0, 1.0, 2.0]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(gx, 0.0, 0.008))
        bar = bpy.context.active_object
        bar.name = f"Graph_Grid_{gx}"
        bar.scale = (0.015, 1.80, 0.015)
        for c in list(bar.users_collection):
            c.objects.unlink(bar)
        col.objects.link(bar)
        bar.data.materials.append(mat_obsidian)

    print("Built PointsGraph_3D.")
    return col


def setup_studio_and_compositor():
    scene = bpy.context.scene
    # Remove old lights/floor
    for o in list(bpy.data.objects):
        if o.type == "LIGHT" or o.name.startswith("Floor_ShadowCatcher"):
            bpy.data.objects.remove(o, do_unlink=True)

    # Floor shadow catcher at Z=0
    bpy.ops.mesh.primitive_plane_add(size=45.0, location=(0.0, 0.0, 0.0))
    fl = bpy.context.active_object
    fl.name = "Floor_ShadowCatcher"
    fl.is_shadow_catcher = True

    # World subtle ambient red/neutral bounce (film_transparent keeps background alpha 0)
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    bg = wnt.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.16, 0.02, 0.025, 1.0)
        bg.inputs["Strength"].default_value = 0.55

    # Crisp 3-point sculptural lighting (sharp directional key for crisp dark shadow under car on red floor!)
    def add_area(name, loc, target, energy, size, color=(1.0, 1.0, 1.0)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        direction = Vector(target) - lo.location
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lo

    # Top-front crisp white key
    add_area("Key_White_Crisp", (3.2, 4.2, 5.8), (0.0, 0.2, 0.35), energy=2200.0, size=1.8, color=(1.0, 0.98, 0.96))
    # Rear pure white rim for razor body edges
    add_area("Rim_White_Edge", (-3.8, -3.5, 3.2), (0.0, 0.4, 0.35), energy=1500.0, size=2.4, color=(1.0, 1.0, 1.0))
    # Hot crimson side fill
    add_area("Fill_Crimson_Side", (-4.5, 2.2, 1.8), (0.0, 0.5, 0.35), energy=1100.0, size=3.2, color=(1.0, 0.08, 0.12))

    # Cycles OptiX ONLY (no CPU contention!) + Guardrails
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == "OPTIX")
    scene.cycles.device = "GPU"
    scene.cycles.samples = 24
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.04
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

    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.35
    scene.render.use_persistent_data = True

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Punchy"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0

    # Blender 5.3 verified ShaderNodeMath alpha-preserving Bloom compositor_effects
    try:
        scene.compositor_effects.clear()
        ef = scene.compositor_effects.new(name="Ep16V2Bloom")
        ng = bpy.data.node_groups.new("Ep16V2BloomTree", "CompositorNodeTree")
        ng.interface.new_socket(name="Image", in_out="INPUT", socket_type="NodeSocketColor")
        ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")

        gi = ng.nodes.new("NodeGroupInput")
        go = ng.nodes.new("NodeGroupOutput")
        glare = ng.nodes.new("CompositorNodeGlare")
        glare.inputs["Type"].default_value = "Bloom"
        glare.inputs["Quality"].default_value = "Medium"
        glare.inputs["Threshold"].default_value = 1.4
        glare.inputs["Smoothness"].default_value = 0.25
        glare.inputs["Strength"].default_value = 0.28
        glare.inputs["Size"].default_value = 0.55

        sep_in = ng.nodes.new("CompositorNodeSeparateColor")
        sep_out = ng.nodes.new("CompositorNodeSeparateColor")
        comb = ng.nodes.new("CompositorNodeCombineColor")
        bw = ng.nodes.new("CompositorNodeRGBToBW")
        mul = ng.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 1.3
        mx = ng.nodes.new("ShaderNodeMath")
        mx.operation = "MAXIMUM"
        mx.use_clamp = True

        ng.links.new(gi.outputs["Image"], glare.inputs["Image"])
        ng.links.new(gi.outputs["Image"], sep_in.inputs["Image"])
        ng.links.new(glare.outputs["Image"], sep_out.inputs["Image"])
        ng.links.new(glare.outputs["Glare"], bw.inputs["Image"])
        ng.links.new(bw.outputs["Val"], mul.inputs[0])
        ng.links.new(sep_in.outputs["Alpha"], mx.inputs[0])
        ng.links.new(mul.outputs["Value"], mx.inputs[1])
        ng.links.new(sep_out.outputs["Red"], comb.inputs["Red"])
        ng.links.new(sep_out.outputs["Green"], comb.inputs["Green"])
        ng.links.new(sep_out.outputs["Blue"], comb.inputs["Blue"])
        ng.links.new(mx.outputs["Value"], comb.inputs["Alpha"])
        ng.links.new(comb.outputs["Image"], go.inputs["Image"])
        ef.node_group = ng
        ef.enable_for_render = True
        print("Configured Blender 5.3 alpha-preserving Bloom compositor_effects.")
    except Exception as e:
        print("Compositor fallback:", e)


def point_camera(loc, target, lens=42.0):
    cam = bpy.data.objects.get("Camera")
    if cam is None:
        cd = bpy.data.cameras.new("Camera")
        cam = bpy.data.objects.new("Camera", cd)
        bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    cam.data.lens = lens
    cam.data.clip_start = 0.02
    cam.data.clip_end = 200.0
    cam.location = Vector(loc)
    direction = Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam


def set_collection_render(col_name: str, show: bool):
    col = bpy.data.collections.get(col_name)
    if not col:
        return
    col.hide_render = not show
    col.hide_viewport = not show


def set_sweep_y(val: float):
    mat = bpy.data.materials.get("Mat_R26_WireframeSweep")
    if mat and mat.use_nodes:
        node = mat.node_tree.nodes.get("Sweep_Y")
        if node:
            node.outputs[0].default_value = val


def main():
    normalize_car("Car_R26", "Sketchfab_model")
    normalize_car("Car_F2006", "Sketchfab_model.001")
    decimate_heavy_meshes("Car_R26")
    decimate_heavy_meshes("Car_F2006")

    mat_wire = make_wireframe_sweep_material()
    mat_ferrari = make_ferrari_dark_crimson()
    mat_tyre = make_principled("Mat_Tyre_Rubber", (0.012, 0.012, 0.014), metallic=0.0, roughness=0.86, spec=0.10)
    mat_carbon = make_principled("Mat_Carbon_Dark", (0.012, 0.012, 0.015), metallic=0.25, roughness=0.40, spec=0.45)
    mat_hub = make_principled("Mat_Wheel_RimAccent", (0.36, 0.28, 0.12), metallic=0.92, roughness=0.22)
    mat_steel = make_principled("Mat_Steel_Housing", (0.14, 0.15, 0.17), metallic=0.92, roughness=0.24)
    mat_gold = make_principled("Mat_Tungsten_Gold", (0.98, 0.72, 0.16), metallic=0.95, roughness=0.16, coat=0.4)
    mat_white_em = make_emission("Mat_White_Em", (1.0, 1.0, 1.0), strength=6.5)
    mat_kerb_dark = make_principled("Mat_Kerb_Dark", (0.015, 0.015, 0.018), metallic=0.1, roughness=0.45)
    mat_obsidian_simple = make_principled("Mat_Obsidian_Graph", (0.018, 0.018, 0.024), metallic=0.78, roughness=0.22, coat=0.85)

    apply_car_materials("Car_R26", mat_wire, mat_tyre, mat_carbon, mat_hub, mat_white_em)
    apply_car_materials("Car_F2006", mat_ferrari, mat_tyre, mat_carbon, mat_hub, mat_white_em)

    nose_center = measure_r26_nose_cavity()
    build_mass_damper_assembly(nose_center, mat_gold, mat_steel, mat_white_em, mat_kerb_dark, mat_white_em)
    build_points_graph_3d(mat_obsidian_simple, mat_white_em, mat_ferrari)
    setup_studio_and_compositor()

    # Save master kit blend file
    bpy.ops.wm.save_as_mainfile(filepath=str(KIT_PATH))
    print(f"Saved kit blend: {KIT_PATH}")

    # Render 4 lookdev stills & benchmark sec/frame
    scene = bpy.context.scene
    lookdev_specs = [
        ("lookdev_r26.png", True, False, False, False, 10.0, (2.6, 4.0, 1.15), (0.0, 0.25, 0.35), 40.0),
        ("lookdev_wireframe.png", True, False, True, False, 1.10, (1.18, 3.15, 0.92), (0.0, 1.38, 0.28), 38.0),
        ("lookdev_ferrari.png", False, True, False, False, 10.0, (-2.6, 3.9, 1.10), (0.0, 0.25, 0.35), 40.0),
        ("lookdev_graph.png", False, False, False, True, 10.0, (0.2, -5.2, 1.45), (0.1, 0.0, 0.75), 38.0),
    ]

    timings = []
    for fn, s_r26, s_f2, s_md, s_gr, sw_y, cam_loc, cam_tgt, lens in lookdev_specs:
        set_collection_render("Car_R26", s_r26)
        set_collection_render("Car_F2006", s_f2)
        set_collection_render("MassDamper_Assembly", s_md)
        set_collection_render("PointsGraph_3D", s_gr)
        set_sweep_y(sw_y)
        point_camera(cam_loc, cam_tgt, lens=lens)
        out_p = V2_QA / fn
        scene.render.filepath = str(out_p)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t0
        timings.append((fn, dt))
        print(f"Lookdev rendered {fn}: {dt:.2f}s")

    # Reset visibility cleanly and re-save kit
    set_collection_render("Car_R26", True)
    set_collection_render("Car_F2006", False)
    set_collection_render("MassDamper_Assembly", True)
    set_collection_render("PointsGraph_3D", False)
    set_sweep_y(10.0)
    bpy.ops.wm.save_as_mainfile(filepath=str(KIT_PATH))
    avg_t = sum(t for _, t in timings) / len(timings)
    print(f"LOOKDEV_AVG_SEC_PER_FRAME={avg_t:.2f}s | MAX={max(t for _, t in timings):.2f}s")


main()
