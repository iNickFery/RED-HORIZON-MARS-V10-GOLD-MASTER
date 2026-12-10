/// Physical Kodak 65mm Film Emulsion Halation Engine.
/// Bright light (plasma, Raptor shock diamonds, solar glints) penetrates the emulsion layers,
/// bounces off the film base, and scatters back into the red-sensitive layer as a wide warm crimson halo.
use rayon::prelude::*;

fn gaussian_kernel(radius: usize, sigma: f32) -> Vec<f32> {
    let mut k = vec![0.0_f32; radius * 2 + 1];
    let mut sum = 0.0_f32;
    let inv2s2 = 1.0 / (2.0 * sigma * sigma);
    for i in -(radius as isize)..=(radius as isize) {
        let v = (-(i * i) as f32 * inv2s2).exp();
        k[(i + radius as isize) as usize] = v;
        sum += v;
    }
    for v in &mut k {
        *v /= sum;
    }
    k
}

/// Separable horizontal + vertical parallel Gaussian blur on a 1-channel float buffer
fn blur_1ch(src: &[f32], w: usize, h: usize, radius: usize, sigma: f32) -> Vec<f32> {
    let k = gaussian_kernel(radius, sigma);
    let mut tmp = vec![0.0_f32; w * h];
    let mut dst = vec![0.0_f32; w * h];
    let r = radius as isize;

    // Horizontal pass
    tmp.par_chunks_mut(w).enumerate().for_each(|(y, row)| {
        let base = y * w;
        for x in 0..w {
            let mut acc = 0.0_f32;
            for (ki, &kw) in k.iter().enumerate() {
                let sx = (x as isize + ki as isize - r).clamp(0, (w as isize) - 1) as usize;
                acc += src[base + sx] * kw;
            }
            row[x] = acc;
        }
    });

    // Vertical pass
    dst.par_chunks_mut(w).enumerate().for_each(|(y, row)| {
        for x in 0..w {
            let mut acc = 0.0_f32;
            for (ki, &kw) in k.iter().enumerate() {
                let sy = (y as isize + ki as isize - r).clamp(0, (h as isize) - 1) as usize;
                acc += tmp[sy * w + x] * kw;
            }
            row[x] = acc;
        }
    });

    dst
}

/// Computes optical red-orange emulsion halation and adds it in linear light space
pub fn apply_film_halation(img: &mut [[f32; 3]], w: usize, h: usize, threshold: f32, intensity: f32) {
    // Extract excess luminance above threshold
    let bright: Vec<f32> = img
        .par_iter()
        .map(|px| {
            let lum = 0.2126 * px[0] + 0.7152 * px[1] + 0.0722 * px[2];
            (lum - threshold).max(0.0).powf(1.25)
        })
        .collect();

    // Two-scale optical scatter: tight inner crimson fringe + wide atmospheric red-amber bloom
    let rad_tight = ((w as f32) * 0.0055).round().clamp(4.0, 14.0) as usize;
    let rad_wide = ((w as f32) * 0.016).round().clamp(10.0, 34.0) as usize;

    let glow_tight = blur_1ch(&bright, w, h, rad_tight, rad_tight as f32 * 0.42);
    let glow_wide = blur_1ch(&bright, w, h, rad_wide, rad_wide as f32 * 0.45);

    img.par_iter_mut()
        .zip(glow_tight.par_iter())
        .zip(glow_wide.par_iter())
        .for_each(|((px, &gt), &gw)| {
            let halo = (gt * 0.65 + gw * 0.45) * intensity;
            // True Kodak halation spectrum: strong deep red, subtle warm orange, minimal blue
            px[0] += halo * 1.00;
            px[1] += halo * 0.24;
            px[2] += halo * 0.04;
        });
}
