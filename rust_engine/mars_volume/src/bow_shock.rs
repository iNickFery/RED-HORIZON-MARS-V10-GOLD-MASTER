use crate::cfd_math::{
    billig_standoff_ratio, fbm3, rh_density_ratio, rh_temp_ratio, ridged3, smoothstep, GAMMA_MARS_CO2,
};
use crate::hdr_atlas::{save_volume_atlas_hdr, GRID_N};
use rayon::prelude::*;
use std::path::Path;

/// Evaluates the Von Karman Mars Lander hull radius at axial height z_m in [0, 46m]
#[inline]
fn hull_radius_at_z(z_m: f64) -> f64 {
    if z_m < 0.0 || z_m > 46.0 {
        return 0.0;
    }
    let t = z_m / 46.0;
    if t < 0.67 {
        4.5
    } else {
        let u = (t - 0.67) / 0.33;
        4.5 * (1.0 - u * u).max(0.0).sqrt()
    }
}

/// Solves 3D Hypersonic Mach-28 Detached Bow Shock & Trailing Ionized Plasma Wake
/// Bounding box in spacecraft local meters:
///   X in [-13.0, +13.0] (spanwise across flaps)
///   Y in [-12.0, +11.0] (+Y = windward stagnation belly, -Y = leeward wake)
///   Z in [-4.0,  +52.0] (aft skirt to beyond nose shock cap)
/// Output channels per voxel:
///   R = plasma gas density
///   G = normalized thermodynamic temperature (0..1.4)
///   B = Martian CO2/N2 CN-band violet-magenta ionization emission
pub fn solve_bow_shock_volume(out_dir: &Path) {
    let mach_inf = 25.0;
    let rho_jump = rh_density_ratio(mach_inf, GAMMA_MARS_CO2); // ~7.7x compression in CO2
    let t_jump = rh_temp_ratio(mach_inf, GAMMA_MARS_CO2);
    let standoff_m = 4.5 * billig_standoff_ratio(mach_inf);    // ~0.65m physical shock standoff!

    println!(
        "[MARS_VOLUME] Solving 64^3 Mach-{:.0} CO2 Detached Bow-Shock CFD (rho2/rho1={:.2}, T2/T1={:.1}, standoff={:.2}m)...",
        mach_inf, rho_jump, t_jump, standoff_m
    );

    let mut voxels = vec![[0.0_f32; 3]; GRID_N * GRID_N * GRID_N];

    voxels
        .par_chunks_mut(GRID_N * GRID_N)
        .enumerate()
        .for_each(|(zi, z_slice)| {
            let uz = (zi as f64 + 0.5) / (GRID_N as f64);
            let z_m = -4.0 + uz * 56.0; // -4m .. +52m
            let r_hull = hull_radius_at_z(z_m);

            for yi in 0..GRID_N {
                let uy = (yi as f64 + 0.5) / (GRID_N as f64);
                let y_m = -12.0 + uy * 23.0; // -12m (leeward wake) .. +11m (windward freestream)

                for xi in 0..GRID_N {
                    let ux = (xi as f64 + 0.5) / (GRID_N as f64);
                    let x_m = -13.0 + ux * 26.0;

                    let r_xy = (x_m * x_m + y_m * y_m).sqrt();

                    // Carve out solid hull interior cleanly (no plasma inside spacecraft!)
                    let inside_hull = z_m >= 0.2 && z_m <= 45.8 && r_xy < (r_hull - 0.15);
                    if inside_hull {
                        z_slice[yi * GRID_N + xi] = [0.0, 0.0, 0.0];
                        continue;
                    }

                    // 1. Detached Hyperbolic Windward Bow Shock Envelope (+Y belly & nose cap)
                    // Shock wraps cylindrically around windward belly and bends smoothly leeward
                    let nose_dist = (z_m - 46.0).max(0.0);
                    let aft_dist = (-z_m).max(0.0);
                    let z_env = smoothstep(-3.0, 4.0, z_m) * smoothstep(51.5, 44.5, z_m);

                    // Hyperbolic shock surface y_shock(x, z): closest at x=0 (standoff), curves back toward -Y at sides
                    let shock_y_apex = r_hull + standoff_m + 0.55;
                    let curvature = 0.095;
                    let y_shock = shock_y_apex - curvature * x_m * x_m - 0.35 * nose_dist * nose_dist;

                    // Signed distance behind shock wave (> 0 means inside post-shock hot plasma!)
                    let d_behind_shock = y_shock - y_m;

                    // Turbulent shock-layer plasma filaments advected around hull toward -Y wake
                    let turb_filament = ridged3(x_m * 0.28, y_m * 0.24, z_m * 0.14, 4);
                    let turb_eddy = fbm3(x_m * 0.45 + 3.1, y_m * 0.45, z_m * 0.22, 4);

                    let mut density = 0.0_f64;
                    let mut temp_norm = 0.0_f64;
                    let mut cn_ion = 0.0_f64;

                    if d_behind_shock > -0.45 && z_env > 0.001 {
                        // Sharp Rankine-Hugoniot shock front compression jump
                        let shock_front = smoothstep(-0.45, 0.55, d_behind_shock);
                        // High-density plasma shell right behind the shock front (peak in windward layer)
                        let windward_shell = (-((d_behind_shock - 0.95) / 2.35).powi(2)).exp();
                        // Stagnation heating peaks near centerline (x=0) and nosecone (z=34..47m)
                        let center_heat = (-((x_m / 6.2).powi(2))).exp();
                        let nose_boost = 0.55 + 0.75 * smoothstep(10.0, 44.0, z_m);

                        // Secondary shock heating on forward & aft aero-flap leading edges!
                        let fwd_flap = (-(((x_m.abs() - 6.0) / 2.2).powi(2) + ((z_m - 34.5) / 4.2).powi(2))).exp();
                        let aft_flap = (-(((x_m.abs() - 6.8) / 2.6).powi(2) + ((z_m - 6.5) / 6.0).powi(2))).exp();
                        let flap_shock = (fwd_flap + aft_flap) * smoothstep(-2.0, 2.2, y_m);

                        // Swirling leeward trailing wake sheets wrapping behind hull into -Y region
                        let wake_mask = smoothstep(2.5, -3.5, y_m)
                            * smoothstep(12.0, 2.5, x_m.abs())
                            * smoothstep(-11.5, -4.5, y_m);
                        let wake_vortex = wake_mask * (0.35 + 0.95 * turb_filament.powf(1.4));

                        let local_rho = shock_front
                            * z_env
                            * ((windward_shell * (0.75 + 0.55 * turb_eddy) * (0.65 + 0.35 * center_heat))
                                + flap_shock * 0.85
                                + wake_vortex * 0.52);

                        // Scale density gently by physical compression ratio (normalized for Cycles raymarch)
                        density = (local_rho * (rho_jump / 7.5)).clamp(0.0, 2.2);

                        // Thermodynamic temperature peaks at stagnation shell & nose, cools in wake
                        let t_stag = windward_shell * center_heat * nose_boost * 1.15 + flap_shock * 0.92;
                        let t_wake = wake_vortex * 0.58 * (0.7 + 0.5 * turb_eddy);
                        temp_norm = (t_stag + t_wake).clamp(0.0, 1.35) * shock_front * z_env;

                        // Non-equilibrium CN-violet emission peaks right at the shock front & shear-layer halo
                        let shock_lip = (-((d_behind_shock - 0.35) / 0.85).powi(2)).exp();
                        cn_ion = ((shock_lip * 1.1 + wake_vortex * 0.72) * (0.55 + 0.75 * turb_filament) * z_env)
                            .clamp(0.0, 1.5);
                    }

                    // Soft radial & axial outer bounding box taper
                    let box_fade = smoothstep(12.6, 9.8, x_m.abs())
                        * smoothstep(10.6, 8.2, y_m)
                        * smoothstep(-11.6, -8.8, y_m)
                        * smoothstep(3.8, 0.2, aft_dist);

                    z_slice[yi * GRID_N + xi] = [
                        (density * box_fade) as f32,
                        (temp_norm * box_fade) as f32,
                        (cn_ion * box_fade) as f32,
                    ];
                }
            }
        });

    save_volume_atlas_hdr(&out_dir.join("vol_bow_shock.hdr"), &voxels);
}
