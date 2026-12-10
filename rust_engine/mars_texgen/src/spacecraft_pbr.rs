use crate::io_formats::{height_to_normal_rgb8, save_png_gray8, save_png_rgb8};
use crate::noise::{cyl_fbm, hash2_f64, lerp, smoothstep, to_u8};
use rayon::prelude::*;
use std::path::Path;

/// Crisp built-in 5x7 aerospace stencil bitmap glyph lookup for 4K hull decals
fn glyph_5x7(ch: char) -> [u8; 7] {
    match ch {
        'A' => [0b01110, 0b10001, 0b10001, 0b11111, 0b10001, 0b10001, 0b10001],
        'C' => [0b01110, 0b10001, 0b10000, 0b10000, 0b10000, 0b10001, 0b01110],
        'D' => [0b11110, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b11110],
        'E' => [0b11111, 0b10000, 0b10000, 0b11110, 0b10000, 0b10000, 0b11111],
        'H' => [0b10001, 0b10001, 0b10001, 0b11111, 0b10001, 0b10001, 0b10001],
        'I' => [0b01110, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b01110],
        'L' => [0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b11111],
        'M' => [0b10001, 0b11011, 0b10101, 0b10101, 0b10001, 0b10001, 0b10001],
        'N' => [0b10001, 0b11001, 0b10101, 0b10011, 0b10001, 0b10001, 0b10001],
        'O' => [0b01110, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01110],
        'R' => [0b11110, 0b10001, 0b10001, 0b11110, 0b10100, 0b10010, 0b10001],
        'S' => [0b01111, 0b10000, 0b10000, 0b01110, 0b00001, 0b00001, 0b11110],
        'T' => [0b11111, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100],
        'U' => [0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01110],
        'X' => [0b10001, 0b10001, 0b01010, 0b00100, 0b01010, 0b10001, 0b10001],
        'Z' => [0b11111, 0b00001, 0b00010, 0b00100, 0b01000, 0b10000, 0b11111],
        '4' => [0b00010, 0b00110, 0b01010, 0b10010, 0b11111, 0b00010, 0b00010],
        '-' => [0b00000, 0b00000, 0b00000, 0b11111, 0b00000, 0b00000, 0b00000],
        '/' => [0b00001, 0b00010, 0b00010, 0b00100, 0b01000, 0b01000, 0b10000],
        _ => [0; 7],
    }
}

fn draw_stencil_text(
    albedo: &mut [u8],
    rough: &mut [u8],
    size: usize,
    text: &str,
    u_start: f64,
    v_top: f64,
    px_scale: usize,
    color: [u8; 3],
) {
    let x0 = (u_start * size as f64) as usize;
    let y0 = ((1.0 - v_top) * size as f64) as usize;
    for (ci, ch) in text.chars().enumerate() {
        let bits = glyph_5x7(ch);
        let gx = x0 + ci * 6 * px_scale;
        for (row_i, &row_bits) in bits.iter().enumerate() {
            for col_i in 0..5 {
                if (row_bits >> (4 - col_i)) & 1 == 1 {
                    for dy in 0..px_scale {
                        for dx in 0..px_scale {
                            let px = (gx + col_i * px_scale + dx) % size;
                            let py = (y0 + row_i * px_scale + dy).min(size - 1);
                            let idx = py * size + px;
                            albedo[idx * 3] = color[0];
                            albedo[idx * 3 + 1] = color[1];
                            albedo[idx * 3 + 2] = color[2];
                            rough[idx] = 175; // Painted aerospace stencil is semi-matte
                        }
                    }
                }
            }
        }
    }
}

