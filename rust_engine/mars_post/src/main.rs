mod film_grain;
mod halation;
mod kodak_lut;
mod lens_flare;

use film_grain::add_iso500_grain;
use halation::apply_film_halation;
use kodak_lut::{apply_kodak_2383, decode_pixel_linear};
use lens_flare::apply_anamorphic_lens_flare;
use rayon::prelude::*;
use std::env;
use std::fs::{self, File};
use std::io::{BufReader, BufWriter};
use std::path::{Path, PathBuf};
use std::time::Instant;

fn read_png_linear(path: &Path) -> (usize, usize, Vec<[f32; 3]>) {
    let decoder = png::Decoder::new(BufReader::new(File::open(path).expect("Open input PNG")));
    let mut reader = decoder.read_info().expect("Read PNG info");
    let mut buf = vec![0u8; reader.output_buffer_size()];
    let info = reader.next_frame(&mut buf).expect("Decode PNG frame");
    let bytes = &buf[..info.buffer_size()];
    let w = info.width as usize;
    let h = info.height as usize;

    let mut img = vec![[0.0_f32; 3]; w * h];
    let ch = match info.color_type {
        png::ColorType::Rgb => 3,
        png::ColorType::Rgba => 4,
        _ => panic!("Unsupported PNG color type: {:?}", info.color_type),
    };

    match info.bit_depth {
        png::BitDepth::Sixteen => {
            let stride = ch * 2;
            img.par_iter_mut().enumerate().for_each(|(i, px)| {
                let off = i * stride;
                let r = u16::from_be_bytes([bytes[off], bytes[off + 1]]) as f32 / 65535.0;
                let g = u16::from_be_bytes([bytes[off + 2], bytes[off + 3]]) as f32 / 65535.0;
                let b = u16::from_be_bytes([bytes[off + 4], bytes[off + 5]]) as f32 / 65535.0;
                *px = decode_pixel_linear(r, g, b);
            });
        }
        png::BitDepth::Eight => {
            img.par_iter_mut().enumerate().for_each(|(i, px)| {
                let off = i * ch;
                let r = bytes[off] as f32 / 255.0;
                let g = bytes[off + 1] as f32 / 255.0;
                let b = bytes[off + 2] as f32 / 255.0;
                *px = decode_pixel_linear(r, g, b);
            });
        }
        _ => panic!("Unsupported PNG bit depth: {:?}", info.bit_depth),
    }

    (w, h, img)
}

fn write_png_rgb16(path: &Path, w: usize, h: usize, img_srgb: &[[f32; 3]]) {
    let mut raw = vec![0u8; w * h * 6];
    raw.par_chunks_mut(6)
        .zip(img_srgb.par_iter())
        .for_each(|(out, px)| {
            let r = (px[0].clamp(0.0, 1.0) * 65535.0 + 0.5) as u16;
            let g = (px[1].clamp(0.0, 1.0) * 65535.0 + 0.5) as u16;
            let b = (px[2].clamp(0.0, 1.0) * 65535.0 + 0.5) as u16;
            out[0..2].copy_from_slice(&r.to_be_bytes());
            out[2..4].copy_from_slice(&g.to_be_bytes());
            out[4..6].copy_from_slice(&b.to_be_bytes());
        });

    let file = File::create(path).expect("Create graded PNG");
    let mut enc = png::Encoder::new(BufWriter::new(file), w as u32, h as u32);
    enc.set_color(png::ColorType::Rgb);
    enc.set_depth(png::BitDepth::Sixteen);
    enc.set_compression(png::Compression::Fast);
    let mut writer = enc.write_header().expect("Write graded PNG header");
    writer.write_image_data(&raw).expect("Write graded PNG data");
}

