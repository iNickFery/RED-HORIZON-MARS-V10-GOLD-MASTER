"""RED HORIZON V9 OMNIBUS — Chapter 1 Earth Geomagnetic Aurora Borealis Volumetric Curtains.
Samples Rust-baked 64^3 32-bit float `vol_aurora.hdr` via Trilinear Atlas Sampler inside
Cycles Volume Emission to render atomic oxygen [OI] 557.7nm emerald-green, [OI] 630.0nm
upper crimson, and N2+ 427.8nm violet auroral ribbons shimmering above Earth's night limb."""
import bpy
import math
from mathutils import Vector, Euler

from volumes import _load_hdr_volume_image, _add_trilinear_atlas_sampler

def _create_aurora_volume_material(vol_dir: str):
    mat = bpy.data.materials.new("EarthMagnetosphericAurora_V9")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Gentle horizontal geomagnetic wave drift in generated coordinates
    drift = nt.nodes.new("ShaderNodeMapping")
    drift.name = "AuroraWaveDrift"
    nt.links.new(tc.outputs["Generated"], drift.inputs["Vector"])

    img = _load_hdr_volume_image(vol_dir, "vol_aurora.hdr")
    red_oi, green_oi, violet_n2 = _add_trilinear_atlas_sampler(nt, img, drift.outputs["Vector"])

    # Physical spectral recombination:
    #   R = 1.0 * [OI 630nm] + 0.14 * [OI 557.7nm] + 0.58 * [N2+ 427.8nm]
    #   G = 0.08 * [OI 630nm] + 1.00 * [OI 557.7nm] + 0.12 * [N2+ 427.8nm]
    #   B = 0.12 * [OI 630nm] + 0.42 * [OI 557.7nm] + 1.00 * [N2+ 427.8nm]
    r_1 = nt.nodes.new("ShaderNodeMath")
    r_1.operation = 'MULTIPLY_ADD'
    r_1.inputs[1].default_value = 0.58
    nt.links.new(violet_n2, r_1.inputs[0])
    nt.links.new(red_oi, r_1.inputs[2])

    g_1 = nt.nodes.new("ShaderNodeMath")
    g_1.operation = 'MULTIPLY_ADD'
    g_1.inputs[1].default_value = 0.12
    nt.links.new(violet_n2, g_1.inputs[0])
    nt.links.new(green_oi, g_1.inputs[2])

    b_1 = nt.nodes.new("ShaderNodeMath")
    b_1.operation = 'MULTIPLY_ADD'
    b_1.inputs[1].default_value = 0.42
    nt.links.new(green_oi, b_1.inputs[0])
    nt.links.new(violet_n2, b_1.inputs[2])

    comb_col = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(r_1.outputs["Value"], comb_col.inputs["Red"])
    nt.links.new(g_1.outputs["Value"], comb_col.inputs["Green"])
    nt.links.new(b_1.outputs["Value"], comb_col.inputs["Blue"])

    # Total radiant emission strength = (R + G + B) * AuroraIntensityDriver
    sum_rg = nt.nodes.new("ShaderNodeMath")
    sum_rg.operation = 'ADD'
    nt.links.new(red_oi, sum_rg.inputs[0])
    nt.links.new(green_oi, sum_rg.inputs[1])

    sum_rgb = nt.nodes.new("ShaderNodeMath")
    sum_rgb.operation = 'ADD'
    nt.links.new(sum_rg.outputs["Value"], sum_rgb.inputs[0])
    nt.links.new(violet_n2, sum_rgb.inputs[1])

    em_drv = nt.nodes.new("ShaderNodeMath")
    em_drv.name = "AuroraIntensityDriver"
    em_drv.operation = 'MULTIPLY'
    em_drv.inputs[1].default_value = 0.085
    nt.links.new(sum_rgb.outputs["Value"], em_drv.inputs[0])

    # Pure luminous upper-thermospheric plasma (zero opaque scattering occlusion of stars!)
    vol.inputs["Density"].default_value = 0.0
    nt.links.new(comb_col.outputs["Color"], vol.inputs["Emission Color"])
    nt.links.new(em_drv.outputs["Value"], vol.inputs["Emission Strength"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat

def build_earth_aurora_curtains(scene, vol_dir: str):
    """Places curved geomagnetic auroral volume ovals hovering ~110-260km above Earth's night-side limb."""
    col = bpy.data.collections.new("EarthAuroraBorealisV9")
    scene.collection.children.link(col)

    mat = _create_aurora_volume_material(vol_dir)

    # Positioned along the upper-horizon night-side auroral arc relative to Earth at (0, 620, -1875), r=1800
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-210.0, 680.0, -58.0))
    curtain = bpy.context.active_object
    for c in list(curtain.users_collection):
        c.objects.unlink(curtain)
    col.objects.link(curtain)
    curtain.name = "AuroraBorealisCurtain_Primary"
    curtain.scale = (680.0, 220.0, 52.0)
    curtain.rotation_euler = Euler((math.radians(-16.0), math.radians(-8.0), math.radians(18.0)), 'XYZ')
    curtain.data.materials.append(mat)

    return {"collection": col, "curtain": curtain, "mat": mat}

def animate_earth_aurora(aurora: dict, local_frame: int):
    """Subtle geomagnetic substorm shimmer and slow Kelvin-Helmholtz curtain drift."""
    t = local_frame / 60.0
    drift = aurora["mat"].node_tree.nodes.get("AuroraWaveDrift")
    if drift is not None:
        drift.inputs["Location"].default_value = (math.sin(t * 0.14) * 0.045, math.cos(t * 0.11) * 0.03, 0.0)
    drv = aurora["mat"].node_tree.nodes.get("AuroraIntensityDriver")
    if drv is not None:
        pulse = 0.075 + 0.028 * (0.5 + 0.5 * math.sin(t * 0.42))
        drv.inputs[1].default_value = pulse
