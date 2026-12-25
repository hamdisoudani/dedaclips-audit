r"""
Episode 15 Blender 5.3.0 Scenes: "McLaren's $100K Self-Opening Wing" (v9.0).
Follows skill.md v9.0 & Carbon Decider Blueprint:
- 1 Primary Hero Set (bright aerodynamics_workshop 2K EXR + medium-bright slate concrete cyclorama)
- 10 kinetic beats (<= 3.79s each) driven on Hero McLaren MCL60 + Ferrari SF23 (Beats 3 & 9 only)
- Lean RTX 4060 OptiX: 1080x1920, 24 adaptive spp, max_bounces=6, AgX - Punchy,
  Motion Blur (0.35), Blender 5.3 scene.compositor_effects Bloom (Medium).
- ZERO banned nodes/patterns: NO #000 black voids, NO set_tree_visible(mclaren, False),
  NO ShaderNodeBevel, NO ShaderNodeAO, NO Principled Volume, NO Lensdist, NO mat.use_nodes.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep15_mclaren_mini_drs")
KIT_BLEND = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep15\ep15_asset_kit.blend")
TEX_ROOT = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep15\textures")
SCHEDULE_JSON = EP_DIR / "audio" / "shot_schedule.json"
RENDERS_DIR = EP_DIR / "renders"
QA_DIR = EP_DIR / "qa"
THUMB_RAW = EP_DIR / "thumbnail" / "thumb_raw_cycles.png"


def parse_args() -> tuple[str, list[int]]:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    mode = "lookdev"
    shots_filter: list[int] = []
    i = 0
    while i < len(argv):
        if argv[i] == "--mode" and i + 1 < len(argv):
            mode = argv[i + 1]
            i += 2
        elif argv[i] == "--shots" and i + 1 < len(argv):
            shots_filter = [int(x) for x in argv[i + 1].split(",") if x.strip()]
            i += 2
        else:
            i += 1
    return mode, shots_filter


def configure_optix_53(scene: bpy.types.Scene, mode: str) -> None:
    scene.render.engine = "CYCLES"
    cprefs = bpy.context.preferences.addons["cycles"].preferences
    cprefs.compute_device_type = "OPTIX"
    cprefs.get_devices()
    for dev in cprefs.devices:
        dev.use = dev.type == "OPTIX"
    scene.cycles.device = "GPU"

    scene.cycles.use_adaptive_sampling = True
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

    scene.render.use_motion_blur = mode != "thumb"
    scene.render.motion_blur_shutter = 0.35
    scene.render.motion_blur_position = "CENTER"
    scene.render.use_persistent_data = True

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
    scene.view_settings.exposure = 0.15

    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    if mode == "thumb":
        scene.cycles.samples = 96
        scene.cycles.adaptive_threshold = 0.015
    else:
        scene.cycles.samples = 24
        scene.cycles.adaptive_threshold = 0.035

    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    scene.compositor_effects.clear()
    ef = scene.compositor_effects.new(name="Ep15LeanBloom")
    ng = bpy.data.node_groups.new("Ep15LeanBloomTree", "CompositorNodeTree")
    ng.interface.new_socket(name="Image", in_out="INPUT", socket_type="NodeSocketColor")
    ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")

    gi = ng.nodes.new("NodeGroupInput")
    glare = ng.nodes.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Quality"].default_value = "Medium"
    glare.inputs["Threshold"].default_value = 1.25
    glare.inputs["Smoothness"].default_value = 0.25
    glare.inputs["Strength"].default_value = 0.28
    glare.inputs["Size"].default_value = 0.55

    go = ng.nodes.new("NodeGroupOutput")
    ng.links.new(gi.outputs["Image"], glare.inputs["Image"])
    ng.links.new(glare.outputs["Image"], go.inputs["Image"])
    ef.node_group = ng
    ef.enable_for_render = True


def get_col(name: str) -> bpy.types.Collection:
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def link_to(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def set_col_visible(col_name: str, visible: bool) -> None:
    col = bpy.data.collections.get(col_name)
    if not col:
        return
    for obj in list(col.all_objects):
        if obj is None:
            continue
        obj.hide_render = not visible
        obj.hide_viewport = not visible


def set_obj_visible(obj_name: str, visible: bool) -> None:
    obj = bpy.data.objects.get(obj_name)
    if not obj:
        return
    obj.hide_render = not visible
    obj.hide_viewport = not visible
    for ch in obj.children_recursive:
        ch.hide_render = not visible
        ch.hide_viewport = not visible


def get_fcurves(action: bpy.types.Action):
    if hasattr(action, "layers") and len(action.layers) > 0:
        for layer in action.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    for fc in cb.fcurves:
                        yield fc
    elif hasattr(action, "fcurves"):
        for fc in action.fcurves:
            yield fc


def clear_anim(obj_or_nt) -> None:
    if getattr(obj_or_nt, "animation_data", None):
        obj_or_nt.animation_data_clear()


def add_camera_noise(cam: bpy.types.Object, strength: float = 0.004, scale: float = 10.0) -> None:
    if not cam.animation_data or not cam.animation_data.action:
        cam.keyframe_insert("location", frame=1)
    for fc in get_fcurves(cam.animation_data.action):
        if fc.data_path == "location":
            m = fc.modifiers.new("NOISE")
            m.strength = strength
            m.scale = scale
            m.offset = fc.array_index * 17.3


def set_linear_key(obj: bpy.types.Object, data_path: str, frame: int) -> None:
    if not obj.animation_data or not obj.animation_data.action:
        return
    for fc in get_fcurves(obj.animation_data.action):
        if fc.data_path == data_path:
            for kp in fc.keyframe_points:
                if abs(kp.co[0] - frame) < 0.1:
                    kp.interpolation = "LINEAR"


def setup_bright_aero_world_and_floor(scene: bpy.types.Scene) -> None:
    """Bright indoor aerodynamics_workshop 2K EXR + smooth curved slate concrete studio sweep (ZERO #000 black voids)."""
    world = scene.world or bpy.data.worlds.new("Ep15World")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.92

    exr_path = TEX_ROOT / "aerodynamics_workshop_2k.exr"
    if exr_path.exists():
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(exr_path), check_existing=True)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(110.0))
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    else:
        bg.inputs["Color"].default_value = (0.24, 0.28, 0.34, 1.0)
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Build smooth circular studio cyclorama bowl (flat radius<=9.5m, curving gently Z=0->10m across r=9.5..17.5m)
    # ZERO mid-frame doorway bisection, ZERO tabletop shelf seam, bright slate-to-steel studio gradient!
    col_env = get_col("Studio_Env")
    if "Studio_Cyclorama_Floor" not in bpy.data.objects:
        n_ring = 48
        radii_z = [
            (0.0, 0.0), (4.5, 0.0), (8.5, 0.0),
            (10.5, 0.35), (12.5, 1.4), (14.5, 3.6), (16.5, 6.8), (18.5, 11.0),
        ]
        mesh = bpy.data.meshes.new("Studio_Bowl_Mesh")
        verts = [(0.0, 3.0, 0.0)]
        faces = []
        for r, z in radii_z[1:]:
            for a_i in range(n_ring):
                ang = (2.0 * math.pi * a_i) / n_ring
                verts.append((r * math.cos(ang), 3.0 + r * math.sin(ang), z))
        # Center fan
        for a_i in range(n_ring):
            faces.append((0, 1 + a_i, 1 + ((a_i + 1) % n_ring)))
        # Concentric quads
        for ring_i in range(len(radii_z) - 2):
            base0 = 1 + ring_i * n_ring
            base1 = 1 + (ring_i + 1) * n_ring
            for a_i in range(n_ring):
                na = (a_i + 1) % n_ring
                faces.append((base0 + a_i, base1 + a_i, base1 + na, base0 + na))
        mesh.from_pydata(verts, [], faces)
        for p in mesh.polygons:
            p.use_smooth = True
        floor_obj = bpy.data.objects.new("Studio_Cyclorama_Floor", mesh)
        col_env.objects.link(floor_obj)
        sub = floor_obj.modifiers.new("Subsurf", "SUBSURF")
        sub.levels = 1
        sub.render_levels = 1

        # Bright slate-to-steel studio gradient floor & sweep
        mat = bpy.data.materials.new("Mat_Ep15_SlateFloor")
        fnt = mat.node_tree
        fnt.nodes.clear()
        fout = fnt.nodes.new("ShaderNodeOutputMaterial")
        fbsdf = fnt.nodes.new("ShaderNodeBsdfPrincipled")
        fbsdf.inputs["Specular IOR Level"].default_value = 0.38
        fnt.links.new(fbsdf.outputs["BSDF"], fout.inputs["Surface"])

        tc = fnt.nodes.new("ShaderNodeTexCoord")
        sep_z = fnt.nodes.new("ShaderNodeSeparateXYZ")
        fnt.links.new(tc.outputs["Object"], sep_z.inputs["Vector"])
        z_map = fnt.nodes.new("ShaderNodeMapRange")
        z_map.inputs["From Min"].default_value = 0.0
        z_map.inputs["From Max"].default_value = 7.5
        fnt.links.new(sep_z.outputs["Z"], z_map.inputs["Value"])
        col_mix = fnt.nodes.new("ShaderNodeMix")
        col_mix.data_type = "RGBA"
        col_mix.inputs["A"].default_value = (0.24, 0.28, 0.34, 1.0)
        col_mix.inputs["B"].default_value = (0.40, 0.46, 0.54, 1.0)
        fnt.links.new(z_map.outputs["Result"], col_mix.inputs["Factor"])
        fnt.links.new(col_mix.outputs["Result"], fbsdf.inputs["Base Color"])

        mp = fnt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (0.35, 0.35, 0.35)
        fnt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

        asph = TEX_ROOT / "clean_asphalt"
        rough_p = asph / "clean_asphalt_Rough_2k.jpg"
        nrm_p = asph / "clean_asphalt_nor_gl_2k.jpg"
        if rough_p.exists():
            r_img = bpy.data.images.load(str(rough_p), check_existing=True)
            r_img.colorspace_settings.name = "Non-Color"
            rt = fnt.nodes.new("ShaderNodeTexImage")
            rt.image = r_img
            rt.projection = "BOX"
            rt.projection_blend = 0.25
            fnt.links.new(mp.outputs["Vector"], rt.inputs["Vector"])
            mm = fnt.nodes.new("ShaderNodeMath")
            mm.operation = "MULTIPLY_ADD"
            mm.inputs[1].default_value = 0.35
            mm.inputs[2].default_value = 0.42
            mm.use_clamp = True
            fnt.links.new(rt.outputs["Color"], mm.inputs[0])
            fnt.links.new(mm.outputs["Value"], fbsdf.inputs["Roughness"])
        else:
            fbsdf.inputs["Roughness"].default_value = 0.55

        if nrm_p.exists():
            n_img = bpy.data.images.load(str(nrm_p), check_existing=True)
            n_img.colorspace_settings.name = "Non-Color"
            ntex = fnt.nodes.new("ShaderNodeTexImage")
            ntex.image = n_img
            ntex.projection = "BOX"
            ntex.projection_blend = 0.25
            fnt.links.new(mp.outputs["Vector"], ntex.inputs["Vector"])
            nm = fnt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = 0.20
            fnt.links.new(ntex.outputs["Color"], nm.inputs["Color"])
            fnt.links.new(nm.outputs["Normal"], fbsdf.inputs["Normal"])

        floor_obj.data.materials.append(mat)

    # 3-Point Wind-Tunnel Softboxes + Rim Lights
    def ensure_area(name, loc, target, energy, color, sx, sy):
        if name in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
        ld = bpy.data.lights.new(name, type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.energy = energy
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        col_env.objects.link(lo)
        lo.location = loc
        direction = Vector(target) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lo

    ensure_area("Light_TopSoftbox", (0.0, 1.8, 3.8), (0.0, 1.8, 0.7), 560.0, (1.0, 0.96, 0.90), 5.5, 2.2)
    ensure_area("Light_AeroCyanRim", (2.5, 4.3, 2.1), (0.0, 2.1, 0.9), 310.0, (0.60, 0.92, 1.0), 2.8, 1.2)
    ensure_area("Light_PapayaFill", (-2.6, 0.6, 1.6), (0.0, 1.8, 0.7), 290.0, (1.0, 0.88, 0.74), 3.2, 1.6)
    ensure_area("Light_BakuFerrariKey", (1.8, 8.5, 3.4), (-0.4, 7.0, 0.6), 440.0, (1.0, 0.95, 0.88), 4.5, 2.5)
    ensure_area("Light_WorkshopSkyWash", (0.0, -3.5, 3.2), (0.0, 3.5, 1.2), 360.0, (0.86, 0.94, 1.0), 6.0, 2.5)


def setup_wing_xray_and_props() -> tuple[bpy.types.Material, bpy.types.Node, bpy.types.Node, bpy.types.Node, bpy.types.Node, bpy.types.Node]:
    """Add Fresnel cyan X-ray + Beat 6 cutaway transparency mask to Hero_McLaren_DRS_Flap,
    Beat 8 wheel X-ray mask + matte tire roughness to Material, animated aero ribbon UVs, and lock ring."""
    # Matte tire fix: boost Roughness >= 0.72 AND zero Coat Weight + cap Specular on dark rubber (luminance < 0.075)
    def apply_matte_tire_fix(mat_obj: bpy.types.Material) -> None:
        if not mat_obj or not mat_obj.node_tree:
            return
        mnt = mat_obj.node_tree
        mbsdf = next((n for n in mnt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not mbsdf or not mbsdf.inputs["Base Color"].is_linked:
            return
        bc_sock = mbsdf.inputs["Base Color"].links[0].from_socket
        rgb2bw = mnt.nodes.new("ShaderNodeRGBToBW")
        mnt.links.new(bc_sock, rgb2bw.inputs["Color"])
        is_dark = mnt.nodes.new("ShaderNodeMath")
        is_dark.operation = "LESS_THAN"
        is_dark.inputs[1].default_value = 0.075
        mnt.links.new(rgb2bw.outputs["Val"], is_dark.inputs[0])

        # Force Roughness >= 0.72 on dark rubber
        if mbsdf.inputs["Roughness"].is_linked:
            rg_sock = mbsdf.inputs["Roughness"].links[0].from_socket
            dark_rg = mnt.nodes.new("ShaderNodeMath")
            dark_rg.operation = "MULTIPLY"
            dark_rg.inputs[1].default_value = 0.72
            mnt.links.new(is_dark.outputs["Value"], dark_rg.inputs[0])
            rg_mix = mnt.nodes.new("ShaderNodeMath")
            rg_mix.operation = "MAXIMUM"
            mnt.links.new(rg_sock, rg_mix.inputs[0])
            mnt.links.new(dark_rg.outputs["Value"], rg_mix.inputs[1])
            mnt.links.new(rg_mix.outputs["Value"], mbsdf.inputs["Roughness"])

        # Zero out Coat Weight on dark rubber (fixes plastic glossy tire reflections!)
        if "Coat Weight" in mbsdf.inputs:
            inv_dark = mnt.nodes.new("ShaderNodeMath")
            inv_dark.operation = "SUBTRACT"
            inv_dark.inputs[0].default_value = 1.0
            mnt.links.new(is_dark.outputs["Value"], inv_dark.inputs[1])
            if mbsdf.inputs["Coat Weight"].is_linked:
                cw_sock = mbsdf.inputs["Coat Weight"].links[0].from_socket
                cw_mul = mnt.nodes.new("ShaderNodeMath")
                cw_mul.operation = "MULTIPLY"
                mnt.links.new(cw_sock, cw_mul.inputs[0])
                mnt.links.new(inv_dark.outputs["Value"], cw_mul.inputs[1])
                mnt.links.new(cw_mul.outputs["Value"], mbsdf.inputs["Coat Weight"])
            else:
                base_cw = mbsdf.inputs["Coat Weight"].default_value
                cw_mul = mnt.nodes.new("ShaderNodeMath")
                cw_mul.operation = "MULTIPLY"
                cw_mul.inputs[0].default_value = base_cw
                mnt.links.new(inv_dark.outputs["Value"], cw_mul.inputs[1])
                mnt.links.new(cw_mul.outputs["Value"], mbsdf.inputs["Coat Weight"])

        # Cap Specular IOR Level to 0.20 on dark rubber
        if "Specular IOR Level" in mbsdf.inputs:
            sp_mix = mnt.nodes.new("ShaderNodeMapRange")
            sp_mix.inputs["From Min"].default_value = 0.0
            sp_mix.inputs["From Max"].default_value = 1.0
            sp_mix.inputs["To Min"].default_value = 0.50
            sp_mix.inputs["To Max"].default_value = 0.18
            mnt.links.new(is_dark.outputs["Value"], sp_mix.inputs["Value"])
            mnt.links.new(sp_mix.outputs["Result"], mbsdf.inputs["Specular IOR Level"])

    car_mat = bpy.data.materials["Material"]
    apply_matte_tire_fix(car_mat)
    if "Body_PBR_Material" in bpy.data.materials:
        apply_matte_tire_fix(bpy.data.materials["Body_PBR_Material"])

    cnt = car_mat.node_tree
    c_out = next(n for n in cnt.nodes if n.type == "OUTPUT_MATERIAL")

    # Right-rear wheel X-ray cutaway value node (0.0 normally, 1.0 in Beat 8)
    wheel_xray_val = cnt.nodes.new("ShaderNodeValue")
    wheel_xray_val.name = "WheelXRayAmount"
    wheel_xray_val.outputs[0].default_value = 0.0

    geom = cnt.nodes.new("ShaderNodeNewGeometry")
    w_sep = cnt.nodes.new("ShaderNodeSeparateXYZ")
    cnt.links.new(geom.outputs["Position"], w_sep.inputs["Vector"])
    # Mask X > 0.64, Y > 1.22, Y < 1.88, Z < 0.66 (right-rear wheel cover & shroud)
    gx = cnt.nodes.new("ShaderNodeMath"); gx.operation = "GREATER_THAN"; gx.inputs[1].default_value = 0.65
    gy1 = cnt.nodes.new("ShaderNodeMath"); gy1.operation = "GREATER_THAN"; gy1.inputs[1].default_value = 1.22
    gy2 = cnt.nodes.new("ShaderNodeMath"); gy2.operation = "LESS_THAN"; gy2.inputs[1].default_value = 1.88
    gz = cnt.nodes.new("ShaderNodeMath"); gz.operation = "LESS_THAN"; gz.inputs[1].default_value = 0.66
    cnt.links.new(w_sep.outputs["X"], gx.inputs[0])
    cnt.links.new(w_sep.outputs["Y"], gy1.inputs[0])
    cnt.links.new(w_sep.outputs["Y"], gy2.inputs[0])
    cnt.links.new(w_sep.outputs["Z"], gz.inputs[0])
    m1 = cnt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY"; cnt.links.new(gx.outputs["Value"], m1.inputs[0]); cnt.links.new(gy1.outputs["Value"], m1.inputs[1])
    m2 = cnt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; cnt.links.new(gy2.outputs["Value"], m2.inputs[0]); cnt.links.new(gz.outputs["Value"], m2.inputs[1])
    m3 = cnt.nodes.new("ShaderNodeMath"); m3.operation = "MULTIPLY"; cnt.links.new(m1.outputs["Value"], m3.inputs[0]); cnt.links.new(m2.outputs["Value"], m3.inputs[1])
    m_gate = cnt.nodes.new("ShaderNodeMath"); m_gate.operation = "MULTIPLY"; cnt.links.new(m3.outputs["Value"], m_gate.inputs[0]); cnt.links.new(wheel_xray_val.outputs[0], m_gate.inputs[1])
    # 0.88 transparency inside wheel mask so rim ghost faintly shows while glowing orange rotor shines cleanly!
    m_alpha = cnt.nodes.new("ShaderNodeMath"); m_alpha.operation = "MULTIPLY"; m_alpha.inputs[1].default_value = 0.88; cnt.links.new(m_gate.outputs["Value"], m_alpha.inputs[0])
    w_trans = cnt.nodes.new("ShaderNodeBsdfTransparent")
    w_mix = cnt.nodes.new("ShaderNodeMixShader")
    c_surf = c_out.inputs["Surface"].links[0].from_socket
    cnt.links.new(m_alpha.outputs["Value"], w_mix.inputs["Fac"])
    cnt.links.new(c_surf, w_mix.inputs[1])
    cnt.links.new(w_trans.outputs["BSDF"], w_mix.inputs[2])
    cnt.links.new(w_mix.outputs["Shader"], c_out.inputs["Surface"])

    # 2. Hero_McLaren_DRS_Flap material: Fresnel cyan rim + Beat 6 X-ray cutaway window mask (X in [0.14..0.52])
    flap = bpy.data.objects["Hero_McLaren_DRS_Flap"]
    if "Mat_McLaren_Flap_XRay" in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials["Mat_McLaren_Flap_XRay"])
    fmat = car_mat.copy()
    fmat.name = "Mat_McLaren_Flap_XRay"
    flap.data.materials[0] = fmat

    nt = fmat.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    surf_link = out.inputs["Surface"].links[0]
    orig_bsdf = surf_link.from_socket

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.25
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.0, 0.90, 1.0, 1.0)
    em.inputs["Strength"].default_value = 4.2

    xray_val = nt.nodes.new("ShaderNodeValue")
    xray_val.name = "XRayMixAmount"
    xray_val.outputs[0].default_value = 0.0

    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(lw.outputs["Fresnel"], mul.inputs[0])
    nt.links.new(xray_val.outputs[0], mul.inputs[1])

    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mul.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(orig_bsdf, mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])

    # Beat 6 object-space X-ray pocket mask (X in [0.14..0.52]) -> 86% transparent exposing internal 0/45 plies cleanly!
    cut_xray_val = nt.nodes.new("ShaderNodeValue")
    cut_xray_val.name = "CutXRayAmount"
    cut_xray_val.outputs[0].default_value = 0.0

    f_geom = nt.nodes.new("ShaderNodeNewGeometry")
    f_sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(f_geom.outputs["Position"], f_sep.inputs["Vector"])
    fx1 = nt.nodes.new("ShaderNodeMath"); fx1.operation = "GREATER_THAN"; fx1.inputs[1].default_value = 0.14
    fx2 = nt.nodes.new("ShaderNodeMath"); fx2.operation = "LESS_THAN"; fx2.inputs[1].default_value = 0.52
    nt.links.new(f_sep.outputs["X"], fx1.inputs[0])
    nt.links.new(f_sep.outputs["X"], fx2.inputs[0])
    fm = nt.nodes.new("ShaderNodeMath"); fm.operation = "MULTIPLY"; nt.links.new(fx1.outputs["Value"], fm.inputs[0]); nt.links.new(fx2.outputs["Value"], fm.inputs[1])
    fg = nt.nodes.new("ShaderNodeMath"); fg.operation = "MULTIPLY"; nt.links.new(fm.outputs["Value"], fg.inputs[0]); nt.links.new(cut_xray_val.outputs[0], fg.inputs[1])
    f_alpha = nt.nodes.new("ShaderNodeMath"); f_alpha.operation = "MULTIPLY"; f_alpha.inputs[1].default_value = 0.86; nt.links.new(fg.outputs["Value"], f_alpha.inputs[0])
    f_trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    f_mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(f_alpha.outputs["Value"], f_mix.inputs["Fac"])
    nt.links.new(mix.outputs["Shader"], f_mix.inputs[1])
    nt.links.new(f_trans.outputs["BSDF"], f_mix.inputs[2])
    nt.links.new(f_mix.outputs["Shader"], out.inputs["Surface"])

    # 3. Upgrade Aero Ribbon materials to animated UV-scrolled dashed streamlines (Recipe E)
    def upgrade_flow(mat_name: str, color_rgba, strength: float, bevel_w: float):
        m = bpy.data.materials[mat_name]
        mnt = m.node_tree
        mnt.nodes.clear()
        mo = mnt.nodes.new("ShaderNodeOutputMaterial")
        mmix = mnt.nodes.new("ShaderNodeMixShader")
        mtrans = mnt.nodes.new("ShaderNodeBsdfTransparent")
        mem = mnt.nodes.new("ShaderNodeEmission")
        mem.inputs["Color"].default_value = color_rgba
        mem.inputs["Strength"].default_value = strength

        for rn in ("Aero_Upper_L", "Aero_Upper_C", "Aero_Upper_R", "Aero_Ferrari_DRS"):
            ro = bpy.data.objects.get(rn)
            if ro and ro.type == "CURVE":
                ro.data.bevel_depth = 0.0028
                ro.data.extrude = 0.0
        for rn in ("Aero_SlotGap_L1", "Aero_SlotGap_L2", "Aero_SlotGap_R1", "Aero_SlotGap_R2"):
            ro = bpy.data.objects.get(rn)
            if ro and ro.type == "CURVE":
                ro.data.bevel_depth = bevel_w
                ro.data.extrude = 0.0

        uv = mnt.nodes.new("ShaderNodeTexCoord")
        mp = mnt.nodes.new("ShaderNodeMapping")
        mp.name = "FlowMapping"
        sep = mnt.nodes.new("ShaderNodeSeparateXYZ")
        wave = mnt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "X"
        wave.inputs["Scale"].default_value = 1.25
        wave.inputs["Distortion"].default_value = 0.4
        ramp = mnt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.18
        ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
        ramp.color_ramp.elements[1].position = 0.82
        ramp.color_ramp.elements[1].color = (1, 1, 1, 1)

        mnt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
        mnt.links.new(mp.outputs["Vector"], sep.inputs["Vector"])
        mnt.links.new(sep.outputs["X"], wave.inputs["Vector"])
        mnt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
        mnt.links.new(ramp.outputs["Color"], mmix.inputs["Fac"])
        mnt.links.new(mtrans.outputs["BSDF"], mmix.inputs[1])
        mnt.links.new(mem.outputs["Emission"], mmix.inputs[2])
        mnt.links.new(mmix.outputs["Shader"], mo.inputs["Surface"])
        return mp

    mp_cyan = upgrade_flow("Mat_Aero_Cyan", (0.0, 0.90, 1.0, 1.0), 6.5, bevel_w=0.0052)
    mp_red = upgrade_flow("Mat_DRS_Red", (1.0, 0.16, 0.06, 1.0), 6.5, bevel_w=0.0045)

    # Beat 2 actuator lock ring around central DRS actuator pod (X=0, Y=2.09, Z=0.95)
    col_props = get_col("FIA_Props")
    if "Mat_Warn_Amber" not in bpy.data.materials:
        m_amb = bpy.data.materials.new("Mat_Warn_Amber")
        b_amb = m_amb.node_tree.nodes["Principled BSDF"]
        b_amb.inputs["Base Color"].default_value = (1.0, 0.48, 0.04, 1.0)
        b_amb.inputs["Emission Color"].default_value = (1.0, 0.48, 0.04, 1.0)
        b_amb.inputs["Emission Strength"].default_value = 5.0
    if "Prop_Actuator_LockRing" not in bpy.data.objects:
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.088, minor_radius=0.007, major_segments=48, minor_segments=12,
            location=(0.0, 2.09, 0.955), rotation=(math.radians(90.0), 0.0, 0.0),
        )
        ring = bpy.context.active_object
        ring.name = "Prop_Actuator_LockRing"
        link_to(ring, col_props)
        ring.data.materials.append(bpy.data.materials["Mat_Warn_Amber"])

    return fmat, xray_val, cut_xray_val, wheel_xray_val, mp_cyan, mp_red


