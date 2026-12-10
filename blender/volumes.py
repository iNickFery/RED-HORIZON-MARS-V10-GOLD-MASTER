"""RED HORIZON V4 (Phase 2) — True 3D Trilinear CFD Volume Shader Engine.
Samples 64x64x64 32-bit Float Radiance (.hdr) 8x8 Z-slice atlases baked by Rust
`mars_volume` directly inside Cycles heterogeneous volume raymarching with
smooth hardware-exact trilinear interpolation and zero external VDB dependencies."""
import os
import bpy
from shaders import mix_rgba

GRID_N = 64.0
ATLAS_TILES = 8.0

def _load_hdr_volume_image(vol_dir: str, filename: str):
    path = os.path.abspath(os.path.join(vol_dir, filename))
    if not os.path.exists(path):
        raise FileNotFoundError(f"Expected Rust CFD volume atlas missing: {path}")
    img = bpy.data.images.load(path, check_existing=True)
    try:
        img.colorspace_settings.name = 'Linear Rec.709'
    except Exception:
        pass
    return img

def _build_slice_uv_nodes(nt, gx_out, gy_out, slice_idx_out):
    """Maps normalized (gx, gy) + integer Z-slice index [0..63] into 8x8 atlas UV."""
    # Clamp gx, gy strictly inside the 1-voxel interior margin [1/64 .. 63/64]
    cx = nt.nodes.new("ShaderNodeClamp")
    cx.inputs["Min"].default_value = 1.0 / GRID_N
    cx.inputs["Max"].default_value = (GRID_N - 1.0) / GRID_N
    nt.links.new(gx_out, cx.inputs["Value"])

    cy = nt.nodes.new("ShaderNodeClamp")
    cy.inputs["Min"].default_value = 1.0 / GRID_N
    cy.inputs["Max"].default_value = (GRID_N - 1.0) / GRID_N
    nt.links.new(gy_out, cy.inputs["Value"])

    # tile_col = slice_idx % 8, tile_row = floor(slice_idx / 8)
    col = nt.nodes.new("ShaderNodeMath")
    col.operation = 'MODULO'
    col.inputs[1].default_value = ATLAS_TILES
    nt.links.new(slice_idx_out, col.inputs[0])

    div_row = nt.nodes.new("ShaderNodeMath")
    div_row.operation = 'DIVIDE'
    div_row.inputs[1].default_value = ATLAS_TILES
    nt.links.new(slice_idx_out, div_row.inputs[0])

    row = nt.nodes.new("ShaderNodeMath")
    row.operation = 'FLOOR'
    nt.links.new(div_row.outputs["Value"], row.inputs[0])

    u_add = nt.nodes.new("ShaderNodeMath")
    u_add.operation = 'ADD'
    nt.links.new(col.outputs["Value"], u_add.inputs[0])
    nt.links.new(cx.outputs["Result"], u_add.inputs[1])

    u_div = nt.nodes.new("ShaderNodeMath")
    u_div.operation = 'DIVIDE'
    u_div.inputs[1].default_value = ATLAS_TILES
    nt.links.new(u_add.outputs["Value"], u_div.inputs[0])

    v_add = nt.nodes.new("ShaderNodeMath")
    v_add.operation = 'ADD'
    nt.links.new(row.outputs["Value"], v_add.inputs[0])
    nt.links.new(cy.outputs["Result"], v_add.inputs[1])

    v_div = nt.nodes.new("ShaderNodeMath")
    v_div.operation = 'DIVIDE'
    v_div.inputs[1].default_value = ATLAS_TILES
    nt.links.new(v_add.outputs["Value"], v_div.inputs[0])

    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(u_div.outputs["Value"], comb.inputs["X"])
    nt.links.new(v_div.outputs["Value"], comb.inputs["Y"])
    return comb.outputs["Vector"]

