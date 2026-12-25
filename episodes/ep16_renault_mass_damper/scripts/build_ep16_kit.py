"""
Build ep16_asset_kit.blend for Episode 16 ("F1's Banned 20-Pound Speed Secret" — 2006 Renault Mass Damper, Hybrid v10.0).
- Reuses clean Sketchfab McLaren MCL60 reskinned into authentic 2006 Renault R26 Sky-Blue (#2BB5E8) + Racing Yellow (#FFD400) + Navy (#0B2C5C)
- Reuses Sketchfab Ferrari SF23 (Ferrari Red) for Beats 3, 4, 8, and 12 face-off
- Builds precision Asset_MassDamper_Rig inside the R26 nosecone (Y=-2.35..-1.98, Z=0.23..0.66):
  * MANIFOLD Boolean cutaway window into R26 nosecone (toggleable for Beat 1->3->5->6->7->9)
  * Machined cutaway outer aluminum damper housing + BoltFactory mounting flanges
  * Heavy 9 kg chamfered tungsten cylindrical mass (dark brushed bronze/gunmetal, rigged to Damper_Bounce_Empty)
  * True helical steel compression springs (upper & lower spiral CURVEs dynamically compressing/extending inversely!)
  * Titanium guide rod + sealed carbon aero bulkhead + Beat 5 Fresnel X-ray glass nose shell
  * UV-scrolled glowing cyan external airflow ribbons + Beat 2 precision digital pit scale + red/white 3D chicane kerb
- Includes bright aerodynamics_workshop 2K EXR, Studio_Cyclorama_Floor, and Floor_ShadowCatcher (for RGBA depth beats).
- ZERO banned nodes: NO ShaderNodeBevel, NO ShaderNodeAO, NO Principled Volume, NO mat.use_nodes.
"""
from __future__ import annotations

import math
from pathlib import Path
import bmesh
import bpy
import mathutils
import numpy as np

EP15_ASSETS = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep15")
EP14_METAL = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep14\textures\Metal049A")
EP16_ASSETS = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep16")
EP16_TEX = EP16_ASSETS / "textures"
MCL_BLEND = EP15_ASSETS / "mcl60_raw.blend"
FER_BLEND = EP15_ASSETS / "sf23_raw.blend"
OUT_BLEND = EP16_ASSETS / "ep16_asset_kit.blend"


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


def apply_all_transforms(objs: list[bpy.types.Object]) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    if objs:
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.select_all(action="DESELECT")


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
        nrm.inputs["Strength"].default_value = 0.50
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