/// Bakes 4K 304L Cold-Rolled Cryo Stainless Steel PBR (Albedo, Roughness, Normal)
/// with circumferential TIG welds, rivets, oil-canning, aft tempering & mission stencils.
pub fn bake_hull_steel_pbr(out_dir: &Path, size: usize) {
    println!("[TEXGEN] Baking {}x{} 304L Cryo-Steel Hull PBR + Mission Stencils...", size, size);

    let mut albedo = vec![0u8; size * size * 3];
    let mut rough = vec![0u8; size * size];
    let mut height = vec![0.0_f32; size * size];

    albedo
        .par_chunks_mut(size * 3)
        .zip(rough.par_chunks_mut(size))
        .zip(height.par_chunks_mut(size))
        .enumerate()
        .for_each(|(y, ((alb_row, rgh_row), h_row))| {
            // v = 0 at engine skirt, v = 1 at nosecone tip
            let v = 1.0 - (y as f64 + 0.5) / (size as f64);
            let ring_pos = v * 22.0; // 22 welded stainless barrel rings along 46m hull
            let ring_id = ring_pos.floor() as i32;
            let ring_frac = ring_pos.fract();

            // Distance to horizontal TIG weld seam
            let d_weld_z = ring_frac.min(1.0 - ring_frac);
            let weld_bead = (-((d_weld_z / 0.018).powi(2))).exp();
            let weld_haz = (-((d_weld_z / 0.065).powi(2))).exp(); // Heat-affected discoloration zone

            // Aft thermal oxidation gradient near Raptor engine skirt (v < 0.24)
            let aft_heat = smoothstep(0.26, 0.02, v);

            for x in 0..size {
                let u = (x as f64 + 0.5) / (size as f64);

                // Vertical longitudinal weld seams staggered per ring
                let v_seam_u = (u * 4.0 + (ring_id as f64) * 0.37).fract();
                let d_weld_u = v_seam_u.min(1.0 - v_seam_u);
                let vert_weld = (-((d_weld_u / 0.008).powi(2))).exp();
                let total_weld = weld_bead.max(vert_weld * 0.85);

                // Per-panel subtle cold-rolled sheen & tint difference
                let panel_id = (u * 4.0 + (ring_id as f64) * 0.37).floor() as i32;
                let panel_var = (hash2_f64(ring_id, panel_id) - 0.5) * 0.09;

                // Oil-canning sheet-metal wave + fine anisotropic circumferential brushing
                let oil_can = cyl_fbm(u, v, 8.0, 26.0, 3) - 0.5;
                let brush = cyl_fbm(u, v, 24.0, 320.0, 4);
                let micro_scratch = cyl_fbm(u + 0.23, v, 110.0, 55.0, 3);

                // Rivet / structural fastener rows flanking major bulkhead rings (rings 3, 8, 13, 17)
                let mut rivet = 0.0;
                if matches!(ring_id, 3 | 8 | 13 | 17) && (ring_frac - 0.08).abs() < 0.025 {
                    let ru = (u * 96.0).fract() - 0.5;
                    let rv = (ring_frac - 0.08) * 18.0;
                    let d2 = ru * ru + rv * rv;
                    rivet = (-d2 / 0.032).exp();
                }

                // Base 304L steel albedo with aft straw-to-indigo tempering + HAZ darkening
                let base_r = 0.77 + panel_var + (brush - 0.5) * 0.07;
                let base_g = 0.79 + panel_var + (brush - 0.5) * 0.07;
                let base_b = 0.83 + panel_var + (brush - 0.5) * 0.07;

                let mut r = lerp(base_r, 0.34, aft_heat * 0.65);
                let mut g = lerp(base_g, 0.30, aft_heat * 0.70);
                let mut b = lerp(base_b, 0.42, aft_heat * 0.52);

                // Heat-affected weld straw-bronze tint
                r = lerp(r, r * 0.86, weld_haz * 0.55);
                g = lerp(g, g * 0.78, weld_haz * 0.62);
                b = lerp(b, b * 0.72, weld_haz * 0.50);

                // Subtle aerospace orange/charcoal mission identification stripe around upper deck (v = 0.61..0.635)
                if v > 0.612 && v < 0.634 {
                    if v > 0.617 && v < 0.629 {
                        r = 0.76;
                        g = 0.24;
                        b = 0.06;
                    } else {
                        r = 0.08;
                        g = 0.09;
                        b = 0.11;
                    }
                }

                let idx = x * 3;
                alb_row[idx] = to_u8(r);
                alb_row[idx + 1] = to_u8(g);
                alb_row[idx + 2] = to_u8(b);

                // Roughness: crisp reflections on clean steel (0.14..0.28), rougher on TIG weld beads & soot
                let rgh = (0.17 + 0.14 * brush + 0.06 * micro_scratch + 0.28 * total_weld + 0.15 * aft_heat)
                    .clamp(0.08, 0.85);
                rgh_row[x] = to_u8(rgh);

                // Heightfield for crisp 4K Normal Map (TIG weld ripple + oil canning + rivets + brushing)
                let weld_ripple = (u * 320.0).sin() * 0.18 + 0.82;
                let h_val = oil_can * 0.32 + total_weld * 0.55 * weld_ripple + rivet * 0.42 + (brush - 0.5) * 0.08;
                h_row[x] = h_val as f32;
            }
        });

    // Paint crisp 4K mission stenciling onto Leeward Steel Side (u around 0.75 = -Y dorsal face)
    let sc_big = (size / 450).max(2);
    let sc_med = (size / 650).max(2);
    draw_stencil_text(&mut albedo, &mut rough, size, "ARES-IX", 0.70, 0.58, sc_big, [225, 228, 232]);
    draw_stencil_text(&mut albedo, &mut rough, size, "RED HORIZON", 0.68, 0.54, sc_med, [215, 95, 38]);
    draw_stencil_text(&mut albedo, &mut rough, size, "LOX", 0.73, 0.42, sc_med, [210, 220, 230]);
    draw_stencil_text(&mut albedo, &mut rough, size, "CH4", 0.73, 0.28, sc_med, [210, 220, 230]);

    let normal = height_to_normal_rgb8(&height, size, size, 4.2, true, false);
    save_png_rgb8(&out_dir.join("hull_steel_albedo.png"), size as u32, size as u32, &albedo);
    save_png_gray8(&out_dir.join("hull_steel_roughness.png"), size as u32, size as u32, &rough);
    save_png_rgb8(&out_dir.join("hull_steel_normal.png"), size as u32, size as u32, &normal);
}

