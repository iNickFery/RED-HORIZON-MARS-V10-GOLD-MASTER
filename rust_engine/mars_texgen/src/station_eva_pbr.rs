use crate::io_formats::{height_to_normal_rgb8, save_png_gray8, save_png_rgb8};
use crate::noise::{fbm3, hash2_f64, lerp, ridged3, smoothstep, to_u8};
use rayon::prelude::*;
use std::path::Path;

/// Bakes 2K Crinkled Gold Kapton MLI Thermal Blanket Foil PBR (Albedo + Sharp Faceted Normal)
/// Used on Chapter 1 Orbital Gateway Station & Chapter 5 Mars Surface Instruments
pub fn bake_kapton_gold_foil(out_dir: &Path, size: usize) {
    println!("[TEXGEN] Baking {}x{} Crinkled Gold Kapton MLI Thermal Foil PBR...", size, size);
    let mut albedo = vec![0u8; size * size * 3];
    let mut height = vec![0.0_f32; size * size];

    albedo
        .par_chunks_mut(size * 3)
        .zip(height.par_chunks_mut(size))
        .enumerate()
        .for_each(|(y, (alb_row, h_row))| {
            let v = (y as f64 + 0.5) / (size as f64);
            for x in 0..size {
                let u = (x as f64 + 0.5) / (size as f64);
                // Sharp faceted crinkle folds via layered ridged multifractal
                let f1 = ridged3(u * 14.0, v * 14.0, 1.2, 4);
                let f2 = ridged3(u * 38.0 + 4.3, v * 38.0 - 2.1, 3.7, 3);
                let seam_x = (u * 6.0).fract().min(1.0 - (u * 6.0).fract());
                let seam_y = (v * 6.0).fract().min(1.0 - (v * 6.0).fract());
                let quilt = smoothstep(0.0, 0.03, seam_x.min(seam_y));

                let h_val = (f1 * 0.65 + f2 * 0.35) * (0.4 + 0.6 * quilt);
                h_row[x] = h_val as f32;

                // Deep amber-gold Kapton polyimide metallic sheen
                let tint = 0.88 + 0.16 * f1;
                let idx = x * 3;
                alb_row[idx] = to_u8((0.94 * tint).clamp(0.0, 1.0));
                alb_row[idx + 1] = to_u8((0.68 * tint).clamp(0.0, 1.0));
                alb_row[idx + 2] = to_u8((0.16 * tint).clamp(0.0, 1.0));
            }
        });

    let normal = height_to_normal_rgb8(&height, size, size, 9.5, true, true);
    save_png_rgb8(&out_dir.join("kapton_foil_albedo.png"), size as u32, size as u32, &albedo);
    save_png_rgb8(&out_dir.join("kapton_foil_normal.png"), size as u32, size as u32, &normal);
}

/// Bakes 2K Triple-Junction GaAs Space Solar Array PBR (Albedo, Roughness, Normal)
pub fn bake_solar_array_pbr(out_dir: &Path, size: usize) {
    println!("[TEXGEN] Baking {}x{} Triple-Junction GaAs Solar Cell Array PBR...", size, size);
    let mut albedo = vec![0u8; size * size * 3];
    let mut rough = vec![0u8; size * size];
    let mut height = vec![0.0_f32; size * size];

    let cols = 16.0_f64;
    let rows = 32.0_f64;

    albedo
        .par_chunks_mut(size * 3)
        .zip(rough.par_chunks_mut(size))
        .zip(height.par_chunks_mut(size))
        .enumerate()
        .for_each(|(y, ((alb_row, rgh_row), h_row))| {
            let v = (y as f64 + 0.5) / (size as f64);
            let gy = v * rows;
            let ry = gy.floor() as i32;
            let fy = gy.fract();
            let d_gap_y = fy.min(1.0 - fy);

            for x in 0..size {
                let u = (x as f64 + 0.5) / (size as f64);
                let gx = u * cols;
                let rx = gx.floor() as i32;
                let fx = gx.fract();
                let d_gap_x = fx.min(1.0 - fx);

                let cell_id = hash2_f64(rx, ry);
                // Inter-cell dark frame gap + cropped octagonal cell corners
                let corner_cut = (fx - 0.5).abs() + (fy - 0.5).abs();
                let in_cell = d_gap_x > 0.045 && d_gap_y > 0.055 && corner_cut < 0.88;

                // Fine silver micro-busbar lines across wafer
                let is_busbar = in_cell && ((fx - 0.25).abs() < 0.012 || (fx - 0.75).abs() < 0.012);
                let is_finger = in_cell && ((fy * 12.0).fract() < 0.06);

                let (r, g, b, rgh, hv) = if !in_cell {
                    // Silver-titanium interconnect frame
                    (0.56, 0.58, 0.62, 0.32, 0.20)
                } else if is_busbar {
                    (0.84, 0.86, 0.90, 0.18, 0.92)
                } else if is_finger {
                    (0.28, 0.34, 0.52, 0.16, 0.86)
                } else {
                    // Deep anti-reflective indigo-cobalt photovoltaic silicon/GaAs
                    let v_tint = 0.88 + 0.24 * cell_id;
                    (0.028 * v_tint, 0.065 * v_tint, 0.22 * v_tint, 0.08, 0.82)
                };

                let idx = x * 3;
                alb_row[idx] = to_u8(r);
                alb_row[idx + 1] = to_u8(g);
                alb_row[idx + 2] = to_u8(b);
                rgh_row[x] = to_u8(rgh);
                h_row[x] = hv as f32;
            }
        });

    let normal = height_to_normal_rgb8(&height, size, size, 4.5, true, true);
    save_png_rgb8(&out_dir.join("solar_array_albedo.png"), size as u32, size as u32, &albedo);
    save_png_gray8(&out_dir.join("solar_array_roughness.png"), size as u32, size as u32, &rough);
    save_png_rgb8(&out_dir.join("solar_array_normal.png"), size as u32, size as u32, &normal);
}