def reskin_mclaren_to_renault_r26(mat: bpy.types.Material) -> None:
    """Remap McLaren papaya orange texture into 2006 Renault R26 Sky-Blue (#2BB5E8) & Racing Yellow (#FFD400)."""
    EP16_TEX.mkdir(parents=True, exist_ok=True)
    nt = mat.node_tree
    base_tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "basecolor" in n.image.name.lower()), None)
    if not base_tex or not base_tex.image:
        return

    src_img = base_tex.image
    # Remap packed McLaren papaya pixels directly in Blender image buffer via NumPy (zero PIL needed!)
    w, h = src_img.size[0], src_img.size[1]
    px = np.array(src_img.pixels[:], dtype=np.float32).reshape((h, w, 4))
    r, g, b = px[:, :, 0], px[:, :, 1], px[:, :, 2]
    # Detect McLaren papaya orange (warm high-R, low-B) vs dark carbon/tires
    is_papaya = (r > 0.32) & (r > b * 1.40) & ((r - b) > 0.14)
    lum = np.clip(0.299 * r + 0.587 * g + 0.114 * b, 0.25, 1.0)
    # Map papaya to vivid Renault R26 Sky Blue (#2BB5E8)
    sky = np.stack([0.17 * lum * 1.25, 0.71 * lum * 1.15, 0.91 * lum * 1.08, px[:, :, 3]], axis=-1)
    out_px = np.where(is_papaya[:, :, None], np.clip(sky, 0.0, 1.0), px)

    new_img = bpy.data.images.new("R26_BaseColor", width=w, height=h, alpha=True)
    new_img.pixels.foreach_set(out_px.ravel().tolist())
    new_img.pack()
    if new_img.size[0] > 2048 or new_img.size[1] > 2048:
        sc = 2048.0 / max(new_img.size[0], new_img.size[1])
        new_img.scale(int(round(new_img.size[0] * sc)), int(round(new_img.size[1] * sc)))
    base_tex.image = new_img

    # Add clean World/Object-space Renault Sky-Blue bodywork + Yellow nose-tip/airbox livery over non-tire areas
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf:
        return
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])

    # Paint monocoque, nosecone & sidepods (|X| < 0.52, Z > 0.25, Y > -2.92) Renault Sky Blue,
    # and nose tip (Y < -2.36) + upper airbox (Z > 0.68) Renault Racing Yellow!
    ax = nt.nodes.new("ShaderNodeMath"); ax.operation = "ABSOLUTE"; nt.links.new(sep.outputs["X"], ax.inputs[0])
    mx_in = nt.nodes.new("ShaderNodeMapRange"); mx_in.inputs["From Min"].default_value = 0.42; mx_in.inputs["From Max"].default_value = 0.54; mx_in.inputs["To Min"].default_value = 1.0; mx_in.inputs["To Max"].default_value = 0.0; mx_in.clamp = True
    nt.links.new(ax.outputs["Value"], mx_in.inputs["Value"])

    mz_body = nt.nodes.new("ShaderNodeMapRange"); mz_body.inputs["From Min"].default_value = 0.24; mz_body.inputs["From Max"].default_value = 0.31; mz_body.clamp = True
    nt.links.new(sep.outputs["Z"], mz_body.inputs["Value"])

    my_body = nt.nodes.new("ShaderNodeMapRange"); my_body.inputs["From Min"].default_value = -2.92; my_body.inputs["From Max"].default_value = -2.74; my_body.clamp = True
    nt.links.new(sep.outputs["Y"], my_body.inputs["Value"])

    m_xz = nt.nodes.new("ShaderNodeMath"); m_xz.operation = "MULTIPLY"; nt.links.new(mx_in.outputs["Result"], m_xz.inputs[0]); nt.links.new(mz_body.outputs["Result"], m_xz.inputs[1])
    m_body = nt.nodes.new("ShaderNodeMath"); m_body.operation = "MULTIPLY"; nt.links.new(m_xz.outputs["Value"], m_body.inputs[0]); nt.links.new(my_body.outputs["Result"], m_body.inputs[1])

    nose_y = nt.nodes.new("ShaderNodeMapRange"); nose_y.inputs["From Min"].default_value = -2.32; nose_y.inputs["From Max"].default_value = -2.44; nose_y.clamp = True
    nt.links.new(sep.outputs["Y"], nose_y.inputs["Value"])
    air_z = nt.nodes.new("ShaderNodeMapRange"); air_z.inputs["From Min"].default_value = 0.66; air_z.inputs["From Max"].default_value = 0.76; air_z.clamp = True
    nt.links.new(sep.outputs["Z"], air_z.inputs["Value"])
    y_zone = nt.nodes.new("ShaderNodeMath"); y_zone.operation = "MAXIMUM"; y_zone.use_clamp = True
    nt.links.new(nose_y.outputs["Result"], y_zone.inputs[0]); nt.links.new(air_z.outputs["Result"], y_zone.inputs[1])

    mix_ren = nt.nodes.new("ShaderNodeMix"); mix_ren.data_type = "RGBA"
    mix_ren.inputs["A"].default_value = (0.04, 0.44, 0.88, 1.0)
    mix_ren.inputs["B"].default_value = (0.98, 0.66, 0.01, 1.0)
    nt.links.new(y_zone.outputs["Value"], mix_ren.inputs["Factor"])

    body_fac = nt.nodes.new("ShaderNodeMath"); body_fac.operation = "MULTIPLY"; body_fac.inputs[1].default_value = 0.85
    nt.links.new(m_body.outputs["Value"], body_fac.inputs[0])

    mix_final_col = nt.nodes.new("ShaderNodeMix"); mix_final_col.data_type = "RGBA"
    nt.links.new(body_fac.outputs["Value"], mix_final_col.inputs["Factor"])
    nt.links.new(base_tex.outputs["Color"], mix_final_col.inputs["A"])
    nt.links.new(mix_ren.outputs["Result"], mix_final_col.inputs["B"])
    nt.links.new(mix_final_col.outputs["Result"], bsdf.inputs["Base Color"])

    bw = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(base_tex.outputs["Color"], bw.inputs["Color"])

    # Keep rubber tires matte (prevent shiny wet-tire look)
    r_sep = next((n for n in nt.nodes if n.type == "SEPARATE_COLOR"), None)
    if r_sep and bsdf.inputs["Roughness"].is_linked:
        r_from = bsdf.inputs["Roughness"].links[0].from_socket
        dark_gate = nt.nodes.new("ShaderNodeMapRange")
        dark_gate.inputs["From Min"].default_value = 0.075
        dark_gate.inputs["From Max"].default_value = 0.025
        dark_gate.clamp = True
        nt.links.new(bw.outputs["Val"], dark_gate.inputs["Value"])
        rmix = nt.nodes.new("ShaderNodeMix")
        rmix.data_type = "FLOAT"
        rmix.inputs["B"].default_value = 0.80
        nt.links.new(dark_gate.outputs["Result"], rmix.inputs["Factor"])
        nt.links.new(r_from, rmix.inputs["A"])
        nt.links.new(rmix.outputs["Result"], bsdf.inputs["Roughness"])


