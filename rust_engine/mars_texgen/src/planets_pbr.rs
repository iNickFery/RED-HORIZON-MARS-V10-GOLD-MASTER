use crate::io_formats::{height_to_normal_rgb8, save_png_gray8, save_png_rgb8};
use crate::noise::{fbm3, hash_u64, lerp, ridged3, smoothstep, to_u8, warped_fbm3};
use rayon::prelude::*;
use std::f64::consts::{PI, TAU};
use std::path::Path;

/// Bakes 4K Equirectangular Earth PBR Suite (Albedo, Roughness, Normal, Night City Lights, Cyclone Clouds)
pub fn bake_earth_pbr(out_dir: &Path, w: usize, h: usize) {
    println!("[TEXGEN] Baking {}x{} Earth 5-Map Equirectangular PBR Suite...", w, h);

    let mut albedo = vec![0u8; w * h * 3];
    let mut rough = vec![0u8; w * h];
    let mut night = vec![0u8; w * h * 3];
    let mut clouds = vec![0u8; w * h];
    let mut height = vec![0.0_f32; w * h];

    albedo
        .par_chunks_mut(w * 3)
        .zip(rough.par_chunks_mut(w))
        .zip(night.par_chunks_mut(w * 3))
        .zip(clouds.par_chunks_mut(w))
        .zip(height.par_chunks_mut(w))
        .enumerate()
        .for_each(|(y, ((((alb_row, rgh_row), ngt_row), cld_row), h_row))| {
            let v = (y as f64 + 0.5) / (h as f64);
            let theta = v * PI;
            let lat = (0.5 - v) * PI; // +PI/2 north pole .. -PI/2 south pole
            let abs_lat = lat.abs() / (PI * 0.5);
            let sin_th = theta.sin();
            let cos_th = theta.cos();

            for x in 0..w {
                let u = (x as f64 + 0.5) / (w as f64);
                let phi = u * TAU;
                let sx = sin_th * phi.cos();
                let sy = sin_th * phi.sin();
                let sz = cos_th;

                // Domain-warped continental plate tectonics
                let plate = warped_fbm3(sx * 2.1, sy * 2.1, sz * 2.1, 7, 0.85);
                let detail = fbm3(sx * 14.0, sy * 14.0, sz * 14.0, 5, 2.1, 0.52);
                let mtn = ridged3(sx * 7.5 + 3.0, sy * 7.5, sz * 7.5, 5);

                let sea_level = 0.515;
                let elev = plate - sea_level + (detail - 0.5) * 0.08;
                let is_land = elev > 0.0;

                // Climate zones driven by latitude + moisture noise
                let moisture = fbm3(sx * 4.2 - 8.0, sy * 4.2 + 3.0, sz * 4.2, 4, 2.0, 0.5);
                let polar_ice = smoothstep(0.76, 0.88, abs_lat + (detail - 0.5) * 0.14);

                let (r, g, b, rgh, h_val) = if polar_ice > 0.55 {
                    (0.84, 0.88, 0.92, 0.62, 0.25 + 0.15 * detail)
                } else if !is_land {
                    // Bathymetry: abyssal navy -> turquoise continental shelf
                    let shelf = smoothstep(-0.075, 0.0, elev);
                    let r = lerp(0.008, 0.025, shelf);
                    let g = lerp(0.028, 0.135, shelf);
                    let b = lerp(0.105, 0.235, shelf);
                    (r, g, b, 0.16, 0.0)
                } else {
                    let h_land = (elev * 3.8 + mtn.powi(2) * 0.55 * smoothstep(0.0, 0.12, elev)).clamp(0.0, 1.0);
                    // Subtropical desert belt around 20-35 deg latitude (abs_lat 0.22..0.42)
                    let desert_belt = (-(((abs_lat - 0.30) / 0.14).powi(2))).exp() * smoothstep(0.58, 0.35, moisture);
                    let snow_peak = smoothstep(0.68, 0.86, h_land + abs_lat * 0.25);

                    // Lush forest -> savanna -> Sahara ochre -> alpine snow
                    let f_r = lerp(0.045, 0.15, moisture);
                    let f_g = lerp(0.115, 0.18, moisture);
                    let f_b = lerp(0.038, 0.065, moisture);

                    let mut lr = lerp(f_r, 0.42, desert_belt);
                    let mut lg = lerp(f_g, 0.33, desert_belt);
                    let mut lb = lerp(f_b, 0.20, desert_belt);

                    lr = lerp(lr, 0.78, snow_peak);
                    lg = lerp(lg, 0.81, snow_peak);
                    lb = lerp(lb, 0.85, snow_peak);

                    (lr, lg, lb, 0.84 - 0.22 * snow_peak, h_land)
                };

                let idx = x * 3;
                alb_row[idx] = to_u8(r);
                alb_row[idx + 1] = to_u8(g);
                alb_row[idx + 2] = to_u8(b);
                rgh_row[x] = to_u8(rgh);
                h_row[x] = h_val as f32;

                // Realistic Coastal-Biased Night City Lights + Highway Spiderwebs
                let mut city_lum = 0.0;
                if is_land && polar_ice < 0.2 && abs_lat < 0.68 {
                    let coastal_bias = smoothstep(0.14, 0.005, elev);
                    let metro = fbm3(sx * 18.0 + 9.0, sy * 18.0, sz * 18.0, 4, 2.2, 0.5);
                    let urban_core = smoothstep(0.60, 0.78, metro + coastal_bias * 0.18);
                    let web = ridged3(sx * 52.0, sy * 52.0, sz * 52.0, 3);
                    let sparkle = fbm3(sx * 140.0, sy * 140.0, sz * 140.0, 2, 2.0, 0.5);
                    city_lum = (urban_core * web.powi(3) * (0.4 + 0.9 * sparkle)).clamp(0.0, 1.0);
                }
                ngt_row[idx] = to_u8(city_lum * 1.0);
                ngt_row[idx + 1] = to_u8(city_lum * 0.72);
                ngt_row[idx + 2] = to_u8(city_lum * 0.32);

                // Coriolis-Swirled Atmospheric Cyclone Cloud Deck
                let coriolis = (lat * 2.0).sin() * 0.65;
                let c_phi = phi + coriolis * fbm3(sx * 3.0, sy * 3.0, sz * 3.0, 3, 2.0, 0.5);
                let cx = sin_th * c_phi.cos();
                let cy = sin_th * c_phi.sin();
                let cld = warped_fbm3(cx * 3.6 + 12.0, cy * 3.6, sz * 4.4, 6, 1.35);
                let cld_alpha = smoothstep(0.47, 0.72, cld);
                cld_row[x] = to_u8(cld_alpha);
            }
        });

    let normal = height_to_normal_rgb8(&height, w, h, 8.5, true, false);
    save_png_rgb8(&out_dir.join("earth_albedo.png"), w as u32, h as u32, &albedo);
    save_png_gray8(&out_dir.join("earth_roughness.png"), w as u32, h as u32, &rough);
    save_png_rgb8(&out_dir.join("earth_normal.png"), w as u32, h as u32, &normal);
    save_png_rgb8(&out_dir.join("earth_night_lights.png"), w as u32, h as u32, &night);
    save_png_gray8(&out_dir.join("earth_clouds.png"), w as u32, h as u32, &clouds);
}

