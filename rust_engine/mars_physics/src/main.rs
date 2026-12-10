mod astrodynamics;
mod config;
mod edl;
mod regolith;

use astrodynamics::{
    integrate_4body_transfer, integrate_leo_tmi_j2, smoothstep, SOLAR_CONST_1AU,
};
use config::{load_physics_params, PhysicsParams};
use edl::{integrate_edl_rk4, mars_pressure, mars_sound_speed, FPS};
use rayon::prelude::*;
use regolith::{simulate_ballistic_regolith, DustFrame};
use serde::Serialize;
use std::env;
use std::f64::consts::{PI, TAU};
use std::fs::File;
use std::io::BufWriter;
use std::path::PathBuf;

const FRAMES_PER_CHAPTER: usize = 3600;
const TOTAL_CHAPTERS: usize = 5;
const TOTAL_FRAMES: usize = FRAMES_PER_CHAPTER * TOTAL_CHAPTERS;

#[derive(Serialize, Clone)]
struct FrameState {
    global_frame: usize,
    chapter: usize,
    local_frame: usize,
    time_sec: f64,
    shot_id: u8,
    altitude_m: f64,
    velocity_ms: f64,
    mach: f64,
    g_load: f64,
    ambient_pressure_pa: f64,
    dynamic_pressure_pa: f64,
    heat_flux_w_m2: f64,
    stagnation_temp_k: f64,
    wake_temp_k: f64,
    plasma_intensity: f64,
    thrust_norm: f64,
    rcs_pulse: f64,
    frost_factor: f64,
    solar_irradiance_w_m2: f64,
    heliocentric_au: f64,
    comms_delay_min: f64,
    specific_energy_mj_kg: f64,
    earth_distance_km: f64,
    ship_pos: [f64; 3],
    ship_rot_rad: [f64; 3],
    flap_fwd_rad: f64,
    flap_aft_rad: f64,
    leg_deploy: f64,
    cam_shake_amp: f64,
    sun_elevation_deg: f64,
    mars_angular_scale: f64,
}

#[derive(Serialize)]
struct OrbitalTrackPoint {
    day: f64,
    ship_xy_au: [f64; 2],
    earth_xy_au: [f64; 2],
    mars_xy_au: [f64; 2],
    comms_delay_min: f64,
    solar_irradiance_w_m2: f64,
}

#[derive(Serialize)]
struct ChapterBundle {
    engine_version: String,
    chapter: usize,
    chapter_title: String,
    fps: f64,
    frame_count: usize,
    global_start: usize,
    global_end: usize,
    frames: Vec<FrameState>,
    regolith_cloud: Vec<DustFrame>,
    orbital_track: Vec<OrbitalTrackPoint>,
}

