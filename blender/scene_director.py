"""RED HORIZON V5 CINEMA MASTER — Master Scene Director (20 Curated IMAX Shots).
Unifies:
  - 240Hz RK4 Physics & 6,000-Particle Dual-Class Regolith (`mars_physics`)
  - 4K/8K Baked PBR Maps, 32-bit Radiance HDRI & 2K Cockpit MFD (`mars_texgen`)
  - 64^3 3D Compressible CFD Volume Grids (`mars_volume`)
  - LEO Orbital Gateway Centrifuge Station Departure (Chapter 1)
  - Interstellar-Style Pressurized Cockpit Interior Cutaways (Chapters 1, 3, 5)
  - Jezero Crater First-Footsteps EVA & Blue Sunset Finale (Chapter 5)"""
import bpy
import json
import math
import os
import sys
import argparse
from mathutils import Vector, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from config import configure_cinema_cycles
from spacecraft import build_mars_lander
from cockpit import build_interior_cockpit, set_cockpit_visibility, update_cockpit_mfd_frame
from orbital_station import build_orbital_gateway_station, animate_orbital_station
from surface_eva import build_mars_surface_eva_outpost, animate_surface_eva
from mars_weather import build_martian_weather_system, animate_martian_weather
from aurora_curtains import build_earth_aurora_curtains, animate_earth_aurora
from mars_habitat import build_mars_base_habitat_and_rover, animate_mars_habitat
from environments import (
    build_interstellar_starfield,
    build_earth_leo_backdrop,
    build_mars_orbital_globe,
    build_jezero_surface_and_mie_atmosphere,
)
from regolith_particles import create_regolith_dust_system, update_regolith_cloud_for_frame

def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--sim", required=True)
    p.add_argument("--texdir", required=True)
    p.add_argument("--voldir", required=True)
    p.add_argument("--chapter", type=int, required=True)
    p.add_argument("--start", type=int, required=True)
    p.add_argument("--end", type=int, required=True)
    p.add_argument("--outdir", required=True)
    p.add_argument("--samples", type=int, default=44)
    p.add_argument("--res-x", type=int, default=1920)
    p.add_argument("--res-y", type=int, default=1080)
    p.add_argument("--config", default=None, help="Optional mission_config.json")
    return p.parse_args(argv)