/// Exact Axial Honeycomb Hexagon Coordinate Distance & Cell ID
/// Returns (cell_q, cell_r, dist_to_edge in [0..0.5], dist_to_center)
#[inline]
fn hex_grid(px: f64, py: f64) -> (i32, i32, f64) {
    // Pointy-top hex lattice basis
    let s3 = 3.0_f64.sqrt();
    let r = (2.0 / 3.0) * py;
    let q = (s3 / 3.0) * px - (1.0 / 3.0) * py;
    let s = -q - r;

    let mut rq = q.round();
    let mut rr = r.round();
    let rs = s.round();

    let dq = (rq - q).abs();
    let dr = (rr - r).abs();
    let ds = (rs - s).abs();

    if dq > dr && dq > ds {
        rq = -rr - rs;
    } else if dr > ds {
        rr = -rq - rs;
    }

    // Local coordinates relative to hex center
    let cx = s3 * (rq + rr * 0.5);
    let cy = 1.5 * rr;
    let lx = (px - cx).abs();
    let ly = (py - cy).abs();

    // Exact Euclidean distance to nearest hex flat edge (inradius = sqrt(3)/2 ≈ 0.866025)
    let inradius = 0.866_025_403_78;
    let hex_sdf = (lx).max(lx * 0.5 + ly * inradius);
    let dist_to_edge = (inradius - hex_sdf).max(0.0);

    (rq as i32, rr as i32, dist_to_edge)
}