struct MarsCrater {
    dir: [f64; 3],
    radius_rad: f64,
    depth: f64,
    has_rays: bool,
}

/// Bakes 4K Equirectangular Mars Orbital PBR Suite (Albedo, Normal, Roughness)
/// Features 380+ profiled impact craters with ejecta rays, Valles Marineris canyon,
/// Tharsis shield domes, Syrtis Major dark basalt, and spiral polar ice caps.
pub fn bake_mars_orbital_pbr(out_dir: &Path, w: usize, h: usize) {
    println!("[TEXGEN] Baking {}x{} Mars Orbital PBR (380+ Impact Craters + Valles Marineris)...", w, h);

    // Pre-generate deterministic astrophysical crater catalog on unit sphere
    let mut craters: Vec<MarsCrater> = Vec::with_capacity(380);
    for c in 0..380u64 {
        let r1 = (hash_u64(c * 4 + 11) >> 11) as f64 / ((1u64 << 53) as f64);
        let r2 = (hash_u64(c * 4 + 12) >> 11) as f64 / ((1u64 << 53) as f64);
        let r3 = (hash_u64(c * 4 + 13) >> 11) as f64 / ((1u64 << 53) as f64);
        let r4 = (hash_u64(c * 4 + 14) >> 11) as f64 / ((1u64 << 53) as f64);

        let lon = r1 * TAU;
        // Martian Southern Highlands (z < 0) are significantly more heavily cratered than Northern Lowlands
        let z = if c % 3 != 0 {
            -(r2.powf(0.75)) * 0.92
        } else {
            r2 * 1.75 - 0.85
        };
        let rad_xy = (1.0 - z * z).max(0.0).sqrt();
        // Power-law crater diameter distribution
        let radius_rad = 0.012 + r3.powf(3.8) * 0.145;
        let depth = (0.18 + 0.55 * (radius_rad / 0.15)).clamp(0.15, 0.75);
        craters.push(MarsCrater {
            dir: [rad_xy * lon.cos(), rad_xy * lon.sin(), z],
            radius_rad,
            depth,
            has_rays: r4 > 0.86 && radius_rad > 0.032,
        });
    }

    let mut albedo = vec![0u8; w * h * 3];
    let mut rough = vec![0u8; w * h];
    let mut height = vec![0.0_f32; w * h];

    albedo
        .par_chunks_mut(w * 3)
        .zip(rough.par_chunks_mut(w))
        .zip(height.par_chunks_mut(w))
        .enumerate()
        .for_each(|(y, ((alb_row, rgh_row), h_row))| {
            let v = (y as f64 + 0.5) / (h as f64);
            let theta = v * PI;
            let lat = (0.5 - v) * PI;
            let abs_lat = lat.abs() / (PI * 0.5);
            let sin_th = theta.sin();
            let cos_th = theta.cos();

            for x in 0..w {
                let u = (x as f64 + 0.5) / (w as f64);
                let phi = u * TAU;
                let sx = sin_th * phi.cos();
                let sy = sin_th * phi.sin();
                let sz = cos_th;

                // Hemispheric dichotomy (elevated Southern Highlands vs smooth Vastitas Borealis)
                let dichotomy = smoothstep(0.25, -0.35, sz) * 0.25;
                let macro_reg = warped_fbm3(sx * 2.6, sy * 2.6, sz * 2.6, 6, 0.65);
                let micro_reg = fbm3(sx * 26.0, sy * 26.0, sz * 26.0, 4, 2.1, 0.55);
                let ridges = ridged3(sx * 8.5, sy * 8.5, sz * 8.5, 5);

                // Valles Marineris giant equatorial tectonic chasm (lon ~ 1.1..2.1 rad, lat ~ -0.18 rad)
                let vm_lon = ((phi - 1.55) / 0.48).abs();
                let vm_lat_center = -0.18 + 0.06 * (phi * 5.0).sin() + (macro_reg - 0.5) * 0.07;
                let vm_lat = ((lat - vm_lat_center) / 0.042).abs();
                let vm_chasm = if vm_lon < 1.0 && vm_lat < 1.8 {
                    let env_lon = smoothstep(1.0, 0.15, vm_lon);
                    let env_lat = (-vm_lat * vm_lat * 2.4).exp();
                    -0.58 * env_lon * env_lat
                } else {
                    0.0
                };

                // Accumulate impact crater profiles & ejecta rays
                let mut crater_h = 0.0;
                let mut ejecta_bright = 0.0;
                for cr in &craters {
                    let dot = (sx * cr.dir[0] + sy * cr.dir[1] + sz * cr.dir[2]).clamp(-1.0, 1.0);
                    // Fast bounding chord rejection
                    if dot < 1.0 - cr.radius_rad * cr.radius_rad * 4.5 {
                        continue;
                    }
                    let ang = dot.acos();
                    let rn = ang / cr.radius_rad;
                    if rn < 2.2 {
                        if rn < 0.85 {
                            // Parabolic crater bowl + central rebound peak for large craters
                            let bowl = -cr.depth * (1.0 - (rn / 0.85).powi(2));
                            let peak = if cr.radius_rad > 0.055 {
                                cr.depth * 0.32 * (-((rn / 0.18).powi(2))).exp()
                            } else {
                                0.0
                            };
                            crater_h += bowl + peak;
                        } else {
                            // Sharp raised rim & outer ejecta apron
                            let rim = cr.depth * 0.36 * (-(((rn - 0.96) / 0.22).powi(2))).exp();
                            crater_h += rim;
                        }
                        if cr.has_rays && rn > 0.9 && rn < 2.1 {
                            let ray_pat = fbm3(sx * 45.0, sy * 45.0, sz * 45.0, 3, 2.0, 0.5);
                            ejecta_bright += (1.0 - (rn - 0.9) / 1.2) * ray_pat * 0.32;
                        }
                    }
                }

                let elev = (0.38 + dichotomy + (macro_reg - 0.5) * 0.42 + ridges * 0.14 + vm_chasm + crater_h)
                    .clamp(0.0, 1.0);

                // Spiral Chasma Boreale polar CO2/H2O ice caps
                let spiral_trough = ((phi * 2.0 + abs_lat * 18.0).sin() * 0.5 + 0.5).powi(2);
                let polar_ice = smoothstep(0.84, 0.915, abs_lat + (macro_reg - 0.5) * 0.05 - spiral_trough * 0.035);

                // Mineralogical Mars Albedo: dark basaltic maria (Syrtis) -> deep hematite rust -> bright Tharsis dust
                let basalt_mask = smoothstep(0.48, 0.26, macro_reg);
                let dust_mask = smoothstep(0.56, 0.82, macro_reg + ejecta_bright);

                let mut r = lerp(0.46, 0.14, basalt_mask);
                let mut g = lerp(0.175, 0.055, basalt_mask);
                let mut b = lerp(0.068, 0.028, basalt_mask);

                r = lerp(r, 0.72, dust_mask * 0.75);
                g = lerp(g, 0.38, dust_mask * 0.75);
                b = lerp(b, 0.18, dust_mask * 0.75);

                // Dark exposed canyon bedrock inside Valles Marineris
                let chasm_dark = (-vm_chasm).clamp(0.0, 1.0);
                r = lerp(r, 0.18, chasm_dark * 0.6);
                g = lerp(g, 0.075, chasm_dark * 0.6);
                b = lerp(b, 0.040, chasm_dark * 0.6);

                // Blend polar ice cap
                r = lerp(r, 0.88, polar_ice);
                g = lerp(g, 0.85, polar_ice);
                b = lerp(b, 0.83, polar_ice);

                // Subtle micro variation
                let mv = (micro_reg - 0.5) * 0.06;
                let idx = x * 3;
                alb_row[idx] = to_u8(r + mv);
                alb_row[idx + 1] = to_u8(g + mv * 0.6);
                alb_row[idx + 2] = to_u8(b + mv * 0.4);

                rgh_row[x] = to_u8(lerp(0.92 - 0.08 * basalt_mask, 0.58, polar_ice));
                h_row[x] = elev as f32;
            }
        });

    let normal = height_to_normal_rgb8(&height, w, h, 10.0, true, false);
    save_png_rgb8(&out_dir.join("mars_albedo.png"), w as u32, h as u32, &albedo);
    save_png_gray8(&out_dir.join("mars_roughness.png"), w as u32, h as u32, &rough);
    save_png_rgb8(&out_dir.join("mars_normal.png"), w as u32, h as u32, &normal);
}
