use std::f64::consts::TAU;

#[inline]
pub fn hash_u64(mut x: u64) -> u64 {
    x ^= x >> 30;
    x = x.wrapping_mul(0xbf58_476d_1ce4_e5b9);
    x ^= x >> 27;
    x = x.wrapping_mul(0x94d0_49bb_1331_11eb);
    x ^ (x >> 31)
}

#[inline]
pub fn hash3_f64(x: i32, y: i32, z: i32) -> f64 {
    let h = hash_u64(
        (x as u64).wrapping_mul(0x9e37_79b9_7f4a_7c15)
            ^ (y as u64).wrapping_mul(0xbf58_476d_1ce4_e5b9)
            ^ (z as u64).wrapping_mul(0x94d0_49bb_1331_11eb),
    );
    (h >> 11) as f64 * (1.0 / ((1u64 << 53) as f64))
}

#[inline]
pub fn hash2_f64(x: i32, y: i32) -> f64 {
    hash3_f64(x, y, 1337)
}

#[inline]
fn fade(t: f64) -> f64 {
    t * t * t * (t * (t * 6.0 - 15.0) + 10.0)
}

#[inline]
pub fn lerp(a: f64, b: f64, t: f64) -> f64 {
    a + (b - a) * t
}

#[inline]
pub fn smoothstep(edge0: f64, edge1: f64, x: f64) -> f64 {
    let t = ((x - edge0) / (edge1 - edge0)).clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

/// Smooth C2 3D value noise in [0.0, 1.0]
#[inline]
pub fn value_noise3(x: f64, y: f64, z: f64) -> f64 {
    let xi = x.floor() as i32;
    let yi = y.floor() as i32;
    let zi = z.floor() as i32;

    let xf = fade(x - (xi as f64));
    let yf = fade(y - (yi as f64));
    let zf = fade(z - (zi as f64));

    let c000 = hash3_f64(xi, yi, zi);
    let c100 = hash3_f64(xi + 1, yi, zi);
    let c010 = hash3_f64(xi, yi + 1, zi);
    let c110 = hash3_f64(xi + 1, yi + 1, zi);
    let c001 = hash3_f64(xi, yi, zi + 1);
    let c101 = hash3_f64(xi + 1, yi, zi + 1);
    let c011 = hash3_f64(xi, yi + 1, zi + 1);
    let c111 = hash3_f64(xi + 1, yi + 1, zi + 1);

    let x00 = lerp(c000, c100, xf);
    let x10 = lerp(c010, c110, xf);
    let x01 = lerp(c001, c101, xf);
    let x11 = lerp(c011, c111, xf);

    let y0 = lerp(x00, x10, yf);
    let y1 = lerp(x01, x11, yf);
    lerp(y0, y1, zf)
}

/// Multi-octave 3D Fractal Brownian Motion in [0.0, 1.0]
#[inline]
pub fn fbm3(mut x: f64, mut y: f64, mut z: f64, octaves: u32, lacunarity: f64, gain: f64) -> f64 {
    let mut sum = 0.0;
    let mut amp = 0.5;
    let mut norm = 0.0;
    for _ in 0..octaves {
        sum += amp * value_noise3(x, y, z);
        norm += amp;
        x = x * lacunarity + 17.13;
        y = y * lacunarity - 9.41;
        z = z * lacunarity + 5.77;
        amp *= gain;
    }
    sum / norm
}

/// Ridged Multifractal 3D noise for tectonic canyons, mountain ridges & craters
#[inline]
pub fn ridged3(mut x: f64, mut y: f64, mut z: f64, octaves: u32) -> f64 {
    let mut sum = 0.0;
    let mut amp = 0.5;
    let mut weight = 1.0;
    let mut norm = 0.0;
    for _ in 0..octaves {
        let mut n = 1.0 - (2.0 * value_noise3(x, y, z) - 1.0).abs();
        n = n * n * weight;
        weight = (n * 1.8).clamp(0.15, 1.0);
        sum += n * amp;
        norm += amp;
        x = x * 2.12 + 11.7;
        y = y * 2.12 + 23.3;
        z = z * 2.12 - 7.9;
        amp *= 0.5;
    }
    (sum / norm).clamp(0.0, 1.0)
}

/// Domain-warped 3D FBM for realistic continental drift, atmospheric cyclones & dust streaks
#[inline]
pub fn warped_fbm3(x: f64, y: f64, z: f64, octaves: u32, warp_amp: f64) -> f64 {
    let wx = fbm3(x + 3.1, y - 1.7, z + 2.3, 3, 2.0, 0.5) - 0.5;
    let wy = fbm3(x - 5.2, y + 4.8, z - 1.9, 3, 2.0, 0.5) - 0.5;
    let wz = fbm3(x + 1.4, y + 6.3, z - 4.1, 3, 2.0, 0.5) - 0.5;
    fbm3(
        x + warp_amp * wx,
        y + warp_amp * wy,
        z + warp_amp * wz,
        octaves,
        2.05,
        0.52,
    )
}

/// Cylindrically seamless FBM (periodic in u in [0,1], continuous along hull height v)
#[inline]
pub fn cyl_fbm(u: f64, v: f64, freq_u: f64, freq_v: f64, octaves: u32) -> f64 {
    let ang = u * TAU;
    let r = freq_u / TAU;
    fbm3(r * ang.cos(), r * ang.sin(), v * freq_v, octaves, 2.05, 0.52)
}

/// Planck Blackbody Color Temperature (K) -> Linear RGB (normalized to peak 1.0)
#[inline]
pub fn blackbody_rgb(temp_k: f64) -> [f32; 3] {
    let t = (temp_k.clamp(1800.0, 32000.0)) / 100.0;
    let r = if t <= 66.0 {
        255.0
    } else {
        (329.698_727_446 * (t - 60.0).powf(-0.133_204_759_2)).clamp(0.0, 255.0)
    };
    let g = if t <= 66.0 {
        (99.470_802_586_1 * t.ln() - 161.119_568_166_1).clamp(0.0, 255.0)
    } else {
        (288.122_169_528_3 * (t - 60.0).powf(-0.075_514_849_2)).clamp(0.0, 255.0)
    };
    let b = if t >= 66.0 {
        255.0
    } else if t <= 19.0 {
        0.0
    } else {
        (138.517_731_223_1 * (t - 10.0).ln() - 305.044_792_730_7).clamp(0.0, 255.0)
    };
    // Convert approximate sRGB to Linear for true HDR light emission
    [
        ((r / 255.0).powf(2.2)) as f32,
        ((g / 255.0).powf(2.2)) as f32,
        ((b / 255.0).powf(2.2)) as f32,
    ]
}

#[inline]
pub fn to_u8(v: f64) -> u8 {
    (v.clamp(0.0, 1.0) * 255.0 + 0.5) as u8
}
