"""RED HORIZON V5 — Chapter 5 Martian Surface EVA Finale & First Outpost Equipment.
Builds two articulated Mars Spacewalk Astronauts (Orthofabric Ripstop + Mars Dust PBR,
PLSS Life-Support Backpacks, Chest Telemetry Units, Reflective Gold Visors, and Volumetric
Helmet Headlamps cutting through the dusty Mie Blue Sunset), physical bootprints stamped on
Jezero Crater, a cargo elevator platform on ARES-IX, Deployable Solar Wing, Kapton Weather/
Seismometer Mast, and High-Gain Earth-Link Dish."""
import bpy
import math
from mathutils import Vector, Euler

from shaders import load_image_node

def _create_eva_fabric_material(tex_dir: str):
    mat = bpy.data.materials.new("EVA_Orthofabric_V5")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    t_alb = load_image_node(nt, tex_dir, "eva_fabric_albedo.png", "sRGB")
    t_nrm = load_image_node(nt, tex_dir, "eva_fabric_normal.png", "Non-Color")
    nt.links.new(tc.outputs["UV"], t_alb.inputs["Vector"])
    nt.links.new(tc.outputs["UV"], t_nrm.inputs["Vector"])

    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.04
    bsdf.inputs["Roughness"].default_value = 0.72

    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 1.25
    nt.links.new(t_nrm.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def _create_kapton_mat(tex_dir: str):
    mat = bpy.data.materials.new("EVA_KaptonGold_V5")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    t_alb = load_image_node(nt, tex_dir, "kapton_foil_albedo.png", "sRGB")
    t_nrm = load_image_node(nt, tex_dir, "kapton_foil_normal.png", "Non-Color")
    nt.links.new(tc.outputs["UV"], t_alb.inputs["Vector"])
    nt.links.new(tc.outputs["UV"], t_nrm.inputs["Vector"])
    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.96
    bsdf.inputs["Roughness"].default_value = 0.22
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 1.5
    nt.links.new(t_nrm.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def _create_solar_mat(tex_dir: str):
    mat = bpy.data.materials.new("SurfaceSolarArray_V5")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    t_alb = load_image_node(nt, tex_dir, "solar_array_albedo.png", "sRGB")
    t_rgh = load_image_node(nt, tex_dir, "solar_array_roughness.png", "Non-Color")
    t_nrm = load_image_node(nt, tex_dir, "solar_array_normal.png", "Non-Color")
    for n in (t_alb, t_rgh, t_nrm):
        nt.links.new(tc.outputs["UV"], n.inputs["Vector"])
    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_rgh.outputs["Color"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.55
    bsdf.inputs["Coat Weight"].default_value = 0.92
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(t_nrm.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def _simple_mat(name, col, met=0.2, rgh=0.45, em=None, em_str=0.0, coat=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Metallic"].default_value = met
    bsdf.inputs["Roughness"].default_value = rgh
    bsdf.inputs["Coat Weight"].default_value = coat
    if em is not None:
        bsdf.inputs["Emission Color"].default_value = em
        bsdf.inputs["Emission Strength"].default_value = em_str
    return mat

def _build_eva_astronaut(name, location, yaw_rad, suit_mat, trim_mat, accent_mat, visor_mat, led_mat, col):
    """Builds a full standing articulated Mars EVA Astronaut (1.86m tall) with PLSS Backpack,
    dual helmet LED spotlights (casting real volumetric beams into the Mie sunset dust!), and limb pivots."""
    root = bpy.data.objects.new(name, None)
    root.location = location
    root.rotation_euler = (0.0, 0.0, yaw_rad)
    col.objects.link(root)

    def _add_part(obj, mat, parent=root):
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        col.objects.link(obj)
        obj.data.materials.append(mat)
        obj.parent = parent
        return obj

    # Torso & Hard Upper Torso (HUT) Chest Plate
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.23, depth=0.62, location=(0.0, 0.0, 1.24))
    torso = _add_part(bpy.context.active_object, suit_mat)
    torso.name = f"{name}_Torso"
    torso.scale = (1.18, 0.82, 1.0)
    torso.data.polygons.foreach_set("use_smooth", [True] * len(torso.data.polygons))

    # Mission Stripe (Orange Commander / Cyan Specialist)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.24, depth=0.07, location=(0.0, 0.0, 1.38))
    band = _add_part(bpy.context.active_object, accent_mat)
    band.name = f"{name}_RankBand"
    band.scale = (1.18, 0.83, 1.0)

    # Portable Life Support System (PLSS) Backpack + Whip Comms Antenna
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.28, 1.28))
    plss = _add_part(bpy.context.active_object, suit_mat)
    plss.name = f"{name}_PLSS_Backpack"
    plss.scale = (0.44, 0.24, 0.68)

    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.012, depth=0.65, location=(0.16, -0.34, 1.88))
    ant = _add_part(bpy.context.active_object, trim_mat)
    ant.name = f"{name}_CommsAntenna"

    # Chest Display & Control Module (DCM)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.22, 1.26))
    dcm = _add_part(bpy.context.active_object, trim_mat)
    dcm.name = f"{name}_ChestDCM"
    dcm.scale = (0.24, 0.09, 0.18)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.27, 1.29))
    led = _add_part(bpy.context.active_object, led_mat)
    led.name = f"{name}_TelemetryLED"
    led.scale = (0.14, 0.015, 0.03)

    # Helmet Pivot + Gold Sun Visor + Dual LED Headlamps (Spotlights!)
    head = bpy.data.objects.new(f"{name}_HeadPivot", None)
    head.location = (0.0, 0.0, 1.60)
    col.objects.link(head)
    head.parent = root

    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=0.175, location=(0.0, 0.0, 0.11))
    helm = _add_part(bpy.context.active_object, suit_mat, parent=head)
    helm.name = f"{name}_Helmet"
    helm.scale = (0.95, 1.06, 1.02)
    helm.data.polygons.foreach_set("use_smooth", [True] * len(helm.data.polygons))

    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=0.165, location=(0.0, 0.036, 0.105))
    visor = _add_part(bpy.context.active_object, visor_mat, parent=head)
    visor.name = f"{name}_GoldVisor"
    visor.scale = (0.86, 0.96, 0.84)
    visor.data.polygons.foreach_set("use_smooth", [True] * len(visor.data.polygons))

    # Dual Helmet Headlamp Spotlight (Casts dramatic volumetric cone into Martian dusk!)
    lamp_data = bpy.data.lights.new(f"{name}_HeadlampSpot", type='SPOT')
    lamp_data.energy = 1200.0
    lamp_data.color = (0.88, 0.95, 1.0)
    lamp_data.spot_size = math.radians(38.0)
    lamp_data.spot_blend = 0.45
    lamp_data.shadow_soft_size = 0.08
    lamp = bpy.data.objects.new(f"{name}_Headlamp", lamp_data)
    lamp.location = (0.0, 0.18, 0.22)
    # Point forward along +Y with slight downward tilt (-12 deg)
    lamp.rotation_euler = (math.radians(78.0), 0.0, 0.0)
    col.objects.link(lamp)
    lamp.parent = head

    # Articulated Legs & Arms (with pivots at hip & shoulder for low-gravity Martian gait!)
    legs = {}
    arms = {}
    for sgn, side in ((-1.0, "L"), (1.0, "R")):
        hip = bpy.data.objects.new(f"{name}_Hip_{side}", None)
        hip.location = (sgn * 0.14, 0.0, 0.92)
        col.objects.link(hip)
        hip.parent = root

        bpy.ops.mesh.primitive_cylinder_add(vertices=18, radius=0.095, depth=0.82, location=(0.0, 0.0, -0.41))
        leg_mesh = _add_part(bpy.context.active_object, suit_mat, parent=hip)
        leg_mesh.name = f"{name}_Leg_{side}"
        leg_mesh.data.polygons.foreach_set("use_smooth", [True] * len(leg_mesh.data.polygons))

        # Rugged Martian EVA Boot
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.05, -0.84))
        boot = _add_part(bpy.context.active_object, trim_mat, parent=hip)
        boot.name = f"{name}_Boot_{side}"
        boot.scale = (0.16, 0.30, 0.14)
        legs[side] = hip

        sh = bpy.data.objects.new(f"{name}_Shoulder_{side}", None)
        sh.location = (sgn * 0.31, 0.0, 1.44)
        col.objects.link(sh)
        sh.parent = root

        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.072, depth=0.62, location=(0.0, 0.04, -0.28))
        arm_mesh = _add_part(bpy.context.active_object, suit_mat, parent=sh)
        arm_mesh.name = f"{name}_Arm_{side}"
        arm_mesh.rotation_euler = (math.radians(14.0), math.radians(sgn * -10.0), 0.0)
        arm_mesh.data.polygons.foreach_set("use_smooth", [True] * len(arm_mesh.data.polygons))

        bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=0.058, location=(sgn * 0.04, 0.12, -0.58))
        glove = _add_part(bpy.context.active_object, trim_mat, parent=sh)
        glove.name = f"{name}_Glove_{side}"
        arms[side] = sh

    return {"root": root, "head": head, "legs": legs, "arms": arms, "lamp": lamp}


