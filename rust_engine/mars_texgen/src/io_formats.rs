use rayon::prelude::*;
use std::fs::File;
use std::io::{BufWriter, Write};
use std::path::Path;

pub fn save_png_rgb8(path: &Path, width: u32, height: u32, data: &[u8]) {
    let file = File::create(path).expect("Failed to create RGB8 PNG");
    let w = BufWriter::new(file);
    let mut encoder = png::Encoder::new(w, width, height);
    encoder.set_color(png::ColorType::Rgb);
    encoder.set_depth(png::BitDepth::Eight);
    encoder.set_compression(png::Compression::Fast);
    let mut writer = encoder.write_header().expect("Failed to write RGB8 PNG header");
    writer
        .write_image_data(data)
        .expect("Failed to write RGB8 PNG data");
}

pub fn save_png_gray8(path: &Path, width: u32, height: u32, data: &[u8]) {
    let file = File::create(path).expect("Failed to create Gray8 PNG");
    let w = BufWriter::new(file);
    let mut encoder = png::Encoder::new(w, width, height);
    encoder.set_color(png::ColorType::Grayscale);
    encoder.set_depth(png::BitDepth::Eight);
    encoder.set_compression(png::Compression::Fast);
    let mut writer = encoder
        .write_header()
        .expect("Failed to write Gray8 PNG header");
    writer
        .write_image_data(data)
        .expect("Failed to write Gray8 PNG data");
}

pub fn save_png_gray16(path: &Path, width: u32, height: u32, data_u16: &[u16]) {
    let mut bytes = Vec::with_capacity(data_u16.len() * 2);
    for &v in data_u16 {
        bytes.extend_from_slice(&v.to_be_bytes());
    }
    let file = File::create(path).expect("Failed to create Gray16 PNG");
    let w = BufWriter::new(file);
    let mut encoder = png::Encoder::new(w, width, height);
    encoder.set_color(png::ColorType::Grayscale);
    encoder.set_depth(png::BitDepth::Sixteen);
    encoder.set_compression(png::Compression::Fast);
    let mut writer = encoder
        .write_header()
        .expect("Failed to write Gray16 PNG header");
    writer
        .write_image_data(&bytes)
        .expect("Failed to write Gray16 PNG data");
}

/// Multi-threaded Scharr-kernel Heightfield -> Tangent-Space OpenGL Normal Map (RGB8)
pub fn height_to_normal_rgb8(
    height: &[f32],
    w: usize,
    h: usize,
    strength: f32,
    wrap_x: bool,
    wrap_y: bool,
) -> Vec<u8> {
    let sample = |x: isize, y: isize| -> f32 {
        let sx = if wrap_x {
            x.rem_euclid(w as isize) as usize
        } else {
            x.clamp(0, (w as isize) - 1) as usize
        };
        let sy = if wrap_y {
            y.rem_euclid(h as isize) as usize
        } else {
            y.clamp(0, (h as isize) - 1) as usize
        };
        height[sy * w + sx]
    };

    let mut out = vec![0u8; w * h * 3];
    out.par_chunks_mut(w * 3)
        .enumerate()
        .for_each(|(y, row)| {
            let yi = y as isize;
            for x in 0..w {
                let xi = x as isize;
                // 3x3 Scharr operator for isotropic high-precision gradients
                let tl = sample(xi - 1, yi - 1);
                let tc = sample(xi, yi - 1);
                let tr = sample(xi + 1, yi - 1);
                let ml = sample(xi - 1, yi);
                let mr = sample(xi + 1, yi);
                let bl = sample(xi - 1, yi + 1);
                let bc = sample(xi, yi + 1);
                let br = sample(xi + 1, yi + 1);

                let dx = (3.0 * tr + 10.0 * mr + 3.0 * br - 3.0 * tl - 10.0 * ml - 3.0 * bl) * (1.0 / 32.0);
                // OpenGL tangent normal convention (+Y points up in UV space, so invert image-down dy)
                let dy = (3.0 * tl + 10.0 * tc + 3.0 * tr - 3.0 * bl - 10.0 * bc - 3.0 * br) * (1.0 / 32.0);

                let nx = -dx * strength;
                let ny = -dy * strength;
                let nz = 1.0_f32;
                let inv_len = 1.0 / (nx * nx + ny * ny + nz * nz).sqrt();

                let idx = x * 3;
                row[idx] = ((nx * inv_len * 0.5 + 0.5).clamp(0.0, 1.0) * 255.0) as u8;
                row[idx + 1] = ((ny * inv_len * 0.5 + 0.5).clamp(0.0, 1.0) * 255.0) as u8;
                row[idx + 2] = ((nz * inv_len * 0.5 + 0.5).clamp(0.0, 1.0) * 255.0) as u8;
            }
        });
    out
}

