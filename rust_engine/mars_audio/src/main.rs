use serde::Deserialize;
use std::env;
use std::f64::consts::TAU;
use std::fs::File;
use std::io::{BufReader, BufWriter, Write};

const SAMPLE_RATE: u32 = 48_000;
const DURATION_SEC: usize = 60;
const TOTAL_SAMPLES: usize = (SAMPLE_RATE as usize) * DURATION_SEC;

#[derive(Deserialize)]
struct FrameTelemetry {
    chapter: usize,
    dynamic_pressure_pa: f64,
    plasma_intensity: f64,
    thrust_norm: f64,
    rcs_pulse: f64,
}

#[derive(Deserialize)]
struct SimBundle {
    chapter: usize,
    fps: f64,
    frames: Vec<FrameTelemetry>,
}

struct Rng(u64);
impl Rng {
    fn next_f64(&mut self) -> f64 {
        let mut x = self.0;
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        self.0 = x;
        ((x as f64) / (u64::MAX as f64)) * 2.0 - 1.0
    }
}

/// Cathedral Pipe Organ + Low Hans Zimmer Cinema Brass Swell Engine
fn cinema_score(t: f64, chapter: usize) -> (f64, f64) {
    let freqs: &[f64] = match chapter {
        1 => &[36.71, 73.42, 110.00, 146.83, 220.00, 293.66], // D minor Heroic Departure
        2 => &[32.70, 65.41, 98.00, 146.83, 196.00, 293.66],  // C sus2 Vast Interstellar Silence
        3 => &[36.71, 55.00, 73.42, 110.00, 174.61, 233.08],  // D minor + Bb tension (Mach 28 Climax)
        4 => &[43.65, 65.41, 87.31, 130.81, 174.61, 261.63],  // F major/minor Urgent SRP
        _ => &[36.71, 73.42, 110.00, 164.81, 220.00, 329.63], // D add9 Transcendent Blue Sunset EVA
    };

    let swell = 0.52 + 0.48 * (t * 0.14).sin().powi(2);
    let mut left = 0.0;
    let mut right = 0.0;

    for (idx, &f) in freqs.iter().enumerate() {
        let detune_l = 1.0 - 0.0012 * ((idx as f64) + 1.0) * 0.35;
        let detune_r = 1.0 + 0.0012 * ((idx as f64) + 1.0) * 0.35;
        let w = 1.0 / ((idx as f64) + 1.6);

        let sig_l = (TAU * f * detune_l * t).sin()
            + 0.38 * (TAU * 2.0 * f * detune_l * t).sin()
            + 0.16 * (TAU * 3.0 * f * detune_l * t).sin();
        let sig_r = (TAU * f * detune_r * t).sin()
            + 0.38 * (TAU * 2.0 * f * detune_r * t).sin()
            + 0.16 * (TAU * 3.0 * f * detune_r * t).sin();

        left += w * sig_l;
        right += w * sig_r;
    }

    // Deep Cinema Brass Horn Swell (saw-filtered sub-octave wave during dramatic peaks)
    let brass_f = freqs[1];
    let brass_env = if chapter == 5 && t > 38.0 {
        ((t - 38.0) / 14.0).clamp(0.0, 1.0) * 0.24
    } else if chapter == 3 && t > 20.0 && t < 48.0 {
        0.22 * ((t - 20.0) * 0.22).sin().abs()
    } else {
        0.0
    };
    let brass = brass_env
        * ((TAU * brass_f * t).sin()
            + 0.55 * (TAU * 2.0 * brass_f * t).sin()
            + 0.28 * (TAU * 3.0 * brass_f * t).sin()
            + 0.14 * (TAU * 4.0 * brass_f * t).sin());

    let tick = if chapter == 2 || chapter == 3 {
        let beat = (t * 2.0).fract();
        let env = (-beat * 32.0).exp();
        0.085 * env * (TAU * 880.0 * t).sin()
    } else {
        0.0
    };

    (
        left * 0.21 * swell + brass + tick,
        right * 0.21 * swell + brass * 0.96 - tick * 0.8,
    )
}

