r"""
Episode 16 Blender 5.3.0 Scenes: "F1's Banned 20-Pound Speed Secret" (Hybrid v10.0).
- Fuses v9.0 bright dual-subject OptiX cutaways (Beats 3, 6, 7, 8, 12a) with
  @t4ctix-inspired transparent RGBA depth-layered poster/slate beats (Beats 1, 2, 4, 5, 9, 12b).
- Live-verified Blender 5.3 ShaderNodeMath alpha-preserving Bloom compositor on RGBA beats.
- ZERO banned nodes: NO ShaderNodeBevel, NO ShaderNodeAO, NO Principled Volume, NO Lensdist.
- Modes: --mode lookdev | contact | render | thumb [--shots 1,2,...]
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep16_renault_mass_damper")
KIT_BLEND = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep16\ep16_asset_kit.blend")
TEX_ROOT = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep15\textures")
SCHEDULE_JSON = EP_DIR / "audio" / "shot_schedule.json"
RENDERS_DIR = EP_DIR / "renders"
QA_DIR = EP_DIR / "qa"
THUMB_RAW = EP_DIR / "thumbnail" / "thumb_raw_cycles.png"

# Beats rendered as transparent RGBA + ShadowCatcher so Remotion places giant Anton typography BEHIND hero
RGBA_BEATS = {1, 2, 4, 5, 9}
POSTER_RED_BEATS = {2, 5, 9}
BLENDER_SHOWN_BEATS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 12]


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


def set_linear_keys(obj: bpy.types.Object) -> None:
    if not obj.animation_data or not obj.animation_data.action:
        return
    for fc in get_fcurves(obj.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def add_camera_noise(cam: bpy.types.Object, strength: float = 0.004, scale: float = 10.0) -> None:
    if not cam.animation_data or not cam.animation_data.action:
        cam.keyframe_insert("location", frame=1)
    for fc in get_fcurves(cam.animation_data.action):
        if fc.data_path == "location":
            m = fc.modifiers.new("NOISE")
            m.strength = strength
            m.scale = scale
            m.offset = fc.array_index * 17.3


def setup_compositor_53(scene: bpy.types.Scene, preserve_alpha_bloom: bool) -> None:
    scene.compositor_effects.clear()
    ef = scene.compositor_effects.new(name="Ep16V10Bloom")
    ng = bpy.data.node_groups.new("Ep16V10BloomTree", "CompositorNodeTree")
    ng.interface.new_socket(name="Image", in_out="INPUT", socket_type="NodeSocketColor")
    ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")

    gi = ng.nodes.new("NodeGroupInput")
    go = ng.nodes.new("NodeGroupOutput")

    glare = ng.nodes.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Quality"].default_value = "Medium"
    glare.inputs["Threshold"].default_value = 1.25
    glare.inputs["Smoothness"].default_value = 0.25
    glare.inputs["Strength"].default_value = 0.28
    glare.inputs["Size"].default_value = 0.55
    ng.links.new(gi.outputs["Image"], glare.inputs["Image"])

    if not preserve_alpha_bloom:
        ng.links.new(glare.outputs["Image"], go.inputs["Image"])
    else:
        # Blender 5.3 verified ShaderNodeMath alpha-preserving Bloom (CompositorNodeMath is removed in 5.3)
        sep_in = ng.nodes.new("CompositorNodeSeparateColor")
        sep_out = ng.nodes.new("CompositorNodeSeparateColor")
        comb = ng.nodes.new("CompositorNodeCombineColor")
        bw = ng.nodes.new("CompositorNodeRGBToBW")

        mul = ng.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 1.4

        mx = ng.nodes.new("ShaderNodeMath")
        mx.operation = "MAXIMUM"
        mx.use_clamp = True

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

    scene.render.use_motion_blur = mode not in ("thumb", "stamp")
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
    elif mode == "stamp":
        scene.cycles.samples = 48
        scene.cycles.adaptive_threshold = 0.025
    else:
        scene.cycles.samples = 24
        scene.cycles.adaptive_threshold = 0.035

    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_depth = "8"
    scene.cycles.film_transparent_glass = True


def setup_world_floors_and_lights(scene: bpy.types.Scene) -> bpy.types.Node:
    world = scene.world or bpy.data.worlds.new("Ep16World")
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
        mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(115.0))
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    else:
        bg.inputs["Color"].default_value = (0.26, 0.30, 0.36, 1.0)
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    col_env = get_col("Studio_Env")

    # 1. Studio Cyclorama Bowl (for RGB Studio beats 3, 6, 7, 8, 12a & Thumb)
    if "Studio_Cyclorama_Floor" not in bpy.data.objects:
        n_ring = 48
        radii_z = [
            (0.0, 0.0), (5.0, 0.0), (9.5, 0.0),
            (11.5, 0.35), (13.5, 1.4), (15.5, 3.6), (17.5, 6.8), (19.5, 11.0),
        ]
        mesh = bpy.data.meshes.new("Ep16_Bowl_Mesh")
        verts = [(0.0, -1.0, 0.0)]
        faces = []
        for r, z in radii_z[1:]:
            for a_i in range(n_ring):
                ang = (2.0 * math.pi * a_i) / n_ring
                verts.append((r * math.cos(ang), -1.0 + r * math.sin(ang), z))
        for a_i in range(n_ring):
            faces.append((0, 1 + a_i, 1 + ((a_i + 1) % n_ring)))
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

        mat = bpy.data.materials.new("Mat_Ep16_SlateFloor")
        fnt = mat.node_tree
        fnt.nodes.clear()
        fout = fnt.nodes.new("ShaderNodeOutputMaterial")
        fbsdf = fnt.nodes.new("ShaderNodeBsdfPrincipled")
        fbsdf.inputs["Specular IOR Level"].default_value = 0.36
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
        col_mix.inputs["B"].default_value = (0.42, 0.48, 0.56, 1.0)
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
            rt.image = r_img; rt.projection = "BOX"; rt.projection_blend = 0.25
            fnt.links.new(mp.outputs["Vector"], rt.inputs["Vector"])
            mm = fnt.nodes.new("ShaderNodeMath"); mm.operation = "MULTIPLY_ADD"
            mm.inputs[1].default_value = 0.35; mm.inputs[2].default_value = 0.42; mm.use_clamp = True
            fnt.links.new(rt.outputs["Color"], mm.inputs[0])
            fnt.links.new(mm.outputs["Value"], fbsdf.inputs["Roughness"])
        else:
            fbsdf.inputs["Roughness"].default_value = 0.55
        if nrm_p.exists():
            n_img = bpy.data.images.load(str(nrm_p), check_existing=True)
            n_img.colorspace_settings.name = "Non-Color"
            ntex = fnt.nodes.new("ShaderNodeTexImage")
            ntex.image = n_img; ntex.projection = "BOX"; ntex.projection_blend = 0.25
            fnt.links.new(mp.outputs["Vector"], ntex.inputs["Vector"])
            nm = fnt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 0.20
            fnt.links.new(ntex.outputs["Color"], nm.inputs["Color"])
            fnt.links.new(nm.outputs["Normal"], fbsdf.inputs["Normal"])
        floor_obj.data.materials.append(mat)

    # 2. Shadow Catcher Plane (16m x 16m at Z=0.0 for RGBA Depth-Layered Beats)
    if "Floor_ShadowCatcher" not in bpy.data.objects:
        bpy.ops.mesh.primitive_plane_add(size=16.0, location=(0.0, -1.5, 0.0))
        sc_plane = bpy.context.active_object
        sc_plane.name = "Floor_ShadowCatcher"
        link_to(sc_plane, col_env)
        sc_plane.is_shadow_catcher = True

    def ensure_area(name, loc, target, energy, color, sx, sy):
        if name in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
        ld = bpy.data.lights.new(name, type="AREA")
        ld.shape = "RECTANGLE"; ld.size = sx; ld.size_y = sy
        ld.energy = energy; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        col_env.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    ensure_area("Light_TopSoftbox", (0.0, -2.2, 3.6), (0.0, -2.2, 0.45), 540.0, (1.0, 0.96, 0.90), 5.0, 2.2)
    ensure_area("Light_NoseKey", (2.2, -3.8, 1.9), (0.0, -2.2, 0.45), 340.0, (1.0, 0.94, 0.86), 2.4, 1.4)
    ensure_area("Light_CyanRim", (-2.4, -0.6, 2.0), (0.0, -2.2, 0.50), 300.0, (0.65, 0.92, 1.0), 2.8, 1.2)
    ensure_area("Light_PosterRim", (0.0, 1.4, 2.3), (0.0, -2.4, 0.45), 420.0, (1.0, 0.85, 0.72), 4.2, 1.5)
    ensure_area("Light_FrontWash", (0.0, -6.2, 2.6), (0.0, -2.2, 0.60), 320.0, (0.90, 0.95, 1.0), 5.5, 2.2)
    return bg


def setup_nose_cutaway_and_flows() -> tuple[bpy.types.Node, bpy.types.Node, bpy.types.Node]:
    """Attach clean shader cutaway window (zero non-manifold Boolean errors!) + Fresnel X-ray shader on Mat_Renault_R26."""
    # Remove any leftover Boolean cutter cube if present
    cutter = bpy.data.objects.get("R26_Nose_Cutaway_Cutter")
    if cutter:
        bpy.data.objects.remove(cutter, do_unlink=True)

    r26_mat = bpy.data.materials["Mat_Renault_R26"]
    nt = r26_mat.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    orig_surf = out.inputs["Surface"].links[0].from_socket

    # 1. Cutaway pocket shader transparency (X > -0.02, Y in [-2.42..-1.94], Z in [0.22..0.68])
    cut_val = nt.nodes.new("ShaderNodeValue")
    cut_val.name = "NoseCutAmount"
    cut_val.outputs[0].default_value = 0.0

    # 2. Fresnel X-ray acrylic shell node (Beat 5)
    xray_val = nt.nodes.new("ShaderNodeValue")
    xray_val.name = "NoseXRayAmount"
    xray_val.outputs[0].default_value = 0.0

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])

    # Cutaway window mask (camera-facing starboard side of nose bay X in [-0.01..0.28], Y in [-2.42..-1.94], Z in [0.21..0.69])
    cx1 = nt.nodes.new("ShaderNodeMath"); cx1.operation = "GREATER_THAN"; cx1.inputs[1].default_value = -0.01
    cx2 = nt.nodes.new("ShaderNodeMath"); cx2.operation = "LESS_THAN"; cx2.inputs[1].default_value = 0.28
    cy1 = nt.nodes.new("ShaderNodeMath"); cy1.operation = "GREATER_THAN"; cy1.inputs[1].default_value = -2.42
    cy2 = nt.nodes.new("ShaderNodeMath"); cy2.operation = "LESS_THAN"; cy2.inputs[1].default_value = -1.94
    cz1 = nt.nodes.new("ShaderNodeMath"); cz1.operation = "GREATER_THAN"; cz1.inputs[1].default_value = 0.21
    cz2 = nt.nodes.new("ShaderNodeMath"); cz2.operation = "LESS_THAN"; cz2.inputs[1].default_value = 0.69
    for node, sock in [(cx1, "X"), (cx2, "X"), (cy1, "Y"), (cy2, "Y"), (cz1, "Z"), (cz2, "Z")]:
        nt.links.new(sep.outputs[sock], node.inputs[0])
    mcx = nt.nodes.new("ShaderNodeMath"); mcx.operation = "MULTIPLY"; nt.links.new(cx1.outputs["Value"], mcx.inputs[0]); nt.links.new(cx2.outputs["Value"], mcx.inputs[1])
    mcy = nt.nodes.new("ShaderNodeMath"); mcy.operation = "MULTIPLY"; nt.links.new(cy1.outputs["Value"], mcy.inputs[0]); nt.links.new(cy2.outputs["Value"], mcy.inputs[1])
    mcz = nt.nodes.new("ShaderNodeMath"); mcz.operation = "MULTIPLY"; nt.links.new(cz1.outputs["Value"], mcz.inputs[0]); nt.links.new(cz2.outputs["Value"], mcz.inputs[1])
    mc1 = nt.nodes.new("ShaderNodeMath"); mc1.operation = "MULTIPLY"; nt.links.new(mcx.outputs["Value"], mc1.inputs[0]); nt.links.new(mcy.outputs["Value"], mc1.inputs[1])
    mc2 = nt.nodes.new("ShaderNodeMath"); mc2.operation = "MULTIPLY"; nt.links.new(mc1.outputs["Value"], mc2.inputs[0]); nt.links.new(mcz.outputs["Value"], mc2.inputs[1])
    mc_gate = nt.nodes.new("ShaderNodeMath"); mc_gate.operation = "MULTIPLY"; nt.links.new(mc2.outputs["Value"], mc_gate.inputs[0]); nt.links.new(cut_val.outputs[0], mc_gate.inputs[1])

    # X-ray nosecone shell mask (Y in [-2.70..-1.78], |X| < 0.28)
    gy1 = nt.nodes.new("ShaderNodeMath"); gy1.operation = "GREATER_THAN"; gy1.inputs[1].default_value = -2.70
    gy2 = nt.nodes.new("ShaderNodeMath"); gy2.operation = "LESS_THAN"; gy2.inputs[1].default_value = -1.78
    gx1 = nt.nodes.new("ShaderNodeMath"); gx1.operation = "GREATER_THAN"; gx1.inputs[1].default_value = -0.28
    gx2 = nt.nodes.new("ShaderNodeMath"); gx2.operation = "LESS_THAN"; gx2.inputs[1].default_value = 0.28
    nt.links.new(sep.outputs["Y"], gy1.inputs[0]); nt.links.new(sep.outputs["Y"], gy2.inputs[0])
    nt.links.new(sep.outputs["X"], gx1.inputs[0]); nt.links.new(sep.outputs["X"], gx2.inputs[0])
    my = nt.nodes.new("ShaderNodeMath"); my.operation = "MULTIPLY"; nt.links.new(gy1.outputs["Value"], my.inputs[0]); nt.links.new(gy2.outputs["Value"], my.inputs[1])
    mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MULTIPLY"; nt.links.new(gx1.outputs["Value"], mx.inputs[0]); nt.links.new(gx2.outputs["Value"], mx.inputs[1])
    mxy = nt.nodes.new("ShaderNodeMath"); mxy.operation = "MULTIPLY"; nt.links.new(my.outputs["Value"], mxy.inputs[0]); nt.links.new(mx.outputs["Value"], mxy.inputs[1])
    mg = nt.nodes.new("ShaderNodeMath"); mg.operation = "MULTIPLY"; nt.links.new(mxy.outputs["Value"], mg.inputs[0]); nt.links.new(xray_val.outputs[0], mg.inputs[1])

    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.28
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.0, 0.90, 1.0, 1.0); em.inputs["Strength"].default_value = 4.0
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix_x = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lw.outputs["Fresnel"], mix_x.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix_x.inputs[1])
    nt.links.new(em.outputs["Emission"], mix_x.inputs[2])

    mix_xray = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mg.outputs["Value"], mix_xray.inputs["Fac"])
    nt.links.new(orig_surf, mix_xray.inputs[1])
    nt.links.new(mix_x.outputs["Shader"], mix_xray.inputs[2])

    # Apply pure transparent cutaway bay on top
    trans_cut = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix_cut = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mc_gate.outputs["Value"], mix_cut.inputs["Fac"])
    nt.links.new(mix_xray.outputs["Shader"], mix_cut.inputs[1])
    nt.links.new(trans_cut.outputs["BSDF"], mix_cut.inputs[2])
    nt.links.new(mix_cut.outputs["Shader"], out.inputs["Surface"])

    # Upgrade Mat_Aero_Cyan to UV-scrolled dashed flow streamlines
    m = bpy.data.materials["Mat_Aero_Cyan"]
    mnt = m.node_tree
    mnt.nodes.clear()
    mo = mnt.nodes.new("ShaderNodeOutputMaterial")
    mmix = mnt.nodes.new("ShaderNodeMixShader")
    mtrans = mnt.nodes.new("ShaderNodeBsdfTransparent")
    mem = mnt.nodes.new("ShaderNodeEmission")
    mem.inputs["Color"].default_value = (0.0, 0.92, 1.0, 1.0)
    mem.inputs["Strength"].default_value = 6.5

    for ro in get_col("Aero_FX").objects:
        if ro.type == "CURVE":
            ro.data.bevel_depth = 0.0045
            ro.data.extrude = 0.0

    uv = mnt.nodes.new("ShaderNodeTexCoord")
    mp = mnt.nodes.new("ShaderNodeMapping"); mp.name = "FlowMapping"
    sxyz = mnt.nodes.new("ShaderNodeSeparateXYZ")
    wave = mnt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"; wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 1.35; wave.inputs["Distortion"].default_value = 0.35
    ramp = mnt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.20; ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = 0.80; ramp.color_ramp.elements[1].color = (1, 1, 1, 1)

    mnt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
    mnt.links.new(mp.outputs["Vector"], sxyz.inputs["Vector"])
    mnt.links.new(sxyz.outputs["X"], wave.inputs["Vector"])
    mnt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    mnt.links.new(ramp.outputs["Color"], mmix.inputs["Fac"])
    mnt.links.new(mtrans.outputs["BSDF"], mmix.inputs[1])
    mnt.links.new(mem.outputs["Emission"], mmix.inputs[2])
    mnt.links.new(mmix.outputs["Shader"], mo.inputs["Surface"])
    return cut_val, xray_val, mp


def create_aimed_camera(name: str, lens: float, fstop: float, shift_y: float = 0.0) -> tuple[bpy.types.Object, bpy.types.Object]:
    col_cam = get_col("Cameras")
    for n in (name, f"{name}_Target"):
        if n in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[n], do_unlink=True)
    tgt = bpy.data.objects.new(f"{name}_Target", None)
    col_cam.objects.link(tgt)
    cd = bpy.data.cameras.new(name)
    cd.lens = lens; cd.sensor_width = 36.0; cd.clip_start = 0.05; cd.clip_end = 120.0
    cd.shift_y = shift_y
    cd.dof.use_dof = True; cd.dof.focus_object = tgt; cd.dof.aperture_fstop = fstop
    cam = bpy.data.objects.new(name, cd)
    col_cam.objects.link(cam)
    tt = cam.constraints.new("TRACK_TO")
    tt.target = tgt; tt.track_axis = "TRACK_NEGATIVE_Z"; tt.up_axis = "UP_Y"
    return cam, tgt


def set_nose_cutaway(cut_val: bpy.types.Node, active: bool) -> None:
    cut_val.outputs[0].default_value = 1.0 if active else 0.0
    set_obj_visible("Damper_Cutaway_GlowRim", active)


def animate_damper_bounce(kf_dz: list[tuple[int, float]], linear: bool = False) -> None:
    """Animate 9 kg tungsten mass (Z=0.44+dz) + physically coupled upper/lower helical spring Z-scales."""
    mass = bpy.data.objects["Damper_Tungsten_9kg"]
    sp_lo = bpy.data.objects["Damper_Spring_Lower"]
    sp_hi = bpy.data.objects["Damper_Spring_Upper"]
    for o in (mass, sp_lo, sp_hi):
        clear_anim(o)
    mass.location = (0.0, -2.18, 0.44)
    sp_lo.location = (0.0, -2.18, 0.268)
    sp_hi.location = (0.0, -2.18, 0.612)
    for f, dz in kf_dz:
        mass.location = (0.0, -2.18, 0.44 + dz)
        mass.keyframe_insert("location", frame=f)
        sp_lo.scale = (1.0, 1.0, max(0.32, (0.114 + dz) / 0.114))
        sp_lo.keyframe_insert("scale", frame=f)
        sp_hi.scale = (1.0, 1.0, -max(0.32, (0.114 - dz) / 0.114))
        sp_hi.keyframe_insert("scale", frame=f)
    if linear:
        for o in (mass, sp_lo, sp_hi):
            set_linear_keys(o)


def reset_rig_positions() -> None:
    r26 = bpy.data.objects["Asset_RenaultR26"]
    fer = bpy.data.objects["Asset_FerrariSF23"]
    clear_anim(r26); clear_anim(fer)
    r26.location = (0.0, 0.0, 0.0); r26.rotation_euler = (0.0, 0.0, 0.0)
    fer.location = (-1.35, 1.55, 0.0); fer.rotation_euler = (0.0, 0.0, 0.0)
    for o in list(get_col("MassDamper_Rig").objects):
        clear_anim(o)
    bpy.data.objects["Damper_Outer_Tube"].location = (0.0, -2.18, 0.44)
    bpy.data.objects["Damper_Guide_Shaft"].location = (0.0, -2.18, 0.44)
    bpy.data.objects["Damper_Bulkhead_Top"].location = (0.0, -2.18, 0.622)
    bpy.data.objects["Damper_Bulkhead_Bot"].location = (0.0, -2.18, 0.258)
    animate_damper_bounce([(1, 0.0)])


def configure_beat(
    beat_id: int,
    dur: int,
    cues: dict,
    bg_node: bpy.types.Node,
    cut_val: bpy.types.Node,
    xray_val: bpy.types.Node,
    mp_flow: bpy.types.Node,
    stamp_still: bool = False,
) -> bpy.types.Object:
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 1 if stamp_still else dur

    reset_rig_positions()
    clear_anim(cut_val.id_data)
    cut_val.outputs[0].default_value = 0.0
    xray_val.outputs[0].default_value = 0.0
    clear_anim(mp_flow.id_data)

    is_rgba = (beat_id in RGBA_BEATS) or stamp_still
    is_poster = (beat_id in POSTER_RED_BEATS) or stamp_still

    scene.render.film_transparent = is_rgba
    scene.render.image_settings.color_mode = "RGBA" if is_rgba else "RGB"
    setup_compositor_53(scene, preserve_alpha_bloom=is_rgba)

    set_obj_visible("Studio_Cyclorama_Floor", not is_rgba)
    set_obj_visible("Floor_ShadowCatcher", is_rgba)
    bg_node.inputs["Strength"].default_value = 0.62 if is_poster else 0.92
    bpy.data.objects["Light_PosterRim"].data.energy = 680.0 if is_poster else 340.0

    # Visibility defaults
    set_col_visible("Renault_R26_Hero", True)
    set_col_visible("MassDamper_Rig", beat_id in (1, 3, 5, 6, 7, 9))
    set_col_visible("Ferrari_Rival", beat_id in (3, 4, 8, 12) and not stamp_still)
    set_obj_visible("Prop_Pit_Scale", beat_id == 2)
    set_obj_visible("Prop_Chicane_Kerb", beat_id in (4, 7, 8))
    set_col_visible("Aero_FX", beat_id in (5, 8))

    for rn in ("Aero_Nose_Top_L", "Aero_Nose_Top_R", "Aero_Nose_Side_R"):
        set_obj_visible(rn, beat_id == 5)
    for rn in ("Aero_Ground_L", "Aero_Ground_R"):
        set_obj_visible(rn, beat_id == 8)

    r26 = bpy.data.objects["Asset_RenaultR26"]
    fer = bpy.data.objects["Asset_FerrariSF23"]

    # Stamp mode (Beat 12b — 1 crisp 48spp RGBA R26 3/4 shot framed in middle band between top DEDA & bottom CLIPS)
    if stamp_still:
        set_nose_cutaway(cut_val, False)
        cam, tgt = create_aimed_camera("Cam_Stamp", lens=36.0, fstop=5.6, shift_y=-0.02)
        cam.location = (2.15, -5.25, 0.88)
        tgt.location = (0.0, -1.35, 0.26)
        scene.camera = cam
        return cam

    if beat_id == 1:
        # Bright dual-subject Frame 0 (studio_depth RGBA): full R26 nose + cutaway opening smoothly by 0.65s!
        set_nose_cutaway(cut_val, True)
        cut_val.outputs[0].default_value = 0.0; cut_val.outputs[0].keyframe_insert("default_value", frame=1)
        cut_val.outputs[0].default_value = 1.0; cut_val.outputs[0].keyframe_insert("default_value", frame=16)
        animate_damper_bounce([(1, -0.025), (18, 0.045), (36, -0.035), (dur, 0.020)])
        cam, tgt = create_aimed_camera("Cam_S1", lens=40.0, fstop=4.8, shift_y=0.07)
        cam.location = (1.78, -4.68, 0.98); cam.keyframe_insert("location", frame=1)
        cam.location = (1.18, -3.72, 0.78); cam.keyframe_insert("location", frame=dur)
        tgt.location = (0.0, -2.05, 0.44); tgt.keyframe_insert("location", frame=1)
        tgt.location = (0.0, -2.18, 0.44); tgt.keyframe_insert("location", frame=dur)
        set_linear_keys(cam); set_linear_keys(tgt)
        scene.camera = cam
        return cam

    if beat_id == 2:
        # Poster Red RGBA: Carbon wing element hovering cleanly above digital pit scale ($1M / GRAM fully clear above!)
        set_nose_cutaway(cut_val, False)
        set_col_visible("Renault_R26_Hero", False)
        w_el = bpy.data.objects["Prop_Carbon_WingElement"]
        clear_anim(w_el)
        w_el.location = (0.0, 0.0, 0.12); w_el.keyframe_insert("location", frame=1)
        w_el.location = (0.0, 0.0, 0.21); w_el.keyframe_insert("location", frame=dur)
        cam, tgt = create_aimed_camera("Cam_S2", lens=48.0, fstop=4.5, shift_y=0.14)
        cam.location = (0.95, -5.65, 0.42); cam.keyframe_insert("location", frame=1)
        cam.location = (0.72, -5.45, 0.36); cam.keyframe_insert("location", frame=dur)
        tgt.location = (0.0, -4.35, 0.16)
        add_camera_noise(cam, 0.003)
        scene.camera = cam
        return cam

    if beat_id == 3:
        # Bright Studio RGB: Rivals laughed — R26 cutaway bolts shut while Ferrari looms behind
        set_nose_cutaway(cut_val, True)
        cut_val.outputs[0].default_value = 1.0; cut_val.outputs[0].keyframe_insert("default_value", frame=1)
        cut_val.outputs[0].default_value = 0.0; cut_val.outputs[0].keyframe_insert("default_value", frame=48)
        fer.location = (-1.18, 1.15, 0.0)
        animate_damper_bounce([(1, 0.01), (dur, -0.01)])
        cam, tgt = create_aimed_camera("Cam_S3", lens=42.0, fstop=4.2, shift_y=0.0)
        cam.location = (1.58, -3.85, 0.88); cam.keyframe_insert("location", frame=1)
        cam.location = (1.92, -3.15, 0.96); cam.keyframe_insert("location", frame=dur)
        tgt.location = (-0.25, -1.65, 0.48)
        add_camera_noise(cam, 0.004)
        scene.camera = cam
        return cam

    if beat_id == 4:
        # Bright Studio Depth RGBA: R26 smashing flat over 3D chicane kerbs while Ferrari bounces behind (-0.3s / LAP)
        set_nose_cutaway(cut_val, False)
        fer.location = (-0.95, 2.35, 0.0)
        kerb_f = int(cues.get("kerbBeat4LocalFrame", 19))
        fer.location = (-0.95, 2.35, 0.0); fer.keyframe_insert("location", frame=1)
        fer.location = (-0.95, 2.05, 0.09); fer.keyframe_insert("location", frame=kerb_f)
        fer.location = (-0.95, 1.85, 0.01); fer.keyframe_insert("location", frame=min(dur, kerb_f + 12))
        fer.location = (-0.95, 1.65, 0.06); fer.keyframe_insert("location", frame=dur)
        fer.rotation_euler = (0.0, 0.0, 0.0); fer.keyframe_insert("rotation_euler", frame=1)
        fer.rotation_euler = (math.radians(-4.5), math.radians(2.8), 0.0); fer.keyframe_insert("rotation_euler", frame=kerb_f)
        fer.rotation_euler = (math.radians(2.2), math.radians(-1.5), 0.0); fer.keyframe_insert("rotation_euler", frame=dur)

        cam, tgt = create_aimed_camera("Cam_S4", lens=38.0, fstop=5.0, shift_y=0.07)
        cam.location = (1.82, -4.15, 0.44); cam.keyframe_insert("location", frame=1)
        cam.location = (1.42, -3.45, 0.36); cam.keyframe_insert("location", frame=dur)
        tgt.location = (-0.15, -1.65, 0.34)
        add_camera_noise(cam, 0.006)
        scene.camera = cam
        return cam

    if beat_id == 5:
        # Poster Red RGBA: Fresnel X-Ray glass nosecone + external glowing cyan airflow ribbons (SEALED behind!)
        set_nose_cutaway(cut_val, False)
        xray_val.outputs[0].default_value = 0.0; xray_val.outputs[0].keyframe_insert("default_value", frame=1)
        xray_val.outputs[0].default_value = 0.90; xray_val.outputs[0].keyframe_insert("default_value", frame=18)
        animate_damper_bounce([(1, 0.03), (45, -0.03), (dur, 0.02)])
        mp_flow.inputs["Location"].default_value = (0.0, 0.0, 0.0); mp_flow.inputs["Location"].keyframe_insert("default_value", frame=1)
        mp_flow.inputs["Location"].default_value = (-7.5, 0.0, 0.0); mp_flow.inputs["Location"].keyframe_insert("default_value", frame=dur)
        for fc in get_fcurves(mp_flow.id_data.animation_data.action):
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR"

        cam, tgt = create_aimed_camera("Cam_S5", lens=52.0, fstop=4.2, shift_y=0.09)
        cam.location = (1.28, -3.48, 0.72); cam.keyframe_insert("location", frame=1)
        cam.location = (1.06, -3.05, 0.62); cam.keyframe_insert("location", frame=dur)
        tgt.location = (0.0, -2.18, 0.44)
        add_camera_noise(cam, 0.003)
        scene.camera = cam
        return cam

    if beat_id == 6:
        # Bright Studio RGB: Tight macro cutaway dive inside nosecone showing 9 kg tungsten + helical springs!
        set_nose_cutaway(cut_val, True)
        animate_damper_bounce([(1, 0.0), (24, 0.040), (52, -0.040), (dur, 0.015)])
        cam, tgt = create_aimed_camera("Cam_S6", lens=58.0, fstop=3.8, shift_y=0.0)
        cam.location = (0.98, -2.85, 0.56); cam.keyframe_insert("location", frame=1)
        cam.location = (0.76, -2.55, 0.48); cam.keyframe_insert("location", frame=dur)
        tgt.location = (0.0, -2.18, 0.44)
        set_linear_keys(cam)
        add_camera_noise(cam, 0.0025)
        scene.camera = cam
        return cam

    if beat_id == 7:
        # Bright Studio RGB: Counter-oscillation physics proof! Kerb up -> tungsten block shoots DOWN opposite!
        set_nose_cutaway(cut_val, True)
        bf = int(cues.get("bounceBeat7LocalFrame", 22))
        animate_damper_bounce([
            (1, 0.01),
            (max(4, bf - 6), 0.028),
            (bf + 2, -0.060),
            (min(dur, bf + 16), 0.048),
            (dur, -0.015),
        ])
        r26.location = (0.0, 0.0, 0.0); r26.keyframe_insert("location", frame=1)
        r26.location = (0.0, 0.0, 0.022); r26.keyframe_insert("location", frame=max(3, bf - 3))
        r26.location = (0.0, 0.0, 0.002); r26.keyframe_insert("location", frame=min(dur, bf + 10))
        r26.location = (0.0, 0.0, 0.0); r26.keyframe_insert("location", frame=dur)

        cam, tgt = create_aimed_camera("Cam_S7", lens=44.0, fstop=4.8, shift_y=0.0)
        cam.location = (0.86, -3.22, 0.74); cam.keyframe_insert("location", frame=1)
        cam.location = (0.76, -3.02, 0.68); cam.keyframe_insert("location", frame=dur)
        tgt.location = (0.0, -2.18, 0.36)
        add_camera_noise(cam, 0.003)
        scene.camera = cam
        return cam

    if beat_id == 8:
        # Bright Studio RGB: Asphalt-level macro — front wing glued 15mm off asphalt + glowing suction stream!
        set_nose_cutaway(cut_val, False)
        fer.location = (-1.10, 1.95, 0.0)
        fer.location = (-1.10, 1.95, 0.06); fer.keyframe_insert("location", frame=1)
        fer.location = (-1.10, 1.65, 0.01); fer.keyframe_insert("location", frame=dur // 2)
        fer.location = (-1.10, 1.35, 0.07); fer.keyframe_insert("location", frame=dur)
        mp_flow.inputs["Location"].default_value = (0.0, 0.0, 0.0); mp_flow.inputs["Location"].keyframe_insert("default_value", frame=1)
        mp_flow.inputs["Location"].default_value = (-6.5, 0.0, 0.0); mp_flow.inputs["Location"].keyframe_insert("default_value", frame=dur)
        for fc in get_fcurves(mp_flow.id_data.animation_data.action):
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR"

        cam, tgt = create_aimed_camera("Cam_S8", lens=50.0, fstop=4.2, shift_y=0.0)
        cam.location = (1.18, -3.72, 0.22); cam.keyframe_insert("location", frame=1)
        cam.location = (0.86, -3.45, 0.16); cam.keyframe_insert("location", frame=dur)
        tgt.location = (0.0, -2.55, 0.16)
        add_camera_noise(cam, 0.004)
        scene.camera = cam
        return cam

    if beat_id == 9:
        # Poster Red RGBA: FIA appeal! Damper assembly extracted cleanly up/out of R26 nose (LEGAL -> BANNED)
        set_nose_cutaway(cut_val, True)
        af = int(cues.get("appealBeat9LocalFrame", 42))
        animate_damper_bounce([(1, 0.0), (max(2, af - 6), 0.0)])
        for obj_n, z0 in [("Damper_Outer_Tube", 0.44), ("Damper_Guide_Shaft", 0.44), ("Damper_Bulkhead_Top", 0.622), ("Damper_Bulkhead_Bot", 0.258)]:
            o = bpy.data.objects[obj_n]
            o.location = (0.0, -2.18, z0); o.keyframe_insert("location", frame=1)
            o.location = (0.0, -2.18, z0); o.keyframe_insert("location", frame=af)
            o.location = (0.14, -2.18, z0 + 0.36); o.keyframe_insert("location", frame=min(dur, af + 26))
        mass = bpy.data.objects["Damper_Tungsten_9kg"]
        mass.location = (0.0, -2.18, 0.44); mass.keyframe_insert("location", frame=af)
        mass.location = (0.14, -2.18, 0.80); mass.keyframe_insert("location", frame=min(dur, af + 26))

        cam, tgt = create_aimed_camera("Cam_S9", lens=46.0, fstop=4.8, shift_y=0.09)
        cam.location = (1.52, -3.72, 0.84); cam.keyframe_insert("location", frame=1)
        cam.location = (1.32, -3.45, 0.90); cam.keyframe_insert("location", frame=dur)
        tgt.location = (0.05, -2.18, 0.56)
        add_camera_noise(cam, 0.003)
        scene.camera = cam
        return cam

    # Beat 12a (RGB Bright Studio): Dramatic nose-to-nose showdown Renault R26 vs Ferrari SF23!
    set_nose_cutaway(cut_val, False)
    fer.location = (0.0, -6.28, 0.0)
    fer.rotation_euler = (0.0, 0.0, math.pi)
    cam, tgt = create_aimed_camera("Cam_S12", lens=42.0, fstop=5.0, shift_y=0.0)
    cam.location = (2.35, -3.50, 0.80); cam.keyframe_insert("location", frame=1)
    cam.location = (2.02, -3.50, 0.68); cam.keyframe_insert("location", frame=dur)
    tgt.location = (0.0, -3.45, 0.34)
    add_camera_noise(cam, 0.003)
    scene.camera = cam
    return cam


def render_thumbnail(bg_node: bpy.types.Node, cut_val: bpy.types.Node, xray_val: bpy.types.Node) -> None:
    scene = bpy.context.scene
    reset_rig_positions()
    clear_anim(cut_val.id_data)
    cut_val.outputs[0].default_value = 0.0
    xray_val.outputs[0].default_value = 0.0
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGB"
    setup_compositor_53(scene, preserve_alpha_bloom=False)
    set_obj_visible("Studio_Cyclorama_Floor", True)
    set_obj_visible("Floor_ShadowCatcher", False)
    bg_node.inputs["Strength"].default_value = 0.95

    set_col_visible("Renault_R26_Hero", True)
    set_col_visible("MassDamper_Rig", True)
    set_col_visible("Ferrari_Rival", True)
    set_obj_visible("Prop_Pit_Scale", False)
    set_obj_visible("Prop_Chicane_Kerb", False)
    set_col_visible("Aero_FX", False)
    set_nose_cutaway(cut_val, True)
    bpy.data.objects["Asset_FerrariSF23"].location = (-1.15, 1.35, 0.0)

    cam, tgt = create_aimed_camera("Cam_Thumbnail", lens=40.0, fstop=5.0, shift_y=0.0)
    cam.location = (1.72, -4.55, 0.96)
    tgt.location = (-0.10, -1.95, 0.64)  # leaves clean upper y=11..24% studio sweep for headline!
    scene.camera = cam
    scene.frame_set(1)
    THUMB_RAW.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(THUMB_RAW)
    bpy.ops.render.render(write_still=True)
    print(f"[ep16_scenes] Thumbnail Cycles rendered -> {THUMB_RAW}")


def build_contact_sheet_3x4(schedule_doc: dict, shot_frames: dict[int, Path]) -> None:
    """Composite all 12 beats into 3x4 QA sheet using system Python PIL."""
    helper = (
        "import numpy as np\n"
        "from pathlib import Path\n"
        "from PIL import Image, ImageDraw, ImageFont\n"
        "ep = Path(r'C:\\Users\\siham\\OneDrive\\Desktop\\DedaClips\\episodes\\ep16_renault_mass_damper')\n"
        "cdir = ep / 'qa' / '_contact_raw'\n"
        "sf = {i: cdir / f'b{i:02d}.png' for i in range(1, 10)}\n"
        "sf[10] = ep / 'renders' / 'shot10' / 'frame_0024.png'\n"
        "sf[11] = ep / 'renders' / 'shot11' / 'frame_0032.png'\n"
        "sf[12] = cdir / 'b12b_stamp.png'\n"
        "W, H, pw, ph = 1080, 1920, 360, 640\n"
        "sheet = Image.new('RGB', (4*pw, 3*ph), (16, 18, 22))\n"
        "fp = r'C:\\Windows\\Fonts\\impact.ttf'\n"
        "fb = ImageFont.truetype(fp, 225)\n"
        "fs = ImageFont.truetype(r'C:\\Windows\\Fonts\\arialbd.ttf', 32)\n"
        "fl = ImageFont.truetype(r'C:\\Windows\\Fonts\\arialbd.ttf', 22)\n"
        "def mr(c0,c1,c2):\n"
        "    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)\n"
        "    d = np.clip(np.sqrt(((xx-W*0.5)/(W*0.62))**2 + ((yy-H*0.46)/(H*0.52))**2), 0.0, 1.0)\n"
        "    bg = np.where(d[:,:,None]<0.55, np.array(c0)*(1-d[:,:,None]/0.55)+np.array(c1)*(d[:,:,None]/0.55), np.array(c1)*(1-(d[:,:,None]-0.55)/0.45)+np.array(c2)*((d[:,:,None]-0.55)/0.45))\n"
        "    return Image.fromarray(np.clip(bg,0,255).astype(np.uint8),'RGB').convert('RGBA')\n"
        "crimson = mr((255,26,36),(217,8,18),(138,0,6))\n"
        "slate = mr((196,208,223),(124,138,156),(70,80,96))\n"
        "meta = {1:('studio_depth','+20 LBS','2006 RENAULT R26','B1 Frame 0 Hook'),2:('poster_red','$1M / GRAM','F1 WEIGHT MARGIN','B2 Pit Scale'),3:('studio',None,None,'B3 Rivals Laughed'),4:('studio_depth','-0.3s / LAP','CHICANE KERBS','B4 Kerb Crush'),5:('poster_red','SEALED','NO AIRFLOW CONTACT','B5 Fresnel X-Ray'),6:('studio',None,None,'B6 9KG Tungsten'),7:('studio',None,None,'B7 Counter-Bounce'),8:('studio',None,None,'B8 Wing Glued'),9:('poster_red','BANNED','FIA APPEAL AUG 2006','B9 Damper Out'),10:('poster_red','BRIATORE','RENAULT BOSS 2006','B10 Briatore'),11:('poster_red','ALONSO','MONZA 2006','B11 Alonso'),12:('stamp_dual','DEDA / CLIPS',None,'B12b Brand Stamp')}\n"
        "for idx in range(1,13):\n"
        "    k,w1,s1,tag = meta[idx]\n"
        "    fg = Image.open(sf[idx])\n"
        "    if k=='studio': comp = fg.convert('RGB')\n"
        "    elif k=='stamp_dual':\n"
        "        bg=crimson.copy(); d=ImageDraw.Draw(bg)\n"
        "        d.text((W*0.5,330),'DEDA',fill=(8,10,14,255),font=ImageFont.truetype(fp,295),anchor='mm')\n"
        "        d.text((W*0.5,1490),'CLIPS',fill=(8,10,14,255),font=ImageFont.truetype(fp,295),anchor='mm')\n"
        "        comp=Image.alpha_composite(bg, fg.convert('RGBA')).convert('RGB')\n"
        "    else:\n"
        "        bg=slate.copy() if k=='studio_depth' else crimson.copy(); d=ImageDraw.Draw(bg)\n"
        "        col=(11,15,22,215) if k=='studio_depth' else (8,10,14,255)\n"
        "        if w1: d.text((W*0.5,375),w1,fill=col,font=fb,anchor='mm')\n"
        "        if s1: d.text((W*0.5,515),s1,fill=col,font=fs,anchor='mm')\n"
        "        comp=Image.alpha_composite(bg, fg.convert('RGBA')).convert('RGB')\n"
        "    th=comp.resize((pw,ph), Image.Resampling.LANCZOS)\n"
        "    td=ImageDraw.Draw(th); td.rectangle([6,6,250,34],fill=(10,12,16)); td.text((12,10),tag,fill=(255,216,59),font=fl)\n"
        "    sheet.paste(th,(((idx-1)%4)*pw,((idx-1)//4)*ph))\n"
        "sheet.save(ep / 'qa' / 'ep16_contact_sheet_3x4.png')\n"
    )
    subprocess.run(["python", "-c", helper], check=True)
    print(f"[ep16_scenes] Contact sheet saved -> {QA_DIR / 'ep16_contact_sheet_3x4.png'}")


def main() -> None:
    mode, shots_filter = parse_args()
    bpy.ops.wm.open_mainfile(filepath=str(KIT_BLEND))
    scene = bpy.context.scene
    sched_doc = json.loads(SCHEDULE_JSON.read_text(encoding="utf-8"))
    shots_map = {s["shot_id"]: s for s in sched_doc["shots"]}
    stamp_frames = int(sched_doc.get("brandStampFrames", 22))

    configure_optix_53(scene, mode)
    bg_node = setup_world_floors_and_lights(scene)
    cut_val, xray_val, mp_flow = setup_nose_cutaway_and_flows()

    if mode == "thumb":
        render_thumbnail(bg_node, cut_val, xray_val)
        return

    if mode == "lookdev":
        # Benchmark 2 frames: 1 bright studio cutaway (B6) + 1 transparent RGBA depth beat (B1)
        for bid, f_idx, tag in [(1, 18, "lookdev_b1_rgba.png"), (6, 30, "lookdev_b6_rgb.png")]:
            sh = shots_map[bid]
            configure_beat(bid, sh["durationFrames"], sched_doc, bg_node, cut_val, xray_val, mp_flow)
            scene.frame_set(f_idx)
            out_p = QA_DIR / tag
            QA_DIR.mkdir(parents=True, exist_ok=True)
            scene.render.filepath = str(out_p)
            t0 = time.time()
            bpy.ops.render.render(write_still=True)
            dt = time.time() - t0
            print(f"[lookdev] Beat {bid} frame {f_idx} rendered in {dt:.2f}s -> {out_p}")
        return

    if mode == "contact":
        QA_DIR.mkdir(parents=True, exist_ok=True)
        contact_dir = QA_DIR / "_contact_raw"
        contact_dir.mkdir(parents=True, exist_ok=True)
        shot_frames: dict[int, Path] = {}
        # Render 1 representative frame per Blender beat
        sample_f = {1: 18, 2: 40, 3: 24, 4: 26, 5: 45, 6: 38, 7: 28, 8: 34, 9: 68}
        for bid in [1, 2, 3, 4, 5, 6, 7, 8, 9]:
            sh = shots_map[bid]
            configure_beat(bid, sh["durationFrames"], sched_doc, bg_node, cut_val, xray_val, mp_flow)
            scene.frame_set(min(sh["durationFrames"], sample_f[bid]))
            p = contact_dir / f"b{bid:02d}.png"
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            shot_frames[bid] = p
        # B10 & B11 real rotoscoped clips (already in renders/shot10 & shot11)
        shot_frames[10] = RENDERS_DIR / "shot10" / "frame_0024.png"
        shot_frames[11] = RENDERS_DIR / "shot11" / "frame_0032.png"
        # B12a faceoff + B12b stamp still
        sh12 = shots_map[12]
        configure_beat(12, sh12["durationFrames"] - stamp_frames, sched_doc, bg_node, cut_val, xray_val, mp_flow, stamp_still=False)
        scene.frame_set(24)
        p12a = contact_dir / "b12a_faceoff.png"
        scene.render.filepath = str(p12a)
        bpy.ops.render.render(write_still=True)

        configure_optix_53(scene, "stamp")
        configure_beat(12, 1, sched_doc, bg_node, cut_val, xray_val, mp_flow, stamp_still=True)
        scene.frame_set(1)
        p12b = contact_dir / "b12b_stamp.png"
        scene.render.filepath = str(p12b)
        bpy.ops.render.render(write_still=True)
        shot_frames[12] = p12b

        build_contact_sheet_3x4(sched_doc, shot_frames)
        print(f"[ep16_scenes] B12a faceoff check -> {p12a}")
        return

    if mode == "render":
        target_ids = shots_filter if shots_filter else BLENDER_SHOWN_BEATS
        t_start_all = time.time()
        total_f = 0
        for bid in target_ids:
            if bid in (10, 11):
                continue
            sh = shots_map[bid]
            dur = (sh["durationFrames"] - stamp_frames) if bid == 12 else sh["durationFrames"]
            configure_optix_53(scene, "render")
            configure_beat(bid, dur, sched_doc, bg_node, cut_val, xray_val, mp_flow, stamp_still=False)
            out_dir = RENDERS_DIR / f"shot{bid}"
            out_dir.mkdir(parents=True, exist_ok=True)
            t0 = time.time()
            for f in range(1, dur + 1):
                scene.frame_set(f)
                scene.render.filepath = str(out_dir / f"frame_{f:04d}.png")
                bpy.ops.render.render(write_still=True)
            dt = time.time() - t0
            total_f += dur
            print(f"[render] Beat {bid}: {dur}f in {dt:.1f}s ({dt/dur:.2f}s/f) -> {out_dir}")

        if not shots_filter or 12 in shots_filter:
            # Render 1 crisp 48spp RGBA still for Beat 12b Brand Stamp
            configure_optix_53(scene, "stamp")
            configure_beat(12, 1, sched_doc, bg_node, cut_val, xray_val, mp_flow, stamp_still=True)
            stamp_dir = RENDERS_DIR / "shot12_stamp"
            stamp_dir.mkdir(parents=True, exist_ok=True)
            scene.frame_set(1)
            scene.render.filepath = str(stamp_dir / "frame_0001.png")
            bpy.ops.render.render(write_still=True)
            print(f"[render] Beat 12b Brand Stamp still -> {stamp_dir / 'frame_0001.png'}")

        print(f"[render] ALL DONE: {total_f}f in {(time.time() - t_start_all)/60.0:.1f} min")


if __name__ == "__main__":
    main()
