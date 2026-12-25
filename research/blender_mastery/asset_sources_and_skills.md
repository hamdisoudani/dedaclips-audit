# DedaClips `$0.00` 3D Asset Sourcing, Blender 5.3 Addons & Agent Skills Guide

> **Verified Against Local Workstation:** Blender `5.3.0` (`Python 3.13.13`, `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`) · NVIDIA GeForce RTX 4060 Laptop GPU (`8 GB VRAM`, Cycles OptiX) · Installed Addon: `MCP for Blender v2.3` (`C:\Users\siham\AppData\Roaming\Blender Foundation\Blender\5.3\scripts\addons\blender_mcp.py`, protocol v19) · Budget: **`$0.00` marginal cost**.

---

## 1. The `$0.00` Asset Sourcing Hierarchy (Mechanical, Motorsport & Engineering Shorts)

Live `@DedaClips` telemetry proved the single biggest visual unlock between Ep 9 (`62.5%` STW, procedural dark primitives) and Ep 11 (`76.7%` STW, `10,026` views): **real, high-detail downloaded 3D hero assets + real 2K HDRIs + PBR surface textures**, paired with tight macro cutaways. However, Ep 12 & Ep 13 hit a secondary ceiling because custom mechanical sub-assemblies (pedal box, water tank cutaway, driver leg) fell back to untextured Lego-like `make_box()` / `make_cyl()` primitives and low-poly triangulated Sketchfab cars with broken split normals.

Use this **5-Tier `$0.00` Sourcing Ladder** for every Ep 14+ asset kit (`assets/3d/epXX/`):

| Tier | Source | Best Use Case for DedaClips | License | Programmatic / MCP Path | Format & Gotchas |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Tier 1 (Primary Hero & Vehicles)** | **Sketchfab** (via `blender_mcp` or REST API v3) | Real historic race cars, jet engines, aircraft fuselages, ships, turbines, calipers, cameras, trophies | CC-BY / CC0 (filter `downloadable=True`) | Built-in `blender_mcp`: `search_sketchfab_models` → `get_sketchfab_model_preview` → `download_sketchfab_model` | Always inspect preview + poly count before download; run our **Sketchfab Normal-Fix** (`customdata_custom_splitnormals_clear` + `WeightedNormal`) to eliminate Ep 13 Tyrrell faceted triangles! |
| **Tier 2 (Environments, Props, HDRIs & PBR)** | **Poly Haven** + **ambientCG** | **2K HDRIs** (indoor workshops, hangars, pit garages — **avoid empty blue-sky wide HDRIs!**), PBR asphalt/metal/concrete/carbon materials, industrial props (wrenches, vices, barrels, workbenches, toolboxes, cameras) | **100% CC0** (no attribution required) | `blender_mcp`: `search_polyhaven_assets` / `download_polyhaven_asset` · Direct REST: `https://api.polyhaven.com/` & `https://ambientCG.com/api/v2/full_json` | Poly Haven requires a custom `User-Agent` header. Prefer `2k` textures/HDRIs (keeps RTX 4060 `8 GB` VRAM safe; `4k/8k` triggers system-RAM swap slowdowns). |
| **Tier 3 (Precision Engineering CAD)** | **McMaster-Carr** + **GrabCAD** + **TraceParts** | Ultra-clean real fasteners, hex bolts, banjo fittings, braided hose couplings, coil springs, bearings, valves, hydraulic master cylinders, pressure gauges, gearboxes | Free CAD download (non-commercial / illustrative render use; verify GrabCAD upload terms) | Download `.STEP` / `.STP` → headless Python **`cascadio`** (`pip install cascadio`) or **`FreeCADCmd`** → `.GLB` → `bpy.ops.import_scene.gltf()` | **Eliminates boxy procedural parts!** Real McMaster-Carr bolts, valves, springs, and fittings in a macro close-up immediately look like Zack D. Films / Animagraffs cinema. |
| **Tier 4 (Museum & Aerospace Open Data)** | **NASA 3D Resources** + **Smithsonian 3D Open Access** + **Poly Pizza** | Spacecraft, jet engines, Apollo/Shuttle hardware, historic aviation/maritime scans (`NASM` Air & Space Museum), stylized lightweight background props | Public Domain / CC0 (`NASA`, `Smithsonian CC0`) / CC-BY (`Poly Pizza`) | GitHub `nasa/NASA-3D-Resources` · Smithsonian API (`api.si.edu/openaccess/api/v1.0/search?q=online_media_type:"3D Models"`) · `blender_mcp`: `search_polypizza_models` / `download_polypizza_model` | Smithsonian scans can be high-poly photogrammetry (`500K+` tris) — run a `DECIMATE` modifier (`0.15–0.25`) after import to stay fast on RTX 4060. |
| **Tier 5 (Parametric & Free Mesh Fallbacks)** | **CadQuery** (Python) + **BlenderKit Free** + **Free3D / CGTrader Free** + **AI Mesh Gen (`Trellis` / `Hunyuan3D` / `Tripo` / `Hyper3D`)** | Bespoke cutaway housings/jigs (`CadQuery`), everyday props (`BlenderKit`), or obscure one-off silhouettes where zero CAD/Sketchfab mesh exists | Open-source (`CadQuery`) / Royalty-Free / CC-BY | `blender_mcp` already supports: `Hyper3D Rodin` (free trial key built into addon), `Hunyuan3D`, `Tripo`, `Meshy` — or local/HF Spaces **Microsoft TRELLIS** (`$0`) | **Rule:** Never use AI-generated meshes for precision mechanical hero close-ups (blobby topology ruins macro cutaways). Reserve AI meshes strictly for organic/mid-ground props (e.g., race mechanics, helmets, trophies, terrain rocks) and re-shade with PBR materials. |