def _add_trilinear_atlas_sampler(nt, img, gen_vec_out):
    """Evaluates 3D trilinear volume lookup (R, G, B) from an 8x8 slice HDR atlas."""
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(gen_vec_out, sep.inputs["Vector"])

    z_clamp = nt.nodes.new("ShaderNodeClamp")
    z_clamp.inputs["Min"].default_value = 0.0
    z_clamp.inputs["Max"].default_value = 0.9999
    nt.links.new(sep.outputs["Z"], z_clamp.inputs["Value"])

    z_scaled = nt.nodes.new("ShaderNodeMath")
    z_scaled.operation = 'MULTIPLY'
    z_scaled.inputs[1].default_value = GRID_N - 1.0
    nt.links.new(z_clamp.outputs["Result"], z_scaled.inputs[0])

    s0 = nt.nodes.new("ShaderNodeMath")
    s0.operation = 'FLOOR'
    nt.links.new(z_scaled.outputs["Value"], s0.inputs[0])

    zf = nt.nodes.new("ShaderNodeMath")
    zf.operation = 'FRACT'
    nt.links.new(z_scaled.outputs["Value"], zf.inputs[0])

    s0_plus1 = nt.nodes.new("ShaderNodeMath")
    s0_plus1.operation = 'ADD'
    s0_plus1.inputs[1].default_value = 1.0
    nt.links.new(s0.outputs["Value"], s0_plus1.inputs[0])

    s1 = nt.nodes.new("ShaderNodeMath")
    s1.operation = 'MINIMUM'
    s1.inputs[1].default_value = GRID_N - 1.0
    nt.links.new(s0_plus1.outputs["Value"], s1.inputs[0])

    uv0 = _build_slice_uv_nodes(nt, sep.outputs["X"], sep.outputs["Y"], s0.outputs["Value"])
    uv1 = _build_slice_uv_nodes(nt, sep.outputs["X"], sep.outputs["Y"], s1.outputs["Value"])

    tex0 = nt.nodes.new("ShaderNodeTexImage")
    tex0.image = img
    tex0.interpolation = 'Linear'
    tex0.extension = 'CLIP'
    nt.links.new(uv0, tex0.inputs["Vector"])

    tex1 = nt.nodes.new("ShaderNodeTexImage")
    tex1.image = img
    tex1.interpolation = 'Linear'
    tex1.extension = 'CLIP'
    nt.links.new(uv1, tex1.inputs["Vector"])

    _, trilin_rgb = mix_rgba(
        nt, 'MIX',
        fac_out=zf.outputs["Value"],
        a_out=tex0.outputs["Color"],
        b_out=tex1.outputs["Color"]
    )
    sep_col = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(trilin_rgb, sep_col.inputs["Color"])
    return sep_col.outputs["Red"], sep_col.outputs["Green"], sep_col.outputs["Blue"]


