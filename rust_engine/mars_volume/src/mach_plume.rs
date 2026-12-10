use crate::cfd_math::{fbm3, pack_shock_cell_length, smoothstep, GAMMA_METHALOX};
use crate::hdr_atlas::{save_volume_atlas_hdr, GRID_N};
use rayon::prelude::*;
use std::f64::consts::TAU;
use std::path::Path;

/// Solves 3D Supersonic 6-Raptor Methalox Exhaust Plume Volumes for two physical pressure regimes:
///   1. `vol_plume_vac.hdr` (Vacuum TMI Burn, Ch 1): Wide Prandtl-Meyer expansion bell, smooth cyan-violet halo
///   2. `vol_plume_atm.hdr` (Mars 610 Pa SRP/Landing, Ch 4-5): Tight collimated supersonic core with
///      6 individual nozzle streams merging into crisp standing Pack Mach Shock Diamonds!
/// Bounding box in local plume space:
///   X, Y in [-8.5, +8.5] m
///   Z in [0.0, 38.0] m (Z=38m = Raptor nozzle exit plane, Z=0m = downstream tip)
/// Output channels:
///   R = exhaust gas density
///   G = Methalox cyan-blue plasma core emission
///   B = incandescent Mach shock-diamond compression peak emission
pub fn solve_raptor_plume_volumes(out_dir: &Path) {
    // 6 Raptor nozzle positions matching blender/spacecraft.py
    let mut nozzles: Vec<(f64, f64, f64)> = Vec::with_capacity(6);
    for idx in 0..6 {
        let ang = (idx as f64 / 6.0) * TAU;
        let is_inner = idx < 3;
        let rad_off = if is_inner { 1.42 } else { 3.05 };
        let r_exit = if is_inner { 0.72 } else { 1.24 };
        nozzles.push((rad_off * ang.cos(), rad_off * ang.sin(), r_exit));
    }

    for &(is_vacuum, filename) in &[(true, "vol_plume_vac.hdr"), (false, "vol_plume_atm.hdr")] {
        let mach_exit = if is_vacuum { 4.2 } else { 3.4 };
        let d_eff = 2.85;
        let cell_len = pack_shock_cell_length(mach_exit, d_eff); // ~12m in vac, ~10m -> compressed ~4.8m in atm
        let lambda = if is_vacuum { cell_len * 2.2 } else { cell_len * 0.48 };

        println!(
            "[MARS_VOLUME] Solving 64^3 6-Raptor Methalox Plume CFD ({}, gamma={:.2}, Mach={:.1}, shock_cell={:.2}m)...",
            filename, GAMMA_METHALOX, mach_exit, lambda
        );

        let mut voxels = vec![[0.0_f32; 3]; GRID_N * GRID_N * GRID_N];

        voxels
            .par_chunks_mut(GRID_N * GRID_N)
            .enumerate()
            .for_each(|(zi, z_slice)| {
                let uz = (zi as f64 + 0.5) / (GRID_N as f64);
                // Distance downstream from nozzle exit plane (d = 0 at nozzle exit, d = 38m at plume tip)
                let d_down = (1.0 - uz) * 38.0;

                // Plume expansion radius vs downstream distance
                let r_jet = if is_vacuum {
                    // Rapid Prandtl-Meyer vacuum expansion bell
                    2.6 + 5.6 * (d_down / 38.0).powf(0.68)
                } else {
                    // Tightly collimated supersonic atmospheric jet with slight wave-pinch oscillations
                    let pinch = 0.28 * (TAU * d_down / lambda).cos() * (-d_down / 24.0).exp();
                    2.4 + 1.95 * (d_down / 38.0).powf(0.85) + pinch
                };

                // Axial energy decay downstream
                let axial_env = smoothstep(0.0, 1.4, d_down) * smoothstep(37.5, 4.0, d_down);

                for yi in 0..GRID_N {
                    let uy = (yi as f64 + 0.5) / (GRID_N as f64);
                    let y_m = -8.5 + uy * 17.0;

                    for xi in 0..GRID_N {
                        let ux = (xi as f64 + 0.5) / (GRID_N as f64);
                        let x_m = -8.5 + ux * 17.0;
                        let r_xy = (x_m * x_m + y_m * y_m).sqrt();

                        // 1. Individual 6-Raptor nozzle streams near exit plane (d_down < 9m)
                        let near_nozzle_w = smoothstep(10.5, 0.5, d_down);
                        let mut multi_core = 0.0;
                        if near_nozzle_w > 0.001 {
                            for &(nx, ny, nr) in &nozzles {
                                // Only 3 center engines fire during Mars atmospheric landing; all 6 during TMI/SRP
                                let rn = ((x_m - nx).powi(2) + (y_m - ny).powi(2)).sqrt();
                                let spread = nr * (1.0 + d_down * if is_vacuum { 0.24 } else { 0.09 });
                                multi_core += (-((rn / spread).powi(2))).exp();
                            }
                            multi_core = multi_core.min(1.6) * near_nozzle_w;
                        }

                        // 2. Collective merged supersonic jet core
                        let merged_w = smoothstep(1.5, 9.0, d_down);
                        let r_norm = r_xy / r_jet;
                        let turb = fbm3(x_m * 0.55, y_m * 0.55, d_down * 0.22, 4);
                        let shear_turb = smoothstep(0.55, 1.15, r_norm) * (turb - 0.35) * 0.55;
                        let jet_core = (-((r_norm / (0.82 + shear_turb)).powi(2)) * 1.85).exp() * merged_w;

                        let total_core = (multi_core + jet_core).clamp(0.0, 1.8) * axial_env;

                        // 3. Standing Mach Shock Diamonds (compression nodes along centerline!)
                        let shock_diamonds = if is_vacuum {
                            // Weak plume-plume impingement glow near center in vacuum
                            (-((r_xy / 1.8).powi(2))).exp() * (-d_down / 7.5).exp() * 0.75
                        } else {
                            // Crisp alternating Mach disks & oblique shock diamonds (Pack correlation)
                            let phase = (TAU * d_down / lambda) - 0.85 * (r_norm * r_norm);
                            let wave = (0.5 + 0.5 * phase.cos()).powf(6.5);
                            let diam_rad = (-((r_norm / 0.52).powi(2))).exp();
                            let diam_decay = (-d_down / 22.0).exp();
                            wave * diam_rad * diam_decay * 2.4
                        };

                        let density = (total_core * if is_vacuum { 0.42 } else { 0.85 }).clamp(0.0, 1.6);
                        let cyan_em = (total_core * (0.75 + 0.45 * turb)).clamp(0.0, 1.8);
                        let diamond_em = (shock_diamonds * axial_env * (0.85 + 0.3 * turb)).clamp(0.0, 2.8);

                        z_slice[yi * GRID_N + xi] = [density as f32, cyan_em as f32, diamond_em as f32];
                    }
                }
            });

        save_volume_atlas_hdr(&out_dir.join(filename), &voxels);
    }
}
