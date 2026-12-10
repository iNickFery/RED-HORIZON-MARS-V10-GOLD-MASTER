"""RED HORIZON V4 (Phase 3) — Enclosed ARES-IX Pressurized Flight Deck Interior.
Features structural bulkhead ribs, open forward armored viewport frames looking directly out
at Earth / Mach 28 CFD Plasma / Jezero Crater, curved 3-panel illuminated Glass Cockpit MFD
(baked by Rust), dual high-G recumbent flight couches, and two articulated seated astronauts
with reflective gold-tinted visors and live G-load / plasma lighting response."""
import bpy
import bmesh
import math
from mathutils import Vector, Euler

from shaders import load_image_node

def _make_simple_mat(name, color, metallic=0.0, roughness=0.5, emission=None, em_strength=0.0, coat=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Coat Weight"].default_value = coat
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = em_strength
    return mat

def _build_mfd_screen_material(tex_dir: str):
    mat = bpy.data.materials.new("ARES_GlassCockpitMFD")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    t_mfd = load_image_node(nt, tex_dir, "cockpit_mfd.png", "sRGB")
    t_mfd.name = "LiveMFDImageNode"
    nt.links.new(tc.outputs["UV"], t_mfd.inputs["Vector"])

    bsdf.inputs["Base Color"].default_value = (0.02, 0.03, 0.05, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.08
    bsdf.inputs["Coat Weight"].default_value = 0.9
    nt.links.new(t_mfd.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 3.8
    return mat

def _build_seated_astronaut(name, location, suit_mat, trim_mat, visor_mat, led_mat, parent, scene):
    """Builds an articulated seated IVA crew member in a pressurized Mars flight suit."""
    astro = bpy.data.objects.new(name, None)
    astro.location = location
    scene.collection.objects.link(astro)
    astro.parent = parent

    # Reclined torso (tilted back 28 deg for high-G launch & Mach 28 entry)
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.22, depth=0.62, location=(0.0, 0.0, 0.56))
    torso = bpy.context.active_object
    torso.name = f"{name}_Torso"
    torso.scale = (1.15, 0.78, 1.0)
    torso.rotation_euler = (math.radians(-26.0), 0.0, 0.0)
    bpy.ops.object.shade_smooth()
    torso.data.materials.append(suit_mat)
    torso.parent = astro

    # Chest life-support control unit + glowing status LED bar
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.21, 0.62))
    chest = bpy.context.active_object
    chest.name = f"{name}_ChestPack"
    chest.scale = (0.24, 0.08, 0.18)
    chest.rotation_euler = (math.radians(-26.0), 0.0, 0.0)
    chest.data.materials.append(trim_mat)
    chest.parent = astro

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.255, 0.65))
    led = bpy.context.active_object
    led.name = f"{name}_ChestLED"
    led.scale = (0.14, 0.02, 0.025)
    led.rotation_euler = (math.radians(-26.0), 0.0, 0.0)
    led.data.materials.append(led_mat)
    led.parent = astro

    # Helmet pivot (allows subtle breathing & looking out at Earth/Plasma/Mars!)
    head_pivot = bpy.data.objects.new(f"{name}_HeadPivot", None)
    head_pivot.location = (0.0, -0.14, 0.94)
    scene.collection.objects.link(head_pivot)
    head_pivot.parent = astro

    # Pressurized IVA helmet shell
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=0.165, location=(0.0, 0.0, 0.08))
    helmet = bpy.context.active_object
    helmet.name = f"{name}_Helmet"
    helmet.scale = (0.94, 1.05, 1.02)
    bpy.ops.object.shade_smooth()
    helmet.data.materials.append(suit_mat)
    helmet.parent = head_pivot

    # Reflective Gold-Tinted Polycarbonate Visor (reflects glowing MFD & external Mach 28 Plasma!)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=0.158, location=(0.0, 0.032, 0.075))
    visor = bpy.context.active_object
    visor.name = f"{name}_GoldVisor"
    visor.scale = (0.86, 0.95, 0.84)
    bpy.ops.object.shade_smooth()
    visor.data.materials.append(visor_mat)
    visor.parent = head_pivot

    # Arms reaching forward toward flight sticks & console
    for sgn, side in ((-1.0, "L"), (1.0, "R")):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=16, radius=0.068, depth=0.46,
            location=(sgn * 0.28, 0.16, 0.56),
            rotation=(math.radians(64.0), math.radians(sgn * -12.0), 0.0)
        )
        arm = bpy.context.active_object
        arm.name = f"{name}_Arm_{side}"
        bpy.ops.object.shade_smooth()
        arm.data.materials.append(suit_mat)
        arm.parent = astro

        # Gloved hand
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=16, ring_count=12, radius=0.055,
            location=(sgn * 0.26, 0.38, 0.44)
        )
        hand = bpy.context.active_object
        hand.name = f"{name}_Glove_{side}"
        hand.data.materials.append(trim_mat)
        hand.parent = astro

        # Seated thighs
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=16, radius=0.088, depth=0.48,
            location=(sgn * 0.13, 0.26, 0.22),
            rotation=(math.radians(82.0), 0.0, 0.0)
        )
        leg = bpy.context.active_object
        leg.name = f"{name}_Thigh_{side}"
        bpy.ops.object.shade_smooth()
        leg.data.materials.append(suit_mat)
        leg.parent = astro

    return {"root": astro, "head": head_pivot}


