/// Organic ISO 500T 65mm Photochemical Film Grain Generator.
/// Luminance-weighted silver-halide grain response (peaks in midtones, vanishes in clipped highlights
/// and prevents 8/10-bit dark-sky gradient banding in deep space).

#[inline]
fn hash_u64(mut x: u64) -> u64 {
    x ^= x >> 30;
    x = x.wrapping_mul(0xbf58_476d_1ce4_e5b9);
    x ^= x >> 27;
    x = x.wrapping_mul(0x94d0_49bb_1331_11eb);
    x ^ (x >> 31)
}

#[inline]
fn rand_signed(x: usize, y: usize, seed: u64) -> f32 {
    let h = hash_u64(
        (x as u64).wrapping_mul(0x9e37_79b9_7f4a_7c15)
            ^ (y as u64).wrapping_mul(0xbf58_476d_1ce4_e5b9)
            ^ seed,
    );
    let u = (h >> 40) as f32 * (1.0 / ((1u32 << 24) as f32));
    u * 2.0 - 1.0
}

/// Adds realistic luminance-weighted color + luma film grain in display-referred sRGB space
#[inline]
pub fn add_iso500_grain(px: [f32; 3], x: usize, y: usize, frame_seed: u64, strength: f32) -> [f32; 3] {
    let lum = (0.2126 * px[0] + 0.7152 * px[1] + 0.0722 * px[2]).clamp(0.0, 1.0);
    // Silver halide grain peaks in midtones (lum ~ 0.35), tapers cleanly in pure black & clipped highlights
    let bell = (4.0 * lum * (1.0 - lum)).powf(0.65) * 0.82 + 0.18 * (1.0 - lum);

    // 2x2 subtle clumping mimics physical 65mm film dye clouds (not harsh 1px digital static)
    let g_fine = rand_signed(x, y, frame_seed);
    let g_clump = rand_signed(x >> 1, y >> 1, frame_seed ^ 0xA5A5_5A5A);
    let luma_grain = (g_fine * 0.55 + g_clump * 0.45) * strength * bell;

    // Slight dye-layer chroma independence
    let cr = rand_signed(x, y, frame_seed ^ 0x1111_2222) * strength * 0.22 * bell;
    let cg = rand_signed(x, y, frame_seed ^ 0x3333_4444) * strength * 0.18 * bell;
    let cb = rand_signed(x, y, frame_seed ^ 0x5555_6666) * strength * 0.28 * bell;

    [
        (px[0] + luma_grain + cr).clamp(0.0, 1.0),
        (px[1] + luma_grain + cg).clamp(0.0, 1.0),
        (px[2] + luma_grain + cb).clamp(0.0, 1.0),
    ]
}