---

## 2. Exact API Endpoints & `$0.00` Automation Recipes

### A. Installed `blender_mcp` v2.3 Capabilities (Already Active in Blender 5.3!)
Read-only audit of `C:\Users\siham\AppData\Roaming\Blender Foundation\Blender\5.3\scripts\addons\blender_mcp.py` confirmed these built-in handlers are **already installed and ready**:

1. **Scene & Execution:** `get_scene_info`, `get_object_info`, `get_world_state_snapshot`, `get_viewport_screenshot`, `execute_code`.
2. **Poly Haven (`$0` CC0):** `get_polyhaven_categories`, `search_polyhaven_assets`, `get_polyhaven_asset_preview`, `download_polyhaven_asset`, `set_texture`.
3. **Sketchfab (`$0` Free CC-BY/CC0):** `get_sketchfab_status`, `search_sketchfab_models`, `get_sketchfab_model_preview`, `download_sketchfab_model(uid, normalize_size=True, target_size=...)`.
4. **Poly Pizza (`$0` CC-BY/CC0 low-poly background props):** `get_polypizza_status`, `search_polypizza_models`, `download_polypizza_model`.
5. **AI 3D Fallback Connectors (when needed):**
   - `Hyper3D Rodin` (`get_hyper3d_status`, `import_generated_asset` — includes built-in free trial key).
   - `Hunyuan3D` (`get_hunyuan3d_status`, `import_generated_asset_hunyuan`).
   - `Tripo` (`get_tripo_status`, `import_generated_asset_tripo`, models `v3.1-20260211` / `P2-20260801`).
   - `Meshy` (`get_meshy_status`, `import_generated_asset_meshy`, models `meshy-7.5` / `meshy-t3-preview` quad-FBX).
   - `World Labs Marble` (`get_worldlabs_status`, `import_worldlabs_world` — Gaussian Splats supported natively in Blender 5.3+!).

> **Important `$0` Rule:** Keep `Poly Haven` + `Sketchfab` + `ambientCG` + `McMaster-Carr/GrabCAD` as the default `$0.00` production stack. Only touch `Tripo`/`Meshy`/`Hyper3D`/`WorldLabs` if free credits exist and a silhouette cannot be sourced from CAD/Sketchfab — or use free Hugging Face Spaces for **Microsoft TRELLIS** / **Hunyuan3D-2** image-to-GLB (`$0`).

### B. Direct Python REST Fetching (Poly Haven & ambientCG — No API Key Required)

```python
import requests

HEADERS = {"User-Agent": "DedaClips-AssetFetcher/1.0"}

# 1. Poly Haven: Search CC0 indoor workshop HDRIs or metal PBR textures
# Types: "hdris", "textures", "models"
r = requests.get("https://api.polyhaven.com/search", params={"q": "garage", "t": "hdris"}, headers=HEADERS, timeout=20)
hdris = r.json()
# Fetch direct 2K EXR/HDR download URL for any slug:
# files = requests.get(f"https://api.polyhaven.com/files/{slug}", headers=HEADERS).json()
# url_2k = files["hdri"]["2k"]["exr"]["url"]

# 2. ambientCG v2 API: Search CC0 PBR materials (brushed aluminum, carbon fiber, weathered steel, grime)
# Types: "Material", "HDRI", "3DModel", "Decal"
r2 = requests.get(
    "https://ambientCG.com/api/v2/full_json",
    params={"q": "carbon fiber", "type": "Material", "limit": 10, "include": "downloadData"},
    headers=HEADERS,
    timeout=20,
)
# Look for "2K-JPG" zip download links -> extract Color, Roughness, NormalGL, Metalness, AO maps
```

