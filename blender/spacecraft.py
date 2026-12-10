"""RED HORIZON V4 (Phases 1+2+3) — UV-Mapped Articulated Mars Spacecraft
coupled to 3D Rust CFD Bow-Shock & 6-Raptor Mach-Diamond Volume Grids."""
import bpy
import bmesh
import math

from shaders import (
    create_cryo_steel_hull_material,
    create_tps_hex_heatshield_material,
    create_inconel_engine_material,
    create_crew_window_material,
    create_rcs_vapor_material,
)
from volumes import (
    create_cfd_bow_shock_material,
    create_cfd_raptor_plume_material,
)

def _build_parabolic_bell(name, r_throat, r_exit, height, location, mat, parent, scene):
    bm = bmesh.new()
    segs = 40
    rings = 16
    prev = None
    for ri in range(rings + 1):
        u = ri / rings
        z = -u * height
        r = r_throat + (r_exit - r_throat) * (1.0 - (1.0 - u) ** 1.75)
        ring = [bm.verts.new((r * math.cos(a), r * math.sin(a), z))
                for a in [(si / segs) * math.tau for si in range(segs)]]
        if prev is not None:
            for si in range(segs):
                nxt = (si + 1) % segs
                bm.faces.new((prev[si], prev[nxt], ring[nxt], ring[si]))
        prev = ring
    mesh = bpy.data.meshes.new(f"{name}Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    scene.collection.objects.link(obj)
    obj.parent = parent
    return obj

def _build_beveled_flap(name, width, thick, length, side_sign, location, mat, parent, scene):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    verts = [
        bm.verts.new((0.0, -thick, -length * 0.5)),
        bm.verts.new((0.0, thick, -length * 0.5)),
        bm.verts.new((0.0, thick, length * 0.5)),
        bm.verts.new((0.0, -thick, length * 0.5)),
        bm.verts.new((side_sign * width, -thick * 0.25, -length * 0.42)),
        bm.verts.new((side_sign * width, thick * 0.25, -length * 0.42)),
        bm.verts.new((side_sign * width * 0.62, thick * 0.22, length * 0.34)),
        bm.verts.new((side_sign * width * 0.62, -thick * 0.22, length * 0.34)),
    ]
    faces = [
        (0, 1, 2, 3), (4, 7, 6, 5),
        (0, 4, 5, 1), (1, 5, 6, 2),
        (2, 6, 7, 3), (3, 7, 4, 0),
    ]
    for f in faces:
        bm.faces.new([verts[i] for i in f])
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.08, segments=3, affect='EDGES')

    for face in bm.faces:
        for loop in face.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (abs(co.x) / 28.0 + 0.1, (co.z + length * 0.5) / 46.0)

    mesh = bpy.data.meshes.new(f"{name}Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    scene.collection.objects.link(obj)
    obj.parent = parent
    return obj

def build_mars_lander(scene, tex_dir: str, vol_dir: str, chapter: int):
    root = bpy.data.objects.new("MarsLanderRoot", None)
    scene.collection.objects.link(root)

    hull_mat = create_cryo_steel_hull_material(tex_dir)
    tps_mat = create_tps_hex_heatshield_material(tex_dir)
    nozzle_mat = create_inconel_engine_material()
    window_mat = create_crew_window_material()
    rcs_mat = create_rcs_vapor_material()

    # Phase 2: True 3D Rust CFD Volumetric Materials!
    plasma_mat = create_cfd_bow_shock_material(vol_dir)
    plume_mat = create_cfd_raptor_plume_material(vol_dir, is_vacuum=(chapter == 1))

    exterior_details = []

    # 1. High-Density 96x64 Von Karman Ogive Hull with Exact Cylindrical Parametric UVs
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    segs = 96
    rings = 64
    height = 46.0
    radius = 4.5
    prev_ring = None
    prev_v = 0.0

    for r_i in range(rings + 1):
        t = r_i / rings
        z = t * height
        if t < 0.67:
            rad = radius
        else:
            u_og = (t - 0.67) / 0.33
            rad = radius * math.sqrt(max(0.0008, 1.0 - u_og * u_og))
        ring = []
        for s_i in range(segs):
            ang = (s_i / segs) * math.tau
            ring.append(bm.verts.new((rad * math.cos(ang), rad * math.sin(ang), z)))
        if prev_ring is not None:
            for s_i in range(segs):
                nxt = (s_i + 1) % segs
                f = bm.faces.new((prev_ring[s_i], prev_ring[nxt], ring[nxt], ring[s_i]))
                c = f.calc_center_median()
                f.material_index = 1 if (c.y > 0.15 or c.z > 42.5) else 0
                u0 = s_i / segs
                u1 = (s_i + 1) / segs
                f.loops[0][uv_layer].uv = (u0, prev_v)
                f.loops[1][uv_layer].uv = (u1, prev_v)
                f.loops[2][uv_layer].uv = (u1, t)
                f.loops[3][uv_layer].uv = (u0, t)
        prev_ring = ring
        prev_v = t

    hull_mesh = bpy.data.meshes.new("LanderHullV4Mesh")
    bm.to_mesh(hull_mesh)
    bm.free()
    hull_mesh.polygons.foreach_set("use_smooth", [True] * len(hull_mesh.polygons))
    hull_mesh.materials.append(hull_mat)
    hull_mesh.materials.append(tps_mat)

    hull_obj = bpy.data.objects.new("LanderHull", hull_mesh)
    scene.collection.objects.link(hull_obj)
    hull_obj.parent = root

    # 2. Structural Stiffener Rings & Dorsal Raceway
    for z_ring in (1.2, 8.8, 17.5, 26.2, 31.0):
        bpy.ops.mesh.primitive_torus_add(
            major_segments=72, minor_segments=12,
            major_radius=4.51, minor_radius=0.055,
            location=(0.0, 0.0, z_ring)
        )
        rib = bpy.context.active_object
        rib.name = f"HullRib_{z_ring:.1f}"
        bpy.ops.object.shade_smooth()
        rib.data.materials.append(hull_mat)
        rib.parent = root
        exterior_details.append(rib)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -4.52, 16.0))
    spine = bpy.context.active_object
    spine.name = "DorsalAvionicsRaceway"
    spine.scale = (0.52, 0.24, 27.0)
    spine.data.materials.append(hull_mat)
    spine.parent = root
    exterior_details.append(spine)

    # 3. Exterior Crew Cabin Viewport Glass Glow Panels (hidden during interior cutaway)
    for deck_z, span_deg in ((32.6, 52.0), (35.2, 42.0)):
        r_deck = 4.5 * math.sqrt(max(0.05, 1.0 - ((deck_z / 46.0 - 0.67) / 0.33) ** 2))
        for k in range(-3, 4):
            ang = -math.pi * 0.5 + math.radians(k * (span_deg / 6.0))
            wx = (r_deck + 0.04) * math.cos(ang)
            wy = (r_deck + 0.04) * math.sin(ang)
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(wx, wy, deck_z))
            win = bpy.context.active_object
            win.name = f"CrewViewport_{deck_z:.1f}_{k}"
            win.scale = (0.48, 0.14, 0.82)
            win.rotation_euler = (0.0, 0.0, ang + math.pi * 0.5)
            win.data.materials.append(window_mat)
            win.parent = root
            exterior_details.append(win)

    # 4. High-Gain Parabolic Comms Dish
    bpy.ops.mesh.primitive_cone_add(
        vertices=36, radius1=1.15, radius2=0.18, depth=0.32,
        location=(-2.8, -3.55, 29.2), rotation=(math.radians(78), 0.0, math.radians(-38))
    )
    dish = bpy.context.active_object
    dish.name = "HighGainCommsDish"
    bpy.ops.object.shade_smooth()
    dish.data.materials.append(hull_mat)
    dish.parent = root
    exterior_details.append(dish)

    # 5. Four Articulated Aerodynamic Flaps
    flaps = {"fwd": [], "aft": []}
    flap_defs = [
        ("Flap_Fwd_L", 3.1, 0.22, 6.4, -1.0, (-4.1, 0.35, 34.5), "fwd"),
        ("Flap_Fwd_R", 3.1, 0.22, 6.4, 1.0, (4.1, 0.35, 34.5), "fwd"),
        ("Flap_Aft_L", 4.6, 0.30, 11.2, -1.0, (-4.4, 0.35, 6.4), "aft"),
        ("Flap_Aft_R", 4.6, 0.30, 11.2, 1.0, (4.4, 0.35, 6.4), "aft"),
    ]
    for name, w, th, ln, sgn, loc, grp in flap_defs:
        fl = _build_beveled_flap(name, w, th, ln, sgn, loc, tps_mat, root, scene)
        flaps[grp].append(fl)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.45, depth=ln * 0.82, location=loc)
        hinge = bpy.context.active_object
        hinge.name = f"{name}_HingeFairing"
        bpy.ops.object.shade_smooth()
        hinge.data.materials.append(tps_mat)
        hinge.parent = root

    # 6. Six Parabolic Rao Raptor-Class Engines
    for idx in range(6):
        ang = (idx / 6.0) * math.tau
        is_inner = idx < 3
        rad_off = 1.42 if is_inner else 3.05
        _build_parabolic_bell(
            f"RaptorBell_{idx}",
            0.28 if is_inner else 0.32,
            0.72 if is_inner else 1.24,
            2.4 if is_inner else 3.5,
            (rad_off * math.cos(ang), rad_off * math.sin(ang), 0.8),
            nozzle_mat, root, scene
        )
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=16, radius=0.14, depth=1.6,
            location=(rad_off * 0.82 * math.cos(ang), rad_off * 0.82 * math.sin(ang), 1.4)
        )
        pipe = bpy.context.active_object
        pipe.name = f"TurbopumpFeed_{idx}"
        pipe.data.materials.append(nozzle_mat)
        pipe.parent = root

    # 7. Six Articulated Hydraulic Landing Legs
    legs = []
    for idx in range(6):
        ang = (idx / 6.0) * math.tau + math.pi / 6.0
        pivot = bpy.data.objects.new(f"LegPivot_{idx}", None)
        pivot.location = (4.15 * math.cos(ang), 4.15 * math.sin(ang), 3.4)
        pivot.rotation_euler = (0.0, 0.0, ang)
        scene.collection.objects.link(pivot)
        pivot.parent = root

        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.24, depth=4.8, location=(0.0, 0.0, -2.4))
        upper = bpy.context.active_object
        upper.name = f"LegUpper_{idx}"
        bpy.ops.object.shade_smooth()
        upper.data.materials.append(nozzle_mat)
        upper.parent = pivot

        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.15, depth=4.2, location=(0.0, 0.0, -6.0))
        piston = bpy.context.active_object
        piston.name = f"LegPiston_{idx}"
        bpy.ops.object.shade_smooth()
        piston.data.materials.append(hull_mat)
        piston.parent = pivot

        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.92, depth=0.26, location=(0.0, 0.0, -8.08))
        pad = bpy.context.active_object
        pad.name = f"LegFootpad_{idx}"
        pad.data.materials.append(tps_mat)
        pad.parent = pivot
        legs.append(pivot)

    # 8. Four Cold-Gas RCS Plumes
    rcs_plumes = []
    for r_i, (rx, ry, rz, rot) in enumerate([
        (-4.5, -0.8, 36.5, (0.0, math.radians(-85), 0.0)),
        (4.5, -0.8, 36.5, (0.0, math.radians(85), 0.0)),
        (0.0, -4.4, 37.2, (math.radians(85), 0.0, 0.0)),
        (0.0, -4.5, 4.2, (math.radians(95), 0.0, 0.0)),
    ]):
        bpy.ops.mesh.primitive_cone_add(
            vertices=24, radius1=1.35, radius2=0.12, depth=5.5,
            location=(rx, ry, rz), rotation=rot
        )
        rp = bpy.context.active_object
        rp.name = f"RCS_Jet_{r_i}"
        rp.data.materials.append(rcs_mat)
        rp.parent = root
        rcs_plumes.append(rp)

    # 9. Exact Bounding Volume Domain for 3D Rust CFD Bow-Shock Plasma (X:[-13,13], Y:[-12,11], Z:[-4,52])
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.5, 24.0))
    plasma = bpy.context.active_object
    plasma.name = "BowShockCFDVolume"
    plasma.scale = (26.0, 23.0, 56.0)
    plasma.data.materials.append(plasma_mat)
    plasma.parent = root

    # 10. Exact Bounding Volume Domain for 3D Rust CFD 6-Raptor Exhaust Plume (X,Y:[-8.5,8.5], Z:[-39.5,-1.5])
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, -20.5))
    plume = bpy.context.active_object
    plume.name = "RaptorPlumeCFDVolume"
    plume.scale = (17.0, 17.0, 38.0)
    plume.data.materials.append(plume_mat)
    plume.parent = root

    return {
        "root": root,
        "hull": hull_obj,
        "exterior_details": exterior_details,
        "flaps": flaps,
        "legs": legs,
        "rcs_plumes": rcs_plumes,
        "plasma": plasma,
        "plume": plume,
        "hull_mat": hull_mat,
        "tps_mat": tps_mat,
        "plasma_mat": plasma_mat,
        "plume_mat": plume_mat,
        "rcs_mat": rcs_mat,
    }
