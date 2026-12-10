use crate::io_formats::{height_to_normal_rgb8, save_png_gray16, save_png_gray8, save_png_rgb8};
use crate::noise::{fbm3, hash_u64, lerp, ridged3, smoothstep, to_u8, warped_fbm3};
use rayon::prelude::*;
use std::path::Path;

struct MicroCrater {
    cx: f64,
    cy: f64,
    rad: f64,
    depth: f64,
}

/// Evaluates physically sculpted Jezero Crater Western Delta elevation at normalized (u, v) in [0, 1]
#[inline]
fn eval_jezero_height(u: f64, v: f64, micro_craters: &[MicroCrater]) -> (f64, f64, f64) {
    // Centered coordinates in [-1, 1] covering 1800m x 1800m landing zone
    let x = (u - 0.5) * 2.0;
    let y = (v - 0.5) * 2.0;
    let r = (x * x + y * y).sqrt();

    // Graded 42m radius outpost pad at center (r < 0.048 of 900m half-width) for ARES-IX + Habitat + Rover + EVA
    let pad_blend = smoothstep(0.046, 0.125, r);

    // 1. Terraced Jezero Crater Rim & Sedimentary Delta Mesas
    let rim_raw = ((r - 0.22).max(0.0) / 0.78).powf(1.85) * 0.62;
    let step_h = 0.075;
    let terrace = (rim_raw / step_h).floor() * step_h + ((rim_raw % step_h) / step_h).powf(1.55) * step_h;
    let rim = lerp(rim_raw, terrace, 0.45);

    // 2. Ancient Braided River Paleochannel meandering past landing pad
    let ch1_y = 0.14 * (x * 4.2).sin() + 0.24;
    let ch2_y = 0.11 * (x * 5.6 + 1.4).sin() + 0.34;
    let d_ch1 = (y - ch1_y).abs();
    let d_ch2 = (y - ch2_y).abs();
    let river = -0.11 * (-((d_ch1 / 0.055).powi(2))).exp() * pad_blend
        - 0.065 * (-((d_ch2 / 0.038).powi(2))).exp() * pad_blend;

    // 3. Fractured Bedrock Ridges + Sedimentary Delta Lobes
    let ridges = ridged3(x * 3.8 + 1.2, y * 3.8 - 0.7, 0.5, 5) * 0.24 * pad_blend;
    let macro_n = warped_fbm3(x * 4.5, y * 4.5, 1.3, 5, 0.45);

    // 4. Wind-Carved Aeolian Sand Mega-Ripples (dominant Martian cross-wind direction)
    let wind_coord = (x * 42.0 + y * 26.0) + fbm3(x * 12.0, y * 12.0, 2.1, 3, 2.0, 0.5) * 3.8;
    let ripple = (wind_coord.sin() * 0.5 + 0.5).powf(1.4) * 0.012 * pad_blend;

    // 5. Scattered local Martian impact pockmarks (10m..90m craters)
    let mut crater_h = 0.0;
    for mc in micro_craters {
        let dx = x - mc.cx;
        let dy = y - mc.cy;
        let d2 = dx * dx + dy * dy;
        let r2 = mc.rad * mc.rad;
        if d2 < r2 * 2.6 {
            let rn = (d2 / r2).sqrt();
            if rn < 0.85 {
                crater_h -= mc.depth * (1.0 - (rn / 0.85).powi(2));
            } else {
                crater_h += mc.depth * 0.32 * (-(((rn - 0.98) / 0.22).powi(2))).exp();
            }
        }
    }

    let h_total = (0.18 + rim + ridges + river + (macro_n - 0.5) * 0.08 * pad_blend + ripple + crater_h)
        .clamp(0.0, 1.0);
    (h_total, ripple / 0.012, macro_n)
}

