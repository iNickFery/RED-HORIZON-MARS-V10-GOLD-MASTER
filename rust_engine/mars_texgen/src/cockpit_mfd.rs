use crate::io_formats::save_png_rgb8;
use rayon::prelude::*;
use serde::Deserialize;
use std::f64::consts::{PI, TAU};
use std::fs::{self, File};
use std::io::BufReader;
use std::path::Path;

#[derive(Deserialize, Clone)]
pub struct MfdFrameTel {
    pub local_frame: usize,
    pub altitude_m: f64,
    pub velocity_ms: f64,
    pub mach: f64,
    pub g_load: f64,
    pub dynamic_pressure_pa: f64,
    pub stagnation_temp_k: f64,
    pub thrust_norm: f64,
    pub ship_rot_rad: [f64; 3],
}

#[derive(Deserialize)]
struct SimFile {
    frames: Vec<MfdFrameTel>,
}

struct Canvas {
    w: usize,
    h: usize,
    rgb: Vec<u8>,
}

impl Canvas {
    fn new(w: usize, h: usize, bg: [u8; 3]) -> Self {
        let mut rgb = vec![0u8; w * h * 3];
        for px in rgb.chunks_exact_mut(3) {
            px.copy_from_slice(&bg);
        }
        Self { w, h, rgb }
    }

    #[inline]
    fn blend_px(&mut self, x: isize, y: isize, col: [u8; 3], alpha: f64) {
        if x < 0 || y < 0 || x >= self.w as isize || y >= self.h as isize {
            return;
        }
        let a = alpha.clamp(0.0, 1.0);
        let idx = (y as usize * self.w + x as usize) * 3;
        for c in 0..3 {
            let old = self.rgb[idx + c] as f64;
            let new_v = old * (1.0 - a) + (col[c] as f64) * a;
            self.rgb[idx + c] = new_v.clamp(0.0, 255.0) as u8;
        }
    }

    fn fill_rect(&mut self, x0: usize, y0: usize, rw: usize, rh: usize, col: [u8; 3], alpha: f64) {
        for y in y0..(y0 + rh).min(self.h) {
            for x in x0..(x0 + rw).min(self.w) {
                self.blend_px(x as isize, y as isize, col, alpha);
            }
        }
    }

    fn stroke_rect(&mut self, x0: usize, y0: usize, rw: usize, rh: usize, thick: usize, col: [u8; 3]) {
        self.fill_rect(x0, y0, rw, thick, col, 1.0);
        self.fill_rect(x0, y0 + rh.saturating_sub(thick), rw, thick, col, 1.0);
        self.fill_rect(x0, y0, thick, rh, col, 1.0);
        self.fill_rect(x0 + rw.saturating_sub(thick), y0, thick, rh, col, 1.0);
    }

    fn draw_line(&mut self, x0: f64, y0: f64, x1: f64, y1: f64, width: f64, col: [u8; 3]) {
        let dx = x1 - x0;
        let dy = y1 - y0;
        let steps = (dx.hypot(dy) * 1.4).ceil().max(1.0) as usize;
        let r = (width * 0.5).ceil() as isize;
        for i in 0..=steps {
            let t = i as f64 / steps as f64;
            let px = x0 + dx * t;
            let py = y0 + dy * t;
            for oy in -r..=r {
                for ox in -r..=r {
                    let ix = px.round() as isize + ox;
                    let iy = py.round() as isize + oy;
                    let d = ((ix as f64 - px).powi(2) + (iy as f64 - py).powi(2)).sqrt();
                    let a = (width * 0.5 + 0.8 - d).clamp(0.0, 1.0);
                    if a > 0.01 {
                        self.blend_px(ix, iy, col, a);
                    }
                }
            }
        }
    }

