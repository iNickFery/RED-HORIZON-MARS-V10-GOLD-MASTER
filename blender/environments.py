"""RED HORIZON V4 — Rust-Baked 4K/8K Texture & 16-bit DEM Environments:
- World: True 32-bit Floating-Point Radiance HDRI Milky Way + 55,000 Blackbody Stars
- Ch 1: 3-Shell Earth wired to Rust-baked 4K Albedo, Roughness, Normal, City Lights & Cyclone Clouds
- Ch 2-3: Mars Orbital wired to Rust-baked 4K Cratered Albedo, Normal & Roughness + Sculpted Phobos
- Ch 4-5: Jezero Western River Delta displaced by True 16-bit DEM (`jezero_height16.png`)
          + 4K Geological PBR + 12,000 Geometry-Nodes Basalt Boulders + Mie Blue Sunset Atmosphere."""
import os
import bpy
import bmesh
import math
from mathutils import Vector, noise

from shaders import mix_rgba, mix_float, load_image_node, _sock

def build_interstellar_starfield(scene, tex_dir: str):
    """Loads true 32-bit float Radiance HDRI (`starfield_milkyway.hdr`) into Cycles World."""
    world = bpy.data.worlds.new("InterstellarHDRI_V4")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.0

    env = nt.nodes.new("ShaderNodeTexEnvironment")
    hdr_path = os.path.abspath(os.path.join(tex_dir, "starfield_milkyway.hdr"))
    img = bpy.data.images.load(hdr_path, check_existing=True)
    try:
        img.colorspace_settings.name = 'Linear Rec.709'
    except Exception:
        pass
    env.image = img

    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def build_earth_leo_backdrop(scene, tex_dir: str):
    """3-Shell Earth wired to Rust-baked 4K Albedo, Roughness, Normal, City Lights & Clouds."""
    center = (0.0, 620.0, -1875.0)
    r_earth = 1800.0

    # --- SHELL 1: Earth Surface ---
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=80, radius=r_earth, location=center)
    earth = bpy.context.active_object
    earth.name = "EarthSurfaceV4"
    bpy.ops.object.shade_smooth()

    mat = bpy.data.materials.new("EarthV4_PBR")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    t_alb = load_image_node(nt, tex_dir, "earth_albedo.png", "sRGB")
    t_rgh = load_image_node(nt, tex_dir, "earth_roughness.png", "Non-Color")
    t_nrm = load_image_node(nt, tex_dir, "earth_normal.png", "Non-Color")
    t_ngt = load_image_node(nt, tex_dir, "earth_night_lights.png", "sRGB")
    for n in (t_alb, t_rgh, t_nrm, t_ngt):
        nt.links.new(tc.outputs["UV"], n.inputs["Vector"])

    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 1.15
    nt.links.new(t_nrm.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])

    # Terminator Night-Side City Lights Mask
    sun_vec = nt.nodes.new("ShaderNodeCombineXYZ")
    sun_vec.inputs["X"].default_value = -0.62
    sun_vec.inputs["Y"].default_value = 0.68
    sun_vec.inputs["Z"].default_value = 0.38

    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = 'DOT_PRODUCT'
    nt.links.new(geom.outputs["Normal"], dot.inputs[0])
    nt.links.new(sun_vec.outputs["Vector"], dot.inputs[1])

    night_mask = nt.nodes.new("ShaderNodeMapRange")
    night_mask.inputs["From Min"].default_value = 0.05
    night_mask.inputs["From Max"].default_value = -0.15
    night_mask.inputs["To Min"].default_value = 0.0
    night_mask.inputs["To Max"].default_value = 4.8
    nt.links.new(dot.outputs["Value"], night_mask.inputs["Value"])

    nt.links.new(t_ngt.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(night_mask.outputs["Result"], bsdf.inputs["Emission Strength"])
    earth.data.materials.append(mat)

    # --- SHELL 2: Cyclone Cloud Deck ---
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=80, radius=r_earth + 6.5, location=center)
    clouds = bpy.context.active_object
    clouds.name = "EarthCloudDeckV4"
    bpy.ops.object.shade_smooth()

    c_mat = bpy.data.materials.new("EarthCloudsV4_PBR")
    c_mat.use_nodes = True
    nt_c = c_mat.node_tree
    nt_c.nodes.clear()
    out_c = nt_c.nodes.new("ShaderNodeOutputMaterial")
    bsdf_c = nt_c.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf_c.inputs["Base Color"].default_value = (0.97, 0.98, 1.0, 1.0)
    bsdf_c.inputs["Roughness"].default_value = 0.90
    trans_c = nt_c.nodes.new("ShaderNodeBsdfTransparent")
    mix_sh = nt_c.nodes.new("ShaderNodeMixShader")
    tc_c = nt_c.nodes.new("ShaderNodeTexCoord")
    t_cld = load_image_node(nt_c, tex_dir, "earth_clouds.png", "Non-Color")
    nt_c.links.new(tc_c.outputs["UV"], t_cld.inputs["Vector"])

    nt_c.links.new(t_cld.outputs["Color"], mix_sh.inputs["Fac"])
    nt_c.links.new(trans_c.outputs["BSDF"], mix_sh.inputs[1])
    nt_c.links.new(bsdf_c.outputs["BSDF"], mix_sh.inputs[2])
    nt_c.links.new(mix_sh.outputs["Shader"], out_c.inputs["Surface"])
    clouds.data.materials.append(c_mat)

    # --- SHELL 3: Rayleigh Blue Limb ---
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=80, radius=r_earth + 26.0, location=center)
    atmo = bpy.context.active_object
    atmo.name = "EarthRayleighLimb"
    bpy.ops.object.shade_smooth()

    a_mat = bpy.data.materials.new("EarthRayleighLimbMat")
    a_mat.use_nodes = True
    nt_a = a_mat.node_tree
    nt_a.nodes.clear()
    out_a = nt_a.nodes.new("ShaderNodeOutputMaterial")
    lw = nt_a.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.24
    pow_l = nt_a.nodes.new("ShaderNodeMath")
    pow_l.operation = 'POWER'
    pow_l.inputs[1].default_value = 2.6
    nt_a.links.new(lw.outputs["Facing"], pow_l.inputs[0])

    em = nt_a.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.14, 0.48, 1.0, 1.0)
    em.inputs["Strength"].default_value = 4.6
    trans = nt_a.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt_a.nodes.new("ShaderNodeMixShader")
    nt_a.links.new(pow_l.outputs["Value"], mix.inputs["Fac"])
    nt_a.links.new(trans.outputs["BSDF"], mix.inputs[1])
    nt_a.links.new(em.outputs["Emission"], mix.inputs[2])
    nt_a.links.new(mix.outputs["Shader"], out_a.inputs["Surface"])
    atmo.data.materials.append(a_mat)
    return [earth, clouds, atmo]