/// Bakes Chapters 4 & 5 Jezero Crater 16-bit DEM + 4K Geological Albedo, Normal & Roughness
pub fn bake_jezero_terrain_pbr(out_dir: &Path, dem_size: usize, pbr_size: usize) {
    println!(
        "[TEXGEN] Baking Jezero Crater {}x{} 16-bit DEM + {}x{} Geological PBR...",
        dem_size, dem_size, pbr_size, pbr_size
    );

    // Pre-generate 95 local Martian crater pockmarks avoiding center landing pad
    let mut micro_craters = Vec::with_capacity(95);
    for i in 0..95u64 {
        let rx = (hash_u64(i * 3 + 501) >> 11) as f64 / ((1u64 << 53) as f64) * 1.8 - 0.9;
        let ry = (hash_u64(i * 3 + 502) >> 11) as f64 / ((1u64 << 53) as f64) * 1.8 - 0.9;
        let rr = (hash_u64(i * 3 + 503) >> 11) as f64 / ((1u64 << 53) as f64);
        if rx * rx + ry * ry < 0.065 {
            continue; // keep landing zone clear
        }
        let rad = 0.014 + rr.powf(2.6) * 0.075;
        micro_craters.push(MicroCrater {
            cx: rx,
            cy: ry,
            rad,
            depth: 0.015 + rad * 0.45,
        });
    }

    // 1. Bake True 16-bit Grayscale Heightmap DEM for Blender Displace Modifier
    let mut dem_u16 = vec![0u16; dem_size * dem_size];
    dem_u16.par_chunks_mut(dem_size).enumerate().for_each(|(y, row)| {
        let v = 1.0 - (y as f64 + 0.5) / (dem_size as f64);
        for (x, px) in row.iter_mut().enumerate() {
            let u = (x as f64 + 0.5) / (dem_size as f64);
            let (h, _, _) = eval_jezero_height(u, v, &micro_craters);
            *px = (h * 65535.0 + 0.5).clamp(0.0, 65535.0) as u16;
        }
    });
    save_png_gray16(
        &out_dir.join("jezero_height16.png"),
        dem_size as u32,
        dem_size as u32,
        &dem_u16,
    );

    // 2. Bake 4K PBR Height, Albedo, Roughness & Slope-Driven Sedimentary Strata
    let mut h_pbr = vec![0.0_f32; pbr_size * pbr_size];
    let mut macro_buf = vec![0.0_f32; pbr_size * pbr_size];
    let mut ripple_buf = vec![0.0_f32; pbr_size * pbr_size];

    h_pbr
        .par_chunks_mut(pbr_size)
        .zip(macro_buf.par_chunks_mut(pbr_size))
        .zip(ripple_buf.par_chunks_mut(pbr_size))
        .enumerate()
        .for_each(|(y, ((h_row, m_row), r_row))| {
            let v = 1.0 - (y as f64 + 0.5) / (pbr_size as f64);
            for x in 0..pbr_size {
                let u = (x as f64 + 0.5) / (pbr_size as f64);
                let (h, rip, mac) = eval_jezero_height(u, v, &micro_craters);
                // Add fine rocky pebble grit directly into 4K normal heightfield
                let grit = fbm3(u * 190.0, v * 190.0, 4.2, 3, 2.1, 0.55) * 0.0045;
                h_row[x] = (h + grit) as f32;
                m_row[x] = mac as f32;
                r_row[x] = rip as f32;
            }
        });

    let mut albedo = vec![0u8; pbr_size * pbr_size * 3];
    let mut rough = vec![0u8; pbr_size * pbr_size];

    albedo
        .par_chunks_mut(pbr_size * 3)
        .zip(rough.par_chunks_mut(pbr_size))
        .enumerate()
        .for_each(|(y, (alb_row, rgh_row))| {
            let v = 1.0 - (y as f64 + 0.5) / (pbr_size as f64);
            let ym = y.saturating_sub(1);
            let yp = (y + 1).min(pbr_size - 1);
            for x in 0..pbr_size {
                let u = (x as f64 + 0.5) / (pbr_size as f64);
                let xm = x.saturating_sub(1);
                let xp = (x + 1).min(pbr_size - 1);

                let idx_c = y * pbr_size + x;
                let h = h_pbr[idx_c] as f64;
                let dx = (h_pbr[y * pbr_size + xp] - h_pbr[y * pbr_size + xm]) as f64 * (pbr_size as f64 * 0.5);
                let dy = (h_pbr[yp * pbr_size + x] - h_pbr[ym * pbr_size + x]) as f64 * (pbr_size as f64 * 0.5);
                let slope = (dx * dx + dy * dy).sqrt();

                let mac = macro_buf[idx_c] as f64;
                let rip = ripple_buf[idx_c] as f64;

                // Steep delta cliffs expose dark stratified sedimentary bedrock!
                let cliff_mask = smoothstep(0.65, 2.4, slope);
                let strata = ((h * 68.0 + mac * 2.5).sin() * 0.5 + 0.5).powf(1.3);

                // Dark basalt sand settles in ripple troughs & paleochannels; bright ochre hematite on crests
                let sand_dark = smoothstep(0.55, 0.25, mac) * 0.65 + (1.0 - rip) * 0.22;

                let mut r = lerp(0.46, 0.14, sand_dark.clamp(0.0, 1.0));
                let mut g = lerp(0.185, 0.062, sand_dark.clamp(0.0, 1.0));
                let mut b = lerp(0.082, 0.036, sand_dark.clamp(0.0, 1.0));

                // Exposed sedimentary cliff bands (tan mudstone alternating with dark basaltic layers)
                let rock_r = lerp(0.11, 0.34, strata);
                let rock_g = lerp(0.068, 0.19, strata);
                let rock_b = lerp(0.052, 0.12, strata);
                r = lerp(r, rock_r, cliff_mask);
                g = lerp(g, rock_g, cliff_mask);
                b = lerp(b, rock_b, cliff_mask);

                // Subtle blast-scoured dark basalt ring around the landing pad center
                let rx = (u - 0.5) * 2.0;
                let ry = (v - 0.5) * 2.0;
                let r_pad = (rx * rx + ry * ry).sqrt();
                let scour = (-((r_pad / 0.032).powi(2))).exp() * 0.45;
                r = lerp(r, 0.10, scour);
                g = lerp(g, 0.055, scour);
                b = lerp(b, 0.042, scour);

                let i3 = x * 3;
                alb_row[i3] = to_u8(r);
                alb_row[i3 + 1] = to_u8(g);
                alb_row[i3 + 2] = to_u8(b);

                rgh_row[x] = to_u8(lerp(0.94, 0.72, cliff_mask));
            }
        });

    let normal = height_to_normal_rgb8(&h_pbr, pbr_size, pbr_size, 18.0, false, false);
    save_png_rgb8(&out_dir.join("jezero_albedo.png"), pbr_size as u32, pbr_size as u32, &albedo);
    save_png_gray8(&out_dir.join("jezero_roughness.png"), pbr_size as u32, pbr_size as u32, &rough);
    save_png_rgb8(&out_dir.join("jezero_normal.png"), pbr_size as u32, pbr_size as u32, &normal);
}