#[inline]
fn rgb_to_rgbe(r: f32, g: f32, b: f32) -> [u8; 4] {
    let max_v = r.max(g).max(b);
    if max_v < 1e-32 {
        return [0, 0, 0, 0];
    }
    let exp_f = max_v.log2().floor() as i32 + 1;
    let scale = 256.0_f32 / (2.0_f32.powi(exp_f));
    [
        (r * scale).clamp(0.0, 255.0) as u8,
        (g * scale).clamp(0.0, 255.0) as u8,
        (b * scale).clamp(0.0, 255.0) as u8,
        (exp_f + 128).clamp(0, 255) as u8,
    ]
}

fn rle_encode_channel(chan: &[u8], out: &mut Vec<u8>) {
    let n = chan.len();
    let mut i = 0;
    while i < n {
        let mut run_len = 1;
        while i + run_len < n && run_len < 127 && chan[i + run_len] == chan[i] {
            run_len += 1;
        }
        if run_len >= 4 {
            out.push((128 + run_len) as u8);
            out.push(chan[i]);
            i += run_len;
        } else {
            let lit_start = i;
            let mut lit_len = 0;
            while i < n && lit_len < 128 {
                let mut r2 = 1;
                while i + r2 < n && r2 < 4 && chan[i + r2] == chan[i] {
                    r2 += 1;
                }
                if r2 >= 4 && lit_len > 0 {
                    break;
                }
                i += 1;
                lit_len += 1;
            }
            out.push(lit_len as u8);
            out.extend_from_slice(&chan[lit_start..lit_start + lit_len]);
        }
    }
}

/// Spec-compliant Radiance 32-bit Floating-Point RLE RGBE (.hdr) writer for Blender Environment HDRI
pub fn save_radiance_hdr(path: &Path, width: usize, height: usize, rgb_f32: &[[f32; 3]]) {
    assert!((8..=32767).contains(&width), "Radiance RLE width out of range");
    let file = File::create(path).expect("Failed to create .hdr file");
    let mut w = BufWriter::new(file);

    writeln!(w, "#?RADIANCE").unwrap();
    writeln!(w, "# Generated by RED HORIZON V4 mars_texgen (Rust)").unwrap();
    writeln!(w, "FORMAT=32-bit_rle_rgbe").unwrap();
    writeln!(w).unwrap();
    writeln!(w, "-Y {} +X {}", height, width).unwrap();

    // Compress scanlines in parallel with Rayon
    let encoded_rows: Vec<Vec<u8>> = (0..height)
        .into_par_iter()
        .map(|y| {
            let row_slice = &rgb_f32[y * width..(y + 1) * width];
            let mut c0 = vec![0u8; width];
            let mut c1 = vec![0u8; width];
            let mut c2 = vec![0u8; width];
            let mut c3 = vec![0u8; width];
            for (x, p) in row_slice.iter().enumerate() {
                let rgbe = rgb_to_rgbe(p[0], p[1], p[2]);
                c0[x] = rgbe[0];
                c1[x] = rgbe[1];
                c2[x] = rgbe[2];
                c3[x] = rgbe[3];
            }
            let mut row_buf = Vec::with_capacity(width * 2);
            row_buf.push(2u8);
            row_buf.push(2u8);
            row_buf.push(((width >> 8) & 0xff) as u8);
            row_buf.push((width & 0xff) as u8);
            rle_encode_channel(&c0, &mut row_buf);
            rle_encode_channel(&c1, &mut row_buf);
            rle_encode_channel(&c2, &mut row_buf);
            rle_encode_channel(&c3, &mut row_buf);
            row_buf
        })
        .collect();

    for row in encoded_rows {
        w.write_all(&row).unwrap();
    }
}