    fn draw_circle(&mut self, cx: f64, cy: f64, rad: f64, thick: f64, col: [u8; 3], fill_alpha: f64) {
        let r_max = (rad + thick + 2.0).ceil() as isize;
        for oy in -r_max..=r_max {
            for ox in -r_max..=r_max {
                let ix = cx.round() as isize + ox;
                let iy = cy.round() as isize + oy;
                let d = ((ix as f64 - cx).powi(2) + (iy as f64 - cy).powi(2)).sqrt();
                if fill_alpha > 0.0 && d < rad {
                    self.blend_px(ix, iy, col, fill_alpha);
                }
                let ring_d = (d - rad).abs();
                if ring_d < thick * 0.5 + 0.8 {
                    let a = (thick * 0.5 + 0.8 - ring_d).clamp(0.0, 1.0);
                    self.blend_px(ix, iy, col, a);
                }
            }
        }
    }

    fn draw_text(&mut self, x0: usize, y0: usize, text: &str, scale: usize, col: [u8; 3]) {
        for (ci, ch) in text.chars().enumerate() {
            let bits = mfd_glyph(ch);
            let gx = x0 + ci * 6 * scale;
            for (ri, &row_bits) in bits.iter().enumerate() {
                for col_i in 0..5 {
                    if (row_bits >> (4 - col_i)) & 1 == 1 {
                        self.fill_rect(gx + col_i * scale, y0 + ri * scale, scale, scale, col, 1.0);
                    }
                }
            }
        }
    }
}

fn mfd_glyph(ch: char) -> [u8; 7] {
    match ch {
        'A' => [0b01110, 0b10001, 0b10001, 0b11111, 0b10001, 0b10001, 0b10001],
        'B' => [0b11110, 0b10001, 0b10001, 0b11110, 0b10001, 0b10001, 0b11110],
        'C' => [0b01110, 0b10001, 0b10000, 0b10000, 0b10000, 0b10001, 0b01110],
        'D' => [0b11110, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b11110],
        'E' => [0b11111, 0b10000, 0b10000, 0b11110, 0b10000, 0b10000, 0b11111],
        'F' => [0b11111, 0b10000, 0b10000, 0b11110, 0b10000, 0b10000, 0b10000],
        'G' => [0b01110, 0b10001, 0b10000, 0b10111, 0b10001, 0b10001, 0b01110],
        'H' => [0b10001, 0b10001, 0b10001, 0b11111, 0b10001, 0b10001, 0b10001],
        'I' => [0b01110, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b01110],
        'J' => [0b00111, 0b00010, 0b00010, 0b00010, 0b10010, 0b10010, 0b01100],
        'K' => [0b10001, 0b10010, 0b10100, 0b11000, 0b10100, 0b10010, 0b10001],
        'L' => [0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b11111],
        'M' => [0b10001, 0b11011, 0b10101, 0b10101, 0b10001, 0b10001, 0b10001],
        'N' => [0b10001, 0b11001, 0b10101, 0b10011, 0b10001, 0b10001, 0b10001],
        'O' => [0b01110, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01110],
        'P' => [0b11110, 0b10001, 0b10001, 0b11110, 0b10000, 0b10000, 0b10000],
        'Q' => [0b01110, 0b10001, 0b10001, 0b10001, 0b10101, 0b10010, 0b01101],
        'R' => [0b11110, 0b10001, 0b10001, 0b11110, 0b10100, 0b10010, 0b10001],
        'S' => [0b01111, 0b10000, 0b10000, 0b01110, 0b00001, 0b00001, 0b11110],
        'T' => [0b11111, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100],
        'U' => [0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01110],
        'V' => [0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01010, 0b00100],
        'W' => [0b10001, 0b10001, 0b10001, 0b10101, 0b10101, 0b11011, 0b10001],
        'X' => [0b10001, 0b10001, 0b01010, 0b00100, 0b01010, 0b10001, 0b10001],
        'Y' => [0b10001, 0b10001, 0b01010, 0b00100, 0b00100, 0b00100, 0b00100],
        'Z' => [0b11111, 0b00001, 0b00010, 0b00100, 0b01000, 0b10000, 0b11111],
        '0' => [0b01110, 0b10011, 0b10101, 0b10101, 0b11001, 0b10001, 0b01110],
        '1' => [0b00100, 0b01100, 0b00100, 0b00100, 0b00100, 0b00100, 0b01110],
        '2' => [0b01110, 0b10001, 0b00001, 0b00110, 0b01000, 0b10000, 0b11111],
        '3' => [0b11110, 0b00001, 0b00001, 0b01110, 0b00001, 0b00001, 0b11110],
        '4' => [0b00010, 0b00110, 0b01010, 0b10010, 0b11111, 0b00010, 0b00010],
        '5' => [0b11111, 0b10000, 0b11110, 0b00001, 0b00001, 0b10001, 0b01110],
        '6' => [0b01110, 0b10000, 0b11110, 0b10001, 0b10001, 0b10001, 0b01110],
        '7' => [0b11111, 0b00001, 0b00010, 0b00100, 0b01000, 0b01000, 0b01000],
        '8' => [0b01110, 0b10001, 0b10001, 0b01110, 0b10001, 0b10001, 0b01110],
        '9' => [0b01110, 0b10001, 0b10001, 0b01111, 0b00001, 0b00001, 0b01110],
        '-' => [0b00000, 0b00000, 0b00000, 0b11111, 0b00000, 0b00000, 0b00000],
        ':' => [0b00000, 0b00100, 0b00100, 0b00000, 0b00100, 0b00100, 0b00000],
        '.' => [0b00000, 0b00000, 0b00000, 0b00000, 0b00000, 0b01100, 0b01100],
        '/' => [0b00001, 0b00010, 0b00010, 0b00100, 0b01000, 0b01000, 0b10000],
        '%' => [0b11001, 0b11010, 0b00010, 0b00100, 0b01000, 0b01011, 0b10011],
        _ => [0; 7],
    }
}