fn write_wav_16bit_stereo(path: &str, left: &[f64], right: &[f64]) {
    let num_samples = left.len();
    let byte_rate = SAMPLE_RATE * 4;
    let data_bytes = (num_samples * 4) as u32;
    let riff_size = 36 + data_bytes;

    let mut w = BufWriter::new(File::create(path).expect("Failed to create WAV"));
    w.write_all(b"RIFF").unwrap();
    w.write_all(&riff_size.to_le_bytes()).unwrap();
    w.write_all(b"WAVEfmt ").unwrap();
    w.write_all(&16u32.to_le_bytes()).unwrap();
    w.write_all(&1u16.to_le_bytes()).unwrap();
    w.write_all(&2u16.to_le_bytes()).unwrap();
    w.write_all(&SAMPLE_RATE.to_le_bytes()).unwrap();
    w.write_all(&byte_rate.to_le_bytes()).unwrap();
    w.write_all(&4u16.to_le_bytes()).unwrap();
    w.write_all(&16u16.to_le_bytes()).unwrap();
    w.write_all(b"data").unwrap();
    w.write_all(&data_bytes.to_le_bytes()).unwrap();

    for i in 0..num_samples {
        let l = (left[i].tanh() * 32000.0) as i16;
        let r = (right[i].tanh() * 32000.0) as i16;
        w.write_all(&l.to_le_bytes()).unwrap();
        w.write_all(&r.to_le_bytes()).unwrap();
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut sim_path = String::from("sim_cache.json");
    let mut out_wav = String::from("soundtrack.wav");

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--sim" => { i += 1; sim_path = args[i].clone(); }
            "--out" => { i += 1; out_wav = args[i].clone(); }
            _ => {}
        }
        i += 1;
    }

    let sim: SimBundle = serde_json::from_reader(BufReader::new(
        File::open(&sim_path).expect("Cannot open sim_cache.json"),
    ))
    .expect("Invalid JSON");

    let mut left = vec![0.0_f64; TOTAL_SAMPLES];
    let mut right = vec![0.0_f64; TOTAL_SAMPLES];
    let mut rng_l = Rng(0xDEAD_BEEF_CAFE_0001 + sim.chapter as u64);
    let mut rng_r = Rng(0xFEED_FACE_1234_9999 + sim.chapter as u64);

    let mut lp_rumble_l = 0.0_f64;
    let mut lp_rumble_r = 0.0_f64;
    let mut lp_wind = 0.0_f64;
    let mut bp_breath = 0.0_f64;
    let mut hp_rcs_prev = 0.0_f64;

    for s in 0..TOTAL_SAMPLES {
        let t = (s as f64) / (SAMPLE_RATE as f64);
        let f_idx = ((t * sim.fps) as usize).min(sim.frames.len() - 1);
        let tel = &sim.frames[f_idx];

        let (mut l, mut r) = cinema_score(t, sim.chapter);
        let nl = rng_l.next_f64();
        let nr = rng_r.next_f64();

        // Chapter 1: Orbital Gateway Docking Clamp Mechanical Release at t = 2.5s
        if tel.chapter == 1 && (2.5..3.3).contains(&t) {
            let dt = t - 2.5;
            let clunk = (-dt * 12.0).exp() * ((TAU * 92.0 * dt).sin() + 0.5 * (TAU * 218.0 * dt).sin()) * 0.45;
            l += clunk;
            r += clunk * 0.9;
        }

        // Rocket Engine Rumble
        let cutoff = if tel.chapter == 1 { 0.008 } else { 0.055 };
        lp_rumble_l += cutoff * (nl - lp_rumble_l);
        lp_rumble_r += cutoff * (nr - lp_rumble_r);

        let thrust_amp = tel.thrust_norm * if tel.chapter == 1 { 0.55 } else { 0.92 };
        let sub_throb = (TAU * 42.0 * t).sin() * 0.25 * tel.thrust_norm;
        l += lp_rumble_l * thrust_amp * 2.4 + sub_throb;
        r += lp_rumble_r * thrust_amp * 2.4 + sub_throb;

        // Cold-gas RCS Burst Hiss
        if tel.rcs_pulse > 0.05 {
            let hp = nl - hp_rcs_prev;
            hp_rcs_prev = nl;
            l += hp * tel.rcs_pulse * 0.14;
            r += hp * tel.rcs_pulse * 0.11;
        }

        // Hypersonic Mach-28 Plasma Buffeting
        if tel.plasma_intensity > 0.01 {
            let buffeting = (tel.dynamic_pressure_pa / 14_000.0).clamp(0.0, 1.0);
            let crackle = (nl * nr).abs() * tel.plasma_intensity * 0.35;
            l += lp_rumble_l * buffeting * 1.4 + crackle;
            r += lp_rumble_r * buffeting * 1.4 - crackle;
        }

        // Chapter 5: Touchdown Impact (22s), Martian Wind (>22.5s), EVA Breathing & Quindar Radio Beep (>38s)
        if tel.chapter == 5 {
            if (22.0..23.2).contains(&t) {
                let dt = t - 22.0;
                let thud = (-dt * 7.5).exp() * (TAU * (58.0 - 24.0 * dt) * dt).sin() * 0.95;
                l += thud;
                r += thud;
            }
            if t > 22.5 {
                let wind_in = rng_l.next_f64();
                lp_wind += 0.014 * (wind_in - lp_wind);
                let gust = 0.075 + 0.055 * (t * 0.31).sin().powi(2);
                l += lp_wind * gust;
                r += lp_wind * gust * 0.92;
            }
            // Intimate Spacewalk Astronaut Pressurized Breathing + Apollo-Style 2525Hz Quindar Telemetry Tone
            if t > 38.0 {
                let breath_phase = ((t - 38.0) / 4.2).fract();
                let inhale = if breath_phase < 0.38 {
                    (breath_phase / 0.38 * std::f64::consts::PI).sin()
                } else if breath_phase > 0.48 && breath_phase < 0.88 {
                    ((breath_phase - 0.48) / 0.40 * std::f64::consts::PI).sin() * 0.72
                } else {
                    0.0
                };
                bp_breath += 0.042 * (nl - bp_breath);
                let breath_sig = bp_breath * inhale * 0.14;
                l += breath_sig;
                r += breath_sig;

                // Iconic NASA Quindar radio chirp at t = 40.0s ("One step onto Mars") & t = 54.0s
                if (40.0..40.25).contains(&t) || (54.0..54.22).contains(&t) {
                    let freq = if t < 45.0 { 2525.0 } else { 2475.0 };
                    let chirp = 0.065 * (TAU * freq * t).sin();
                    l += chirp;
                    r += chirp;
                }
            }
        }

        let env = (t / 0.4).min(1.0) * (((DURATION_SEC as f64) - t) / 0.4).clamp(0.0, 1.0);
        left[s] = l * env;
        right[s] = r * env;
    }

    let delay_l = (SAMPLE_RATE as usize) * 87 / 1000;
    let delay_r = (SAMPLE_RATE as usize) * 113 / 1000;
    for s in delay_r..TOTAL_SAMPLES {
        left[s] += right[s - delay_l] * 0.24;
        right[s] += left[s - delay_r] * 0.24;
    }

    write_wav_16bit_stereo(&out_wav, &left, &right);
    println!("[MARS_AUDIO V5] Master 48kHz Stereo Score + EVA SFX written to {}", out_wav);
}
