"""RED HORIZON V8 MASTERPIECE — Dynamic Martian Weather & Atmospheric Optics (Chapters 4 & 5).
Builds:
  1. Two 3D Rankine-Burgers Volumetric Dust Devils (`vol_dust_devil.hdr` sampled via Trilinear
     3D Atlas Sampler) drifting across Jezero Crater floor & western delta mesas
  2. High-altitude Martian Water-Ice Twilight Cirrus Clouds (Z = 640m) casting soft moving
     shadows over Jezero boulders & terraced ridges
  3. Low-altitude Aeolian Saltation Dust Veil skimming across the basalt boulder field."""
import bpy
import math
from mathutils import Vector, Euler

from shaders import mix_rgba
from volumes import _load_hdr_volume_image, _add_trilinear_atlas_sampler

def _create_cfd_dust_devil_material(vol_dir: str):
    mat = bpy.data.materials.new("CFD_MartianDustDevil_V8")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    img = _load_hdr_volume_image(vol_dir, "vol_dust_devil.hdr")
    rho_out, ochre_out, _updraft = _add_trilinear_atlas_sampler(nt, img, tc.outputs["Generated"])

    # Upward helical micro-turbulence scroll inside Cycles raymarch
    scroll = nt.nodes.new("ShaderNodeMapping")
    scroll.name = "DustDevilScroll"
    scroll.inputs["Scale"].default_value = (2.4, 2.4, 1.2)
    nt.links.new(tc.outputs["Object"], scroll.inputs["Vector"])

    turb = nt.nodes.new("ShaderNodeTexNoise")
    turb.inputs["Scale"].default_value = 3.5
    turb.inputs["Detail"].default_value = 6.0
    nt.links.new(scroll.outputs["Vector"], turb.inputs["Vector"])

    turb_gain = nt.nodes.new("ShaderNodeMapRange")
    turb_gain.inputs["To Min"].default_value = 0.55
    turb_gain.inputs["To Max"].default_value = 1.45
    nt.links.new(turb.outputs["Fac"], turb_gain.inputs["Value"])

    # Blend dark basaltic base dust with bright fine ochre upper column
    _, dust_col = mix_rgba(
        nt, 'MIX',
        fac_out=ochre_out,
        a_val=(0.24, 0.095, 0.048, 1.0),
        b_val=(0.66, 0.32, 0.16, 1.0)
    )
    nt.links.new(dust_col, vol.inputs["Color"])

    dens_mul = nt.nodes.new("ShaderNodeMath")
    dens_mul.operation = 'MULTIPLY'
    nt.links.new(rho_out, dens_mul.inputs[0])
    nt.links.new(turb_gain.outputs["Result"], dens_mul.inputs[1])

    dens_scale = nt.nodes.new("ShaderNodeMath")
    dens_scale.operation = 'MULTIPLY'
    dens_scale.inputs[1].default_value = 0.16
    nt.links.new(dens_mul.outputs["Value"], dens_scale.inputs[0])
    nt.links.new(dens_scale.outputs["Value"], vol.inputs["Density"])

    vol.inputs["Anisotropy"].default_value = 0.62
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat

