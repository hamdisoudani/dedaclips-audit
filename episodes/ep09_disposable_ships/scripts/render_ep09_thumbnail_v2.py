"""
High-key golden-hour sunlit Blender 5.3 Cycles OptiX thumbnail renderer (v2) for @JustDedaClips Ep 9.
Replaces dark studio thumbnail with bright daytime harbor lighting, tight high-CTR mascot/ship/coins framing,
and zero text/gibberish so build_ep09_thumbnail.py can composite razor-sharp safe-zone comic typography.
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import bpy

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import render_ep09_shots as r9  # noqa: E402

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep09_disposable_ships")
OUT_RAW = EP_DIR / "thumbnail" / "thumb_raw_v2.png"


def make_beveled_coin(name: str, loc: tuple[float, float, float], rot_deg: tuple[float, float, float], mat: bpy.types.Material, radius: float = 0.22, depth: float = 0.055) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=24,
        radius=radius,
        depth=depth,
        location=loc,
        rotation=tuple(math.radians(a) for a in rot_deg),
    )
    coin = bpy.context.active_object
    coin.name = name
    bv = coin.modifiers.new("Bevel", "BEVEL")
    bv.width = 0.008
    bv.segments = 2
    for p in coin.data.polygons:
        p.use_smooth = True
    coin.data.materials.append(mat)
    r9.add_ink(coin, 0.006)
    return coin


def main() -> None:
    scene = r9.reset_scene(fps=24)
    r9.configure_render_res(scene, "thumb")
    scene.view_settings.exposure = 0.25

    # High-CTR golden-hour sunlit harbor gradient (vivid sky blue top fading into warm golden horizon)
    r9.set_world_gradient(scene, bottom_hex="#FFE2A8", horizon_hex="#7CCBFF", top_hex="#0E4DA4", strength=1.45)

    # Crisp sunlit lighting
    r9.add_light(scene, "Sun_Key", "SUN", (0, 0, 12), (48, 0, -35), 4.5, "#FFE4B0", 3.5)
    r9.add_light(scene, "Sky_Fill", "AREA", (4.5, -4.0, 7.0), (45, 0, 40), 1000.0, "#A5E3FF", 5.0)
    r9.add_light(scene, "Warm_Bounce", "AREA", (-3.5, -5.5, 3.2), (72, 0, -28), 700.0, "#FFD580", 3.5, glossy=False)

    # Sunlit ocean & pier
    mat_ocean = r9.make_ocean_mat("Mat_SunlitOcean", deep_hex="#0B4F71", crest_hex="#1588A8", foam_hex="#F1F5F9", foam_thresh=0.68)
    r9.build_ocean(scene, "Ocean_Thumb", size=90.0, amp=0.26, freq=0.36, mat=mat_ocean, end_frame=24)

    mat_hull = r9.make_wood_mat("Mat_ThumbShipOak", "#6E3F1C", "#A05E2F", roughness=0.50, plank_scale=2.4)
    mat_deck = r9.make_wood_mat("Mat_ThumbDeckPine", "#B87A3C", "#E0A458", roughness=0.44, plank_scale=3.0)
    mat_sail = r9.make_pbr_mat("Mat_ThumbSail", "#FFF9EC", roughness=0.68)
    mat_lantern = r9.make_pbr_mat("Mat_ThumbLantern", "#FFD166", roughness=0.2, emission_hex="#FFB703", emission_str=4.5)
    mat_gold = r9.make_pbr_mat("Mat_ThumbGold", "#FFD026", roughness=0.16, metallic=0.92, coat=0.3)
    mat_harbor = r9.make_pbr_mat("Mat_HarborSilhouette", "#5B738C", roughness=0.82)
    mat_roof = r9.make_pbr_mat("Mat_HarborRoof", "#44586E", roughness=0.80)

    # Wide sunlit wooden pier (top at z = 0.455)
    r9.create_box("Pier_Thumb", (7.8, 4.6, 0.55), (-0.2, -3.4, 0.18), mat_hull, bevel_w=0.04, ink=0.015)

    # Distant warm-mist harbor waterfront silhouettes along y = 26..28 (low, grounded, zero floating gaps)
    harbor_specs = [
        (-10.5, 27.0, 4.4, 2.2, 2.0),
        (-5.2, 28.0, 3.8, 2.4, 2.4),
        (1.0, 28.5, 5.0, 2.2, 1.9),
        (6.8, 27.5, 4.0, 2.4, 2.5),
        (11.8, 26.5, 4.4, 2.2, 2.1),
    ]
    for hi, (hx, hy, hw, hd, hh) in enumerate(harbor_specs):
        r9.create_box(f"HarborBldg_{hi}", (hw, hd, hh), (hx, hy, hh * 0.5 - 0.15), mat_harbor, bevel_w=0.04)
        r9.create_box(f"HarborRoof_{hi}", (hw * 1.03, hd * 1.03, 0.28), (hx, hy, hh - 0.15 + 0.10), mat_roof, bevel_w=0.03)

    # Hero Deda Mascot (foreground left, fully inside frame, grounded at z = 0.455)
    deda = r9.import_deda(scene)
    d_root = deda["Deda_Root"]
    d_root.location = (-1.10, -3.55, 0.455)
    d_root.scale = (1.10, 1.10, 1.10)
    d_root.rotation_euler = (0, 0, math.radians(-22))
    r9.set_obj_hidden(deda["Deda_Mouth_Smile"], True)
    r9.set_obj_hidden(deda["Deda_Mouth_WideGrin"], False)
    r9.set_obj_hidden(deda["Deda_Prop_Crowbar"], False)
    r9.set_obj_hidden(deda["Deda_Prop_Sparkle"], False)
    if "Deda_Shoulder_R_Ctrl" in deda:
        deda["Deda_Shoulder_R_Ctrl"].rotation_euler = (math.radians(-68), math.radians(-10), math.radians(34))

    # Towering gold coin stacks on foreground-right pier (pier top = 0.455)
    pier_z = 0.455
    coin_h = 0.055
    stack_specs = [
        (0.55, -3.55, 14),
        (1.05, -3.60, 10),
        (0.80, -3.15, 8),
        (1.42, -3.28, 7),
        (1.22, -2.90, 12),
    ]
    rng = random.Random(2026)
    for si, (sx, sy, count) in enumerate(stack_specs):
        for ci in range(count):
            jx = rng.uniform(-0.014, 0.014)
            jy = rng.uniform(-0.014, 0.014)
            cz = pier_z + coin_h * 0.5 + ci * (coin_h * 1.02)
            make_beveled_coin(f"Coin_{si}_{ci}", (sx + jx, sy + jy, cz), (0, 0, rng.uniform(0, 360)), mat_gold)

    # 4 loose foreground coins
    loose_specs = [
        (0.25, -3.82, pier_z + coin_h * 0.5, (0, 0, 24)),
        (0.75, -3.92, pier_z + coin_h * 0.5, (0, 0, 110)),
        (1.28, -3.84, pier_z + 0.14, (22, -16, 48)),
        (1.56, -3.62, pier_z + 0.12, (-18, 25, 15)),
    ]
    for li, (lx, ly, lz, lrot) in enumerate(loose_specs):
        make_beveled_coin(f"LooseCoin_{li}", (lx, ly, lz), lrot, mat_gold)

    # Stack of 6 fresh golden oak beams right behind coins (x=1.5, y=-2.3)
    for bi in range(6):
        row = bi // 2
        col = bi % 2
        bx = 1.25 + col * 0.42
        by = -2.35 + (row % 2) * 0.04
        bz = pier_z + 0.16 + row * 0.32
        r9.create_box(f"LumberBeam_{bi}", (0.36, 1.55, 0.28), (bx, by, bz), mat_deck, bevel_w=0.02, ink=0.010)

    # Colossal 1824 ship cracking open mid-ground center-right (angled so sculpted hull & bow read clearly!)
    ship, _ = r9.build_stylized_ship(
        "Ship_Thumb",
        length=9.6,
        beam=2.7,
        height=2.1,
        masts=3,
        mast_height=3.6,
        mat_hull=mat_hull,
        mat_deck=mat_deck,
        mat_sail=mat_sail,
        mat_gold=mat_lantern,
        cutaway=True,
    )
    ship.location = (0.75, 3.2, -0.22)
    ship.rotation_euler = (math.radians(2.5), 0, math.radians(-26))

    # 12 dynamic exploding oak breakaway planks frozen mid-burst (kept below sky headline band!)
    for pi in range(12):
        px = -0.1 + (pi % 4) * 0.78 + rng.uniform(-0.12, 0.12)
        py = 0.5 + (pi % 3) * 0.65 + rng.uniform(-0.1, 0.12)
        pz = 1.55 + (pi // 4) * 0.85 + rng.uniform(-0.15, 0.25)
        plank = r9.create_box(f"ThumbExplodePlank_{pi}", (1.05, 0.14, 0.36), (px, py, pz), mat_deck, bevel_w=0.02, ink=0.013)
        plank.rotation_euler = (rng.uniform(-1.3, 1.3), rng.uniform(-1.4, 1.4), rng.uniform(-1.2, 1.2))

    # 12 wood splinter chips
    for si in range(12):
        sx = -0.1 + rng.uniform(0.0, 2.9)
        sy = 0.4 + rng.uniform(0.0, 1.8)
        sz = 1.5 + rng.uniform(0.0, 2.1)
        chip = r9.create_box(f"ThumbChip_{si}", (0.24, 0.08, 0.11), (sx, sy, sz), mat_deck, bevel_w=0.01, ink=0.009)
        chip.rotation_euler = (rng.uniform(-3.0, 3.0), rng.uniform(-3.0, 3.0), rng.uniform(-3.0, 3.0))

    # 29mm camera framing: full Deda + crowbar left, full coin stacks right, full recognizable ship center-right, clean blue sky top 28%
    cam, target = r9.add_camera(scene, lens=29.0)
    cam.location = (-0.05, -9.85, 2.55)
    target.location = (0.15, 0.40, 2.45)

    OUT_RAW.parent.mkdir(parents=True, exist_ok=True)
    scene.frame_set(12)
    scene.render.filepath = str(OUT_RAW)
    bpy.ops.render.render(write_still=True)
    print(f"[thumb_v2] Rendered {OUT_RAW}")


if __name__ == "__main__":
    main()
