/// Physically-Based Multi-Element Panavision 65mm Anamorphic Lens Flare & Ghosting Engine.
/// Simulates internal reflections across multi-coated glass lens elements:
///   1. Point-symmetric optical iris ghosts mirrored through the optical center (0.5, 0.5)
///   2. Spectral anti-reflective coating dispersion tints (cyan, violet, warm amber)
///   3. Signature Panavision cylindrical anamorphic horizontal cyan streak across intense peaks
use rayon::prelude::*;

#[inline]
fn sample_bilinear(buf: &[[f32; 3]], w: usize, h: usize, u: f32, v: f32) -> [f32; 3] {
    if u <= 0.0 || u >= 1.0 || v <= 0.0 || v >= 1.0 {
        return [0.0, 0.0, 0.0];
    }
    let fx = u * ((w - 1) as f32);
    let fy = v * ((h - 1) as f32);
    let x0 = fx.floor() as usize;
    let y0 = fy.floor() as usize;
    let x1 = (x0 + 1).min(w - 1);
    let y1 = (y0 + 1).min(h - 1);
    let tx = fx - (x0 as f32);
    let ty = fy - (y0 as f32);

    let p00 = buf[y0 * w + x0];
    let p10 = buf[y0 * w + x1];
    let p01 = buf[y1 * w + x0];
    let p11 = buf[y1 * w + x1];

    let mut out = [0.0_f32; 3];
    for c in 0..3 {
        let a = p00[c] * (1.0 - tx) + p10[c] * tx;
        let b = p01[c] * (1.0 - tx) + p11[c] * tx;
        out[c] = a * (1.0 - ty) + b * ty;
    }
    out
}

/// Applies optical multi-element lens ghosts and anamorphic streak in linear light space
pub fn apply_anamorphic_lens_flare(
    img: &mut [[f32; 3]],
    w: usize,
    h: usize,
    threshold: f32,
    strength: f32,
) {
    if strength <= 0.001 || w < 16 || h < 16 {
        return;
    }

    // 1. Downsample 4x into bright feature buffer (fast + naturally softens optical reflections)
    let dw = (w / 4).max(4);
    let dh = (h / 4).max(4);
    let mut feat = vec![[0.0_f32; 3]; dw * dh];

    feat.par_chunks_mut(dw).enumerate().for_each(|(dy, row)| {
        let sy0 = (dy * 4).min(h - 1);
        let sy1 = (sy0 + 4).min(h);
        for dx in 0..dw {
            let sx0 = (dx * 4).min(w - 1);
            let sx1 = (sx0 + 4).min(w);
            let mut acc = [0.0_f32; 3];
            let mut cnt = 0.0_f32;
            for sy in sy0..sy1 {
                for sx in sx0..sx1 {
                    let p = img[sy * w + sx];
                    let lum = 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2];
                    if lum > threshold {
                        let excess = (lum - threshold) / lum.max(1e-5);
                        acc[0] += p[0] * excess;
                        acc[1] += p[1] * excess;
                        acc[2] += p[2] * excess;
                    }
                    cnt += 1.0;
                }
            }
            let inv = 1.0 / cnt.max(1.0);
            row[dx] = [acc[0] * inv, acc[1] * inv, acc[2] * inv];
        }
    });

    // 2. Wide Horizontal Panavision Anamorphic Streak Pass (pure 1D horizontal blur on bright peaks)
    let streak_rad = (dw / 9).clamp(6, 56) as isize;
    let mut streak = vec![[0.0_f32; 3]; dw * dh];
    streak.par_chunks_mut(dw).enumerate().for_each(|(y, row)| {
        let base = y * dw;
        for x in 0..dw {
            let mut acc = [0.0_f32; 3];
            let mut wsum = 0.0_f32;
            for ox in -streak_rad..=streak_rad {
                let sx = (x as isize + ox).clamp(0, (dw as isize) - 1) as usize;
                let d = (ox.abs() as f32) / (streak_rad as f32);
                // Exponential optical streak falloff
                let wt = (-d * 3.8).exp();
                let p = feat[base + sx];
                acc[0] += p[0] * wt;
                acc[1] += p[1] * wt;
                acc[2] += p[2] * wt;
                wsum += wt;
            }
            let inv = 1.0 / wsum.max(1e-5);
            // Panavision coated glass shifts horizontal flare cool blue-cyan
            row[x] = [
                acc[0] * inv * 0.55,
                acc[1] * inv * 0.88,
                acc[2] * inv * 1.45,
            ];
        }
    });

    // 3. Multi-Element Ghost Mirroring across Optical Axis (6 virtual lens bounce elements)
    // Each tuple: (scale_factor_from_center, weight, [R_tint, G_tint, B_tint])
    const GHOSTS: &[(f32, f32, [f32; 3])] = &[
        (-0.55, 0.32, [0.45, 0.85, 1.25]), // Primary coated cyan reflection
        (-1.15, 0.24, [1.10, 0.62, 0.95]), // Secondary magenta internal bounce
        (-1.85, 0.16, [1.20, 0.82, 0.42]), // Warm amber rear-element ghost
        (0.62,  0.18, [0.55, 0.95, 1.15]), // Forward subtle halo ring
        (-0.28, 0.22, [0.85, 1.05, 0.90]), // Close axial soft disc
    ];

    let inv_w = 1.0 / (w as f32);
    let inv_h = 1.0 / (h as f32);

    img.par_chunks_mut(w).enumerate().for_each(|(y, row)| {
        let v = (y as f32 + 0.5) * inv_h;
        let dv = v - 0.5;
        for (x, px) in row.iter_mut().enumerate() {
            let u = (x as f32 + 0.5) * inv_w;
            let du = u - 0.5;

            // Radial falloff suppresses harsh artificial ghost clipping at frame corners
            let r_edge = (du * du + dv * dv).sqrt();
            let edge_atten = (1.0 - (r_edge / 0.78).powi(3)).clamp(0.0, 1.0);

            // Add anamorphic blue-cyan horizontal streak
            let st = sample_bilinear(&streak, dw, dh, u, v);
            let mut fr = st[0] * 0.48;
            let mut fg = st[1] * 0.48;
            let mut fb = st[2] * 0.48;

            // Accumulate point-symmetric internal lens ghosts with subtle chromatic radial dispersion
            for &(scale, wt, tint) in GHOSTS {
                let gu_r = 0.5 + du * (scale * 0.985);
                let gv_r = 0.5 + dv * (scale * 0.985);
                let gu_g = 0.5 + du * scale;
                let gv_g = 0.5 + dv * scale;
                let gu_b = 0.5 + du * (scale * 1.018);
                let gv_b = 0.5 + dv * (scale * 1.018);

                let sr = sample_bilinear(&feat, dw, dh, gu_r, gv_r)[0];
                let sg = sample_bilinear(&feat, dw, dh, gu_g, gv_g)[1];
                let sb = sample_bilinear(&feat, dw, dh, gu_b, gv_b)[2];

                let w_eff = wt * edge_atten;
                fr += sr * tint[0] * w_eff;
                fg += sg * tint[1] * w_eff;
                fb += sb * tint[2] * w_eff;
            }

            px[0] += fr * strength;
            px[1] += fg * strength;
            px[2] += fb * strength;
        }
    });
}