def build_mars_surface_eva_outpost(scene, tex_dir: str):
    """Builds the Chapter 5 Surface EVA Finale Set around the ARES-IX Jezero Landing Pad."""
    col = bpy.data.collections.new("MarsSurfaceEVAOutpost")
    scene.collection.children.link(col)

    suit_mat = _create_eva_fabric_material(tex_dir)
    kapton_mat = _create_kapton_mat(tex_dir)
    solar_mat = _create_solar_mat(tex_dir)
    trim_mat = _simple_mat("EVA_CarbonTrim", (0.12, 0.11, 0.10, 1.0), met=0.35, rgh=0.62)
    cmd_accent = _simple_mat("EVA_CommanderOrange", (0.86, 0.26, 0.05, 1.0), met=0.1, rgh=0.45)
    spec_accent = _simple_mat("EVA_SpecialistCyan", (0.08, 0.56, 0.85, 1.0), met=0.1, rgh=0.45)
    visor_mat = _simple_mat("EVA_GoldVisor", (0.95, 0.68, 0.22, 1.0), met=0.96, rgh=0.04, coat=1.0)
    led_mat = _simple_mat("EVA_TelemetryLED", (0.15, 0.92, 1.0, 1.0), em=(0.18, 0.92, 1.0, 1.0), em_str=6.0)
    metal_mat = _simple_mat("OutpostTitanium", (0.64, 0.66, 0.70, 1.0), met=0.92, rgh=0.30)
    bootprint_mat = _simple_mat("MartianBootprintRegolith", (0.12, 0.048, 0.025, 1.0), met=0.0, rgh=0.96)
    beacon_amber = _simple_mat("OutpostBeaconAmber", (1.0, 0.45, 0.1, 1.0), em=(1.0, 0.48, 0.12, 1.0), em_str=12.0)

    def _put(obj, mat):
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        col.objects.link(obj)
        obj.data.materials.append(mat)
        return obj

    # 1. Two Articulated EVA Spacewalk Astronauts exploring Jezero Crater toward the Blue Sunset
    commander = _build_eva_astronaut(
        "EVA_Commander", (11.5, -16.5, 0.0), math.radians(152.0),
        suit_mat, trim_mat, cmd_accent, visor_mat, led_mat, col
    )
    specialist = _build_eva_astronaut(
        "EVA_Specialist", (15.2, -14.8, 0.0), math.radians(118.0),
        suit_mat, trim_mat, spec_accent, visor_mat, led_mat, col
    )

    # 2. Stamped Physical Bootprint Trail leading from Lander Winch out to the Commander!
    for step_i in range(18):
        u = step_i / 17.0
        bx = 4.2 + u * 7.2 + (0.18 if step_i % 2 == 0 else -0.18)
        by = -5.5 - u * 10.6
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, by, 0.03), rotation=(0.0, 0.0, math.radians(-34.0)))
        bp = _put(bpy.context.active_object, bootprint_mat)
        bp.name = f"MarsBootprint_{step_i}"
        bp.scale = (0.17, 0.34, 0.04)

    # 3. Deployable Mars Surface Photovoltaic Solar Wing (angled toward low setting sun)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(18.5, -11.0, 0.55))
    s_base = _put(bpy.context.active_object, kapton_mat)
    s_base.name = "SurfaceSolarBatteryBox"
    s_base.scale = (1.4, 0.9, 1.1)

    bpy.ops.mesh.primitive_plane_add(
        size=1.0, location=(18.5, -11.0, 1.65),
        rotation=(math.radians(52.0), 0.0, math.radians(-22.0))
    )
    s_wing = _put(bpy.context.active_object, solar_mat)
    s_wing.name = "SurfaceSolarWing"
    s_wing.scale = (6.8, 2.4, 1.0)

    # 4. Kapton-Wrapped Martian Weather, Seismometer & High-Gain Earth-Link Comms Mast
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.075, depth=4.4, location=(14.4, -12.6, 2.2))
    mast = _put(bpy.context.active_object, metal_mat)
    mast.name = "JezeroMetCommsMast"

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(14.4, -12.6, 0.55))
    rtg = _put(bpy.context.active_object, kapton_mat)
    rtg.name = "SeismometerKaptonCore"
    rtg.scale = (0.78, 0.78, 0.95)

    bpy.ops.mesh.primitive_cone_add(
        vertices=32, radius1=0.92, radius2=0.14, depth=0.28,
        location=(14.4, -12.6, 4.1), rotation=(math.radians(48.0), 0.0, math.radians(150.0))
    )
    dish = _put(bpy.context.active_object, metal_mat)
    dish.name = "EarthLinkHighGainDish"
    dish.data.polygons.foreach_set("use_smooth", [True] * len(dish.data.polygons))

    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.09, location=(14.4, -12.6, 4.55))
    beacon = _put(bpy.context.active_object, beacon_amber)
    beacon.name = "OutpostMastBeacon"

    # 5. External Crew Cargo Elevator Platform descending from ARES-IX lower hatch
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(4.8, -4.8, 0.16))
    plat = _put(bpy.context.active_object, metal_mat)
    plat.name = "LanderCargoElevatorPad"
    plat.scale = (2.4, 2.4, 0.18)

    for cx, cy in ((3.7, -3.7), (5.9, -5.9)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.018, depth=26.0, location=(cx, cy, 13.0))
        cable = _put(bpy.context.active_object, metal_mat)
        cable.name = f"ElevatorCable_{cx:.1f}"

    return {
        "collection": col,
        "commander": commander,
        "specialist": specialist,
        "beacon": beacon,
    }


