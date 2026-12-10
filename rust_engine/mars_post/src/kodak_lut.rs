/// Kodak 2383 65mm Print Film Emulation + Anamorphic Vignette + Subtle Chromatic Edge Fringe.

#[inline]
fn srgb_to_linear(c: f32) -> f32 {
    if c <= 0.04045 {
        c / 12.92
    } else {
        ((c + 0.055) / 1.055).powf(2.4)
    }
}

#[inline]
fn linear_to_srgb(c: f32) -> f32 {
    let x = c.clamp(0.0, 1.0);
    if x <= 0.0031308 {
        x * 12.92
    } else {
        1.055 * x.powf(1.0 / 2.4) - 0.055
    }
}

/// Filmic S-curve with gentle Kodak shoulder rolloff & lifted space-shadow toe preservation
#[inline]
fn print_curve(x: f32) -> f32 {
    // Toe + contrast + soft highlight compression
    let t = x.max(0.0);
    let num = t * (2.51 * t + 0.03);
    let den = t * (2.43 * t + 0.59) + 0.14;
    let ace = (num / den).clamp(0.0, 1.0);
    // Blend 35% print curve with 65% clean AgX Cycles linear response so we never crush space stars
    (t / (1.0 + t * 0.22)).clamp(0.0, 1.0) * 0.68 + ace * 0.32
}

/// Applies Kodak 2383 split-tone print emulation in linear light space
#[inline]
pub fn apply_kodak_2383(px: [f32; 3], vignette_factor: f32) -> [f32; 3] {
    let mut r = px[0] * vignette_factor;
    let mut g = px[1] * vignette_factor;
    let mut b = px[2] * vignette_factor;

    let lum = (0.2126 * r + 0.7152 * g + 0.0722 * b).clamp(0.0, 4.0);

    // Subtle Kodak 2383 shadow-cool / highlight-warm photochemical split tone
    let shadow_w = (1.0 - (lum / 0.22).clamp(0.0, 1.0)).powi(2);
    let high_w = ((lum - 0.35) / 0.65).clamp(0.0, 1.0);

    // Cool cyan-slate deep space shadows; warm golden Kodak highlight rolloff
    r *= 1.0 - 0.035 * shadow_w + 0.030 * high_w;
    g *= 1.0 - 0.010 * shadow_w + 0.010 * high_w;
    b *= 1.0 + 0.045 * shadow_w - 0.025 * high_w;

    // Gentle Mars iron-oxide saturation richness without clipping blues
    let l2 = 0.2126 * r + 0.7152 * g + 0.0722 * b;
    let sat = 1.06;
    r = l2 + (r - l2) * sat;
    g = l2 + (g - l2) * sat;
    b = l2 + (b - l2) * sat;

    [
        linear_to_srgb(print_curve(r)),
        linear_to_srgb(print_curve(g)),
        linear_to_srgb(print_curve(b)),
    ]
}

#[inline]
pub fn decode_pixel_linear(r: f32, g: f32, b: f32) -> [f32; 3] {
    [srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b)]
}