def setup_sun_and_imax_camera(scene, chapter: int):
    sun_data = bpy.data.lights.new("SolarDisc", type='SUN')
    sun_data.energy = 11.8 if chapter == 1 else (7.8 if chapter == 2 else 6.4)
    sun_data.angle = math.radians(0.53 if chapter == 1 else 0.35)
    sun = bpy.data.objects.new("SolarDisc", sun_data)
    scene.collection.objects.link(sun)

    engine_light_data = bpy.data.lights.new("EnginePlumeLight", type='POINT')
    engine_light_data.color = (0.58, 0.80, 1.0)
    engine_light_data.shadow_soft_size = 3.2
    engine_light_data.energy = 0.0
    engine_light = bpy.data.objects.new("EnginePlumeLight", engine_light_data)
    scene.collection.objects.link(engine_light)

    cam_data = bpy.data.cameras.new("IMAX_65mm_Camera")
    cam_data.sensor_width = 52.0
    cam_data.clip_start = 0.1
    cam_data.clip_end = 120000.0
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = 4.0
    cam = bpy.data.objects.new("IMAX_65mm_Camera", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return sun, engine_light, cam

def is_interior_cutaway_frame(chapter: int, lf: int) -> bool:
    if chapter == 1 and 1650 <= lf <= 2250:
        return True
    if chapter == 3 and 1750 <= lf <= 2350:
        return True
    if chapter == 5 and 1601 <= lf <= 2199:
        return True
    return False

def direct_camera_for_frame(cam, craft, cockpit, eva, st: dict, interior_active: bool, shake_mult: float = 1.0, lens_scale: float = 1.0):
    ch = st["chapter"]
    lf = st["local_frame"]
    shot = st["shot_id"]
    u_shot = ((lf - 1) % 1200) / 1199.0
    ship_pos = Vector(st["ship_pos"])

    shake = st["cam_shake_amp"] * shake_mult
    jx = math.sin(lf * 2.91) * shake + math.cos(lf * 7.13) * shake * 0.35
    jz = math.cos(lf * 4.37) * shake + math.sin(lf * 9.07) * shake * 0.35

    # --- INTERIOR FLIGHT DECK CUTAWAY SHOTS ---
    if interior_active:
        bpy.context.view_layer.update()
        mat_w = cockpit["root"].matrix_world
        if ch == 1:
            u_in = (lf - 1650) / 600.0
            local_pos = Vector((-0.18 + 0.36 * u_in + jx * 0.6, 0.32, 1.52 + jz * 0.6))
            local_tgt = Vector((0.0, 3.2, 1.25))
            cam.data.lens = 28.0
        elif ch == 3:
            u_in = (lf - 1750) / 600.0
            local_pos = Vector((-1.42 + 0.25 * u_in + jx * 1.4, 1.65, 1.48 + jz * 1.4))
            local_tgt = Vector((-0.35, 1.28, 1.38))
            cam.data.lens = 42.0
        else:
            u_in = (lf - 1601) / 598.0
            local_pos = Vector((0.0, 0.35 + 0.55 * u_in, 1.55))
            local_tgt = Vector((0.0, 5.5, 1.42))
            cam.data.lens = 26.0

        cam.location = mat_w @ local_pos
        world_tgt = mat_w @ local_tgt
        direction = world_tgt - cam.location
        cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        cam.data.dof.focus_distance = max(0.6, direction.length)
        cam.data.dof.aperture_fstop = 2.8
        return

    # --- EXTERIOR & EVA CINEMA SHOTS ---
    bpy.context.view_layer.update()
    ship_mat = craft["root"].matrix_world
    ship_mid = ship_mat @ Vector((0.0, 0.0, 23.0))
    cam.data.dof.aperture_fstop = 4.0
    target = ship_mid

    if ch == 1:
        if shot == 1:
            # Shot 1: Wide orbital reveal capturing BOTH ARES-IX and the rotating Orbital Gateway Station over Earth!
            cam.data.lens = 28.0
            pos = ship_pos + Vector((28.0 - 8.0 * u_shot, -48.0 + 10.0 * u_shot, 18.0 + 6.0 * u_shot))
            target = ship_pos + Vector((-8.0, -4.0, 22.0))
        elif shot == 2:
            cam.data.lens = 24.0
            pos = ship_mat @ Vector((10.2 + jx * 2.4, -13.5, -2.0 + jz * 2.4))
            target = ship_mat @ Vector((0.0, 0.0, 4.0))
        else:
            cam.data.lens = 50.0
            pos = ship_pos + Vector((34.0 + 18.0 * u_shot, -55.0 - 25.0 * u_shot, 24.0))
    elif ch == 2:
        if shot == 1:
            cam.data.lens = 18.0
            ang = u_shot * 0.55
            pos = Vector((78.0 * math.cos(ang), -78.0 * math.sin(ang) - 20.0, 26.0))
        elif shot == 2:
            cam.data.lens = 85.0
            pos = Vector((10.5, -16.8, 15.0 + 22.0 * u_shot))
            target = Vector((0.0, -2.5, 17.0 + 19.0 * u_shot))
        else:
            cam.data.lens = 65.0
            pos = Vector((-16.0 + 10.0 * u_shot, -44.0, 36.0 - 6.0 * u_shot))
            target = Vector((45.0, 220.0, 12.0))
    elif ch == 3:
        # With pitch = -1.22 rad, ship nose points +Y/+Z and TPS belly/plasma faces DOWN (-Z/+Y)!
        if shot == 1:
            cam.data.lens = 35.0
            pos = ship_mid + Vector((28.0 + jx * 2.0, -26.0, 16.0 + jz * 2.0))
        elif shot == 2:
            cam.data.lens = 28.0
            pos = ship_mat @ Vector((12.5 + jx * 4.0, 7.5 + jz * 2.0, 34.0 + jz * 4.0))
            target = ship_mat @ Vector((0.0, 3.5, 21.0))
        else:
            cam.data.lens = 75.0
            pos = ship_mid + Vector((-44.0 + jx * 2.5, -42.0, -14.0 + jz * 2.5))
    elif ch == 4:
        if shot == 1:
            cam.data.lens = 50.0
            pos = ship_mid + Vector((42.0 + jx, -54.0, 14.0 + jz))
        elif shot == 2:
            cam.data.lens = 65.0
            pos = ship_mid + Vector((36.0 * math.cos(u_shot * 0.7) + jx * 2.0, -64.0, -14.0 + 22.0 * u_shot + jz * 2.0))
        else:
            cam.data.lens = 85.0
            pos = Vector((62.0, -88.0, 14.0))
            target = ship_mid
    else:
        if lf < 1200:
            # Final powered hover-slam descent & leg deployment
            cam.data.lens = 35.0
            pos = Vector((44.0 - 8.0 * u_shot + jx, -66.0 + 10.0 * u_shot, 7.0 + jz))
            target = ship_pos + Vector((0.0, 0.0, 15.0))
        elif lf <= 1600:
            # Touchdown impact & 6,000-particle dual-class ballistic ejecta sweeping past lens
            u_td = (lf - 1200) / 400.0
            cam.data.lens = 24.0
            pos = Vector((34.0 + 5.0 * u_td + jx * 2.5, -52.0 - 6.0 * u_td, 3.0 + 1.5 * u_td + jz * 2.5))
            target = Vector((0.0, 0.0, 14.0))
        elif lf < 2680:
            # HERO EVA SHOT 19: Low-angle tracking alongside Commander's first footsteps in Jezero dust
            u_eva = (lf - 2200) / 480.0
            cmd_loc = eva["commander"]["root"].location
            cam.data.lens = 45.0
            cam.data.dof.aperture_fstop = 2.8
            pos = Vector((cmd_loc.x + 5.4 - 1.2 * u_eva, cmd_loc.y - 5.2, 1.15 + 0.65 * u_eva))
            target = Vector((cmd_loc.x - 1.8, cmd_loc.y + 3.2, 1.55 + 2.8 * u_eva))
        elif lf < 3050:
            # HERO OUTPOST SHOT 20: Sweeping crane reveal of the warm-lit Geodesic Mars Habitat Dome,
            # 6-wheel Pressurized Rover headlights & towering ARES-IX under twilight cirrus!
            u_hab = (lf - 2680) / 370.0
            cam.data.lens = 32.0
            pos = Vector((-2.5 - 6.0 * u_hab, -38.0 + 4.0 * u_hab, 3.2 + 5.5 * u_hab))
            target = Vector((-12.0 + 6.0 * u_hab, -14.0, 3.8 + 3.2 * u_hab))
        else:
            # FINALE SHOT 20: Iconic Interstellar wide silhouette — Two EVA astronauts & towering ARES-IX
            # gazing across boulder-strewn Jezero Crater directly into the Martian Blue Sunset!
            u_fin = (lf - 3050) / 550.0
            cam.data.lens = 35.0
            pos = Vector((23.5 + 8.0 * u_fin, -29.0 - 7.0 * u_fin, 2.2 + 2.2 * u_fin))
            sun_horizon = Vector((-145.0 * u_fin, 240.0 * u_fin, 14.0 - 4.0 * u_fin))
            target = Vector((7.5, -8.5, 6.5)).lerp(sun_horizon, u_fin * 0.72)

    cam.location = pos
    direction = target - cam.location
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens *= lens_scale
    cam.data.dof.focus_distance = max(1.8, direction.length)

def apply_frame_state(st, craft, cockpit, station, aurora, eva, habitat, weather, sun, engine_light, cam, tex_dir, cine_cfg, mars_globe=None):
    lf = st["local_frame"]
    ch = st["chapter"]
    interior_active = is_interior_cutaway_frame(ch, lf)
    set_cockpit_visibility(cockpit, craft, interior_active)

    ship_pos = Vector(st["ship_pos"])
    craft["root"].location = ship_pos
    craft["root"].rotation_euler = Euler(st["ship_rot_rad"], 'XYZ')

    craft["hull_mat"].node_tree.nodes["CryoFrostDriver"].inputs[1].default_value = st["frost_factor"]

    # Symmetric Z-axis hinge actuation (Left=-angle, Right=+angle) — sweeps cleanly in XY plane without hull clipping!
    for idx, fl in enumerate(craft["flaps"]["fwd"]):
        sgn = -1.0 if idx == 0 else 1.0
        fl.rotation_euler = Euler((0.0, 0.0, sgn * st["flap_fwd_rad"]), 'XYZ')
    for idx, fl in enumerate(craft["flaps"]["aft"]):
        sgn = -1.0 if idx == 0 else 1.0
        fl.rotation_euler = Euler((0.0, 0.0, sgn * st["flap_aft_rad"]), 'XYZ')

    # Negative local-Y pivot rotation splays all 6 landing legs radially OUTWARD away from Raptor bells!
    leg_ang = -st["leg_deploy"] * 0.55
    for pivot in craft["legs"]:
        pivot.rotation_euler.y = leg_ang

    rcs_val = st["rcs_pulse"]
    rcs_vol = craft["rcs_mat"].node_tree.nodes["RCSVolumeDriver"]
    rcs_vol.inputs["Density"].default_value = rcs_val * 0.35
    rcs_vol.inputs["Emission Strength"].default_value = rcs_val * 2.2
    for rp in craft["rcs_plumes"]:
        rp.hide_render = (rcs_val <= 0.02)

    tps_nodes = craft["tps_mat"].node_tree.nodes
    tps_nodes["TPSStagKelvin"].inputs["Temperature"].default_value = st["stagnation_temp_k"]
    tps_nodes["TPSWakeKelvin"].inputs["Temperature"].default_value = st["wake_temp_k"]
    tps_nodes["TPSEmissionDriver"].inputs[1].default_value = st["plasma_intensity"] * 14.0

    p_nodes = craft["plasma_mat"].node_tree.nodes
    p_nodes["PlasmaStagKelvin"].inputs[1].default_value = st["stagnation_temp_k"]
    p_nodes["PlasmaDensityDriver"].inputs[1].default_value = st["plasma_intensity"] * 0.52
    p_nodes["PlasmaEmissionDriver"].inputs[1].default_value = st["plasma_intensity"] * 38.0
    p_nodes["PlasmaFlowScroll"].inputs["Location"].default_value = (0.0, 0.0, lf * 0.24)
    craft["plasma"].hide_render = (st["plasma_intensity"] <= 0.005)

    plume_nodes = craft["plume_mat"].node_tree.nodes
    plume_nodes["PlumeDensityDriver"].inputs[1].default_value = st["thrust_norm"] * 0.28
    plume_nodes["PlumeStrengthDriver"].inputs[1].default_value = st["thrust_norm"] * 56.0
    craft["plume"].hide_render = (st["thrust_norm"] <= 0.005)

    if station is not None:
        animate_orbital_station(station, lf)
    if aurora is not None:
        animate_earth_aurora(aurora, lf)
    if eva is not None:
        animate_surface_eva(eva, lf)
    if habitat is not None:
        animate_mars_habitat(habitat, lf)
    if weather is not None:
        animate_martian_weather(weather, lf)

    if interior_active:
        update_cockpit_mfd_frame(cockpit, tex_dir, ch, lf)
        t_s = lf / 60.0
        for idx, member in enumerate(cockpit["crew"]):
            yaw = math.sin(t_s * 0.55 + idx * 1.4) * 0.14
            pitch = -st["g_load"] * 0.035 + math.cos(t_s * 0.8 + idx) * 0.04
            member["head"].rotation_euler = Euler((pitch, 0.0, yaw), 'XYZ')

        if ch == 3:
            cockpit["cabin_light"].data.color = (1.0, 0.24, 0.12)
            cockpit["cabin_light"].data.energy = 26.0
            flicker = 0.78 + 0.22 * math.sin(lf * 0.85) * math.cos(lf * 1.9)
            cockpit["window_light"].data.color = (1.0, 0.44, 0.20)
            cockpit["window_light"].data.energy = st["plasma_intensity"] * 340.0 * flicker
        else:
            cockpit["cabin_light"].data.color = (0.65, 0.88, 1.0)
            cockpit["cabin_light"].data.energy = 36.0
            cockpit["window_light"].data.energy = 0.0

    bpy.context.view_layer.update()
    ship_mat = craft["root"].matrix_world
    if st["thrust_norm"] > 0.02 and not interior_active:
        engine_light.location = ship_mat @ Vector((0.0, 0.0, -9.0))
        engine_light.data.color = (0.55, 0.78, 1.0)
        engine_light.data.energy = st["thrust_norm"] * 4.5e5
    elif st["plasma_intensity"] > 0.02 and not interior_active:
        engine_light.location = ship_mat @ Vector((0.0, 9.0, 23.0))
        engine_light.data.color = (1.0, 0.56, 0.28)
        engine_light.data.energy = st["plasma_intensity"] * 3.8e5
    else:
        engine_light.data.energy = 0.0

    if mars_globe is not None and ch == 2:
        sc = st["mars_angular_scale"]
        mars_globe.scale = (sc, sc, sc)

    sun_pitch = math.radians(90.0 - st["sun_elevation_deg"])
    # Ch 5 sun_az = +30 deg puts the setting Martian Blue Sun at (-0.50, +0.866, +0.02) dead-center in Finale Shot 20!
    sun_az = math.radians(30.0 if ch == 5 else 42.0)
    sun.rotation_euler = Euler((sun_pitch, 0.0, sun_az), 'XYZ')

    direct_camera_for_frame(cam, craft, cockpit, eva, st, interior_active, cine_cfg["cam_shake_multiplier"], cine_cfg["lens_scale"])

def main():
    args = parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    with open(args.sim, "r", encoding="utf-8") as fp:
        sim = json.load(fp)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    cine_cfg = {"agx_exposure": -0.22, "cam_shake_multiplier": 1.0, "lens_scale": 1.0, "enable_dust_devils": True}
    if args.config and os.path.exists(args.config):
        with open(args.config, "r", encoding="utf-8") as cfp:
            cine_cfg.update(json.load(cfp).get("cinematography", {}))
    configure_cinema_cycles(scene, args.samples, args.res_x, args.res_y, fps=60, exposure=cine_cfg["agx_exposure"])
    build_interstellar_starfield(scene, args.texdir)

    craft = build_mars_lander(scene, args.texdir, args.voldir, args.chapter)
    cockpit = build_interior_cockpit(scene, craft["root"], args.texdir)
    sun, engine_light, cam = setup_sun_and_imax_camera(scene, args.chapter)

    mars_globe = None
    regolith_cloud = None
    station = None
    aurora = None
    eva = None
    habitat = None
    weather = None
    dust_map = {}

    if args.chapter == 1:
        build_earth_leo_backdrop(scene, args.texdir)
        station = build_orbital_gateway_station(scene, args.texdir)
        aurora = build_earth_aurora_curtains(scene, args.voldir)
    elif args.chapter in (2, 3):
        mars_globe = build_mars_orbital_globe(scene, args.chapter, args.texdir)
    else:
        build_jezero_surface_and_mie_atmosphere(scene, args.texdir)
        weather = build_martian_weather_system(scene, args.voldir, enable_dust_devils=bool(cine_cfg.get('enable_dust_devils', True)))
        if args.chapter == 5:
            regolith_cloud = create_regolith_dust_system(scene)
            dust_map = {item["local_frame"]: item["particles"] for item in sim.get("regolith_cloud", [])}
            eva = build_mars_surface_eva_outpost(scene, args.texdir)
            habitat = build_mars_base_habitat_and_rover(scene, args.texdir)

    frame_map = {f["local_frame"]: f for f in sim["frames"]}

    for lf in range(args.start, args.end + 1):
        out_file = os.path.join(args.outdir, f"frame_{lf:04d}.png")
        if os.path.exists(out_file) and os.path.getsize(out_file) > 1024:
            continue

        st = frame_map[lf]
        scene.frame_set(lf)
        apply_frame_state(st, craft, cockpit, station, aurora, eva, habitat, weather, sun, engine_light, cam, args.texdir, cine_cfg, mars_globe=mars_globe)

        if regolith_cloud is not None:
            update_regolith_cloud_for_frame(regolith_cloud, dust_map, lf)

        scene.render.filepath = out_file
        bpy.ops.render.render(write_still=True)

    print(f"[BLENDER_WORKER V10 GOLD MASTER] Chapter {args.chapter} finished frames {args.start}..{args.end}")

if __name__ == "__main__":
    main()