def create_cfd_bow_shock_material(vol_dir: str):
    """3D Rust CFD Hypersonic Mach-28 Detached Bow-Shock Plasma Volume Material.
    Reads vol_bow_shock.hdr:
      R -> gas density
      G -> normalized thermodynamic temperature -> ShaderNodeBlackbody Kelvin
      B -> non-equilibrium Martian CO2/N2 CN-violet ionization radiance."""
    mat = bpy.data.materials.new("CFD_BowShockPlasma_V4")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    img = _load_hdr_volume_image(vol_dir, "vol_bow_shock.hdr")
    rho_out, temp_norm_out, cn_out = _add_trilinear_atlas_sampler(nt, img, tc.outputs["Generated"])

    # Fine advected hypersonic turbulence modulation overlaid on the 64^3 CFD macro structure
    flow_map = nt.nodes.new("ShaderNodeMapping")
    flow_map.name = "PlasmaFlowScroll"
    flow_map.inputs["Scale"].default_value = (1.8, 1.8, 0.55)
    nt.links.new(tc.outputs["Object"], flow_map.inputs["Vector"])

    turb = nt.nodes.new("ShaderNodeTexNoise")
    turb.noise_type = 'RIDGED_MULTIFRACTAL'
    turb.inputs["Scale"].default_value = 3.2
    turb.inputs["Detail"].default_value = 6.0
    nt.links.new(flow_map.outputs["Vector"], turb.inputs["Vector"])

    turb_gain = nt.nodes.new("ShaderNodeMapRange")
    turb_gain.inputs["To Min"].default_value = 0.65
    turb_gain.inputs["To Max"].default_value = 1.45
    nt.links.new(turb.outputs["Fac"], turb_gain.inputs["Value"])

    # Density channel driven by CFD rho * live Rust PlasmaDensityDriver
    dens_drv = nt.nodes.new("ShaderNodeMath")
    dens_drv.name = "PlasmaDensityDriver"
    dens_drv.operation = 'MULTIPLY'
    dens_drv.inputs[1].default_value = 0.0
    nt.links.new(rho_out, dens_drv.inputs[0])
    nt.links.new(dens_drv.outputs["Value"], vol.inputs["Density"])

    # Physical Kelvin temperature field = temp_norm * stagnation_temp_k -> Blackbody RGB!
    kelvin_mul = nt.nodes.new("ShaderNodeMath")
    kelvin_mul.name = "PlasmaStagKelvin"
    kelvin_mul.operation = 'MULTIPLY'
    kelvin_mul.inputs[1].default_value = 2850.0
    nt.links.new(temp_norm_out, kelvin_mul.inputs[0])

    bb = nt.nodes.new("ShaderNodeBlackbody")
    nt.links.new(kelvin_mul.outputs["Value"], bb.inputs["Temperature"])

    # Mix Blackbody thermal core with Martian CO2 CN-band violet-pink shock lip
    cn_fac = nt.nodes.new("ShaderNodeClamp")
    nt.links.new(cn_out, cn_fac.inputs["Value"])
    _, em_col = mix_rgba(
        nt, 'MIX',
        fac_out=cn_fac.outputs["Result"],
        a_out=bb.outputs["Color"],
        b_val=(0.82, 0.36, 1.0, 1.0)
    )
    nt.links.new(em_col, vol.inputs["Emission Color"])

    # Emission energy = (temp_norm + 0.55 * cn_ion) * turb_gain * PlasmaEmissionDriver
    cn_w = nt.nodes.new("ShaderNodeMath")
    cn_w.operation = 'MULTIPLY_ADD'
    cn_w.inputs[1].default_value = 0.55
    nt.links.new(cn_out, cn_w.inputs[0])
    nt.links.new(temp_norm_out, cn_w.inputs[2])

    em_turb = nt.nodes.new("ShaderNodeMath")
    em_turb.operation = 'MULTIPLY'
    nt.links.new(cn_w.outputs["Value"], em_turb.inputs[0])
    nt.links.new(turb_gain.outputs["Result"], em_turb.inputs[1])

    em_drv = nt.nodes.new("ShaderNodeMath")
    em_drv.name = "PlasmaEmissionDriver"
    em_drv.operation = 'MULTIPLY'
    em_drv.inputs[1].default_value = 0.0
    nt.links.new(em_turb.outputs["Value"], em_drv.inputs[0])
    nt.links.new(em_drv.outputs["Value"], vol.inputs["Emission Strength"])

    vol.inputs["Color"].default_value = (1.0, 0.48, 0.25, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.74
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat


def create_cfd_raptor_plume_material(vol_dir: str, is_vacuum: bool):
    """3D Rust CFD 6-Raptor Methalox Exhaust Plume Volume Material.
    Reads vol_plume_vac.hdr (Ch 1) or vol_plume_atm.hdr (Ch 4-5):
      R -> exhaust gas density
      G -> cyan-violet Methalox plasma core
      B -> incandescent Pack Mach Shock Diamond compression peaks."""
    mat_name = "CFD_RaptorPlume_Vac_V4" if is_vacuum else "CFD_RaptorPlume_Atm_V4"
    hdr_file = "vol_plume_vac.hdr" if is_vacuum else "vol_plume_atm.hdr"

    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    img = _load_hdr_volume_image(vol_dir, hdr_file)
    rho_out, cyan_out, diam_out = _add_trilinear_atlas_sampler(nt, img, tc.outputs["Generated"])

    # Density modulated by ThrustDensityDriver
    dens_drv = nt.nodes.new("ShaderNodeMath")
    dens_drv.name = "PlumeDensityDriver"
    dens_drv.operation = 'MULTIPLY'
    dens_drv.inputs[1].default_value = 0.0
    nt.links.new(rho_out, dens_drv.inputs[0])
    nt.links.new(dens_drv.outputs["Value"], vol.inputs["Density"])

    # Color blend: Methalox electric cyan-violet -> white-gold incandescent Mach Shock Diamonds
    diam_fac = nt.nodes.new("ShaderNodeClamp")
    nt.links.new(diam_out, diam_fac.inputs["Value"])
    _, plume_col = mix_rgba(
        nt, 'MIX',
        fac_out=diam_fac.outputs["Result"],
        a_val=(0.34, 0.66, 1.0, 1.0),
        b_val=(1.0, 0.94, 0.84, 1.0)
    )
    nt.links.new(plume_col, vol.inputs["Emission Color"])

    # Emission = (cyan_core + 1.85 * mach_diamonds) * PlumeStrengthDriver
    em_sum = nt.nodes.new("ShaderNodeMath")
    em_sum.operation = 'MULTIPLY_ADD'
    em_sum.inputs[1].default_value = 1.85
    nt.links.new(diam_out, em_sum.inputs[0])
    nt.links.new(cyan_out, em_sum.inputs[2])

    em_drv = nt.nodes.new("ShaderNodeMath")
    em_drv.name = "PlumeStrengthDriver"
    em_drv.operation = 'MULTIPLY'
    em_drv.inputs[1].default_value = 0.0
    nt.links.new(em_sum.outputs["Value"], em_drv.inputs[0])
    nt.links.new(em_drv.outputs["Value"], vol.inputs["Emission Strength"])

    vol.inputs["Color"].default_value = (0.45, 0.72, 1.0, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.68
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat
