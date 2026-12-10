use crate::cfd_math::{fbm3, ridged3, smoothstep};
use crate::hdr_atlas::{save_volume_atlas_hdr, GRID_N};
use rayon::prelude::*;
use std::path::Path;

/// Solves 3D Magnetospheric Auroral Curtain Electron Precipitation (64x64x64 -> vol_aurora.hdr)
/// Models solar-wind electrons streaming down Earth's geomagnetic dipole field lines into the
/// upper thermosphere (altitude z_km in [95 km .. 310 km]):
///   - R channel: Forbidden Atomic Oxygen [OI] 630.0 nm deep crimson-red upper crown (>190 km)
///   - G channel: Atomic Oxygen [OI] 557.7 nm iconic luminous emerald-green core (105..185 km)
///   - B channel: Ionized Molecular Nitrogen N2+ 427.8 nm violet-indigo lower edge (95..118 km)
/// Bounding box in normalized ribbon space:
///   X in [-1.0, +1.0] (along auroral oval arc)
///   Y in [-1.0, +1.0] (cross-curtain thickness & magnetic Kelvin-Helmholtz folds)
///   Z in [0.0,  +1.0] (altitude 95 km -> 310 km along geomagnetic field lines)
pub fn solve_aurora_curtain_volume(out_dir: &Path) {
    println!("[MARS_VOLUME V9] Solving 64^3 Earth Magnetospheric Aurora Curtain (vol_aurora.hdr)...");
    let mut voxels = vec![[0.0_f32; 3]; GRID_N * GRID_N * GRID_N];

    voxels
        .par_chunks_mut(GRID_N * GRID_N)
        .enumerate()
        .for_each(|(zi, z_slice)| {
            let uz = (zi as f64 + 0.5) / (GRID_N as f64);
            let alt_km = 95.0 + uz * 215.0; // 95 km .. 310 km

            // Physical atmospheric Chapman-like emission altitude profiles:
            // 1. N2+ 427.8nm violet-pink lower shock border (sharp peak near 105 km)
            let prof_n2_violet = (-(((alt_km - 106.0) / 11.5).powi(2))).exp() * smoothstep(95.0, 101.0, alt_km);
            // 2. [OI] 557.7nm emerald green main auroral band (brightest 112..165 km, exponential scale decay up)
            let prof_oi_green = smoothstep(99.0, 114.0, alt_km) * (-((alt_km - 114.0).max(0.0) / 46.0)).exp();
            // 3. [OI] 630.0nm crimson-red upper thermospheric crown (collisional quenching below 175 km!)
            let prof_oi_red = smoothstep(160.0, 215.0, alt_km) * smoothstep(308.0, 240.0, alt_km);

            for yi in 0..GRID_N {
                let uy = (yi as f64 + 0.5) / (GRID_N as f64);
                let y = -1.0 + uy * 2.0;

                for xi in 0..GRID_N {
                    let ux = (xi as f64 + 0.5) / (GRID_N as f64);
                    let x = -1.0 + ux * 2.0;

                    // Dual folded geomagnetic ribbon sheets (Kelvin-Helmholtz magnetospheric waves)
                    let fold1 = 0.28 * (x * 4.2 + 0.4).sin()
                        + 0.16 * (x * 9.5 - 1.1).cos()
                        + (fbm3(x * 2.4, 0.5, 0.3, 3) - 0.5) * 0.32;
                    let fold2 = -0.22 + 0.24 * (x * 3.6 + 2.1).cos()
                        + 0.14 * (x * 7.8 + 0.7).sin();

                    // Field-aligned vertical electron precipitation rays (striations stretch purely along Z!)
                    let ray_noise = ridged3(x * 16.5, y * 10.5, uz * 0.45, 4);
                    let fine_rays = (0.35 + 0.65 * (x * 46.0 + fold1 * 8.0).sin().abs()).powf(1.6);
                    let ray_beam = (0.28 + 1.15 * ray_noise.powf(1.35)) * fine_rays;

                    // Sharp narrow ribbon thickness (~10-20 km horizontal cross-section)
                    let sheet1 = (-(((y - fold1) / 0.085).powi(2))).exp();
                    let sheet2 = (-(((y - fold2) / 0.105).powi(2))).exp() * 0.72;
                    let curtain_mask = (sheet1 + sheet2).clamp(0.0, 1.4);

                    // Taper cleanly at horizontal bounding box edges
                    let arc_fade = smoothstep(0.98, 0.76, x.abs()) * smoothstep(0.98, 0.78, y.abs());
                    let energy = curtain_mask * ray_beam * arc_fade;

                    let em_red = (energy * prof_oi_red * 1.45).clamp(0.0, 2.5);
                    let em_green = (energy * prof_oi_green * 2.10).clamp(0.0, 3.0);
                    let em_violet = (energy * prof_n2_violet * 1.35).clamp(0.0, 2.2);

                    z_slice[yi * GRID_N + xi] = [em_red as f32, em_green as f32, em_violet as f32];
                }
            }
        });

    save_volume_atlas_hdr(&out_dir.join("vol_aurora.hdr"), &voxels);
}
