"""RED HORIZON V9 OMNIBUS — Chapter 5 Jezero Crater Pressurized Mars Base Habitat & 6-Wheel Rover.
Constructs an authentic NASA/ESA-inspired inflatable Kevlar-Vectran geodesic Mars Habitat Dome
(using Rust-baked 2K `habitat_kevlar` PBR), pressurized Airlock Tunnel, illuminated Botanical
Hydroponics Bay (warm 3200K golden-amber interior glow contrasting with the Mie Blue Sunset!),
and a 6-wheel Pressurized Mars Exploration Rover with volumetric twin LED headlights."""
import bpy
import math
from mathutils import Vector, Euler

from shaders import load_image_node

def _create_habitat_kevlar_material(tex_dir: str):
    mat = bpy.data.materials.new("MarsHabitatKevlar_V9")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    t_alb = load_image_node(nt, tex_dir, "habitat_kevlar_albedo.png", "sRGB")
    t_nrm = load_image_node(nt, tex_dir, "habitat_kevlar_normal.png", "Non-Color")
    nt.links.new(tc.outputs["UV"], t_alb.inputs["Vector"])
    nt.links.new(tc.outputs["UV"], t_nrm.inputs["Vector"])

    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.06
    bsdf.inputs["Roughness"].default_value = 0.68

    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 1.35
    nt.links.new(t_nrm.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def _mat(name, col, met=0.4, rgh=0.4, em=None, em_str=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = col
    b.inputs["Metallic"].default_value = met
    b.inputs["Roughness"].default_value = rgh
    b.inputs["Coat Weight"].default_value = coat
    if em is not None:
        b.inputs["Emission Color"].default_value = em
        b.inputs["Emission Strength"].default_value = em_str
    return m

def build_mars_base_habitat_and_rover(scene, tex_dir: str):
    """Builds the first human Mars Outpost Habitat Dome + Hydroponic Greenhouse + 6-Wheel Rover
    just downrange from ARES-IX (active during Chapter 5 EVA Finale frames 2200..3600)."""
    col = bpy.data.collections.new("MarsBaseHabitatOutpostV9")
    scene.collection.children.link(col)

    kevlar_mat = _create_habitat_kevlar_material(tex_dir)
    ti_mat = _mat("HabitatTitaniumFrame", (0.52, 0.55, 0.59, 1.0), met=0.92, rgh=0.28)
    dark_tire = _mat("RoverMeshTitaniumWheel", (0.14, 0.13, 0.12, 1.0), met=0.72, rgh=0.58)
    warm_win = _mat("HabitatWarmInteriorWindow", (1.0, 0.72, 0.36, 1.0), met=0.1, rgh=0.08,
                    em=(1.0, 0.66, 0.28, 1.0), em_str=6.5, coat=1.0)
    hydro_win = _mat("HydroponicGrowBayWindow", (0.76, 1.0, 0.68, 1.0), met=0.1, rgh=0.08,
                     em=(0.55, 0.96, 0.58, 1.0), em_str=4.2, coat=1.0)
    accent_orange = _mat("RoverMissionOrange", (0.85, 0.25, 0.05, 1.0), met=0.15, rgh=0.38)
    headlamp_mat = _mat("RoverHeadlampGlass", (0.95, 0.98, 1.0, 1.0), em=(0.92, 0.96, 1.0, 1.0), em_str=18.0)

    def _put(obj, mat, parent=None):
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        col.objects.link(obj)
        obj.data.materials.append(mat)
        if parent is not None:
            obj.parent = parent
        return obj

    # =========================================================================
    # 1. INFLATABLE GEODESIC MARS BASE HABITAT DOME (Located at (-20.5, -18.5, 0))
    # =========================================================================
    hab_root = bpy.data.objects.new("MarsHabitatDomeRoot", None)
    hab_root.location = (-20.5, -18.5, 0.0)
    hab_root.rotation_euler = (0.0, 0.0, math.radians(-28.0))
    col.objects.link(hab_root)

    # Foundation structural deck ring
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=6.4, depth=0.65, location=(0.0, 0.0, 0.32))
    _put(bpy.context.active_object, ti_mat, hab_root).name = "HabitatBaseRing"

    # Primary Pressurized Kevlar-Vectran Inflatable Dome Shell
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=28, radius=6.0, location=(0.0, 0.0, 0.4))
    dome = _put(bpy.context.active_object, kevlar_mat, hab_root)
    dome.name = "HabitatKevlarDome"
    dome.scale = (1.0, 1.0, 0.72)
    dome.data.polygons.foreach_set("use_smooth", [True] * len(dome.data.polygons))

    # Geodesic External Titanium Structural Exoskeleton Ribs
    for k in range(6):
        ang = (k / 6.0) * math.pi
        bpy.ops.mesh.primitive_torus_add(
            major_segments=48, minor_segments=10,
            major_radius=6.08, minor_radius=0.085,
            location=(0.0, 0.0, 0.4),
            rotation=(math.pi * 0.5, 0.0, ang)
        )
        rib = _put(bpy.context.active_object, ti_mat, hab_root)
        rib.name = f"HabitatGeodesicRib_{k}"
        rib.scale = (1.0, 1.0, 0.72)
        rib.data.polygons.foreach_set("use_smooth", [True] * len(rib.data.polygons))

    # Panoramic Warm-Lit Habitat Crew Viewports (spilling golden 3200K light onto blue-dusk soil!)
    for w_i, deg in enumerate((-55, -28, 0, 28, 55)):
        ang = math.radians(deg)
        wx = 5.65 * math.cos(ang)
        wy = 5.65 * math.sin(ang)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(wx, wy, 2.15), rotation=(0.0, math.radians(-18.0), ang))
        win = _put(bpy.context.active_object, warm_win, hab_root)
        win.name = f"HabitatViewport_{w_i}"
        win.scale = (0.35, 1.25, 1.05)

    # Warm Golden Spill Area Light radiating out of the Habitat Windows onto Jezero Boulders
    hab_l_data = bpy.data.lights.new("HabitatWarmSpillLight", type='POINT')
    hab_l_data.energy = 14000.0
    hab_l_data.color = (1.0, 0.64, 0.28)
    hab_l_data.shadow_soft_size = 1.6
    hab_light = bpy.data.objects.new("HabitatWarmSpillLight", hab_l_data)
    hab_light.location = (6.8, 0.0, 2.4)
    col.objects.link(hab_light)
    hab_light.parent = hab_root

    # Pressurized Cylindrical Airlock Tunnel extending toward ARES-IX (+X)
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=28, radius=1.55, depth=5.2,
        location=(7.2, 0.0, 1.65), rotation=(0.0, math.pi * 0.5, 0.0)
    )
    airlock = _put(bpy.context.active_object, ti_mat, hab_root)
    airlock.name = "HabitatAirlockTunnel"
    airlock.data.polygons.foreach_set("use_smooth", [True] * len(airlock.data.polygons))

    # Hydroponic Botanical Greenhouse Pod (Secondary inflatable cylinder glowing emerald-warm!)
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32, radius=2.6, depth=7.8,
        location=(-2.5, -7.8, 1.75), rotation=(math.pi * 0.5, 0.0, math.radians(24.0))
    )
    hydro = _put(bpy.context.active_object, kevlar_mat, hab_root)
    hydro.name = "HydroponicsGreenhousePod"
    hydro.data.polygons.foreach_set("use_smooth", [True] * len(hydro.data.polygons))

    bpy.ops.mesh.primitive_cube_add(
        size=1.0, location=(-0.6, -7.2, 2.35), rotation=(0.0, 0.0, math.radians(24.0))
    )
    hwin = _put(bpy.context.active_object, hydro_win, hab_root)
    hwin.name = "HydroponicsBotanicalSkylight"
    hwin.scale = (0.45, 5.2, 1.15)

    # =========================================================================
    # 2. 6-WHEEL PRESSURIZED MARS EXPLORATION ROVER (Parked at (-4.5, -24.5, 0))
    # =========================================================================
    rover = bpy.data.objects.new("PressurizedMarsRoverRoot", None)
    rover.location = (-4.5, -24.5, 0.0)
    rover.rotation_euler = (0.0, 0.0, math.radians(48.0))
    col.objects.link(rover)

    # Pressurized Cabin Chassis & Sloped Panoramic Cockpit Canopy
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 1.55))
    body = _put(bpy.context.active_object, kevlar_mat, rover)
    body.name = "RoverPressurizedHull"
    body.scale = (2.25, 4.4, 1.48)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.25, 2.32))
    stripe = _put(bpy.context.active_object, accent_orange, rover)
    stripe.name = "RoverRoofAccent"
    stripe.scale = (1.85, 3.6, 0.14)

    # Glowing Rover Windshield Cockpit Bubble
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 2.15, 1.68), rotation=(math.radians(-22.0), 0.0, 0.0))
    r_win = _put(bpy.context.active_object, warm_win, rover)
    r_win.name = "RoverFrontCanopyWindow"
    r_win.scale = (1.82, 0.35, 0.92)

    # 6 Oversized Titanium Wire-Mesh Martian Wheels (Rocker-Bogie Suspension)
    for sx in (-1.35, 1.35):
        for sy in (-1.65, 0.0, 1.65):
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=24, radius=0.58, depth=0.42,
                location=(sx, sy, 0.58), rotation=(0.0, math.pi * 0.5, 0.0)
            )
            whl = _put(bpy.context.active_object, dark_tire, rover)
            whl.name = f"RoverWheel_{sx:.1f}_{sy:.1f}"
            whl.data.polygons.foreach_set("use_smooth", [True] * len(whl.data.polygons))

    # Twin Volumetric Rover LED Headlights slicing across Jezero rocks & dust!
    for idx, sx in enumerate((-0.78, 0.78)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.14, location=(sx, 2.26, 1.12))
        _put(bpy.context.active_object, headlamp_mat, rover).name = f"RoverHeadlampLens_{idx}"

        sp_data = bpy.data.lights.new(f"RoverHeadlightSpot_{idx}", type='SPOT')
        sp_data.energy = 3200.0
        sp_data.color = (0.90, 0.96, 1.0)
        sp_data.spot_size = math.radians(44.0)
        sp_data.spot_blend = 0.5
        sp_data.shadow_soft_size = 0.12
        sp = bpy.data.objects.new(f"RoverHeadlight_{idx}", sp_data)
        sp.location = (sx, 2.38, 1.14)
        sp.rotation_euler = (math.radians(80.0), 0.0, 0.0)
        col.objects.link(sp)
        sp.parent = rover

    return {"collection": col, "habitat": hab_root, "rover": rover, "hab_light": hab_light}

def animate_mars_habitat(hab: dict, local_frame: int):
    """Activates the Mars Base Habitat & Rover during the Chapter 5 EVA Finale (frames 2200..3600)
    with a subtle warm interior power-up glow as Martian twilight deepens."""
    active = local_frame >= 2200
    hab["collection"].hide_render = not active
    hab["collection"].hide_viewport = not active
    if not active:
        return
    u = (local_frame - 2200) / 1400.0
    # Habitat interior warm glow intensifies gently as the Sun sinks below Jezero's rim!
    hab["hab_light"].data.energy = 11000.0 + 9500.0 * u