def build_interior_cockpit(scene, lander_root, tex_dir: str):
    """Builds the ARES-IX Pressurized Flight Deck parented to the spacecraft at Z = 32.2m.
    Faces -Y (Leeward panoramic window deck looking straight toward the horizon/camera view)."""
    cockpit_col = bpy.data.collections.new("InteriorFlightDeck")
    scene.collection.children.link(cockpit_col)

    deck_root = bpy.data.objects.new("CockpitDeckRoot", None)
    deck_root.location = (0.0, 0.0, 32.0)
    # Orient deck so cockpit +Y faces spacecraft -Y (out through the panoramic upper deck windows)
    deck_root.rotation_euler = (0.0, 0.0, math.pi)
    cockpit_col.objects.link(deck_root)
    deck_root.parent = lander_root

    # Materials
    bulkhead_mat = _make_simple_mat("CockpitBulkheadDark", (0.08, 0.09, 0.11, 1.0), metallic=0.55, roughness=0.48)
    frame_mat = _make_simple_mat("CockpitTitaniumFrame", (0.22, 0.24, 0.27, 1.0), metallic=0.88, roughness=0.32)
    couch_mat = _make_simple_mat("FlightCouchCarbon", (0.05, 0.055, 0.065, 1.0), metallic=0.12, roughness=0.68)
    suit_mat = _make_simple_mat("IVA_MarsFlightSuit", (0.86, 0.88, 0.90, 1.0), metallic=0.05, roughness=0.58)
    trim_mat = _make_simple_mat("IVA_SuitCharcoalTrim", (0.11, 0.12, 0.14, 1.0), metallic=0.35, roughness=0.45)
    visor_mat = _make_simple_mat("HelmetGoldVisor", (0.95, 0.68, 0.22, 1.0), metallic=0.96, roughness=0.05, coat=1.0)
    led_mat = _make_simple_mat("SuitStatusLED", (0.1, 0.9, 1.0, 1.0), emission=(0.15, 0.85, 1.0, 1.0), em_strength=4.5)
    mfd_mat = _build_mfd_screen_material(tex_dir)

    def _link_to_cockpit(obj):
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        cockpit_col.objects.link(obj)
        obj.parent = deck_root

    # 1. Pressurized Cabin Floor, Rear Bulkhead & Curved Ceiling Ribs (Open Panoramic Front +Y!)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=3.95, depth=0.18, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "CockpitFloorDeck"
    floor.data.materials.append(bulkhead_mat)
    _link_to_cockpit(floor)

    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=3.75, depth=0.18, location=(0.0, 0.0, 2.75))
    ceil = bpy.context.active_object
    ceil.name = "CockpitCeilingDeck"
    ceil.data.materials.append(bulkhead_mat)
    _link_to_cockpit(ceil)

    # Rear curved bulkhead wall enclosing behind the crew (-Y half)
    bm = bmesh.new()
    segs = 32
    for i in range(segs):
        a0 = math.pi + (i / segs) * math.pi
        a1 = math.pi + ((i + 1) / segs) * math.pi
        v0 = bm.verts.new((3.85 * math.cos(a0), 3.85 * math.sin(a0), 0.0))
        v1 = bm.verts.new((3.85 * math.cos(a1), 3.85 * math.sin(a1), 0.0))
        v2 = bm.verts.new((3.65 * math.cos(a1), 3.65 * math.sin(a1), 2.75))
        v3 = bm.verts.new((3.65 * math.cos(a0), 3.65 * math.sin(a0), 2.75))
        bm.faces.new((v0, v1, v2, v3))
    rear_mesh = bpy.data.meshes.new("CockpitRearBulkheadMesh")
    bm.to_mesh(rear_mesh)
    bm.free()
    rear_mesh.materials.append(bulkhead_mat)
    rear_obj = bpy.data.objects.new("CockpitRearBulkhead", rear_mesh)
    cockpit_col.objects.link(rear_obj)
    rear_obj.parent = deck_root

    # Forward Panoramic Armored Viewport Mullions (vertical titanium pillars framing the view outside!)
    for ang_deg in (-75, -45, -18, 18, 45, 75):
        ang = math.radians(90.0 + ang_deg)
        px = 3.72 * math.cos(ang)
        py = 3.72 * math.sin(ang)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, py, 1.38))
        pillar = bpy.context.active_object
        pillar.name = f"ViewportMullion_{ang_deg}"
        pillar.scale = (0.14, 0.24, 2.75)
        pillar.rotation_euler = (0.0, 0.0, ang - math.pi * 0.5)
        pillar.data.materials.append(frame_mat)
        _link_to_cockpit(pillar)

    # Lower forward window sill apron (below console height Z = 0..1.05m)
    bm_sill = bmesh.new()
    for i in range(24):
        a0 = (i / 24.0) * math.pi
        a1 = ((i + 1) / 24.0) * math.pi
        v0 = bm_sill.verts.new((3.82 * math.cos(a0), 3.82 * math.sin(a0), 0.0))
        v1 = bm_sill.verts.new((3.82 * math.cos(a1), 3.82 * math.sin(a1), 0.0))
        v2 = bm_sill.verts.new((3.74 * math.cos(a1), 3.74 * math.sin(a1), 1.05))
        v3 = bm_sill.verts.new((3.74 * math.cos(a0), 3.74 * math.sin(a0), 1.05))
        bm_sill.faces.new((v0, v1, v2, v3))
    sill_mesh = bpy.data.meshes.new("CockpitWindowSillMesh")
    bm_sill.to_mesh(sill_mesh)
    bm_sill.free()
    sill_mesh.materials.append(bulkhead_mat)
    sill_obj = bpy.data.objects.new("CockpitWindowSill", sill_mesh)
    cockpit_col.objects.link(sill_obj)
    sill_obj.parent = deck_root

    # 2. Curved 3-Panel Illuminated Glass Cockpit MFD Console (with exact UV for cockpit_mfd.png!)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 2.38, 1.08))
    mfd_screen = bpy.context.active_object
    mfd_screen.name = "GlassCockpitMFD_Screen"
    mfd_screen.scale = (2.35, 0.82, 1.0)
    mfd_screen.rotation_euler = (math.radians(62.0), 0.0, 0.0)
    mfd_screen.data.materials.append(mfd_mat)
    _link_to_cockpit(mfd_screen)

    # Console housing shroud underneath MFD
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 2.52, 0.62))
    shroud = bpy.context.active_object
    shroud.name = "AvionicsConsoleHousing"
    shroud.scale = (2.55, 0.92, 0.85)
    shroud.data.materials.append(frame_mat)
    _link_to_cockpit(shroud)

    # 3. Dual Recumbent High-G Flight Couches + Side-Sticks + Two Articulated Astronauts
    crew = []
    for side_idx, x_seat in enumerate((-0.78, 0.78)):
        # Couch base & reclined backrest
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x_seat, 1.18, 0.45))
        seat = bpy.context.active_object
        seat.name = f"FlightCouchBase_{side_idx}"
        seat.scale = (0.64, 0.68, 0.14)
        seat.data.materials.append(couch_mat)
        _link_to_cockpit(seat)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x_seat, 0.72, 0.92))
        back = bpy.context.active_object
        back.name = f"FlightCouchBack_{side_idx}"
        back.scale = (0.62, 0.14, 1.02)
        back.rotation_euler = (math.radians(-26.0), 0.0, 0.0)
        back.data.materials.append(couch_mat)
        _link_to_cockpit(back)

        # Articulated Astronaut seated on couch
        role = "Commander" if side_idx == 0 else "Pilot"
        a = _build_seated_astronaut(
            role, (x_seat, 1.08, 0.48),
            suit_mat, trim_mat, visor_mat, led_mat, deck_root, scene
        )
        # Re-link astronaut hierarchy into cockpit collection
        for obj in [a["root"], a["head"]] + list(a["root"].children) + list(a["head"].children):
            for c in list(obj.users_collection):
                c.objects.unlink(obj)
            cockpit_col.objects.link(obj)
        crew.append(a)

    # 4. Dynamic Interior Cabin Area Lights (Cool Cyan Orbital / Red-Amber Mach-28 Alert)
    cabin_l_data = bpy.data.lights.new("CockpitOverheadLight", type='AREA')
    cabin_l_data.shape = 'RECTANGLE'
    cabin_l_data.size = 1.8
    cabin_l_data.size_y = 0.6
    cabin_l_data.energy = 38.0
    cabin_l_data.color = (0.65, 0.88, 1.0)
    cabin_light = bpy.data.objects.new("CockpitOverheadLight", cabin_l_data)
    cabin_light.location = (0.0, 1.6, 2.58)
    cockpit_col.objects.link(cabin_light)
    cabin_light.parent = deck_root

    # MFD bounce light onto astronauts' gold visors & chest packs
    mfd_l_data = bpy.data.lights.new("MFD_VisorBounce", type='AREA')
    mfd_l_data.shape = 'RECTANGLE'
    mfd_l_data.size = 2.0
    mfd_l_data.size_y = 0.5
    mfd_l_data.energy = 24.0
    mfd_l_data.color = (0.30, 0.85, 1.0)
    mfd_light = bpy.data.objects.new("MFD_VisorBounce", mfd_l_data)
    mfd_light.location = (0.0, 2.25, 1.15)
    mfd_light.rotation_euler = (math.radians(-65.0), 0.0, 0.0)
    cockpit_col.objects.link(mfd_light)
    mfd_light.parent = deck_root

    # Window Plasma Fill Light (floods cockpit with roaring orange-violet plasma light in Ch 3!)
    win_l_data = bpy.data.lights.new("WindowPlasmaFlood", type='AREA')
    win_l_data.shape = 'RECTANGLE'
    win_l_data.size = 3.2
    win_l_data.size_y = 1.4
    win_l_data.energy = 0.0
    win_l_data.color = (1.0, 0.45, 0.22)
    win_light = bpy.data.objects.new("WindowPlasmaFlood", win_l_data)
    win_light.location = (0.0, 3.45, 1.65)
    win_light.rotation_euler = (math.radians(-85.0), 0.0, 0.0)
    cockpit_col.objects.link(win_light)
    win_light.parent = deck_root

    return {
        "collection": cockpit_col,
        "mfd_mat": mfd_mat,
        "mfd_cache": {},
        "root": deck_root,
        "crew": crew,
        "cabin_light": cabin_light,
        "mfd_light": mfd_light,
        "window_light": win_light,
    }