def create_aimed_camera(name: str, lens: float, fstop: float) -> tuple[bpy.types.Object, bpy.types.Object]:
    col_cam = get_col("Cameras")
    for n in (name, f"{name}_Target"):
        if n in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[n], do_unlink=True)
    tgt = bpy.data.objects.new(f"{name}_Target", None)
    col_cam.objects.link(tgt)
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 120.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_object = tgt
    cam_data.dof.aperture_fstop = fstop
    cam = bpy.data.objects.new(name, cam_data)
    col_cam.objects.link(cam)
    tt = cam.constraints.new("TRACK_TO")
    tt.target = tgt
    tt.track_axis = "TRACK_NEGATIVE_Z"
    tt.up_axis = "UP_Y"
    return cam, tgt


def animate_flow(mp_node: bpy.types.Node, n_frames: int, speed: float = 0.08) -> None:
    clear_anim(mp_node.id_data)
    mp_node.inputs["Location"].default_value = (0.0, 0.0, 0.0)
    mp_node.inputs["Location"].keyframe_insert("default_value", frame=1)
    mp_node.inputs["Location"].default_value = (-speed * n_frames, 0.0, 0.0)
    mp_node.inputs["Location"].keyframe_insert("default_value", frame=n_frames)
    nt = mp_node.id_data
    if nt.animation_data and nt.animation_data.action:
        for fc in get_fcurves(nt.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


def configure_beat(
    beat_id: int,
    dur: int,
    cues: dict,
    xray_val: bpy.types.Node,
    cut_xray_val: bpy.types.Node,
    wheel_xray_val: bpy.types.Node,
    mp_cyan: bpy.types.Node,
    mp_red: bpy.types.Node,
) -> bpy.types.Object:
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = dur

    flap = bpy.data.objects["Hero_McLaren_DRS_Flap"]
    sk_open = flap.data.shape_keys.key_blocks["MiniDRS_Open"]
    clear_anim(flap.data.shape_keys)
    sk_open.value = 0.0

    clear_anim(xray_val.id_data)
    xray_val.outputs[0].default_value = 0.0
    cut_xray_val.outputs[0].default_value = 0.0

    clear_anim(wheel_xray_val.id_data)
    wheel_xray_val.outputs[0].default_value = 0.0

    # Reset per-beat visibility (Hero McLaren ALWAYS visible — NEVER hide hero car!)
    set_col_visible("McLaren_Hero", True)
    set_col_visible("Ferrari_Rival", beat_id in (3, 9))
    set_obj_visible("Prop_FIA_LoadRig", beat_id == 4)
    set_obj_visible("Prop_Actuator_LockRing", beat_id == 2)
    set_obj_visible("Prop_CarbonPly_Layers", beat_id == 6)
    set_obj_visible("Hero_McLaren_DRS_Flap", True)
    set_obj_visible("Prop_Brake_Rotor_L", beat_id == 8)
    set_obj_visible("Prop_Brake_Rotor_R", beat_id == 8)
    set_obj_visible("Prop_FIA_CamPod", beat_id in (5, 10))
    for i in range(4):
        set_obj_visible(f"FIA_TrackDot_{i}", beat_id == 10)

    # Unconditionally clear anim on ALL aero ribbons so Beat 1 keyframes never leak into Beat 4/9!
    for rn in ("Aero_Upper_L", "Aero_Upper_C", "Aero_Upper_R", "Aero_SlotGap_L1", "Aero_SlotGap_L2", "Aero_SlotGap_R1", "Aero_SlotGap_R2", "Aero_Ferrari_DRS"):
        ro = bpy.data.objects.get(rn)
        if ro:
            clear_anim(ro)
    for rn in ("Aero_Upper_L", "Aero_Upper_C", "Aero_Upper_R"):
        set_obj_visible(rn, beat_id in (1, 3, 5, 7))
    for rn in ("Aero_SlotGap_L1", "Aero_SlotGap_L2", "Aero_SlotGap_R1", "Aero_SlotGap_R2"):
        set_obj_visible(rn, beat_id in (1, 6, 7))
    set_obj_visible("Aero_Ferrari_DRS", beat_id == 3)

    animate_flow(mp_cyan, dur, speed=0.10 if beat_id in (3, 5, 7) else 0.06)
    animate_flow(mp_red, dur, speed=0.10)

    # Brake rotor emission reset
    for rname in ("Mat_BrakeRotor_L", "Mat_BrakeRotor_R"):
        m = bpy.data.materials[rname]
        clear_anim(m.node_tree)
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Emission Strength"].default_value = 3.5

    # Load rig reset
    ram = bpy.data.objects["Prop_FIA_LoadRig"]
    clear_anim(ram)
    ram.location = (0.0, 0.0, 0.0)

    cam, tgt = create_aimed_camera(f"Cam_B{beat_id:02d}", lens=50.0, fstop=4.0)

    def key_cam(f: int, loc, tloc, linear: bool = False):
        cam.location = loc
        tgt.location = tloc
        cam.keyframe_insert("location", frame=f)
        tgt.keyframe_insert("location", frame=f)
        if linear:
            set_linear_key(cam, "location", f)
            set_linear_key(tgt, "location", f)

    if beat_id == 1:
        # Bright dual-subject Frame 0: papaya McLaren rear-3/4 + wing ALREADY cracking open & glowing cyan at f=1!
        cam.data.lens = 44.0
        cam.data.dof.aperture_fstop = 4.2
        key_cam(1, (1.42, 4.10, 1.38), (-0.05, 1.55, 0.72), linear=True)
        key_cam(dur, (1.06, 3.42, 1.24), (0.00, 1.82, 0.80), linear=True)
        add_camera_noise(cam, strength=0.003, scale=9.0)

        sk_open.value = 0.40; sk_open.keyframe_insert("value", frame=1)
        sk_open.value = 0.95; sk_open.keyframe_insert("value", frame=20)
        sk_open.value = 1.00; sk_open.keyframe_insert("value", frame=dur)

        xray_val.outputs[0].default_value = 0.55; xray_val.outputs[0].keyframe_insert("default_value", frame=1)
        xray_val.outputs[0].default_value = 0.85; xray_val.outputs[0].keyframe_insert("default_value", frame=18)
        xray_val.outputs[0].default_value = 0.55; xray_val.outputs[0].keyframe_insert("default_value", frame=dur)

    elif beat_id == 2:
        # Elevated rear-3/4 framing central DRS actuator pod + amber LOCKED ring unoccluded
        cam.data.lens = 44.0
        cam.data.dof.aperture_fstop = 4.0
        key_cam(1, (-0.75, 3.25, 1.42), (0.0, 2.02, 0.92), linear=True)
        key_cam(dur, (0.52, 3.08, 1.36), (0.0, 2.05, 0.92), linear=True)
        add_camera_noise(cam, strength=0.003, scale=8.0)

    elif beat_id == 3:
        # Elevated track-side Baku chase: McLaren ahead + bright Ferrari SF23 clearly visible behind with wide-open DRS
        cam.data.lens = 35.0
        cam.data.dof.aperture_fstop = 4.5
        key_cam(1, (1.72, -0.25, 1.44), (-0.15, 4.40, 0.68), linear=True)
        key_cam(dur, (1.48, -0.95, 1.36), (-0.22, 4.85, 0.68), linear=True)
        add_camera_noise(cam, strength=0.005, scale=12.0)
        sk_open.value = 0.65; sk_open.keyframe_insert("value", frame=1)
        sk_open.value = 0.90; sk_open.keyframe_insert("value", frame=dur)

    elif beat_id == 4:
        # Bright scrutineering bay: machined FIA load rams seated flush on rigid wing (0 flex, 0 cyan leaks!)
        cam.data.lens = 44.0
        cam.data.dof.aperture_fstop = 4.2
        key_cam(1, (1.72, 3.38, 1.34), (0.0, 1.98, 0.92), linear=True)
        key_cam(dur, (1.38, 2.92, 1.22), (0.0, 2.04, 0.94), linear=True)
        add_camera_noise(cam, strength=0.002, scale=8.0)

        f_ram = cues.get("ramBeat4LocalFrame", 50)
        ram.location = (0.0, 0.0, 0.12); ram.keyframe_insert("location", frame=1)
        ram.location = (0.0, 0.0, 0.00); ram.keyframe_insert("location", frame=min(dur - 8, f_ram))
        ram.location = (0.0, 0.0, 0.00); ram.keyframe_insert("location", frame=dur)

    elif beat_id == 5:
        # Over-airbox rear-facing FIA T-cam POV showing airbox shoulder + sleek aero ribbons curving cleanly OVER flexing wing
        cam.data.lens = 35.0
        cam.data.dof.aperture_fstop = 4.0
        key_cam(1, (0.30, 0.22, 1.38), (0.12, 2.08, 0.90), linear=True)
        key_cam(dur, (0.24, 0.58, 1.32), (0.16, 2.12, 0.92), linear=True)
        add_camera_noise(cam, strength=0.005, scale=12.0)
        sk_open.value = 0.20; sk_open.keyframe_insert("value", frame=1)
        sk_open.value = 1.00; sk_open.keyframe_insert("value", frame=dur)

    elif beat_id == 6:
        # Clean dark carbon cutaway bay on closed right outer flap exposing green 0-deg rigid vs cyan 45-deg weave (tack sharp)
        cam.data.lens = 52.0
        cam.data.dof.aperture_fstop = 4.5
        key_cam(1, (0.76, 2.78, 1.54), (0.32, 2.15, 1.01), linear=True)
        key_cam(dur, (0.60, 2.60, 1.46), (0.33, 2.15, 1.01), linear=True)
        add_camera_noise(cam, strength=0.003, scale=9.0)
        sk_open.value = 0.00; sk_open.keyframe_insert("value", frame=1)
        sk_open.value = 0.00; sk_open.keyframe_insert("value", frame=dur)

    elif beat_id == 7:
        # Level/rear-3/4 angle so bright studio cyclorama + cyan streams shine THROUGH both lifted outer Mini-DRS slot gaps while center stays locked
        cam.data.lens = 38.0
        cam.data.dof.aperture_fstop = 4.2
        key_cam(1, (-0.48, 3.35, 1.14), (0.0, 2.12, 0.97), linear=True)
        key_cam(dur, (0.52, 3.22, 1.12), (0.0, 2.14, 0.97), linear=True)
        add_camera_noise(cam, strength=0.004, scale=10.0)
        f_gap = cues.get("gapOpenBeat7LocalFrame", 30)
        sk_open.value = 0.35; sk_open.keyframe_insert("value", frame=1)
        sk_open.value = 1.00; sk_open.keyframe_insert("value", frame=min(dur - 6, f_gap))
        sk_open.value = 1.00; sk_open.keyframe_insert("value", frame=dur)

    elif beat_id == 8:
        # Side-rear 3/4 whip: glowing #FF4500 annular brake rotor + hub visible through X-ray wheel (f=1..28), then X-ray closes cleanly by f=40 as wing snaps shut!
        cam.data.lens = 36.0
        cam.data.dof.aperture_fstop = 4.5
        f_brk = cues.get("brakeBeat8LocalFrame", 38)
        key_cam(1, (2.15, 2.15, 0.68), (0.55, 1.72, 0.56))
        key_cam(max(12, f_brk - 6), (1.88, 2.68, 0.92), (0.35, 1.88, 0.72))
        key_cam(dur, (1.42, 3.38, 1.22), (0.08, 2.08, 0.92))
        add_camera_noise(cam, strength=0.006, scale=13.0)

        wheel_xray_val.outputs[0].default_value = 1.0; wheel_xray_val.outputs[0].keyframe_insert("default_value", frame=1)
        wheel_xray_val.outputs[0].default_value = 1.0; wheel_xray_val.outputs[0].keyframe_insert("default_value", frame=28)
        wheel_xray_val.outputs[0].default_value = 0.0; wheel_xray_val.outputs[0].keyframe_insert("default_value", frame=40)
        wheel_xray_val.outputs[0].default_value = 0.0; wheel_xray_val.outputs[0].keyframe_insert("default_value", frame=dur)

        sk_open.value = 1.00; sk_open.keyframe_insert("value", frame=1)
        sk_open.value = 1.00; sk_open.keyframe_insert("value", frame=max(2, f_brk - 1))
        sk_open.value = 0.00; sk_open.keyframe_insert("value", frame=min(dur, f_brk + 4))
        sk_open.value = 0.00; sk_open.keyframe_insert("value", frame=dur)

        for rname in ("Mat_BrakeRotor_L", "Mat_BrakeRotor_R"):
            bsdf = bpy.data.materials[rname].node_tree.nodes["Principled BSDF"]
            bsdf.inputs["Emission Strength"].default_value = 11.0
            bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=1)
            bsdf.inputs["Emission Strength"].default_value = 16.0
            bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=max(2, f_brk))
            bsdf.inputs["Emission Strength"].default_value = 5.0
            bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=dur)

    elif beat_id == 9:
        # Heroic rear-3/4 victory pull-out: McLaren pulls ahead of Ferrari (legal closed wing, zero leaked cyan streaks)
        cam.data.lens = 36.0
        cam.data.dof.aperture_fstop = 4.5
        key_cam(1, (2.05, -0.15, 1.25), (-0.15, 3.10, 0.62), linear=True)
        key_cam(dur, (2.45, -0.95, 1.44), (-0.18, 3.55, 0.65), linear=True)
        add_camera_noise(cam, strength=0.003, scale=9.0)

    elif beat_id == 10:
        # Wide framing capturing BOTH Prop_FIA_CamPod (left-mid frame) AND all 4 black-ringed yellow FIA tracking dots on closed wing (right-mid)
        cam.data.lens = 32.0
        cam.data.dof.aperture_fstop = 4.5
        key_cam(1, (-1.42, 3.12, 1.68), (-0.12, 1.68, 1.00), linear=True)
        key_cam(dur, (-1.18, 2.84, 1.58), (-0.10, 1.72, 1.00), linear=True)
        add_camera_noise(cam, strength=0.003, scale=8.0)

    scene.camera = cam
    return cam


