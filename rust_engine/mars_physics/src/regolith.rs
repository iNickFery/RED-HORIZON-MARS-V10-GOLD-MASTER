use crate::edl::{FPS, G_MARS};
use rayon::prelude::*;
use serde::Serialize;
use std::f64::consts::TAU;

#[derive(Serialize)]
pub struct DustFrame {
    pub local_frame: usize,
    pub particles: Vec<[f32; 5]>,
}

pub fn simulate_ballistic_regolith(altitudes: &[(usize, f64)], n_particles: usize) -> Vec<DustFrame> {
    altitudes
        .par_iter()
        .map(|&(f, _alt)| {
            let t = (f as f64) / FPS;
            let t_start = 360.0 / FPS;
            let t_cutoff = 1350.0 / FPS;

            if t < t_start {
                return DustFrame {
                    local_frame: f,
                    particles: Vec::new(),
                };
            }

            let mut particles = Vec::with_capacity(n_particles);
            for p in 0..n_particles {
                let pf = p as f64;
                let h1 = ((pf * 12.9898 + 78.233).sin() * 43758.5453).fract().abs();
                let h2 = ((pf * 39.3467 + 11.135).sin() * 24634.6345).fract().abs();
                let h3 = ((pf * 73.1561 + 52.235).sin() * 19283.4712).fract().abs();

                let emit_t = t_start + h1 * (t_cutoff - t_start);
                if t < emit_t {
                    continue;
                }
                let dt = t - emit_t;

                let emit_frame_idx = ((emit_t * FPS) as usize).min(altitudes.len() - 1);
                let alt_at_emit = altitudes[emit_frame_idx].1;
                let jet_power = (1.0 - (alt_at_emit / 145.0).clamp(0.0, 0.92)).powf(1.35);

                let is_gravel = if h3 > 0.78 { 1.0_f32 } else { 0.0_f32 };
                let azimuth = h2 * TAU;
                let v_radial = if is_gravel > 0.5 {
                    (10.0 + h3 * 28.0) * jet_power
                } else {
                    (18.0 + h3 * 58.0) * jet_power
                };
                let v_vertical = if is_gravel > 0.5 {
                    (2.5 + h1 * 8.5) * jet_power
                } else {
                    (4.5 + h1 * 15.0) * jet_power
                };

                let k_drag = if is_gravel > 0.5 {
                    0.015
                } else {
                    0.065 + 0.11 * (1.0 - h3)
                };
                let drag_int = (1.0 - (-k_drag * dt).exp()) / k_drag;

                let r = 3.0 + v_radial * drag_int;
                let z = (v_vertical * dt - 0.5 * G_MARS * dt * dt).max(0.05);

                let radius = if is_gravel > 0.5 {
                    (0.08 + 0.16 * h1) as f32
                } else if z <= 0.06 {
                    0.08_f32
                } else {
                    ((0.24 + 0.45 * (1.0 - h3)) * (1.0 + 0.18 * dt).min(3.0)) as f32
                };

                particles.push([
                    (r * azimuth.cos()) as f32,
                    (r * azimuth.sin()) as f32,
                    z as f32,
                    radius,
                    is_gravel,
                ]);
            }

            DustFrame {
                local_frame: f,
                particles,
            }
        })
        .collect()
}