fn build_chapter(chapter: usize, cfg: &PhysicsParams) -> ChapterBundle {
    let chapter_title = match chapter {
        1 => "CH1: ESCAPE FROM THE GRAVITY WELL (J2 LEO & TMI BURN)",
        2 => "CH2: THE HELIOCENTRIC SILENCE (4-BODY 210-DAY TRANSFER)",
        3 => "CH3: WALL OF PLASMA (MACH 28 HYPERSONIC ENTRY)",
        4 => "CH4: SUPERSONIC RETROPROPULSION & THE FLIP",
        5 => "CH5: TOUCHDOWN IN JEZERO & THE BLUE SUNSET",
        _ => panic!("Invalid chapter: must be 1..=5"),
    }
    .to_string();

    let global_start = (chapter - 1) * FRAMES_PER_CHAPTER + 1;
    let global_end = chapter * FRAMES_PER_CHAPTER;

    let leo_data = if chapter == 1 {
        Some(integrate_leo_tmi_j2(FRAMES_PER_CHAPTER, cfg.leo_altitude_km, cfg.entry_mass_kg))
    } else {
        None
    };

    let helio_data = if chapter == 2 {
        Some(integrate_4body_transfer(FRAMES_PER_CHAPTER, cfg.transfer_days))
    } else {
        None
    };

    let edl_data = if chapter >= 3 {
        Some(integrate_edl_rk4(FRAMES_PER_CHAPTER * 3, cfg))
    } else {
        None
    };

    let frames: Vec<FrameState> = (1..=FRAMES_PER_CHAPTER)
        .into_par_iter()
        .map(|lf| {
            let gf = global_start + lf - 1;
            let u = (lf - 1) as f64 / (FRAMES_PER_CHAPTER - 1) as f64;
            let time_sec = (gf - 1) as f64 / FPS;

            let shot_id = if lf <= 1200 {
                1
            } else if lf <= 2400 {
                2
            } else {
                3
            };

            match chapter {
                1 => {
                    let s = leo_data.as_ref().unwrap()[lf - 1];
                    let shake = s.thrust_norm * 0.018 * (1.0 + 0.4 * (lf as f64 * 0.25).sin().abs());
                    let rcs = if (lf > 420 && lf < 510) || (lf > 760 && lf < 830) { 1.0 } else { 0.0 };
                    let frost = 0.85 * (1.0 - 0.35 * smoothstep(840.0, 3600.0, lf as f64));

                    FrameState {
                        global_frame: gf,
                        chapter,
                        local_frame: lf,
                        time_sec,
                        shot_id,
                        altitude_m: s.alt_m,
                        velocity_ms: s.speed_ms,
                        mach: 0.0,
                        g_load: s.g_load,
                        ambient_pressure_pa: 0.0,
                        dynamic_pressure_pa: 0.0,
                        heat_flux_w_m2: 0.0,
                        stagnation_temp_k: 265.0,
                        wake_temp_k: 250.0,
                        plasma_intensity: 0.0,
                        thrust_norm: s.thrust_norm,
                        rcs_pulse: rcs,
                        frost_factor: frost,
                        solar_irradiance_w_m2: SOLAR_CONST_1AU,
                        heliocentric_au: 1.0,
                        comms_delay_min: (s.alt_m / 299_792_458.0) / 60.0,
                        specific_energy_mj_kg: s.specific_energy_mj_kg,
                        earth_distance_km: s.alt_m / 1000.0,
                        ship_pos: [0.0, s.visual_displacement_m, 0.0],
                        ship_rot_rad: [0.0, 0.0, -0.08 * u],
                        flap_fwd_rad: 0.0,
                        flap_aft_rad: 0.0,
                        leg_deploy: 0.0,
                        cam_shake_amp: shake,
                        sun_elevation_deg: 16.0 - 4.0 * u,
                        mars_angular_scale: 0.0,
                    }
                }
                2 => {
                    let s = helio_data.as_ref().unwrap()[lf - 1];
                    let mars_scale = 0.12 + 2.1 * u.powf(2.35);
                    let rcs = if (lf > 1500 && lf < 1570) || (lf > 3100 && lf < 3180) { 0.85 } else { 0.0 };

                    FrameState {
                        global_frame: gf,
                        chapter,
                        local_frame: lf,
                        time_sec,
                        shot_id,
                        altitude_m: s.dist_to_mars_m,
                        velocity_ms: s.helio_speed_ms,
                        mach: 0.0,
                        g_load: 0.0,
                        ambient_pressure_pa: 0.0,
                        dynamic_pressure_pa: 0.0,
                        heat_flux_w_m2: 0.0,
                        stagnation_temp_k: 215.0 - 35.0 * u,
                        wake_temp_k: 205.0 - 30.0 * u,
                        plasma_intensity: 0.0,
                        thrust_norm: 0.0,
                        rcs_pulse: rcs,
                        frost_factor: 0.25 * (1.0 - u),
                        solar_irradiance_w_m2: s.solar_irradiance_w_m2,
                        heliocentric_au: s.helio_r_au,
                        comms_delay_min: s.comms_delay_min,
                        specific_energy_mj_kg: s.specific_energy_mj_kg,
                        earth_distance_km: s.dist_to_earth_km,
                        ship_pos: [0.0, 0.0, 0.0],
                        ship_rot_rad: [0.12 * (u * PI).sin(), u * 0.65, 0.08 * u],
                        flap_fwd_rad: 0.0,
                        flap_aft_rad: 0.0,
                        leg_deploy: 0.0,
                        cam_shake_amp: 0.0,
                        sun_elevation_deg: 24.0 - 10.0 * u,
                        mars_angular_scale: mars_scale,
                    }
                }
                _ => {
                    let edl_idx = (chapter - 3) * FRAMES_PER_CHAPTER + (lf - 1);
                    let sample = edl_data.as_ref().unwrap()[edl_idx];
                    let a_sound = mars_sound_speed(sample.alt_m);
                    let mach = sample.vel_ms / a_sound;
                    let plasma_intensity = ((sample.stag_temp_k - 850.0) / 1450.0)
                        .clamp(0.0, 1.0)
                        .powf(1.5);
                    let p_amb = mars_pressure(sample.alt_m);

                    let (pitch, roll, flap_fwd, flap_aft, leg_deploy, vis_z, sun_el, rcs, frost) =
                        match chapter {
                            3 => {
                                let bank = 0.22 * (u * TAU * 0.75).sin();
                                let f_trim = 0.25 + 0.12 * (u * 18.0).sin();
                                let rcs_on = if lf < 300 { 0.7 } else { 0.0 };
                                (-1.22, bank, f_trim, -f_trim * 0.8, 0.0, 0.0, 26.0 - 6.0 * u, rcs_on, 0.0)
                            }
                            4 => {
                                let flip = smoothstep(1000.0, 2600.0, lf as f64);
                                let pitch_rad = -1.22 * (1.0 - flip);
                                let flap_f = 0.30 * (1.0 - flip) + 0.95 * (flip * (1.0 - flip) * 4.0);
                                let flap_a = -0.25 * (1.0 - flip) - 0.85 * (flip * (1.0 - flip) * 4.0);
                                let z_vis = 3.60 + sample.alt_m.min(1800.0);
                                let rcs_on = if lf > 950 && lf < 1450 { 1.0 } else { 0.0 };
                                let frost_re = 0.35 * smoothstep(1200.0, 3200.0, lf as f64);
                                (pitch_rad, 0.05 * (1.0 - flip), flap_f, flap_a, 0.0, z_vis, 20.0 - 8.0 * u, rcs_on, frost_re)
                            }
                            _ => {
                                let legs = smoothstep(540.0, 1080.0, lf as f64);
                                let bounce = if lf >= 1320 && lf < 1480 {
                                    let bt = (lf - 1320) as f64 / 60.0;
                                    -0.32 * (-4.2 * bt).exp() * (bt * 16.0).sin().abs()
                                } else {
                                    0.0
                                };
                                let z_vis = (3.60 + sample.alt_m + bounce).max(3.28);
                                let sun_angle = 11.0 - 10.3 * smoothstep(0.15, 0.98, u);
                                let rcs_on = if lf > 1050 && lf < 1300 { 0.6 } else { 0.0 };
                                let frost_end = 0.55 * (1.0 - 0.5 * u);
                                (0.0, 0.0, 0.0, 0.0, legs, z_vis, sun_angle, rcs_on, frost_end)
                            }
                        };

                    let shake = (sample.q_dyn_pa / 10_000.0).clamp(0.0, 1.0) * 0.065
                        + sample.thrust_norm * 0.028;

                    FrameState {
                        global_frame: gf,
                        chapter,
                        local_frame: lf,
                        time_sec,
                        shot_id,
                        altitude_m: sample.alt_m,
                        velocity_ms: sample.vel_ms,
                        mach,
                        g_load: sample.g_load,
                        ambient_pressure_pa: p_amb,
                        dynamic_pressure_pa: sample.q_dyn_pa,
                        heat_flux_w_m2: sample.q_dot_total,
                        stagnation_temp_k: sample.stag_temp_k,
                        wake_temp_k: sample.wake_temp_k,
                        plasma_intensity,
                        thrust_norm: sample.thrust_norm,
                        rcs_pulse: rcs,
                        frost_factor: frost,
                        solar_irradiance_w_m2: 589.2,
                        heliocentric_au: 1.524,
                        comms_delay_min: 12.42,
                        specific_energy_mj_kg: 0.5 * sample.vel_ms * sample.vel_ms / 1e6,
                        earth_distance_km: 223_400_000.0,
                        ship_pos: [0.0, 0.0, vis_z],
                        ship_rot_rad: [pitch, roll, 0.0],
                        flap_fwd_rad: flap_fwd,
                        flap_aft_rad: flap_aft,
                        leg_deploy,
                        cam_shake_amp: shake,
                        sun_elevation_deg: sun_el,
                        mars_angular_scale: 1.0,
                    }
                }
            }
        })
        .collect();

    // Sampled 180-point 4-Body Heliocentric Ephemeris Track for Chapter 2 PDF Dossier
    let orbital_track = if let Some(ref hd) = helio_data {
        let step = (hd.len() / 180).max(1);
        hd.iter()
            .enumerate()
            .step_by(step)
            .map(|(idx, s)| OrbitalTrackPoint {
                day: (idx as f64 / (hd.len() - 1) as f64) * cfg.transfer_days,
                ship_xy_au: s.ship_xy_au,
                earth_xy_au: s.earth_xy_au,
                mars_xy_au: s.mars_xy_au,
                comms_delay_min: s.comms_delay_min,
                solar_irradiance_w_m2: s.solar_irradiance_w_m2,
            })
            .collect()
    } else {
        Vec::new()
    };

    let regolith_cloud = if chapter == 5 {
        println!(
            "[MARS_PHYSICS V7] Solving {}-particle dual-class ballistic regolith ejecta...",
            cfg.regolith_particles
        );
        let alts: Vec<(usize, f64)> = frames.iter().map(|f| (f.local_frame, f.altitude_m)).collect();
        simulate_ballistic_regolith(&alts, cfg.regolith_particles)
    } else {
        Vec::new()
    };

    ChapterBundle {
        engine_version: "10.0.0-GOLD-MASTER".to_string(),
        chapter,
        chapter_title,
        fps: FPS,
        frame_count: FRAMES_PER_CHAPTER,
        global_start,
        global_end,
        frames,
        regolith_cloud,
        orbital_track,
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut chapter: usize = 1;
    let mut out_path = String::from("sim_cache.json");
    let mut cfg_path: Option<PathBuf> = None;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--chapter" => { i += 1; chapter = args[i].parse().expect("Invalid --chapter (1..5)"); }
            "--out" => { i += 1; out_path = args[i].clone(); }
            "--config" => { i += 1; cfg_path = Some(PathBuf::from(&args[i])); }
            _ => {}
        }
        i += 1;
    }

    let cfg = load_physics_params(cfg_path.as_deref());
    println!(
        "[MARS_PHYSICS V10 GOLD] Computing Chapter {} ({} frames @ {} fps, Total Documentary = {} frames)...",
        chapter, FRAMES_PER_CHAPTER, FPS, TOTAL_FRAMES
    );
    let bundle = build_chapter(chapter, &cfg);

    let max_temp = bundle.frames.iter().map(|f| f.stagnation_temp_k).fold(0.0_f64, f64::max);
    let max_g = bundle.frames.iter().map(|f| f.g_load).fold(0.0_f64, f64::max);
    let max_mach = bundle.frames.iter().map(|f| f.mach).fold(0.0_f64, f64::max);
    println!(
        "[MARS_PHYSICS V10 GOLD] Audit -> Peak Stagnation: {:.1} K | Peak G: {:.2} G | Peak Mach: {:.2}",
        max_temp, max_g, max_mach
    );

    let file = File::create(&out_path).expect("Failed to create output JSON");
    serde_json::to_writer(BufWriter::new(file), &bundle).expect("Failed to serialize JSON");
}