def configure_thumbnail(xray_val: bpy.types.Node, cut_xray_val: bpy.types.Node, wheel_xray_val: bpy.types.Node) -> None:
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 1
    scene.frame_set(1)

    set_col_visible("McLaren_Hero", True)
    set_col_visible("Ferrari_Rival", False)
    set_obj_visible("Prop_FIA_LoadRig", False)
    set_obj_visible("Prop_Actuator_LockRing", False)
    set_obj_visible("Prop_CarbonPly_Layers", False)
    set_obj_visible("Hero_McLaren_DRS_Flap", True)
    set_obj_visible("Prop_Brake_Rotor_L", False)
    set_obj_visible("Prop_Brake_Rotor_R", False)
    set_obj_visible("Prop_FIA_CamPod", False)
    for i in range(4):
        set_obj_visible(f"FIA_TrackDot_{i}", False)

    for rn in ("Aero_Upper_L", "Aero_Upper_C", "Aero_Upper_R", "Aero_SlotGap_L1", "Aero_SlotGap_L2", "Aero_SlotGap_R1", "Aero_SlotGap_R2", "Aero_Ferrari_DRS"):
        ro = bpy.data.objects.get(rn)
        if ro:
            clear_anim(ro)
    for rn in ("Aero_Upper_L", "Aero_Upper_C", "Aero_Upper_R", "Aero_SlotGap_L1", "Aero_SlotGap_L2", "Aero_SlotGap_R1", "Aero_SlotGap_R2"):
        set_obj_visible(rn, True)
    set_obj_visible("Aero_Ferrari_DRS", False)

    flap = bpy.data.objects["Hero_McLaren_DRS_Flap"]
    clear_anim(flap.data.shape_keys)
    flap.data.shape_keys.key_blocks["MiniDRS_Open"].value = 1.0
    clear_anim(xray_val.id_data)
    xray_val.outputs[0].default_value = 0.45
    cut_xray_val.outputs[0].default_value = 0.0
    clear_anim(wheel_xray_val.id_data)
    wheel_xray_val.outputs[0].default_value = 0.0

    cam, tgt = create_aimed_camera("Cam_Thumbnail", lens=40.0, fstop=4.2)
    # Show locked center actuator + dramatically lifted glowing cyan outer slot gap cleanly below y=11%..24% headline zone
    cam.location = (0.88, 3.45, 1.12)
    tgt.location = (0.0, 1.85, 0.94)
    scene.camera = cam


