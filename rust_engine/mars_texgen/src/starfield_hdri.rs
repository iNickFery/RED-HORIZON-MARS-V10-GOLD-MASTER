use crate::io_formats::save_radiance_hdr;
use crate::noise::{blackbody_rgb, fbm3, hash_u64, ridged3};
use rayon::prelude::*;
use std::f64::consts::{PI, TAU};
use std::path::Path;

pub fn bake_starfield_hdri(out_dir: &Path, w: usize, h: usize) {
    println!("[TEXGEN] Baking {}x{} 32-bit Float Radiance Starfield & Milky Way HDRI...", w, h);

    // Tilt Galactic Plane by 62.87 deg relative to Ecliptic (realistic solar system sky orientation)
    let tilt = 62.87_f64.to_radians();
    let cos_t = tilt.cos();
    let sin_t = tilt.sin();

    // 1. Parallel background Milky Way galactic band, dark Great Rift dust lanes & faint nebulae
    let mut img: Vec<[f32; 3]> = vec![[0.0, 0.0, 0.0]; w * h];
    img.par_chunks_mut(w).enumerate().for_each(|(y, row)| {
        let v = (y as f64 + 0.5) / (h as f64);
        let theta = v * PI;
        let sin_th = theta.sin();
        let cos_th = theta.cos();

        for (x, px) in row.iter_mut().enumerate() {
            let u = (x as f64 + 0.5) / (w as f64);
            let phi = u * TAU;

            // Unit direction on celestial sphere
            let dx = sin_th * phi.cos();
            let dy = sin_th * phi.sin();
            let dz = cos_th;

            // Rotate into Galactic coordinates
            let gx = dx;
            let gy = dy * cos_t - dz * sin_t;
            let gz = dy * sin_t + dz * cos_t;

            // Galactic band Gaussian envelope (thin luminous disk + core bulge near gx > 0)
            let band = (-((gz / 0.145).powi(2))).exp();
            let core_bulge = (-(((gx - 0.85).powi(2) + gy.powi(2) * 1.6 + gz.powi(2) * 5.0) / 0.28)).exp();

            if band > 0.004 || core_bulge > 0.004 {
                let cloud = fbm3(gx * 4.5, gy * 4.5, gz * 6.5, 5, 2.08, 0.54);
                let rift = ridged3(gx * 7.2 + 4.1, gy * 7.2, gz * 10.5, 4);
                // Great Rift dark interstellar dust absorbs light near galactic equator
                let dust_absorb = 1.0 - 0.82 * rift * (-((gz / 0.055).powi(2))).exp();

                let mw_lum = ((band * 0.055 * cloud.powf(1.8)) + (core_bulge * 0.085 * cloud)) * dust_absorb;
                // Subtle H-alpha emission knots
                let h_alpha = fbm3(gx * 12.0 - 2.0, gy * 12.0, gz * 14.0, 3, 2.1, 0.5);
                let pink = (h_alpha - 0.62).max(0.0) * band * 0.09 * dust_absorb;

                let r = (mw_lum * 0.92 + pink * 1.45) as f32;
                let g = (mw_lum * 0.95 + pink * 0.42) as f32;
                let b = (mw_lum * 1.15 + pink * 0.68) as f32;
                *px = [r, g, b];
            }
        }
    });

    // 2. Deposit 55,000 physically distributed Planck Blackbody HDR stars with Airy-like PSF splatting
    let n_stars: u64 = 55_000;
    for s in 0..n_stars {
        let r1 = (hash_u64(s * 3 + 1) >> 11) as f64 / ((1u64 << 53) as f64);
        let r2 = (hash_u64(s * 3 + 2) >> 11) as f64 / ((1u64 << 53) as f64);
        let r3 = (hash_u64(s * 3 + 3) >> 11) as f64 / ((1u64 << 53) as f64);
        let r4 = (hash_u64(s * 3 + 100_007) >> 11) as f64 / ((1u64 << 53) as f64);

        // 45% concentrated near Galactic Plane, 55% isotropic celestial sphere
        let (gx, gy, gz) = if s % 20 < 9 {
            let lon = r1 * TAU;
            let lat = (r2 * 2.0 - 1.0).powi(3) * 0.45;
            (lat.cos() * lon.cos(), lat.cos() * lon.sin(), lat.sin())
        } else {
            let lon = r1 * TAU;
            let z = r2 * 2.0 - 1.0;
            let rad = (1.0 - z * z).max(0.0).sqrt();
            (rad * lon.cos(), rad * lon.sin(), z)
        };

        // Inverse-rotate from Galactic back to Ecliptic
        let dx = gx;
        let dy = gy * cos_t + gz * sin_t;
        let dz = -gy * sin_t + gz * cos_t;

        let theta = dz.clamp(-1.0, 1.0).acos();
        let mut phi = dy.atan2(dx);
        if phi < 0.0 {
            phi += TAU;
        }

        let fx = (phi / TAU) * (w as f64);
        let fy = (theta / PI) * (h as f64);

        // Power-law astrophysical magnitude distribution: rare Mag 0..1 hero stars hit HDR 25..42!
        let lum = if r3 > 0.997 {
            16.0 + (r3 - 0.997) / 0.003 * 28.0
        } else if r3 > 0.975 {
            3.5 + ((r3 - 0.975) / 0.022).powi(2) * 11.0
        } else {
            0.18 + r3.powf(5.5) * 3.2
        } as f32;

        // Spectral class distribution (M/K amber -> G/F solar white -> A/B/O blue giants)
        let temp_k = if r4 < 0.18 {
            3200.0 + r4 / 0.18 * 1400.0
        } else if r4 < 0.72 {
            4800.0 + (r4 - 0.18) / 0.54 * 2600.0
        } else {
            7600.0 + (r4 - 0.72) / 0.28 * 18000.0
        };
        let col = blackbody_rgb(temp_k);

        // Anti-aliased Gaussian star kernel (radius scales with HDR magnitude)
        let rad_px: i32 = if lum > 12.0 { 3 } else if lum > 3.0 { 2 } else { 1 };
        let sigma = if lum > 12.0 { 0.95 } else { 0.62 };
        let cx = fx.floor() as i32;
        let cy = fy.floor() as i32;

        for oy in -rad_px..=rad_px {
            let py = (cy + oy).clamp(0, (h as i32) - 1) as usize;
            for ox in -rad_px..=rad_px {
                let px = (cx + ox).rem_euclid(w as i32) as usize;
                let d2 = ((cx + ox) as f64 + 0.5 - fx).powi(2) + ((cy + oy) as f64 + 0.5 - fy).powi(2);
                let wgt = (-d2 / (2.0 * sigma * sigma)).exp() as f32;
                let idx = py * w + px;
                img[idx][0] += col[0] * lum * wgt;
                img[idx][1] += col[1] * lum * wgt;
                img[idx][2] += col[2] * lum * wgt;
            }
        }
    }

    save_radiance_hdr(&out_dir.join("starfield_milkyway.hdr"), w, h, &img);
}