#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_j2_leo_tmi_reaches_escape_energy() {
        let leo = integrate_leo_tmi_j2(3600, 408.0, 165_000.0);
        assert_eq!(leo.len(), 3600);
        // Starts in bound LEO (E < 0) and accelerates to positive hyperbolic escape energy (E > 0)
        assert!(leo[0].specific_energy_mj_kg < -25.0);
        let last = leo.last().unwrap();
        assert!(last.specific_energy_mj_kg > 2.0 && last.specific_energy_mj_kg < 25.0, "Unrealistic TMI escape energy: {}", last.specific_energy_mj_kg);
        assert!(last.speed_ms > 10_900.0 && last.speed_ms < 12_200.0, "Unrealistic TMI velocity: {}", last.speed_ms);
    }

    #[test]
    fn test_4body_heliocentric_transfer_conservation_and_comms() {
        let helio = integrate_4body_transfer(3600, 210.0);
        assert_eq!(helio.len(), 3600);
        let e0 = helio[0].specific_energy_mj_kg;
        let e1 = helio.last().unwrap().specific_energy_mj_kg;
        let rel_drift = ((e1 - e0) / e0).abs();
        assert!(rel_drift < 0.05, "4-body energy drift exceeded 5%: {}", rel_drift);
        assert!(helio.last().unwrap().comms_delay_min > 5.0);
        assert!(helio.last().unwrap().solar_irradiance_w_m2 < 700.0);
        let min_mars_km = helio.iter().map(|s| s.dist_to_mars_m).fold(f64::MAX, f64::min) / 1000.0;
        assert!(min_mars_km < 5_000.0, "4-Body shooting solver missed Mars rendezvous: {:.0} km", min_mars_km);
    }

    #[test]
    fn test_edl_peak_heating_and_soft_touchdown() {
        let cfg = PhysicsParams::default();
        let edl = integrate_edl_rk4(3600 * 3, &cfg);
        let max_t = edl.iter().map(|s| s.stag_temp_k).fold(0.0_f64, f64::max);
        assert!(max_t > 1600.0 && max_t < 3300.0, "Unphysical peak TPS temperature: {}", max_t);
        assert!(edl.last().unwrap().alt_m < 0.01, "Lander did not touch down cleanly!");
    }
}