def build_mars_orbital_globe(scene, chapter: int, tex_dir: str):
    """Mars Orbital Globe wired to Rust-baked 4K Cratered Albedo, Normal & Roughness + Phobos."""
    loc = (340.0, 1450.0, -80.0) if chapter == 2 else (0.0, 260.0, -1550.0)
    rad = 110.0 if chapter == 2 else 1480.0

    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=80, radius=rad, location=loc)
    mars = bpy.context.active_object
    mars.name = "MarsOrbitalV4"
    bpy.ops.object.shade_smooth()

    mat = bpy.data.materials.new("MarsOrbitalV4_PBR")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    t_alb = load_image_node(nt, tex_dir, "mars_albedo.png", "sRGB")
    t_rgh = load_image_node(nt, tex_dir, "mars_roughness.png", "Non-Color")
    t_nrm = load_image_node(nt, tex_dir, "mars_normal.png", "Non-Color")
    for n in (t_alb, t_rgh, t_nrm):
        nt.links.new(tc.outputs["UV"], n.inputs["Vector"])

    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 1.45
    nt.links.new(t_nrm.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    mars.data.materials.append(mat)

    # Atmospheric Dust Limb
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=80, radius=rad * 1.015, location=loc)
    haze = bpy.context.active_object
    haze.name = "MarsDustLimb"
    bpy.ops.object.shade_smooth()
    haze.parent = mars
    haze.matrix_parent_inverse = mars.matrix_world.inverted()

    h_mat = bpy.data.materials.new("MarsDustLimbMat")
    h_mat.use_nodes = True
    nt_h = h_mat.node_tree
    nt_h.nodes.clear()
    out_h = nt_h.nodes.new("ShaderNodeOutputMaterial")
    lw = nt_h.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.22
    em = nt_h.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.82, 0.48, 0.30, 1.0)
    em.inputs["Strength"].default_value = 1.9
    trans = nt_h.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt_h.nodes.new("ShaderNodeMixShader")
    nt_h.links.new(lw.outputs["Facing"], mix.inputs["Fac"])
    nt_h.links.new(trans.outputs["BSDF"], mix.inputs[1])
    nt_h.links.new(em.outputs["Emission"], mix.inputs[2])
    nt_h.links.new(mix.outputs["Shader"], out_h.inputs["Surface"])
    haze.data.materials.append(h_mat)

    if chapter == 2:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=11.0, location=(145.0, 920.0, 68.0))
        phobos = bpy.context.active_object
        phobos.name = "PhobosMoon"
        for v in phobos.data.vertices:
            p = v.co
            n = noise.noise(p * 0.14)
            stickney = max(0.0, 1.0 - (p - Vector((9.0, -3.0, 1.5))).length / 6.5)
            v.co = Vector((p.x * 1.25, p.y * 0.92, p.z * 0.85)) * (1.0 + 0.14 * n - 0.26 * stickney)
        bpy.ops.object.shade_smooth()
        p_mat = bpy.data.materials.new("PhobosRegolithMat")
        p_mat.use_nodes = True
        p_bsdf = p_mat.node_tree.nodes.get("Principled BSDF")
        p_bsdf.inputs["Base Color"].default_value = (0.14, 0.12, 0.11, 1.0)
        p_bsdf.inputs["Roughness"].default_value = 0.96
        phobos.data.materials.append(p_mat)

    return mars