def _create_mars_cirrus_cloud_material():
    """High-altitude Martian noctilucent water-ice cirrus clouds (Perseverance twilight style)
    that cast subtle moving cloud shadows across Jezero Crater."""
    mat = bpy.data.materials.new("MarsWaterIceCirrus_V8")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.78, 0.84, 0.94, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.92
    # Faint twilight forward-scattered icy sheen
    bsdf.inputs["Emission Color"].default_value = (0.58, 0.72, 0.92, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 0.14

    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    drift = nt.nodes.new("ShaderNodeMapping")
    drift.name = "CirrusWindDrift"
    drift.inputs["Scale"].default_value = (1.6, 4.8, 1.0) # Streaky high-altitude Martian jetstream bands
    nt.links.new(tc.outputs["Generated"], drift.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4.2
    noise.inputs["Detail"].default_value = 10.0
    noise.inputs["Roughness"].default_value = 0.68
    noise.inputs["Distortion"].default_value = 1.6
    nt.links.new(drift.outputs["Vector"], noise.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.56
    ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp.color_ramp.elements[1].position = 0.84
    ramp.color_ramp.elements[1].color = (0.42, 0.42, 0.42, 1.0) # Wispy translucent cirrus
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])

    nt.links.new(ramp.outputs["Color"], mix_sh.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(bsdf.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
    return mat

def _create_saltation_veil_material():
    """Low-lying wind-blown Martian regolith saltation mist skimming the boulder field."""
    mat = bpy.data.materials.new("MarsSaltationVeil_V8")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])

    h_fade = nt.nodes.new("ShaderNodeMapRange")
    h_fade.inputs["From Min"].default_value = 0.2
    h_fade.inputs["From Max"].default_value = 4.8
    h_fade.inputs["To Min"].default_value = 0.012
    h_fade.inputs["To Max"].default_value = 0.0
    nt.links.new(sep.outputs["Z"], h_fade.inputs["Value"])

    drift = nt.nodes.new("ShaderNodeMapping")
    drift.name = "SaltationWindScroll"
    nt.links.new(geom.outputs["Position"], drift.inputs["Vector"])

    wisp = nt.nodes.new("ShaderNodeTexNoise")
    wisp.inputs["Scale"].default_value = 0.045
    wisp.inputs["Detail"].default_value = 6.0
    nt.links.new(drift.outputs["Vector"], wisp.inputs["Vector"])

    dens = nt.nodes.new("ShaderNodeMath")
    dens.operation = 'MULTIPLY'
    nt.links.new(h_fade.outputs["Result"], dens.inputs[0])
    nt.links.new(wisp.outputs["Fac"], dens.inputs[1])

    vol.inputs["Color"].default_value = (0.58, 0.27, 0.14, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.72
    nt.links.new(dens.outputs["Value"], vol.inputs["Density"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat

def build_martian_weather_system(scene, vol_dir: str, enable_dust_devils: bool = True):
    """Builds Jezero Crater dynamic weather: 2 volumetric Dust Devils + Cirrus Shadow Deck + Saltation Veil."""
    col = bpy.data.collections.new("MartianWeatherV8")
    scene.collection.children.link(col)

    def _put(obj, mat):
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        col.objects.link(obj)
        obj.data.materials.append(mat)
        return obj

    # 1. Two Drifting 3D CFD Dust Devils across the distant Jezero landscape
    dd_mat = _create_cfd_dust_devil_material(vol_dir)
    devils = []
    if enable_dust_devils:
        specs = [
            ("JezeroDustDevil_Hero", (-95.0, 145.0, 62.0), (48.0, 48.0, 124.0)),
            ("JezeroDustDevil_Distant", (165.0, 240.0, 82.0), (64.0, 64.0, 165.0)),
        ]
        for name, loc, sc in specs:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
            d = _put(bpy.context.active_object, dd_mat)
            d.name = name
            d.scale = sc
            devils.append(d)

    # 2. High-Altitude Martian Water-Ice Cirrus Shadow Canopy (Z = 640m)
    cirrus_mat = _create_mars_cirrus_cloud_material()
    bpy.ops.mesh.primitive_plane_add(size=2400.0, location=(0.0, 160.0, 640.0))
    cirrus = _put(bpy.context.active_object, cirrus_mat)
    cirrus.name = "MarsTwilightCirrusCanopy"

    # 3. Low-Lying Ground Saltation Dust Mist around EVA Boulders
    salt_mat = _create_saltation_veil_material()
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(10.0, -10.0, 2.5))
    salt = _put(bpy.context.active_object, salt_mat)
    salt.name = "MarsGroundSaltationVeil"
    salt.scale = (260.0, 260.0, 5.2)

    return {
        "collection": col,
        "devils": devils,
        "dd_mat": dd_mat,
        "cirrus_mat": cirrus_mat,
        "salt_mat": salt_mat,
    }

def animate_martian_weather(weather: dict, local_frame: int):
    """Animates swirling Dust Devils drifting across Jezero Crater + Cirrus shadow drift."""
    t = local_frame / 60.0

    # Spin and drift the 3D volumetric Dust Devils along prevailing Martian afternoon wind
    if len(weather["devils"]) >= 1:
        d0 = weather["devils"][0]
        d0.location = Vector((-108.0 + t * 1.45, 138.0 + math.sin(t * 0.08) * 14.0, 62.0))
        d0.rotation_euler = Euler((0.0, 0.0, t * 1.15), 'XYZ')
    if len(weather["devils"]) >= 2:
        d1 = weather["devils"][1]
        d1.location = Vector((150.0 + t * 1.1, 232.0 + math.cos(t * 0.06) * 16.0, 82.0))
        d1.rotation_euler = Euler((0.0, 0.0, -t * 0.85), 'XYZ')

    # Upward helical dust advection inside CFD dust devil shader
    dd_scroll = weather["dd_mat"].node_tree.nodes.get("DustDevilScroll")
    if dd_scroll is not None:
        dd_scroll.inputs["Location"].default_value = (0.0, 0.0, -t * 0.65)

    # Drift high-altitude cirrus cloud shadow canopy slowly across crater rim
    c_drift = weather["cirrus_mat"].node_tree.nodes.get("CirrusWindDrift")
    if c_drift is not None:
        c_drift.inputs["Location"].default_value = (t * 0.0085, t * 0.003, 0.0)

    # Low ground saltation mist skimming past astronauts' boots
    s_scroll = weather["salt_mat"].node_tree.nodes.get("SaltationWindScroll")
    if s_scroll is not None:
        s_scroll.inputs["Location"].default_value = (t * 2.4, t * 0.9, 0.0)
