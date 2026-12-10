/// Compressible Gas Dynamics & 3D Aerothermodynamic Math Library
/// Covers Martian CO2 (gamma = 1.294) hypersonic shock relations & Methalox (gamma = 1.21) plumes.

pub const GAMMA_MARS_CO2: f64 = 1.294;
pub const GAMMA_METHALOX: f64 = 1.210;

#[inline]
pub fn smoothstep(edge0: f64, edge1: f64, x: f64) -> f64 {
    let t = ((x - edge0) / (edge1 - edge0)).clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

#[inline]
pub fn lerp(a: f64, b: f64, t: f64) -> f64 {
    a + (b - a) * t
}

/// Rankine-Hugoniot Normal Shock Density Compression Ratio rho2 / rho1
#[inline]
pub fn rh_density_ratio(mach: f64, gamma: f64) -> f64 {
    let m2 = mach * mach;
    ((gamma + 1.0) * m2) / ((gamma - 1.0) * m2 + 2.0)
}

/// Rankine-Hugoniot Normal Shock Static Temperature Ratio T2 / T1
#[inline]
pub fn rh_temp_ratio(mach: f64, gamma: f64) -> f64 {
    let m2 = mach * mach;
    let p_ratio = 1.0 + (2.0 * gamma / (gamma + 1.0)) * (m2 - 1.0);
    p_ratio / rh_density_ratio(mach, gamma)
}

/// Billig's (1967) Empirical Hypersonic Detached Bow-Shock Standoff Distance delta / R_n
#[inline]
pub fn billig_standoff_ratio(mach: f64) -> f64 {
    0.143 * (3.24 / (mach * mach).max(1.1)).exp()
}

/// Pack's (1950) Supersonic Jet Shock-Diamond Cell Wavelength lambda / D_e
#[inline]
pub fn pack_shock_cell_length(mach_jet: f64, nozzle_diam: f64) -> f64 {
    1.306 * nozzle_diam * (mach_jet * mach_jet - 1.0).max(0.1).sqrt()
}

#[inline]
fn hash_u64(mut x: u64) -> u64 {
    x ^= x >> 30;
    x = x.wrapping_mul(0xbf58_476d_1ce4_e5b9);
    x ^= x >> 27;
    x = x.wrapping_mul(0x94d0_49bb_1331_11eb);
    x ^ (x >> 31)
}

#[inline]
fn hash3(x: i32, y: i32, z: i32) -> f64 {
    let h = hash_u64(
        (x as u64).wrapping_mul(0x9e37_79b9_7f4a_7c15)
            ^ (y as u64).wrapping_mul(0xbf58_476d_1ce4_e5b9)
            ^ (z as u64).wrapping_mul(0x94d0_49bb_1331_11eb),
    );
    (h >> 11) as f64 * (1.0 / ((1u64 << 53) as f64))
}

#[inline]
fn fade(t: f64) -> f64 {
    t * t * t * (t * (t * 6.0 - 15.0) + 10.0)
}

#[inline]
pub fn noise3(x: f64, y: f64, z: f64) -> f64 {
    let xi = x.floor() as i32;
    let yi = y.floor() as i32;
    let zi = z.floor() as i32;
    let xf = fade(x - xi as f64);
    let yf = fade(y - yi as f64);
    let zf = fade(z - zi as f64);

    let c000 = hash3(xi, yi, zi);
    let c100 = hash3(xi + 1, yi, zi);
    let c010 = hash3(xi, yi + 1, zi);
    let c110 = hash3(xi + 1, yi + 1, zi);
    let c001 = hash3(xi, yi, zi + 1);
    let c101 = hash3(xi + 1, yi, zi + 1);
    let c011 = hash3(xi, yi + 1, zi + 1);
    let c111 = hash3(xi + 1, yi + 1, zi + 1);

    let x00 = lerp(c000, c100, xf);
    let x10 = lerp(c010, c110, xf);
    let x01 = lerp(c001, c101, xf);
    let x11 = lerp(c011, c111, xf);
    lerp(lerp(x00, x10, yf), lerp(x01, x11, yf), zf)
}

#[inline]
pub fn fbm3(mut x: f64, mut y: f64, mut z: f64, octaves: u32) -> f64 {
    let mut sum = 0.0;
    let mut amp = 0.5;
    let mut norm = 0.0;
    for _ in 0..octaves {
        sum += amp * noise3(x, y, z);
        norm += amp;
        x = x * 2.08 + 13.7;
        y = y * 2.08 - 7.3;
        z = z * 2.08 + 5.1;
        amp *= 0.5;
    }
    sum / norm
}

#[inline]
pub fn ridged3(mut x: f64, mut y: f64, mut z: f64, octaves: u32) -> f64 {
    let mut sum = 0.0;
    let mut amp = 0.5;
    let mut norm = 0.0;
    for _ in 0..octaves {
        let n = 1.0 - (2.0 * noise3(x, y, z) - 1.0).abs();
        sum += n * n * amp;
        norm += amp;
        x = x * 2.1 + 9.1;
        y = y * 2.1 + 17.4;
        z = z * 2.1 - 6.3;
        amp *= 0.5;
    }
    (sum / norm).clamp(0.0, 1.0)
}