def set_cockpit_visibility(cockpit, craft, interior_active: bool):
    """Toggles between Exterior Spacecraft Mode and Interstellar Interior Flight Deck Cutaway."""
    cockpit["collection"].hide_render = not interior_active
    cockpit["collection"].hide_viewport = not interior_active
    # Hide only outer opaque hull shell during interior cutaway so panoramic windows look straight
    # out at the live Earth, Mach-28 CFD Bow-Shock Plasma, or Jezero Blue Sunset!
    craft["hull"].hide_render = interior_active
    for obj in craft["exterior_details"]:
        obj.hide_render = interior_active


def update_cockpit_mfd_frame(cockpit: dict, tex_dir: str, chapter: int, local_frame: int):
    """Swaps the 2K Glass Cockpit MFD texture live from the Rust 60-frame animated sequence."""
    import os
    cutaway_starts = {1: 1650, 3: 1750, 5: 1601}
    start_f = cutaway_starts.get(chapter)
    if start_f is None:
        return
    seq_idx = max(0, min(59, (local_frame - start_f) // 10))
    seq_path = os.path.abspath(os.path.join(tex_dir, "mfd_seq", f"cockpit_mfd_{seq_idx:03d}.png"))
    if not os.path.exists(seq_path):
        return
    cache = cockpit["mfd_cache"]
    img = cache.get(seq_idx)
    if img is None:
        img = bpy.data.images.load(seq_path, check_existing=True)
        try:
            img.colorspace_settings.name = 'sRGB'
        except Exception:
            pass
        cache[seq_idx] = img
    node = cockpit["mfd_mat"].node_tree.nodes.get("LiveMFDImageNode")
    if node is not None and node.image != img:
        node.image = img