def main() -> None:
    mode, shots_filter = parse_args()
    schedule_doc = json.loads(SCHEDULE_JSON.read_text(encoding="utf-8"))
    shots = schedule_doc["shots"]

    bpy.ops.wm.open_mainfile(filepath=str(KIT_BLEND))
    scene = bpy.context.scene
    configure_optix_53(scene, mode)
    setup_bright_aero_world_and_floor(scene)
    _, xray_val, cut_xray_val, wheel_xray_val, mp_cyan, mp_red = setup_wing_xray_and_props()

    if mode == "thumb":
        configure_thumbnail(xray_val, cut_xray_val, wheel_xray_val)
        THUMB_RAW.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(THUMB_RAW)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"THUMB_RENDER_OK in {time.time() - t0:.2f}s -> {THUMB_RAW}")
        return

    if mode == "lookdev":
        b1 = shots[0]
        configure_beat(1, b1["durationFrames"], schedule_doc, xray_val, cut_xray_val, wheel_xray_val, mp_cyan, mp_red)
        scene.frame_set(1)
        out_p = QA_DIR / "lookdev_f0001.png"
        QA_DIR.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(out_p)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t0
        print(f"LOOKDEV_OK frame_time={dt:.2f}s -> {out_p}")
        return

    if mode == "contact_sheet":
        QA_DIR.mkdir(parents=True, exist_ok=True)
        for s in shots:
            bid = s["shot_id"]
            if shots_filter and bid not in shots_filter:
                continue
            dur = s["durationFrames"]
            configure_beat(bid, dur, schedule_doc, xray_val, cut_xray_val, wheel_xray_val, mp_cyan, mp_red)
            if bid == 1:
                pick_f = 1
            elif bid == 4:
                pick_f = min(dur, max(2, schedule_doc.get("ramBeat4LocalFrame", dur // 2) + 8))
            elif bid == 7:
                pick_f = min(dur, max(2, schedule_doc.get("gapOpenBeat7LocalFrame", dur // 2) + 10))
            elif bid == 8:
                pick_f = max(2, schedule_doc.get("brakeBeat8LocalFrame", 42) - 18)
            else:
                pick_f = max(2, int(dur * 0.55))
            scene.frame_set(pick_f)
            out_p = QA_DIR / f"beat{bid:02d}_f{pick_f:04d}.png"
            scene.render.filepath = str(out_p)
            t0 = time.time()
            bpy.ops.render.render(write_still=True)
            print(f"CONTACT_BEAT_{bid:02d} (f={pick_f}/{dur}) rendered in {time.time() - t0:.2f}s -> {out_p}")
            if bid == 8:
                # Also verify post-snap frame (wing snapped shut at f=brake+6)
                snap_f = min(dur, schedule_doc.get("brakeBeat8LocalFrame", 42) + 6)
                scene.frame_set(snap_f)
                snap_p = QA_DIR / f"beat08_snap_f{snap_f:04d}.png"
                scene.render.filepath = str(snap_p)
                bpy.ops.render.render(write_still=True)
                print(f"CONTACT_BEAT_08_SNAP (f={snap_f}/{dur}) -> {snap_p}")
        return

    if mode == "full":
        RENDERS_DIR.mkdir(parents=True, exist_ok=True)
        for s in shots:
            bid = s["shot_id"]
            if shots_filter and bid not in shots_filter:
                continue
            dur = s["durationFrames"]
            configure_beat(bid, dur, schedule_doc, xray_val, cut_xray_val, wheel_xray_val, mp_cyan, mp_red)
            shot_dir = RENDERS_DIR / f"shot{bid}"
            shot_dir.mkdir(parents=True, exist_ok=True)
            t_shot = time.time()
            for f in range(1, dur + 1):
                frame_png = shot_dir / f"frame_{f:04d}.png"
                if frame_png.exists() and frame_png.stat().st_size > 10000:
                    continue
                scene.frame_set(f)
                scene.render.filepath = str(frame_png)
                bpy.ops.render.render(write_still=True)
            dt_shot = time.time() - t_shot
            print(f"FULL_BEAT_{bid:02d}_DONE ({dur}f) in {dt_shot:.1f}s ({dt_shot/max(1,dur):.2f}s/f)")


if __name__ == "__main__":
    main()