fn process_frame(path: &Path, grain_strength: f32, halation_strength: f32, flare_strength: f32) {
    let (w, h, mut lin) = read_png_linear(path);

    // 1. Panavision 65mm Multi-Element Anamorphic Lens Flare & Ghosting (Linear Space)
    apply_anamorphic_lens_flare(&mut lin, w, h, 0.82, flare_strength);

    // 2. Physical Kodak 65mm Emulsion Halation (Red-Orange Backscatter)
    apply_film_halation(&mut lin, w, h, 0.78, halation_strength);

    let stem = path.file_stem().and_then(|s| s.to_str()).unwrap_or("0");
    let frame_num: u64 = stem
        .chars()
        .filter(|c| c.is_ascii_digit())
        .collect::<String>()
        .parse()
        .unwrap_or(1);
    let frame_seed = frame_num.wrapping_mul(0xD1B5_4A32_D192_ED03) ^ 0x9E37_79B9_7F4A_7C15;

    // 3. Anamorphic Vignette + Kodak 2383 Print Emulation + ISO 500T Photochemical Film Grain
    let mut out_srgb = vec![[0.0_f32; 3]; w * h];
    let inv_w = 1.0 / (w as f32);
    let inv_h = 1.0 / (h as f32);

    out_srgb
        .par_chunks_mut(w)
        .zip(lin.par_chunks(w))
        .enumerate()
        .for_each(|(y, (out_row, lin_row))| {
            let ny = (y as f32 * inv_h) * 2.0 - 1.0;
            for x in 0..w {
                let nx = (x as f32 * inv_w) * 2.0 - 1.0;
                let r2 = nx * nx * 0.78 + ny * ny;
                let vig = (1.0 - 0.14 * r2 * r2).clamp(0.76, 1.0);
                let graded = apply_kodak_2383(lin_row[x], vig);
                out_row[x] = add_iso500_grain(graded, x, y, frame_seed, grain_strength);
            }
        });

    let tmp_path = path.with_extension("tmp.png");
    write_png_rgb16(&tmp_path, w, h, &out_srgb);
    fs::rename(&tmp_path, path).expect("Replace graded PNG");
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut dir = PathBuf::from(".");
    let mut grain = 0.015_f32;
    let mut halation = 0.24_f32;
    let mut flare = 0.22_f32;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--dir" => { i += 1; dir = PathBuf::from(&args[i]); }
            "--grain" => { i += 1; grain = args[i].parse().unwrap_or(0.015); }
            "--halation" => { i += 1; halation = args[i].parse().unwrap_or(0.24); }
            "--flare" => { i += 1; flare = args[i].parse().unwrap_or(0.22); }
            _ => {}
        }
        i += 1;
    }

    let mut frames: Vec<PathBuf> = fs::read_dir(&dir)
        .expect("Read frames directory")
        .filter_map(|e| e.ok().map(|x| x.path()))
        .filter(|p| p.extension().and_then(|s| s.to_str()) == Some("png"))
        .collect();
    frames.sort();

    let t0 = Instant::now();
    println!(
        "[MARS_POST V8] Applying Panavision Lens Flare + Kodak Halation + 2383 LUT + ISO 500T Grain to {} frames...",
        frames.len()
    );
    for f in &frames {
        process_frame(f, grain, halation, flare);
    }
    println!(
        "[MARS_POST V8] Finished photochemical 65mm film grading for {} frames in {:.2}s!",
        frames.len(),
        t0.elapsed().as_secs_f64()
    );
}

#[cfg(test)]
mod tests {
    use super::halation::apply_film_halation;
    use super::kodak_lut::apply_kodak_2383;
    use super::lens_flare::apply_anamorphic_lens_flare;

    #[test]
    fn test_kodak_halation_and_flare_energy_positivity() {
        let (w, h) = (64, 64);
        let mut img = vec![[0.01_f32, 0.01, 0.01]; w * h];
        // Bright solar highlight in upper-left quadrant
        for y in 12..18 {
            for x in 12..18 {
                img[y * w + x] = [3.5, 3.2, 2.8];
            }
        }
        apply_anamorphic_lens_flare(&mut img, w, h, 0.8, 0.35);
        apply_film_halation(&mut img, w, h, 0.78, 0.25);

        // Verify red-channel halation bloom next to highlight & non-NaN output
        assert!(img[15 * w + 22][0] > 0.05, "Halation failed to bloom outward");
        for p in &img {
            let g = apply_kodak_2383(*p, 0.95);
            assert!(g[0].is_finite() && g[1].is_finite() && g[2].is_finite());
            assert!(g[0] >= 0.0 && g[0] <= 1.0);
        }
    }
}
