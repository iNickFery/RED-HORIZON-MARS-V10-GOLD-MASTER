use rayon::prelude::*;
use std::fs::File;
use std::io::{BufWriter, Write};
use std::path::Path;

pub const GRID_N: usize = 64;     // 64 x 64 x 64 = 262,144 voxels per 3D CFD volume
pub const ATLAS_TILES: usize = 8; // 8 x 8 = 64 Z-slices packed into 512 x 512 float HDR atlas
pub const ATLAS_DIM: usize = GRID_N * ATLAS_TILES; // 512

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

/// Packs a 3D grid `[z][y][x]` (each `[density, temperature, ionization]`) into a 512x512
/// 32-bit Float Radiance `.hdr` atlas using Blender UV orientation (v=0 at bottom row).
pub fn save_volume_atlas_hdr(path: &Path, voxels: &[[f32; 3]]) {
    assert_eq!(voxels.len(), GRID_N * GRID_N * GRID_N);
    let mut img = vec![[0.0_f32; 3]; ATLAS_DIM * ATLAS_DIM];

    for z in 0..GRID_N {
        let tile_col = z % ATLAS_TILES;
        let tile_row_uv = z / ATLAS_TILES; // 0 = bottom UV row, 7 = top UV row
        for y in 0..GRID_N {
            // Convert UV-bottom-up tile coordinate to Radiance top-down scanline coordinate
            let uv_y_px = tile_row_uv * GRID_N + y;
            let img_y = (ATLAS_DIM - 1) - uv_y_px;
            for x in 0..GRID_N {
                let img_x = tile_col * GRID_N + x;
                // Enforce zero boundary on outer 1-voxel margin so linear UV interpolation never bleeds across tiles
                let on_edge = x == 0 || x == GRID_N - 1 || y == 0 || y == GRID_N - 1 || z == 0 || z == GRID_N - 1;
                let val = if on_edge {
                    [0.0, 0.0, 0.0]
                } else {
                    voxels[z * GRID_N * GRID_N + y * GRID_N + x]
                };
                img[img_y * ATLAS_DIM + img_x] = val;
            }
        }
    }

    let file = File::create(path).expect("Failed to create 3D volume atlas .hdr");
    let mut w = BufWriter::new(file);
    writeln!(w, "#?RADIANCE").unwrap();
    writeln!(w, "# RED HORIZON V4 3D CFD Volume Atlas (64x64x64 packed 8x8)").unwrap();
    writeln!(w, "FORMAT=32-bit_rle_rgbe").unwrap();
    writeln!(w).unwrap();
    writeln!(w, "-Y {} +X {}", ATLAS_DIM, ATLAS_DIM).unwrap();

    let rows: Vec<Vec<u8>> = (0..ATLAS_DIM)
        .into_par_iter()
        .map(|y| {
            let slice = &img[y * ATLAS_DIM..(y + 1) * ATLAS_DIM];
            let mut c0 = vec![0u8; ATLAS_DIM];
            let mut c1 = vec![0u8; ATLAS_DIM];
            let mut c2 = vec![0u8; ATLAS_DIM];
            let mut c3 = vec![0u8; ATLAS_DIM];
            for (x, p) in slice.iter().enumerate() {
                let rgbe = rgb_to_rgbe(p[0], p[1], p[2]);
                c0[x] = rgbe[0];
                c1[x] = rgbe[1];
                c2[x] = rgbe[2];
                c3[x] = rgbe[3];
            }
            let mut buf = Vec::with_capacity(ATLAS_DIM * 2);
            buf.push(2);
            buf.push(2);
            buf.push(((ATLAS_DIM >> 8) & 0xff) as u8);
            buf.push((ATLAS_DIM & 0xff) as u8);
            rle_encode_channel(&c0, &mut buf);
            rle_encode_channel(&c1, &mut buf);
            rle_encode_channel(&c2, &mut buf);
            rle_encode_channel(&c3, &mut buf);
            buf
        })
        .collect();

    for row in rows {
        w.write_all(&row).unwrap();
    }
}