def _create_rock_prototype_collection(scene, rock_mat):
    col = bpy.data.collections.new("JezeroRockPrototypes")
    scene.collection.children.link(col)
    for k in range(4):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        seed_off = Vector((k * 17.3, k * 9.1, k * 5.7))
        for v in bm.verts:
            p = v.co + seed_off
            disp = 0.32 * noise.noise(p * 1.4) + 0.14 * noise.noise(p * 3.8)
            v.co.x *= (1.1 + 0.22 * (k % 2))
            v.co.z *= (0.58 + 0.14 * (k % 3))
            v.co += v.co.normalized() * disp
        mesh = bpy.data.meshes.new(f"BasaltBoulderMesh_{k}")
        bm.to_mesh(mesh)
        bm.free()
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        mesh.materials.append(rock_mat)
        obj = bpy.data.objects.new(f"BasaltBoulder_{k}", mesh)
        col.objects.link(obj)
        obj.location = (0.0, 0.0, -500.0)
    return col


def _create_martian_rock_material():
    mat = bpy.data.materials.new("JezeroBasaltRock_DustCoated")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    micro = nt.nodes.new("ShaderNodeTexNoise")
    micro.noise_type = 'RIDGED_MULTIFRACTAL'
    micro.inputs["Scale"].default_value = 9.5
    micro.inputs["Detail"].default_value = 12.0
    nt.links.new(tc.outputs["Object"], micro.inputs["Vector"])

    dust_mask = nt.nodes.new("ShaderNodeMapRange")
    dust_mask.inputs["From Min"].default_value = 0.35
    dust_mask.inputs["From Max"].default_value = 0.78
    nt.links.new(sep_n.outputs["Z"], dust_mask.inputs["Value"])

    _, col = mix_rgba(
        nt, 'MIX',
        fac_out=dust_mask.outputs["Result"],
        a_val=(0.065, 0.052, 0.048, 1.0),
        b_val=(0.44, 0.17, 0.078, 1.0)
    )
    nt.links.new(col, bsdf.inputs["Base Color"])

    _, rough = mix_float(nt, fac_out=dust_mask.outputs["Result"], a_val=0.68, b_val=0.95)
    nt.links.new(rough, bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.65
    nt.links.new(micro.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_jezero_surface_and_mie_atmosphere(scene, tex_dir: str):
    """360x360 Jezero Crater Delta displaced by True 16-bit Rust DEM (`jezero_height16.png`)
    + 4K Geological Albedo/Normal/Roughness + 12,000 Geometry-Nodes Dust-Coated Boulders
    + Height-Stratified Mie Scattering Atmosphere for authentic Blue Sunset."""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=360, y_subdivisions=360, size=1800.0, location=(0.0, 0.0, 0.0))
    terrain = bpy.context.active_object
    terrain.name = "JezeroCraterDeltaV4"
    bpy.ops.object.shade_smooth()

    # 1. Apply True 16-bit Rust DEM via Displace Modifier (placed BEFORE Geometry Nodes!)
    dem_path = os.path.abspath(os.path.join(tex_dir, "jezero_height16.png"))
    dem_img = bpy.data.images.load(dem_path, check_existing=True)
    try:
        dem_img.colorspace_settings.name = 'Non-Color'
    except Exception:
        pass
    dem_tex = bpy.data.textures.new("JezeroDEM16Tex", type='IMAGE')
    dem_tex.image = dem_img
    dem_tex.extension = 'EXTEND'

    disp = terrain.modifiers.new("JezeroDEM16Displace", 'DISPLACE')
    disp.texture = dem_tex
    disp.texture_coords = 'UV'
    # Midlevel 0.18 aligns the graded central landing pad precisely at Z = 0.0m!
    disp.mid_level = 0.18
    disp.strength = 135.0

    # 2. Wire 4K Geological Albedo, Roughness & Tangent Normal Maps
    mat = bpy.data.materials.new("JezeroTerrainV4_PBR")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    t_alb = load_image_node(nt, tex_dir, "jezero_albedo.png", "sRGB")
    t_rgh = load_image_node(nt, tex_dir, "jezero_roughness.png", "Non-Color")
    t_nrm = load_image_node(nt, tex_dir, "jezero_normal.png", "Non-Color")
    for n in (t_alb, t_rgh, t_nrm):
        nt.links.new(tc.outputs["UV"], n.inputs["Vector"])

    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 1.35
    nt.links.new(t_nrm.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    terrain.data.materials.append(mat)

    # 3. Geometry Nodes: Scatter 12,000+ Dust-Coated Basalt Boulders directly on top of displaced DEM!
    rock_mat = _create_martian_rock_material()
    rock_col = _create_rock_prototype_collection(scene, rock_mat)

    gn_mod = terrain.modifiers.new("JezeroBoulderField", 'NODES')
    ng = bpy.data.node_groups.new("JezeroRockScatterGN", 'GeometryNodeTree')
    gn_mod.node_group = ng
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')

    inp = ng.nodes.new("NodeGroupInput")
    out = ng.nodes.new("NodeGroupOutput")
    join = ng.nodes.new("GeometryNodeJoinGeometry")

    pos_node = ng.nodes.new("GeometryNodeInputPosition")
    sep_pos = ng.nodes.new("ShaderNodeSeparateXYZ")
    ng.links.new(pos_node.outputs["Position"], sep_pos.inputs["Vector"])

    # Horizontal radial distance from landing pad center (XY plane)
    comb_xy = ng.nodes.new("ShaderNodeCombineXYZ")
    ng.links.new(sep_pos.outputs["X"], comb_xy.inputs["X"])
    ng.links.new(sep_pos.outputs["Y"], comb_xy.inputs["Y"])
    vec_len = ng.nodes.new("ShaderNodeVectorMath")
    vec_len.operation = 'LENGTH'
    ng.links.new(comb_xy.outputs["Vector"], vec_len.inputs[0])

    clear_pad = ng.nodes.new("ShaderNodeMath")
    clear_pad.operation = 'GREATER_THAN'
    clear_pad.inputs[1].default_value = 35.0
    ng.links.new(vec_len.outputs["Value"], clear_pad.inputs[0])

    dist = ng.nodes.new("GeometryNodeDistributePointsOnFaces")
    dist.distribute_method = 'POISSON'
    dist.inputs["Distance Min"].default_value = 2.6
    dist.inputs["Density Max"].default_value = 0.045
    ng.links.new(inp.outputs["Geometry"], dist.inputs["Mesh"])
    ng.links.new(clear_pad.outputs["Value"], dist.inputs["Selection"])

    col_info = ng.nodes.new("GeometryNodeCollectionInfo")
    col_info.inputs["Collection"].default_value = rock_col
    col_info.inputs["Separate Children"].default_value = True
    col_info.inputs["Reset Children"].default_value = True

    rand_rot = ng.nodes.new("FunctionNodeRandomValue")
    rand_rot.data_type = 'FLOAT_VECTOR'
    _sock(rand_rot.inputs, "Min", 'VECTOR').default_value = (-0.25, -0.25, 0.0)
    _sock(rand_rot.inputs, "Max", 'VECTOR').default_value = (0.25, 0.25, 6.283)

    rand_s = ng.nodes.new("FunctionNodeRandomValue")
    rand_s.data_type = 'FLOAT'
    _sock(rand_s.inputs, "Min", 'VALUE').default_value = 0.0
    _sock(rand_s.inputs, "Max", 'VALUE').default_value = 1.0

    pow_s = ng.nodes.new("ShaderNodeMath")
    pow_s.operation = 'POWER'
    pow_s.inputs[1].default_value = 3.2
    ng.links.new(_sock(rand_s.outputs, "Value", 'VALUE'), pow_s.inputs[0])

    map_s = ng.nodes.new("ShaderNodeMapRange")
    map_s.inputs["To Min"].default_value = 0.14
    map_s.inputs["To Max"].default_value = 2.65
    ng.links.new(pow_s.outputs["Value"], map_s.inputs["Value"])

    inst = ng.nodes.new("GeometryNodeInstanceOnPoints")
    inst.inputs["Pick Instance"].default_value = True
    ng.links.new(dist.outputs["Points"], inst.inputs["Points"])
    ng.links.new(col_info.outputs[0], inst.inputs["Instance"])
    ng.links.new(_sock(rand_rot.outputs, "Value", 'VECTOR'), inst.inputs["Rotation"])
    ng.links.new(map_s.outputs["Result"], inst.inputs["Scale"])

    ng.links.new(inp.outputs["Geometry"], join.inputs["Geometry"])
    ng.links.new(inst.outputs["Instances"], join.inputs["Geometry"])
    ng.links.new(join.outputs["Geometry"], out.inputs["Geometry"])

    # 4. Height-Stratified Exponential Mie Scattering Dust Atmosphere (Authentic Blue Sunset)
    bpy.ops.mesh.primitive_cube_add(size=2200.0, location=(0.0, 0.0, 460.0))
    atmo = bpy.context.active_object
    atmo.name = "MarsMieStratifiedVolume"

    a_mat = bpy.data.materials.new("MarsMieBlueSunsetV4")
    a_mat.use_nodes = True
    nt_a = a_mat.node_tree
    nt_a.nodes.clear()
    out_a = nt_a.nodes.new("ShaderNodeOutputMaterial")
    vol_a = nt_a.nodes.new("ShaderNodeVolumePrincipled")

    geom_a = nt_a.nodes.new("ShaderNodeNewGeometry")
    sep_a = nt_a.nodes.new("ShaderNodeSeparateXYZ")
    nt_a.links.new(geom_a.outputs["Position"], sep_a.inputs["Vector"])

    alt_map = nt_a.nodes.new("ShaderNodeMapRange")
    alt_map.inputs["From Min"].default_value = 0.0
    alt_map.inputs["From Max"].default_value = 520.0
    alt_map.inputs["To Min"].default_value = 0.0026
    alt_map.inputs["To Max"].default_value = 0.00018
    nt_a.links.new(sep_a.outputs["Z"], alt_map.inputs["Value"])

    wisp = nt_a.nodes.new("ShaderNodeTexNoise")
    wisp.inputs["Scale"].default_value = 0.004
    wisp.inputs["Detail"].default_value = 6.0
    nt_a.links.new(geom_a.outputs["Position"], wisp.inputs["Vector"])

    dens_mod = nt_a.nodes.new("ShaderNodeMath")
    dens_mod.operation = 'MULTIPLY'
    nt_a.links.new(alt_map.outputs["Result"], dens_mod.inputs[0])
    nt_a.links.new(wisp.outputs["Fac"], dens_mod.inputs[1])

    vol_a.inputs["Color"].default_value = (0.64, 0.48, 0.43, 1.0)
    vol_a.inputs["Absorption Color"].default_value = (0.86, 0.40, 0.24, 1.0)
    vol_a.inputs["Anisotropy"].default_value = 0.78
    nt_a.links.new(dens_mod.outputs["Value"], vol_a.inputs["Density"])
    nt_a.links.new(vol_a.outputs["Volume"], out_a.inputs["Volume"])
    atmo.data.materials.append(a_mat)

    return terrain, atmo