def animate_surface_eva(eva: dict, local_frame: int):
    """Shows the EVA Outpost starting at local_frame 2200 (after cockpit cutaway)
    and drives low-gravity Martian 0.38G footsteps + head gaze toward the Blue Sunset."""
    active = local_frame >= 2200
    eva["collection"].hide_render = not active
    eva["collection"].hide_viewport = not active
    if not active:
        return

    u = (local_frame - 2200) / 1400.0  # 0..1 across final 23.3 seconds
    t = (local_frame - 2200) / 60.0

    # Commander takes slow, deliberate 0.38G Martian steps forward toward ridge, then pauses in awe at sunset!
    walk_u = min(1.0, u / 0.58)
    stride_speed = 2.6
    stride_amp = 0.28 * (1.0 - max(0.0, (u - 0.50) / 0.08))
    step_sin = math.sin(t * stride_speed) * stride_amp
    bob_z = abs(math.sin(t * stride_speed)) * 0.08 * (1.0 if u < 0.58 else 0.0)

    cmd = eva["commander"]
    cmd["root"].location = Vector((11.2 + walk_u * 2.8, -15.8 - walk_u * 3.8, bob_z))
    cmd["legs"]["L"].rotation_euler.x = step_sin
    cmd["legs"]["R"].rotation_euler.x = -step_sin
    cmd["arms"]["L"].rotation_euler.x = -step_sin * 0.65
    cmd["arms"]["R"].rotation_euler.x = step_sin * 0.65
    # Slowly lifts visor gaze upward toward the Martian Blue Sunset!
    cmd["head"].rotation_euler = Euler((math.radians(4.0 + 14.0 * u), 0.0, math.radians(-18.0 * u)), 'XYZ')

    # Specialist tends to the Met/Comms Mast & turns to look at the sunset
    spec = eva["specialist"]
    spec["arms"]["R"].rotation_euler.x = math.radians(38.0 * (1.0 - u * 0.6))
    spec["head"].rotation_euler = Euler((math.radians(6.0 + 10.0 * u), 0.0, math.radians(28.0 * u)), 'XYZ')

    # 1 Hz amber outpost telemetry beacon
    eva["beacon"].hide_render = ((t % 1.2) > 0.25)