/// Bakes 4K True Mathematical Hexagonal Carbon-Phenolic TPS Heatshield PBR Set
/// (Albedo, Roughness, Normal, Thermal Edge-Glow Mask)
pub fn bake_tps_hex_pbr(out_dir: &Path, size: usize) {
    println!("[TEXGEN] Baking {}x{} True Mathematical Honeycomb Hex TPS Heatshield PBR...", size, size);

    let mut albedo = vec![0u8; size * size * 3];
    let mut rough = vec![0u8; size * size];
    let mut heat_mask = vec![0u8; size * size];
    let mut height = vec![0.0_f32; size * size];

    // Tile frequency calibrated to realistic ~28cm Starship ceramic hex tiles across 46m hull
    let scale_x = 84.0_f64;
    let scale_y = 148.0_f64;

    albedo
        .par_chunks_mut(size * 3)
        .zip(rough.par_chunks_mut(size))
        .zip(heat_mask.par_chunks_mut(size))
        .zip(height.par_chunks_mut(size))
        .enumerate()
        .for_each(|(y, (((alb_row, rgh_row), msk_row), h_row))| {
            let v = 1.0 - (y as f64 + 0.5) / (size as f64);
            for x in 0..size {
                let u = (x as f64 + 0.5) / (size as f64);
                let (hq, hr, d_edge) = hex_grid(u * scale_x, v * scale_y);

                // Per-tile deterministic properties (wear, thermal cycle tint, occasional brand-new replacement tile)
                let tid1 = hash2_f64(hq, hr);
                let tid2 = hash2_f64(hq + 7919, hr - 3571);
                let is_replaced = tid1 > 0.945;

                // Crisp mortar gap + chamfered ceramic tile edge bevel
                let gap = smoothstep(0.032, 0.075, d_edge);
                let bevel = smoothstep(0.045, 0.16, d_edge);

                // Micro ceramic sintering texture + hypersonic aerodynamic soot streaks
                let soot = cyl_fbm(u, v, 36.0, 14.0, 4);
                let pits = cyl_fbm(u + 0.41, v, 140.0, 210.0, 3);

                let base_lum = if is_replaced {
                    0.020 // Fresh glossy pitch-black replacement tile
                } else {
                    0.030 + tid2 * 0.042 + (soot - 0.5) * 0.018
                };

                // Slight warm brown/ash oxidation on heavily cycled tiles
                let r = (base_lum * (1.02 + 0.14 * tid1) * (0.28 + 0.72 * gap)).clamp(0.0, 1.0);
                let g = (base_lum * (0.99 + 0.08 * tid1) * (0.28 + 0.72 * gap)).clamp(0.0, 1.0);
                let b = (base_lum * (1.00 - 0.04 * tid1) * (0.28 + 0.72 * gap)).clamp(0.0, 1.0);

                let idx = x * 3;
                alb_row[idx] = to_u8(r);
                alb_row[idx + 1] = to_u8(g);
                alb_row[idx + 2] = to_u8(b);

                // Roughness: glossy glazed silicon-carbide centers (0.35..0.68), matte mortar gaps (0.95)
                let tile_rgh = if is_replaced { 0.34 } else { 0.46 + tid2 * 0.26 + pits * 0.12 };
                rgh_row[x] = to_u8(lerp(0.95, tile_rgh, gap));

                // Thermal glow mask: tile bevels & nose stagnation edges heat slightly hotter than mortar recesses
                let edge_boost = (1.0 - bevel) * gap * 0.35;
                let glow_weight = (0.72 * gap + edge_boost + 0.12 * tid2).clamp(0.0, 1.0);
                msk_row[x] = to_u8(glow_weight);

                // Heightfield: deep mortar grooves + crisp bevels + subtle per-tile seating offset + micro pits
                let seat_off = (tid1 - 0.5) * 0.08;
                h_row[x] = (bevel * (0.85 + seat_off) + (pits - 0.5) * 0.06) as f32;
            }
        });

    let normal = height_to_normal_rgb8(&height, size, size, 7.5, true, false);
    save_png_rgb8(&out_dir.join("tps_hex_albedo.png"), size as u32, size as u32, &albedo);
    save_png_gray8(&out_dir.join("tps_hex_roughness.png"), size as u32, size as u32, &rough);
    save_png_gray8(&out_dir.join("tps_hex_mask.png"), size as u32, size as u32, &heat_mask);
    save_png_rgb8(&out_dir.join("tps_hex_normal.png"), size as u32, size as u32, &normal);
}