fn render_mfd_image(out_path: &Path, chapter: usize, tel: &MfdFrameTel, seq_u: f64) {
    let w = 2048usize;
    let h = 1024usize;
    let mut c = Canvas::new(w, h, [5, 10, 18]);

    let cyan = [45, 215, 255];
    let dim_cyan = [18, 72, 105];
    let amber = [255, 155, 35];
    let red = [255, 58, 45];
    let green = [52, 235, 145];
    let white = [232, 242, 255];

    let is_hot = tel.stagnation_temp_k > 1400.0;
    let accent = if is_hot { red } else if chapter == 3 { amber } else { cyan };

    // Background telemetry micro-grid
    for x in (0..w).step_by(64) {
        c.fill_rect(x, 0, 1, h, [14, 30, 48], 0.55);
    }
    for y in (0..h).step_by(64) {
        c.fill_rect(0, y, w, 1, [14, 30, 48], 0.55);
    }

    // Top Header Banner with live Mission Frame & Alert Blink
    c.fill_rect(24, 20, w - 48, 66, [12, 26, 44], 0.92);
    c.stroke_rect(24, 20, w - 48, 66, 3, accent);
    let hdr = format!("ARES-IX FLIGHT DECK // T+{:05.1}S", tel.local_frame as f64 / 60.0);
    c.draw_text(48, 38, &hdr, 4, white);
    let phase_lbl = match chapter {
        1 => "MODE: LEO TMI BURN",
        2 => "MODE: HELIO COAST",
        3 => "WARN: MACH 28 EDL",
        4 => "MODE: SRP RETRO",
        _ => "MODE: JEZERO LAND",
    };
    let blink_col = if is_hot && ((seq_u * 20.0) as usize) % 2 == 0 { amber } else if chapter == 3 { red } else { green };
    c.draw_text(1420, 38, phase_lbl, 4, blink_col);

    // =========================================================================
    // LEFT PANEL: Orbital Trajectory + Live Kinematic Instruments
    // =========================================================================
    c.stroke_rect(24, 110, 620, 885, 3, dim_cyan);
    c.draw_text(48, 132, "ORBITAL TELEMETRY", 3, accent);
    let ox = 334.0;
    let oy = 420.0;
    c.draw_circle(ox, oy, 22.0, 2.0, amber, 0.85);
    c.draw_circle(ox, oy, 145.0, 2.5, [45, 150, 255], 0.0);
    c.draw_circle(ox, oy, 228.0, 2.5, [235, 95, 52], 0.0);

    for k in 0..90 {
        let a0 = (k as f64 / 90.0) * PI;
        let a1 = ((k + 1) as f64 / 90.0) * PI;
        let rx0 = ox - 42.0 + 186.0 * a0.cos();
        let ry0 = oy + 178.0 * a0.sin();
        let rx1 = ox - 42.0 + 186.0 * a1.cos();
        let ry1 = oy + 178.0 * a1.sin();
        if k % 2 == 0 {
            c.draw_line(rx0, ry0, rx1, ry1, 3.0, green);
        }
    }
    // Animated Spacecraft Marker along Transfer Arc
    let arc_prog = match chapter {
        1 => 0.04 + seq_u * 0.04,
        2 => 0.25 + seq_u * 0.45,
        3 => 0.94 + seq_u * 0.04,
        _ => 0.99,
    };
    let a_ship = arc_prog * PI;
    let sx = ox - 42.0 + 186.0 * a_ship.cos();
    let sy = oy + 178.0 * a_ship.sin();
    c.draw_circle(sx, sy, 9.0, 3.0, white, 0.95);
    c.draw_circle(ox + 145.0, oy, 9.0, 2.0, [75, 180, 255], 0.9);
    c.draw_circle(ox - 228.0, oy, 10.0, 2.0, [245, 105, 58], 0.9);

    // Live Numeric Readouts from Rust RK4 Cache
    let alt_str = format!("ALT  {:8.2} KM", tel.altitude_m / 1000.0);
    let vel_str = format!("VEL  {:8.3} KM/S", tel.velocity_ms / 1000.0);
    let mch_str = format!("MACH {:8.2}", tel.mach);
    let g_str = format!("LOAD {:8.2} G", tel.g_load);
    let q_str = format!("Q-DYN{:8.2} KPA", tel.dynamic_pressure_pa / 1000.0);

    c.draw_text(52, 680, &alt_str, 3, white);
    c.draw_text(52, 735, &vel_str, 3, cyan);
    c.draw_text(52, 790, &mch_str, 3, if tel.mach > 5.0 { amber } else { green });
    c.draw_text(52, 845, &g_str, 3, if tel.g_load > 3.5 { red } else { white });
    c.draw_text(52, 900, &q_str, 3, amber);

    // =========================================================================
    // CENTER PANEL: Live Moving Artificial Horizon + Animated EDL Thermal Plot
    // =========================================================================
    c.stroke_rect(672, 110, 704, 885, 3, accent);
    c.draw_text(700, 132, "ATTITUDE / EDL THERMAL CORRIDOR", 3, accent);

    let ax = 1024.0;
    let ay = 405.0;
    c.draw_circle(ax, ay, 195.0, 4.0, cyan, 0.08);

    // Live Roll & Pitch Artificial Horizon Line driven by `ship_rot_rad`!
    let roll = tel.ship_rot_rad[1] + 0.08 * (seq_u * TAU).sin();
    let pitch_px = (tel.ship_rot_rad[0] * 65.0).clamp(-110.0, 110.0);
    let cr = roll.cos();
    let sr = roll.sin();
    let hx = 175.0 * cr;
    let hy = 175.0 * sr;
    c.draw_line(ax - hx, ay + pitch_px - hy, ax + hx, ay + pitch_px + hy, 4.0, green);
    for p in [-80.0, -40.0, 40.0, 80.0] {
        let px = 65.0 * cr;
        let py = 65.0 * sr;
        let off_x = -p * sr;
        let off_y = p * cr + pitch_px;
        if off_x.hypot(off_y) < 155.0 {
            c.draw_line(ax + off_x - px, ay + off_y - py, ax + off_x + px, ay + off_y + py, 2.0, dim_cyan);
        }
    }
    // Fixed spacecraft boresight reticle
    c.draw_line(ax - 44.0, ay, ax - 14.0, ay, 4.5, amber);
    c.draw_line(ax + 14.0, ay, ax + 44.0, ay, 4.5, amber);
    c.draw_circle(ax, ay, 8.0, 2.5, amber, 0.0);

    // Animated EDL Thermal Corridor Plot
    c.stroke_rect(704, 650, 640, 290, 2, dim_cyan);
    let tps_lbl = format!("TPS STAGNATION  {:4.0} K", tel.stagnation_temp_k);
    c.draw_text(722, 668, &tps_lbl, 3, if is_hot { red } else { white });

    for i in 0..48 {
        let t0 = i as f64 / 48.0;
        let t1 = (i + 1) as f64 / 48.0;
        let x0 = 720.0 + t0 * 608.0;
        let x1 = 720.0 + t1 * 608.0;
        let y0 = 915.0 - 200.0 * (1.0 - t0).powf(1.55);
        let y1 = 915.0 - 200.0 * (1.0 - t1).powf(1.55);
        c.draw_line(x0, y0 - 22.0, x1, y1 - 22.0, 2.0, red);
        c.draw_line(x0, y0, x1, y1, 4.0, if is_hot { amber } else { green });
        c.draw_line(x0, y0 + 22.0, x1, y1 + 22.0, 2.0, dim_cyan);
    }
    // Live moving glowing cursor dot on thermal curve
    let cur_u = (0.15 + seq_u * 0.72).clamp(0.05, 0.95);
    let cx_cur = 720.0 + cur_u * 608.0;
    let cy_cur = 915.0 - 200.0 * (1.0 - cur_u).powf(1.55);
    c.draw_circle(cx_cur, cy_cur, 11.0, 3.0, white, 0.9);
    c.draw_circle(cx_cur, cy_cur, 20.0, 2.0, accent, 0.25);

    // =========================================================================
    // RIGHT PANEL: Live 6-Raptor Cluster Throttle + Draining Tanks + Sweeping Radar
    // =========================================================================
    c.stroke_rect(1404, 110, 620, 885, 3, dim_cyan);
    c.draw_text(1430, 132, "PROPULSION / JEZERO RADAR", 3, accent);

    let rx = 1714.0;
    let ry = 375.0;
    c.draw_circle(rx, ry, 165.0, 3.0, dim_cyan, 0.04);
    for idx in 0..6 {
        let ang = (idx as f64 / 6.0) * TAU;
        let is_inner = idx < 3;
        let ro = if is_inner { 52.0 } else { 112.0 };
        let rr = if is_inner { 26.0 } else { 36.0 };
        let firing = tel.thrust_norm > 0.05 && (chapter == 1 || chapter == 4 || is_inner);
        let col = if firing { green } else { dim_cyan };
        let fill = if firing { 0.22 + 0.65 * tel.thrust_norm } else { 0.08 };
        c.draw_circle(rx + ro * ang.cos(), ry + ro * ang.sin(), rr, 4.0, col, fill);
    }
    let thr_lbl = format!("THRUST {:5.1}%", tel.thrust_norm * 100.0);
    c.draw_text(1585, 558, &thr_lbl, 3, if tel.thrust_norm > 0.05 { green } else { dim_cyan });

    // Live Draining Propellant Bars (LOX & CH4)
    let lox_pct = match chapter {
        1 => (94.0 - seq_u * 26.0).clamp(10.0, 100.0),
        3 => 48.0,
        _ => (24.0 - seq_u * 4.0).clamp(8.0, 100.0),
    };
    let ch4_pct = (lox_pct - 2.5).clamp(6.0, 100.0);
    c.draw_text(1442, 608, &format!("LOX  CRYO {:4.1}%", lox_pct), 3, cyan);
    c.fill_rect(1442, 642, 540, 28, [16, 36, 56], 1.0);
    c.fill_rect(1442, 642, ((lox_pct / 100.0) * 540.0) as usize, 28, cyan, 0.88);

    c.draw_text(1442, 692, &format!("CH4  CRYO {:4.1}%", ch4_pct), 3, green);
    c.fill_rect(1442, 726, 540, 28, [16, 36, 56], 1.0);
    c.fill_rect(1442, 726, ((ch4_pct / 100.0) * 540.0) as usize, 28, green, 0.88);

    // Sweeping Jezero Crater Landing Radar Target Box
    c.stroke_rect(1442, 788, 540, 178, 2, dim_cyan);
    c.draw_text(1462, 804, "JEZERO LZ-01  18.38N 77.58E", 3, white);
    let rcx = 1712.0;
    let rcy = 898.0;
    c.draw_circle(rcx, rcy, 56.0, 2.5, green, 0.05);
    c.draw_circle(rcx, rcy, 26.0, 2.0, green, 0.12);
    c.draw_line(rcx - 68.0, rcy, rcx + 68.0, rcy, 2.0, dim_cyan);
    c.draw_line(rcx, rcy - 64.0, rcx, rcy + 64.0, 2.0, dim_cyan);
    // Rotating live radar sweep beam
    let sweep_ang = seq_u * TAU * 3.0;
    c.draw_line(rcx, rcy, rcx + 55.0 * sweep_ang.cos(), rcy + 55.0 * sweep_ang.sin(), 3.5, green);

    save_png_rgb8(out_path, w as u32, h as u32, &c.rgb);
}