### C. Engineering CAD Pipeline: McMaster-Carr / GrabCAD `.STEP` → Clean `.GLB` (`$0`)

Stop modeling bolts, valves, fittings, brake calipers, pressure gauges, and springs from bare Blender cylinders!

1. **Where to Grab Precision Parts (`$0`):**
   - **McMaster-Carr** (`mcmaster.com`): Every single fastener, banjo fitting, ball valve, hydraulic cylinder, compression spring, pressure gauge, hose clamp, and bearing has a free `3D STEP` download directly on the product page.
   - **GrabCAD Community** (`grabcad.com/library`): Millions of free full assemblies — F1 suspension uprights, turbochargers, V8/V10 engines, jet turbines, aircraft doors, hydraulic actuators, gearboxes.
   - **NASA 3D Resources** (`github.com/nasa/NASA-3D-Resources`): Rockets, rovers, capsules, satellites, space suits (`.glb` / `.fbx`).
   - **Smithsonian Open Access** (`3d.si.edu` / `api.si.edu/openaccess/api/v1.0/search?q=online_media_type:"3D Models"&api_key=YOUR_FREE_KEY`): Historic engines, aircraft (Wright Flyer, Bell X-1, Apollo CM), industrial machines in `.glb`.
2. **Fastest Headless `.STEP` → `.GLB` Converter (No GUI, 100% Python):**
   - **Option 1 (Lightweight — Recommended):** `pip install cascadio trimesh` (OpenCASCADE bindings without installing FreeCAD):
     ```python
     import trimesh
     # cascadio registers STEP/STP loader automatically inside trimesh!
     scene_or_mesh = trimesh.load("mcmaster_valve.step", tol_linear=0.05, tol_angular=0.2)
     scene_or_mesh.export("mcmaster_valve.glb")
     ```
   - **Option 2 (Full Assembly Hierarchy Preserved):** Install free **FreeCAD** and run headless `FreeCADCmd` to tessellate each sub-part to `.obj`/`.stl` or `.glb`, then import into Blender 5.3 with `bpy.ops.import_scene.gltf(filepath=...)`.
   - **Option 3 (Programmatic Precision Parts in Python):** `pip install cadquery` — write 15 lines of Python to generate exact chamfered, filleted, watertight flanges, cutaway engine blocks, or valve bodies and export `.STEP`/`.STL` cleanly without Boolean topology glitches.

---

## 3. Blender 5.3 Addons, Extensions & Agent Skills Audit

### A. Verified Bundled Addons in Local Blender 5.3.0
Live read-only audit of `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe` confirmed:

| Addon / Module | Status on This PC | Why DedaClips Needs It |
| :--- | :--- | :--- |
| `cycles` | **Enabled** (RTX 4060 OptiX) | Primary photorealistic renderer. |
| `blender_mcp` | **Enabled** (v2.3) | Live agentic asset search, viewport screenshot QA, and `bpy` execution. |
| `io_scene_gltf2` / `io_scene_fbx` / `io_anim_bvh` | **Enabled** | Importing Sketchfab `.glb`, Mixamo `.fbx` animated rigs, and mocap `.bvh`. |
| **`node_wrangler`** | Bundled (**currently disabled**) | Essential for rapid PBR shader inspection & batch Principled PBR texture-set wiring (`Ctrl+Shift+T`). Enable via `bpy.ops.preferences.addon_enable(module="node_wrangler")`. |
| **`rigify`** | Bundled (**currently disabled**) | Instant production-grade FK/IK character rigs for stylized mechanic silhouettes / driver hands / upgraded character rigs. |
| `bl_pkg` | **Enabled** (`extensions.blender.org` repo active!) | Blender 4.2–5.3 native **Extensions Platform** — replaces old bundled contrib addons. |

