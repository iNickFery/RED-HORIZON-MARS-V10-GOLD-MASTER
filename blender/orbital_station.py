"""RED HORIZON V5 — Chapter 1 LEO Orbital Gateway Propellant Depot & Centrifuge Station.
Wired to Rust-baked 2K Crinkled Gold Kapton MLI Foil & GaAs Triple-Junction Solar Array PBR maps.
Slowly separates from ARES-IX after undocking while its gravity centrifuge ring rotates over Earth."""
import bpy
import math
from mathutils import Vector, Euler

from shaders import load_image_node

def _create_kapton_foil_material(tex_dir: str):
    mat = bpy.data.materials.new("KaptonGoldMLI_V5")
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
    bsdf.inputs["Coat Weight"].default_value = 0.35

    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 1.65
    nt.links.new(t_nrm.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def _create_solar_array_material(tex_dir: str):
    mat = bpy.data.materials.new("GaAs_SolarArray_V5")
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
    bsdf.inputs["Coat Weight"].default_value = 0.95
    bsdf.inputs["Coat Roughness"].default_value = 0.04

    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 1.1
    nt.links.new(t_nrm.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat

def _simple_mat(name, col, met=0.8, rgh=0.35, em=None, em_str=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Metallic"].default_value = met
    bsdf.inputs["Roughness"].default_value = rgh
    if em is not None:
        bsdf.inputs["Emission Color"].default_value = em
        bsdf.inputs["Emission Strength"].default_value = em_str
    return mat

def build_orbital_gateway_station(scene, tex_dir: str):
    """Builds the LEO Orbital Propellant Gateway & Endurance-style Rotating Centrifuge Ring."""
    root = bpy.data.objects.new("OrbitalGatewayRoot", None)
    # Positioned just aft-port of ARES-IX after undocking release
    root.location = (-36.0, -32.0, 26.0)
    root.rotation_euler = (math.radians(14.0), math.radians(-18.0), math.radians(22.0))
    scene.collection.objects.link(root)

    kapton_mat = _create_kapton_foil_material(tex_dir)
    solar_mat = _create_solar_array_material(tex_dir)
    truss_mat = _simple_mat("StationTitaniumTruss", (0.68, 0.70, 0.74, 1.0), met=0.90, rgh=0.30)
    hab_mat = _simple_mat("StationWhiteComposite", (0.86, 0.87, 0.89, 1.0), met=0.18, rgh=0.42)
    radiator_mat = _simple_mat("ThermalRadiatorWhite", (0.94, 0.95, 0.97, 1.0), met=0.25, rgh=0.25)
    beacon_red = _simple_mat("NavBeaconRed", (1.0, 0.1, 0.08, 1.0), met=0.0, rgh=0.2, em=(1.0, 0.12, 0.08, 1.0), em_str=14.0)
    beacon_cyan = _simple_mat("DockBeaconCyan", (0.1, 0.85, 1.0, 1.0), met=0.0, rgh=0.2, em=(0.15, 0.88, 1.0, 1.0), em_str=12.0)

    # 1. Central Pressurized Core Spine & Cryo-Propellant Transfer Tanks (Kapton Gold Wrapped!)
    bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=2.6, depth=46.0, location=(0.0, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    spine = bpy.context.active_object
    spine.name = "GatewayCoreSpine"
    bpy.ops.object.shade_smooth()
    spine.data.materials.append(hab_mat)
    spine.parent = root

    for sx in (-12.0, 0.0, 12.0):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=3.4, location=(sx, 0.0, -4.6))
        tank = bpy.context.active_object
        tank.name = f"CryoDepotTank_{sx:.0f}"
        bpy.ops.object.shade_smooth()
        tank.data.materials.append(kapton_mat)
        tank.parent = root

    # Docking Adapter Node pointing toward ARES-IX (+X / +Y)
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=1.7, depth=5.5, location=(25.0, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    dock = bpy.context.active_object
    dock.name = "GatewayDockingNode"
    bpy.ops.object.shade_smooth()
    dock.data.materials.append(truss_mat)
    dock.parent = root

    # 2. Rotating Artificial-Gravity Centrifuge Ring (Endurance-inspired 12-module ring!)
    ring_pivot = bpy.data.objects.new("CentrifugeRingPivot", None)
    ring_pivot.location = (-4.0, 0.0, 0.0)
    scene.collection.objects.link(ring_pivot)
    ring_pivot.parent = root

    ring_rad = 18.5
    bpy.ops.mesh.primitive_torus_add(
        major_segments=64, minor_segments=16,
        major_radius=ring_rad, minor_radius=1.15,
        location=(0.0, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0)
    )
    torus = bpy.context.active_object
    torus.name = "CentrifugeRingTorus"
    bpy.ops.object.shade_smooth()
    torus.data.materials.append(hab_mat)
    torus.parent = ring_pivot

    # 4 Radial Elevator Spokes + 12 External Habitation Modules on Ring
    for k in range(4):
        ang = (k / 4.0) * math.tau
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=16, radius=0.62, depth=ring_rad,
            location=(0.0, (ring_rad * 0.5) * math.cos(ang), (ring_rad * 0.5) * math.sin(ang)),
            rotation=(math.pi * 0.5 - ang, 0.0, 0.0)
        )
        spoke = bpy.context.active_object
        spoke.name = f"CentrifugeSpoke_{k}"
        spoke.data.materials.append(truss_mat)
        spoke.parent = ring_pivot

    for m in range(12):
        ang = (m / 12.0) * math.tau
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(0.0, ring_rad * math.cos(ang), ring_rad * math.sin(ang)),
            rotation=(ang, 0.0, 0.0)
        )
        pod = bpy.context.active_object
        pod.name = f"RingHabPod_{m}"
        pod.scale = (3.4, 2.8, 4.2)
        pod.data.materials.append(kapton_mat if m % 3 == 0 else hab_mat)
        pod.parent = ring_pivot

    # 3. Massive Dual-Wing GaAs Photovoltaic Solar Arrays (88m Wingspan!)
    for sgn, side in ((-1.0, "Port"), (1.0, "Starboard")):
        # Structural mast boom
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=12, radius=0.35, depth=44.0,
            location=(14.0, sgn * 24.0, 0.0), rotation=(math.pi * 0.5, 0.0, 0.0)
        )
        mast = bpy.context.active_object
        mast.name = f"SolarMast_{side}"
        mast.data.materials.append(truss_mat)
        mast.parent = root

        for panel_i, y_off in enumerate((14.0, 26.0, 38.0)):
            bpy.ops.mesh.primitive_plane_add(
                size=1.0,
                location=(14.0, sgn * y_off, 0.0),
                rotation=(math.radians(24.0), 0.0, 0.0)
            )
            wing = bpy.context.active_object
            wing.name = f"SolarWing_{side}_{panel_i}"
            wing.scale = (11.5, 9.6, 1.0)
            wing.data.materials.append(solar_mat)
            wing.parent = root

        # White Thermal Rejection Radiator Fins
        bpy.ops.mesh.primitive_plane_add(
            size=1.0,
            location=(-18.0, sgn * 11.0, 0.0),
            rotation=(math.radians(90.0), 0.0, 0.0)
        )
        rad_fin = bpy.context.active_object
        rad_fin.name = f"ThermalRadiator_{side}"
        rad_fin.scale = (8.5, 12.0, 1.0)
        rad_fin.data.materials.append(radiator_mat)
        rad_fin.parent = root

    # 4. Navigation Strobe Beacons (Blinking in Scene Director)
    beacons = []
    for bi, (loc, bmat) in enumerate([
        ((27.8, 0.0, 1.9), beacon_cyan),
        ((27.8, 0.0, -1.9), beacon_cyan),
        ((14.0, 44.0, 0.5), beacon_red),
        ((14.0, -44.0, 0.5), beacon_red),
    ]):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.32, location=loc)
        b = bpy.context.active_object
        b.name = f"StationBeacon_{bi}"
        b.data.materials.append(bmat)
        b.parent = root
        beacons.append(b)

    return {"root": root, "ring_pivot": ring_pivot, "beacons": beacons}

def animate_orbital_station(station: dict, local_frame: int):
    """Smooth centrifuge rotation + undocking drift separation + realistic 1Hz aviation strobes."""
    t = local_frame / 60.0
    # Gentle 4.5 RPM artificial gravity centrifuge rotation
    station["ring_pivot"].rotation_euler.x = t * 0.45

    # Slow relative separation drift as ARES-IX backs away and ignites TMI at t=14s
    drift = t * 0.85 + max(0.0, t - 14.0) ** 1.65 * 0.9
    station["root"].location = Vector((-34.0 - drift * 0.7, -28.0 - drift * 1.4, 24.0 - drift * 0.25))

    # Crisp 1 Hz navigation strobe pulse
    strobe_on = (t % 1.0) < 0.18
    for idx, b in enumerate(station["beacons"]):
        if idx >= 2:  # Wingtip red strobes blink; docking cyan beacons remain steady
            b.hide_render = not strobe_on