/// Bakes 2K Martian EVA Spacesuit Orthofabric Ripstop Weave + Red Regolith Dust Staining
pub fn bake_eva_suit_fabric(out_dir: &Path, size: usize) {
    println!("[TEXGEN] Baking {}x{} EVA Spacesuit Orthofabric Ripstop + Mars Dust PBR...", size, size);
    let mut albedo = vec![0u8; size * size * 3];
    let mut height = vec![0.0_f32; size * size];

    albedo
        .par_chunks_mut(size * 3)
        .zip(height.par_chunks_mut(size))
        .enumerate()
        .for_each(|(y, (alb_row, h_row))| {
            let v = 1.0 - (y as f64 + 0.5) / (size as f64); // 0 = boot cuff, 1 = upper chest
            for x in 0..size {
                let u = (x as f64 + 0.5) / (size as f64);

                // Ripstop Kevlar/Nomex cross-hatch micro-weave
                let wx = ((u * 260.0).sin() * 0.5 + 0.5).powi(2);
                let wy = ((v * 260.0).sin() * 0.5 + 0.5).powi(2);
                let rip_x: f64 = if (u * 42.0).fract() < 0.08 { 0.35 } else { 0.0 };
                let rip_y: f64 = if (v * 42.0).fract() < 0.08 { 0.35 } else { 0.0 };
                let weave = 0.5 * (wx + wy) + (rip_x + rip_y).min(0.45);

                // Martian iron-oxide dust clings to lower suit knees & boots (v < 0.38)
                let dust_n = fbm3(u * 12.0, v * 12.0, 2.5, 4, 2.05, 0.52);
                let dust_mask = smoothstep(0.42, 0.05, v + (dust_n - 0.5) * 0.22);

                let r = lerp(0.86, 0.44, dust_mask * 0.72);
                let g = lerp(0.87, 0.19, dust_mask * 0.72);
                let b = lerp(0.89, 0.09, dust_mask * 0.72);

                let idx = x * 3;
                alb_row[idx] = to_u8(r);
                alb_row[idx + 1] = to_u8(g);
                alb_row[idx + 2] = to_u8(b);
                h_row[x] = (weave * 0.7 + dust_n * 0.18) as f32;
            }
        });

    let normal = height_to_normal_rgb8(&height, size, size, 3.8, true, true);
    save_png_rgb8(&out_dir.join("eva_fabric_albedo.png"), size as u32, size as u32, &albedo);
    save_png_rgb8(&out_dir.join("eva_fabric_normal.png"), size as u32, size as u32, &normal);
}


/// Bakes 2K Inflatable Kevlar-Vectran Mars Habitat Restraint Quilt PBR (Albedo + Normal)
/// Used on Chapter 5 Jezero Base Geodesic Habitat Dome & Pressurized Airlock Tunnel
pub fn bake_habitat_kevlar_pbr(out_dir: &Path, size: usize) {
    println!("[TEXGEN V9] Baking {}x{} Mars Habitat Kevlar-Vectran Restraint Quilt PBR...", size, size);
    let mut albedo = vec![0u8; size * size * 3];
    let mut height = vec![0.0_f32; size * size];

    albedo
        .par_chunks_mut(size * 3)
        .zip(height.par_chunks_mut(size))
        .enumerate()
        .for_each(|(y, (alb_row, h_row))| {
            let v = 1.0 - (y as f64 + 0.5) / (size as f64); // 0 = Martian ground base, 1 = dome apex
            let py = (v * 10.0).fract();
            let strap_y = smoothstep(0.055, 0.025, py.min(1.0 - py));
            let pillow_y = (py * std::f64::consts::PI).sin().powf(0.55);

            for x in 0..size {
                let u = (x as f64 + 0.5) / (size as f64);
                let px = (u * 16.0).fract();
                let strap_x = smoothstep(0.055, 0.025, px.min(1.0 - px));
                let pillow_x = (px * std::f64::consts::PI).sin().powf(0.55);

                let strap = strap_x.max(strap_y);
                let quilt_bulge = pillow_x * pillow_y * (1.0 - 0.65 * strap);
                let weave = (((u * 300.0).sin() * (v * 300.0).sin()) * 0.5 + 0.5) * 0.14;

                // Subtle red Martian dust settling on lower 28% of inflatable dome walls
                let dust_n = fbm3(u * 14.0, v * 14.0, 3.1, 4, 2.05, 0.52);
                let dust = smoothstep(0.32, 0.02, v + (dust_n - 0.5) * 0.18);

                // Off-white Beta-cloth thermal pillows + tan-gold Kevlar restraint straps
                let mut r = lerp(0.84, 0.72, strap);
                let mut g = lerp(0.83, 0.64, strap);
                let mut b = lerp(0.80, 0.48, strap);

                r = lerp(r, 0.48, dust * 0.65);
                g = lerp(g, 0.21, dust * 0.65);
                b = lerp(b, 0.10, dust * 0.65);

                let idx = x * 3;
                alb_row[idx] = to_u8(r);
                alb_row[idx + 1] = to_u8(g);
                alb_row[idx + 2] = to_u8(b);
                h_row[x] = (quilt_bulge * 0.78 + strap * 0.25 + weave) as f32;
            }
        });

    let normal = height_to_normal_rgb8(&height, size, size, 6.2, true, false);
    save_png_rgb8(&out_dir.join("habitat_kevlar_albedo.png"), size as u32, size as u32, &albedo);
    save_png_rgb8(&out_dir.join("habitat_kevlar_normal.png"), size as u32, size as u32, &normal);
}