/// Bakes fallback `cockpit_mfd.png` PLUS a live 60-frame animated MFD sequence (`mfd_seq/cockpit_mfd_000..059.png`)
/// synchronized directly to Rust RK4 telemetry during Chapters 1, 3, and 5 interior cockpit cutaways!
pub fn bake_cockpit_mfd_suite(out_dir: &Path, chapter: usize, sim_path: Option<&Path>) {
    let default_tel = MfdFrameTel {
        local_frame: 1800,
        altitude_m: if chapter == 1 { 520_000.0 } else if chapter == 3 { 48_000.0 } else { 0.0 },
        velocity_ms: if chapter == 1 { 9400.0 } else if chapter == 3 { 6200.0 } else { 0.0 },
        mach: if chapter == 3 { 24.5 } else { 0.0 },
        g_load: if chapter == 3 { 4.2 } else if chapter == 1 { 2.3 } else { 0.38 },
        dynamic_pressure_pa: if chapter == 3 { 9800.0 } else { 0.0 },
        stagnation_temp_k: if chapter == 3 { 2680.0 } else { 250.0 },
        thrust_norm: if chapter == 1 { 1.0 } else { 0.0 },
        ship_rot_rad: [if chapter == 3 { -1.22 } else { 0.0 }, 0.0, 0.0],
    };

    // Always bake static base `cockpit_mfd.png`
    render_mfd_image(&out_dir.join("cockpit_mfd.png"), chapter, &default_tel, 0.5);

    // Cutaway window ranges matching blender/scene_director.py (600 frames = 10s -> 60 live 6Hz frames)
    let cutaway_start: Option<usize> = match chapter {
        1 => Some(1650),
        3 => Some(1750),
        5 => Some(1550),
        _ => None,
    };

    if let (Some(start_f), Some(sp)) = (cutaway_start, sim_path) {
        if let Ok(file) = File::open(sp) {
            if let Ok(sim) = serde_json::from_reader::<_, SimFile>(BufReader::new(file)) {
                let seq_dir = out_dir.join("mfd_seq");
                fs::create_dir_all(&seq_dir).expect("Failed to create mfd_seq dir");
                println!(
                    "[TEXGEN V6] Baking 60-frame Live Animated Glass Cockpit MFD Sequence (Ch {}, frames {}..{})...",
                    chapter,
                    start_f,
                    start_f + 600
                );

                (0..60usize).into_par_iter().for_each(|k| {
                    let target_lf = start_f + k * 10;
                    let idx = target_lf.saturating_sub(1).min(sim.frames.len() - 1);
                    let tel = &sim.frames[idx];
                    let out_p = seq_dir.join(format!("cockpit_mfd_{:03}.png", k));
                    render_mfd_image(&out_p, chapter, tel, (k as f64) / 59.0);
                });
            }
        }
    }
}
