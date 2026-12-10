use crate::cfd_math::{fbm3, ridged3, smoothstep};
use crate::hdr_atlas::{save_volume_atlas_hdr, GRID_N};
use rayon::prelude::*;
use std::path::Path;

/// Solves a 3D Martian Convective Dust Devil Vortex (64x64x64 voxels -> vol_dust_devil.hdr)
/// Uses a physical Rankine-Burgers swirling column model:
///   - Wide turbulent suction dust skirt right above the Martian regolith floor (z = 0..12m)
///   - Hollow low-pressure central eye surrounded by high-density helical hematite dust walls
///   - Expanding upper convective plume top (z = 75..120m)
/// Bounding box in local meters:
///   X, Y in [-24.0, +24.0] m
///   Z in [0.0, 120.0] m
/// Output channels per voxel:
///   R = optical dust column density
///   G = fine bright ochre dust ratio (for forward Mie sunlight scattering)
///   B = vertical updraft turbulence intensity
pub fn solve_dust_devil_volume(out_dir: &Path) {
    println!("[MARS_VOLUME V8] Solving 64^3 Martian Rankine-Burgers Dust Devil CFD (vol_dust_devil.hdr)...");
    let mut voxels = vec![[0.0_f32; 3]; GRID_N * GRID_N * GRID_N];

    voxels
        .par_chunks_mut(GRID_N * GRID_N)
        .enumerate()
        .for_each(|(zi, z_slice)| {
            let uz = (zi as f64 + 0.5) / (GRID_N as f64);
            let z_m = uz * 120.0;

            // Gentle S-curve convective tilt of vortex centerline with altitude
            let cx = 2.6 * (uz * 3.2).sin() * smoothstep(0.0, 0.25, uz);
            let cy = 1.9 * (uz * 2.4 + 0.8).cos() * smoothstep(0.0, 0.25, uz);

            // Core radius expands smoothly from 3.4m near ground to 10.5m at upper convective anvil
            let r_core = 3.2 + 7.4 * uz.powf(1.25);
            // Wide surface suction skirt (saltation entrainment boundary layer)
            let skirt_w = (-((z_m / 11.5).powi(2))).exp();
            let top_fade = smoothstep(118.0, 86.0, z_m);
            let bot_fade = smoothstep(0.0, 3.5, z_m);

            for yi in 0..GRID_N {
                let uy = (yi as f64 + 0.5) / (GRID_N as f64);
                let y_m = -24.0 + uy * 48.0;

                for xi in 0..GRID_N {
                    let ux = (xi as f64 + 0.5) / (GRID_N as f64);
                    let x_m = -24.0 + ux * 48.0;

                    let dx = x_m - cx;
                    let dy = y_m - cy;
                    let r = dx.hypot(dy);
                    let theta = dy.atan2(dx);

                    // Helical vortex coordinate twist: dust ribbons spiral upward around core wall
                    let twist = theta + z_m * 0.145;
                    let hx = r * twist.cos();
                    let hy = r * twist.sin();

                    let ribbon = ridged3(hx * 0.16, hy * 0.16, z_m * 0.048, 4);
                    let billow = fbm3(hx * 0.22 + 4.1, hy * 0.22 - 2.3, z_m * 0.065, 4);

                    // Rankine vortex radial dust wall: hollow low-pressure eye inside 0.42*r_core, dense wall around r_core
                    let rn = r / r_core;
                    let eye_mask = smoothstep(0.28, 0.78, rn);
                    let wall_ring = (-(((rn - 1.0) / 0.62).powi(2))).exp();
                    let outer_halo = (-((rn / 1.85).powi(2))).exp() * 0.35;

                    // Ground entrainment suction skirt lifts dense basaltic dust horizontally into core
                    let skirt_dens = skirt_w * (-((r / 15.5).powi(2))).exp() * (0.45 + 0.85 * billow);

                    let column_dens = (wall_ring * eye_mask + outer_halo)
                        * (0.42 + 0.95 * ribbon.powf(1.25))
                        * (0.65 + 0.55 * billow);

                    // Soft radial box edge fade
                    let edge_fade = smoothstep(23.2, 18.0, x_m.abs()) * smoothstep(23.2, 18.0, y_m.abs());

                    let rho = ((column_dens * 0.92 + skirt_dens * 0.78) * bot_fade * top_fade * edge_fade)
                        .clamp(0.0, 1.8);
                    let ochre_frac = (0.35 + 0.65 * uz + 0.25 * (billow - 0.5)).clamp(0.0, 1.0);
                    let updraft = (wall_ring * ribbon * top_fade).clamp(0.0, 1.0);

                    z_slice[yi * GRID_N + xi] = [rho as f32, ochre_frac as f32, updraft as f32];
                }
            }
        });

    save_volume_atlas_hdr(&out_dir.join("vol_dust_devil.hdr"), &voxels);
}