### B. Must-Install Free Extensions from `extensions.blender.org` (`$0.00`)
In Blender 5.3, classic addons like **Bool Tool**, **Cell Fracture**, **Extra Mesh Objects**, and **LoopTools** moved to the official Extensions Platform (`extensions.blender.org`, already configured in this PC's `bpy.context.preferences.extensions.repos`).

Install them via **Edit → Preferences → Get Extensions** (or CLI: `blender --command extension repo-sync --all; blender --command extension install <pkg_id> --repo extensions_blender_org --enable`):

1. **Bool Tool (`bool_tool`)** — 1-click non-destructive live Brush Booleans (auto-sets cutter to wireframe + hidden from render). Perfect for interactive cutaway setup before exporting to script.
2. **Cell Fracture (`cell_fracture`)** — Voronoï / annotation-driven 3D shattering for bursting tanks, snapping bolts, shattering glass, or exploding engine components (pairs with Rigid Body physics!).
3. **Add Mesh: Extra Objects (`extra_mesh_objects`)** — Instant procedural **Gears (Spur/Worm)**, **Pipe Joints (Elbow/Tee/Wye)**, **Bolts**, and **Mechanical Solids** with clean quad topology.
4. **BoltFactory (`boltfactory`)** — Instant parametric hex bolts, Allen socket screws, washers, and locknuts (`bpy.ops.mesh.bolt_add(...)`). Adding 12 real bolts around a cutaway housing immediately upgrades realism by 10x.
5. **LoopTools (`looptools`)** — Clean circular holes (`Circle`), bridge loops, and mesh relaxation when cutting inspection windows into Sketchfab car body panels.
6. **BlenderKit (`blenderkit`)** *(Free Tier)* — Direct inside-Blender access to thousands of free CC0/RF mechanical props, industrial environments, decals, and wear-and-tear materials (filter `free_only=True`).
7. **Poly Haven Assets (`polyhavenassets`)** — Drag-and-drop Asset Browser integration for Poly Haven HDRIs, materials, and models.
8. **Mixamo Converter / Rigify-Mixamo Bridge (Free GitHub)** — Auto-generates FK/IK control rigs from downloaded Adobe Mixamo `.fbx` animations (see Character Verdict in `blender_mastery_playbook.md`).

### C. Recommended Agent Marketplace Plugins & External `bpy` Libraries
- **Antigravity Marketplace Match:** **`CAD and Simulation`** (`antigravity-plugins-official/plugin/cad`) — provides parametric 3D mechanical CAD authoring, STEP/STL/GLB viewer, and real physics/FEA/CFD tooling (note: ask user before installing; never install automatically).
- **Useful Open-Source Python Libraries (`$0`, `pip`):**
  - `cascadio` + `trimesh` — Zero-GUI `.STEP`/`.IGES` → `.GLB` conversion.
  - `cadquery` — Scripted precision mechanical CAD parts.
  - `Pillow` + `cairosvg` — Crisp 2K procedural decals, gauges, racing livery numbers, and technical stencils (already used effectively in `build_ep13_textures.py`).
- **Reusable Local Geometry Nodes Asset Library (`$0`, build once in `assets/blender/deda_cinema_kit.blend`):**
  - **GN_AnimatedCutaway**: Object-driven live cutaway with auto-capped cross-section material slot + glowing cut rim.
  - **GN_FluidPelletStream**: Curve-guided fluid droplets / metallic pellet stream / airflow ribbons (replaces Ep 11's crude cone-arrows and Ep 13's floating blue circles!).
  - **GN_SparksBurst**: Velocity-stretched glowing motion streaks for brake sparks, metal impacts, and electrical arcs.
  - **GN_RivetBoltArray**: Scatters real hex bolts along any flange edge curve.

---

## 4. Per-Episode Asset Quality Gate (Before Rendering a Single Frame)

Before building `epXX_asset_kit.blend`, enforce these **5 hard `$0` asset rules**:
1. **Zero Bare Primitive Hero Cutaways:** Never build a hero footwell, water tank, or engine housing from un-beveled `make_box()` / `make_cyl()`. Either source a real Sketchfab/GrabCAD/McMaster-Carr mesh OR add `BoltFactory` fasteners + chamfered flanges + `ambientCG` 2K metal/carbon PBR maps + procedural AO grime.
2. **Mandatory Sketchfab Mesh Hygiene:** On every imported Sketchfab `.glb`, run `clean_sketchfab_mesh()` (clear broken custom split normals, apply auto-smooth / `WeightedNormal`, weld doubles by `0.0002m`, verify manifold/subdiv on hero close-up curves) — **prevents Ep 13's faceted Tyrrell bodywork**.
3. **Never Use Wide Flat Blue-Sky Track HDRIs for Vertical 9:16 Hooks:** An outdoor sky HDRI puts 40% empty flat blue sky at the top of a 9:16 frame and creates a razor-sharp fake asphalt horizon line (`Ep 12 qa_f0000`, `Ep 12 qa_f0385`, `Ep 13 qa_f0000`). Use **enclosed Poly Haven indoor workshop / pit garage / wind-tunnel / studio HDRIs** OR build 3D architectural foreground/midground framing (pit wall, gantry, engine hoist, studio cyclorama).
4. **2K Texture Cap for RTX 4060 (`8 GB VRAM`):** Downscale any `4K`/`8K` Sketchfab/Poly Haven texture maps to `2048x2048` (or `1024x1024` for background props) so Cycles OptiX stays 100% resident in GPU VRAM.
5. **Real 3D Human Parts Instead of Cylinders:** Never build a driver's leg (`ep12 qa_f0080`) out of a blue primitive cylinder. Use a free Mixamo / Sketchfab rigged mechanic/driver hand, boot, or stylized matte-clay human silhouette.
