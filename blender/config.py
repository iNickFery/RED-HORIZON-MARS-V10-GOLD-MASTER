import bpy

def configure_cinema_cycles(scene, samples: int, res_x: int, res_y: int, fps: int = 60, exposure: float = -0.22):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    fast_mode = samples <= 28
    scene.cycles.adaptive_threshold = 0.032 if fast_mode else 0.022
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.max_bounces = 6 if fast_mode else 8
    scene.cycles.diffuse_bounces = 2 if fast_mode else 3
    scene.cycles.glossy_bounces = 3 if fast_mode else 4
    scene.cycles.transmission_bounces = 4
    scene.cycles.volume_bounces = 1 if fast_mode else 2
    scene.cycles.volume_step_rate = 1.65 if fast_mode else 1.25
    scene.cycles.sample_clamp_indirect = 9.0

    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.5

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_depth = '16'
    scene.render.image_settings.compression = 15

    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Punchy'
    except Exception:
        scene.view_settings.view_transform = 'Filmic'
    scene.view_settings.exposure = exposure

    # Optical IMAX Compositor: Fog Glow + Anamorphic Flares + Kodak Color Grade + Lens Dispersion
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")

    glare_glow = nt.nodes.new("CompositorNodeGlare")
    glare_glow.glare_type = 'FOG_GLOW'
    glare_glow.quality = 'HIGH'
    glare_glow.threshold = 1.25
    glare_glow.size = 7
    glare_glow.mix = -0.10

    glare_streaks = nt.nodes.new("CompositorNodeGlare")
    glare_streaks.glare_type = 'STREAKS'
    glare_streaks.streaks = 2
    glare_streaks.angle_offset = 0.0
    glare_streaks.threshold = 2.8
    glare_streaks.fade = 0.93
    glare_streaks.mix = -0.40

    cb = nt.nodes.new("CompositorNodeColorBalance")
    cb.correction_method = 'LIFT_GAMMA_GAIN'
    cb.lift = (0.985, 0.992, 1.01)
    cb.gamma = (1.0, 1.0, 1.0)
    cb.gain = (1.02, 1.005, 0.985)

    lens = nt.nodes.new("CompositorNodeLensdist")
    if hasattr(lens, "use_fit"):
        lens.use_fit = True
    for k in ("Distortion", "Distort"):
        if k in lens.inputs:
            lens.inputs[k].default_value = -0.005
            break
    if "Dispersion" in lens.inputs:
        lens.inputs["Dispersion"].default_value = 0.0035

    comp = nt.nodes.new("CompositorNodeComposite")

    nt.links.new(rl.outputs["Image"], glare_glow.inputs["Image"])
    nt.links.new(glare_glow.outputs["Image"], glare_streaks.inputs["Image"])
    nt.links.new(glare_streaks.outputs["Image"], cb.inputs["Image"])
    nt.links.new(cb.outputs["Image"], lens.inputs["Image"])
    nt.links.new(lens.outputs["Image"], comp.inputs["Image"])