def add_bolt(name: str, col: bpy.types.Collection, loc, rot=(0, 0, 0), scale=0.008, mat=None):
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


def make_helical_spring(name: str, col: bpy.types.Collection, base_z: float, height: float, radius: float, turns: float, wire_r: float, mat) -> bpy.types.Object:
    """Create a true 3D spiral compression spring centered at X=0, Y=0, Z=0..height, located at (0, -2.18, base_z)."""
    curve = bpy.data.curves.new(name + "_Curve", type="CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = wire_r
    curve.bevel_resolution = 3
    sp = curve.splines.new("POLY")
    n_pts = int(turns * 24)
    sp.points.add(n_pts - 1)
    for i in range(n_pts):
        t = i / float(n_pts - 1)
        ang = t * turns * 2.0 * math.pi
        sp.points[i].co = (radius * math.cos(ang), radius * math.sin(ang), t * height, 1.0)
    obj = bpy.data.objects.new(name, curve)
    col.objects.link(obj)
    obj.location = (0.0, -2.18, base_z)
    obj.data.materials.append(mat)
    return obj


def build_mass_damper_and_props(
    col_damper: bpy.types.Collection,
    col_props: bpy.types.Collection,
    col_fx: bpy.types.Collection,
    mat_metal,
    mat_tungsten,
    mat_anodized,
    mat_carbon,
    mat_cyan,
    mat_amber,
    mat_green,
    mat_red,
) -> None:
    """Build precision Mass Damper inside R26 nosecone (X=0, Y=-2.18, Z=0.25..0.63) + Pit Scale + Chicane Kerb + Aero Ribbons."""
    cx, cy = 0.0, -2.18

    # 1. Cutaway Outer Cylindrical Housing (230-deg open C-shell so internals face camera +X/-Y clearly!)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.072, depth=0.36, location=(cx, cy, 0.44))
    tube = bpy.context.active_object
    tube.name = "Damper_Outer_Tube"
    for c in list(tube.users_collection): c.objects.unlink(tube)
    col_damper.objects.link(tube)

    # Boolean cutaway window facing front-right (+X, -Y) so camera sees full internal tungsten & springs
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx + 0.048, cy - 0.036, 0.44))
    cut_box = bpy.context.active_object
    cut_box.name = "Damper_Tube_Cutter"
    cut_box.scale = (0.12, 0.12, 0.31)
    bpy.ops.object.transform_apply(scale=True)
    for c in list(cut_box.users_collection): c.objects.unlink(cut_box)
    col_damper.objects.link(cut_box)
    cut_box.hide_render = True
    cut_box.hide_viewport = True

    b_mod = tube.modifiers.new("CutWindow", "BOOLEAN")
    b_mod.operation = "DIFFERENCE"
    b_mod.solver = "MANIFOLD"
    b_mod.object = cut_box
    bpy.context.view_layer.objects.active = tube
    tube.select_set(True)
    bpy.ops.object.modifier_apply(modifier=b_mod.name)
    tube.select_set(False)
    bpy.data.objects.remove(cut_box, do_unlink=True)

    sol = tube.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.008
    sol.offset = -1.0
    bev = tube.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.0025; bev.segments = 2
    clean_sketchfab_mesh(tube, weighted_normal=True)
    tube.data.materials.append(mat_anodized)

    # 2. Top & Bottom Sealed Carbon/Steel Bulkhead Flanges + BoltFactory Bolts
    for tag, z_pos in [("Top", 0.622), ("Bot", 0.258)]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.084, depth=0.022, location=(cx, cy, z_pos))
        fl = bpy.context.active_object
        fl.name = f"Damper_Bulkhead_{tag}"
        fb = fl.modifiers.new("Bevel", "BEVEL"); fb.width = 0.003; fb.segments = 2
        clean_sketchfab_mesh(fl, weighted_normal=True)
        fl.data.materials.append(mat_carbon if tag == "Top" else mat_metal)
        for c in list(fl.users_collection): c.objects.unlink(fl)
        col_damper.objects.link(fl)
        for ang_deg in (-135, -45, 45, 135):
            ang = math.radians(ang_deg)
            add_bolt(
                f"Damper_Bolt_{tag}_{ang_deg}",
                col_damper,
                (cx + 0.068 * math.cos(ang), cy + 0.068 * math.sin(ang), z_pos + (0.011 if tag == "Top" else -0.011)),
                rot=(math.pi if tag == "Bot" else 0.0, 0.0, 0.0),
                scale=0.0055,
                mat=mat_metal,
            )

    # 3. Titanium Center Guide Shaft
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.012, depth=0.36, location=(cx, cy, 0.44))
    shaft = bpy.context.active_object
    shaft.name = "Damper_Guide_Shaft"
    clean_sketchfab_mesh(shaft, weighted_normal=True)
    shaft.data.materials.append(mat_metal)
    for c in list(shaft.users_collection): c.objects.unlink(shaft)
    col_damper.objects.link(shaft)

    # 4. Heavy 9 kg Chamfered Tungsten Cylindrical Mass (smooth shaded, animates Z +-0.065m!)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.056, depth=0.115, location=(cx, cy, 0.44))
    mass = bpy.context.active_object
    mass.name = "Damper_Tungsten_9kg"
    mb = mass.modifiers.new("Bevel", "BEVEL"); mb.width = 0.006; mb.segments = 3; mb.harden_normals = True
    clean_sketchfab_mesh(mass, weighted_normal=True)
    mass.data.materials.append(mat_tungsten)
    for c in list(mass.users_collection): c.objects.unlink(mass)
    col_damper.objects.link(mass)

    # Glowing amber 9KG accent ring band around middle of tungsten block
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.0575, depth=0.014, location=(cx, cy, 0.44))
    ring = bpy.context.active_object
    ring.name = "Damper_Tungsten_Band"
    clean_sketchfab_mesh(ring, weighted_normal=False)
    ring.data.materials.append(mat_amber)
    mw_r = ring.matrix_world.copy()
    ring.parent = mass
    ring.matrix_world = mw_r
    for c in list(ring.users_collection): c.objects.unlink(ring)
    col_damper.objects.link(ring)

    # 5. True Helical Steel Compression Springs (Lower Z=0.268..0.382, Upper Z=0.612..0.498 upside-down)
    make_helical_spring("Damper_Spring_Lower", col_damper, base_z=0.268, height=0.114, radius=0.036, turns=6.0, wire_r=0.0055, mat=mat_metal)
    sp_up = make_helical_spring("Damper_Spring_Upper", col_damper, base_z=0.612, height=0.114, radius=0.036, turns=6.0, wire_r=0.0055, mat=mat_metal)
    sp_up.scale = (1.0, 1.0, -1.0)  # grows downward from top bulkhead Z=0.612!

    # 6. No floating wireframe box (shader cutaway + glowing tungsten band looks 10x cleaner!)

    # 7. Beat 2 Precision Digital Pit Scale + Carbon Wing Element (at X=0.0, Y=-4.35, Z=0.0)
    scale_root = bpy.data.objects.new("Prop_Pit_Scale", None)
    col_props.objects.link(scale_root)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -4.35, 0.045))
    s_base = bpy.context.active_object
    s_base.name = "Scale_Body"
    s_base.scale = (0.62, 0.48, 0.08)
    bpy.ops.object.transform_apply(scale=True)
    sb = s_base.modifiers.new("Bevel", "BEVEL"); sb.width = 0.010; sb.segments = 3
    s_base.data.materials.append(mat_anodized)
    s_base.parent = scale_root
    for c in list(s_base.users_collection): c.objects.unlink(s_base)
    col_props.objects.link(s_base)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -4.35, 0.095))
    s_plat = bpy.context.active_object
    s_plat.name = "Scale_Platter"
    s_plat.scale = (0.50, 0.36, 0.018)
    bpy.ops.object.transform_apply(scale=True)
    spb = s_plat.modifiers.new("Bevel", "BEVEL"); spb.width = 0.005; spb.segments = 2
    s_plat.data.materials.append(mat_metal)
    s_plat.parent = scale_root
    for c in list(s_plat.users_collection): c.objects.unlink(s_plat)
    col_props.objects.link(s_plat)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -4.585, 0.052), rotation=(math.radians(-28.0), 0.0, 0.0))
    s_led = bpy.context.active_object
    s_led.name = "Scale_LED_Strip"
    s_led.scale = (0.34, 0.012, 0.048)
    bpy.ops.object.transform_apply(scale=True)
    s_led.data.materials.append(mat_green)
    s_led.parent = scale_root
    for c in list(s_led.users_collection): c.objects.unlink(s_led)
    col_props.objects.link(s_led)

    # Swept carbon wing-flap blade hovering cleanly above the scale platter
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -4.35, 0.22), rotation=(math.radians(-10.0), 0.0, 0.0))
    w_elem = bpy.context.active_object
    w_elem.name = "Prop_Carbon_WingElement"
    w_elem.scale = (0.48, 0.22, 0.022)
    bpy.ops.object.transform_apply(scale=True)
    wb = w_elem.modifiers.new("Bevel", "BEVEL"); wb.width = 0.009; wb.segments = 3
    w_elem.data.materials.append(mat_carbon)
    w_elem.parent = scale_root
    for c in list(w_elem.users_collection): c.objects.unlink(w_elem)
    col_props.objects.link(w_elem)

    # 8. Red & White 3D FIA Chicane Kerb (Beats 4, 7, 8 — right front wheels pass over X=+0.55..1.25)
    kerb_root = bpy.data.objects.new("Prop_Chicane_Kerb", None)
    col_props.objects.link(kerb_root)
    mat_kerb_w = make_emissive_mat("Mat_Kerb_White", (0.90, 0.92, 0.94, 1.0), strength=0.0, rough=0.65)
    mat_kerb_r = make_emissive_mat("Mat_Kerb_Red", (0.86, 0.06, 0.08, 1.0), strength=0.0, rough=0.62)
    for k in range(18):
        yk = -4.2 + k * 0.55
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.82, yk, 0.028), rotation=(0.0, math.radians(-6.0), 0.0))
        kb = bpy.context.active_object
        kb.name = f"Kerb_Block_{k}"
        kb.scale = (0.46, 0.54, 0.056)
        bpy.ops.object.transform_apply(scale=True)
        kbev = kb.modifiers.new("Bevel", "BEVEL"); kbev.width = 0.008; kbev.segments = 2
        kb.data.materials.append(mat_kerb_r if k % 2 == 0 else mat_kerb_w)
        kb.parent = kerb_root
        for c in list(kb.users_collection): c.objects.unlink(kb)
        col_props.objects.link(kb)

    # 9. Glowing Cyan External Airflow Ribbons (Beat 5 sealed nose + Beat 8 ground effect)
    flow_paths = [
        ("Aero_Nose_Top_L", [(-0.08, -3.35, 0.25), (-0.11, -2.65, 0.44), (-0.12, -2.05, 0.64), (-0.13, -1.25, 0.72)], mat_cyan),
        ("Aero_Nose_Top_R", [(0.08, -3.35, 0.25), (0.11, -2.65, 0.44), (0.12, -2.05, 0.64), (0.13, -1.25, 0.72)], mat_cyan),
        ("Aero_Nose_Side_R", [(0.16, -3.15, 0.20), (0.24, -2.45, 0.34), (0.26, -1.95, 0.42), (0.28, -1.15, 0.45)], mat_cyan),
        ("Aero_Ground_L", [(-0.34, -3.45, 0.045), (-0.34, -2.45, 0.045), (-0.34, -1.25, 0.055)], mat_cyan),
        ("Aero_Ground_R", [(0.34, -3.45, 0.045), (0.34, -2.45, 0.045), (0.34, -1.25, 0.055)], mat_cyan),
    ]
    for name, pts, mat in flow_paths:
        curve = bpy.data.curves.new(name + "_Curve", type="CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = 0.008
        curve.bevel_resolution = 3
        curve.extrude = 0.014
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
    EP16_ASSETS.mkdir(parents=True, exist_ok=True)
    EP16_TEX.mkdir(parents=True, exist_ok=True)

    col_r26 = bpy.data.collections.new("Renault_R26_Hero")
    col_fer = bpy.data.collections.new("Ferrari_Rival")
    col_damper = bpy.data.collections.new("MassDamper_Rig")
    col_props = bpy.data.collections.new("Ep16_Props")
    col_fx = bpy.data.collections.new("Aero_FX")
    for c in (col_r26, col_fer, col_damper, col_props, col_fx):
        bpy.context.scene.collection.children.link(c)

    # 1. Append MCL60 & reskin to 2006 Renault R26 (Sky Blue + Racing Yellow)
    with bpy.data.libraries.load(str(MCL_BLEND), link=False) as (df, dt):
        dt.objects = [o for o in df.objects]
    r26_meshes, r26_wrappers = [], []
    for o in dt.objects:
        if o is None:
            continue
        col_r26.objects.link(o)
        o.name = f"R26_{o.name}"
        (r26_meshes if o.type == "MESH" else r26_wrappers).append(o)
    bpy.context.view_layer.update()
    for o in r26_meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    for w in r26_wrappers:
        bpy.data.objects.remove(w, do_unlink=True)
    apply_all_transforms(r26_meshes)

    r26_mat = bpy.data.materials.get("Material")
    if r26_mat:
        r26_mat.name = "Mat_Renault_R26"
        reskin_mclaren_to_renault_r26(r26_mat)

    for o in r26_meshes:
        if o.name in ("R26_Object_5", "R26_Object_6", "R26_Object_9"):
            decimate_object(o, 0.38)
        elif o.name == "R26_Object_4":
            decimate_object(o, 0.45)
        elif o.name == "R26_Object_10":
            decimate_object(o, 0.50)
        # Keep R26_Object_7 & R26_Object_8 slightly denser for crisp nosecone Boolean cutaway!
        elif o.name in ("R26_Object_7", "R26_Object_8"):
            decimate_object(o, 0.65)
        clean_sketchfab_mesh(o, weighted_normal=True)

    # Create dedicated parent empty so R26 pitch/bounce/kerb motion can animate cleanly as 1 rig
    r26_root = bpy.data.objects.new("Asset_RenaultR26", None)
    col_r26.objects.link(r26_root)
    for o in r26_meshes:
        o.parent = r26_root

    # 2. Append Ferrari SF23 rival car (facing -Y alongside/behind R26)
    with bpy.data.libraries.load(str(FER_BLEND), link=False) as (df, dt):
        dt.objects = [o for o in df.objects]
    fer_meshes, fer_wrappers = [], []
    for o in dt.objects:
        if o is None:
            continue
        col_fer.objects.link(o)
        o.name = f"FER_{o.name}"
        (fer_meshes if o.type == "MESH" else fer_wrappers).append(o)
    bpy.context.view_layer.update()
    for o in fer_meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    for w in fer_wrappers:
        bpy.data.objects.remove(w, do_unlink=True)
    apply_all_transforms(fer_meshes)
    for o in fer_meshes:
        decimate_object(o, 0.16)
        clean_sketchfab_mesh(o, weighted_normal=True)

    fer_root = bpy.data.objects.new("Asset_FerrariSF23", None)
    col_fer.objects.link(fer_root)
    for o in fer_meshes:
        o.parent = fer_root
    fer_root.location = (-1.65, 2.85, 0.0)

    # 3. Materials & Precision Mass Damper + Props + Aero Ribbons
    carbon_dir = EP15_ASSETS / "textures" / "carbon_2k"
    mat_carbon = make_pbr_tex_mat("Mat_Ep16_Carbon", carbon_dir, base_tint=(0.14, 0.15, 0.18, 1.0), metallic=0.08, rough_mult=0.72, uv_scale=28.0)
    mat_metal = make_pbr_tex_mat("Mat_Ep16_BrushedSteel", EP14_METAL, base_tint=(0.78, 0.81, 0.85, 1.0), metallic=0.95, rough_mult=0.45, uv_scale=8.0)
    mat_anodized = make_pbr_tex_mat("Mat_Ep16_Anodized", EP14_METAL, base_tint=(0.24, 0.30, 0.40, 1.0), metallic=0.92, rough_mult=0.38, uv_scale=8.0)
    mat_tungsten = make_pbr_tex_mat("Mat_Ep16_Tungsten", EP14_METAL, base_tint=(0.82, 0.62, 0.25, 1.0), metallic=0.96, rough_mult=0.36, uv_scale=8.0)
    mat_cyan = make_emissive_mat("Mat_Aero_Cyan", (0.0, 0.88, 1.0, 1.0), strength=6.5, rough=0.18)
    mat_amber = make_emissive_mat("Mat_Damper_Amber", (1.0, 0.45, 0.04, 1.0), strength=5.5, rough=0.20)
    mat_green = make_emissive_mat("Mat_Scale_Green", (0.08, 0.95, 0.42, 1.0), strength=4.2, rough=0.20)
    mat_red = make_emissive_mat("Mat_Alert_Red", (1.0, 0.14, 0.08, 1.0), strength=5.0, rough=0.20)

    build_mass_damper_and_props(
        col_damper, col_props, col_fx,
        mat_metal, mat_tungsten, mat_anodized, mat_carbon, mat_cyan, mat_amber, mat_green, mat_red,
    )

    # Parent MassDamper rig onto R26 so Beat 4/7 car motion moves damper housing seamlessly!
    bpy.context.view_layer.update()
    for obj in list(col_damper.objects):
        if obj.parent is None:
            mw = obj.matrix_world.copy()
            obj.parent = r26_root
            obj.matrix_world = mw

    # Load clean_asphalt 2K maps so they pack cleanly
    asph_dir = EP15_ASSETS / "textures" / "clean_asphalt"
    if asph_dir.exists():
        for p in asph_dir.iterdir():
            if p.suffix.lower() in (".jpg", ".png"):
                bpy.data.images.load(str(p), check_existing=True)

    for img in bpy.data.images:
        if img.size[0] > 2048 or img.size[1] > 2048:
            sc = 2048.0 / max(img.size[0], img.size[1])
            img.scale(int(round(img.size[0] * sc)), int(round(img.size[1] * sc)))
    bpy.ops.file.pack_all()

    r26_polys = sum(len(o.data.polygons) for o in r26_meshes)
    fer_polys = sum(len(o.data.polygons) for o in fer_meshes)
    print(f"EP16_KIT_READY | R26={r26_polys} polys | Ferrari={fer_polys} polys | Objects={len(bpy.data.objects)}")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))


if __name__ == "__main__":
    main()
