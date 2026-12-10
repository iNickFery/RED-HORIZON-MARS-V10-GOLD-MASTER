mod aurora;
mod bow_shock;
mod cfd_math;
mod dust_devil;
mod hdr_atlas;
mod mach_plume;

use std::env;
use std::fs;
use std::path::PathBuf;
use std::time::Instant;

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut out_dir = PathBuf::from("volumes");

    let mut i = 1;
    while i < args.len() {
        if args[i] == "--outdir" && i + 1 < args.len() {
            out_dir = PathBuf::from(&args[i + 1]);
            i += 1;
        }
        i += 1;
    }

    fs::create_dir_all(&out_dir).expect("Failed to create volume output directory");
    let t0 = Instant::now();
    println!(
        "[MARS_VOLUME V9] Baking 5x 3D Compressible CFD, Dust Devil & Aurora Volume Atlases into {}...",
        out_dir.display()
    );

    bow_shock::solve_bow_shock_volume(&out_dir);
    mach_plume::solve_raptor_plume_volumes(&out_dir);
    dust_devil::solve_dust_devil_volume(&out_dir);
    aurora::solve_aurora_curtain_volume(&out_dir);

    println!(
        "[MARS_VOLUME V9] All 5 3D Volume Atlases baked in {:.2}s!",
        t0.elapsed().as_secs_f64()
    );
}

#[cfg(test)]
mod tests {
    use super::cfd_math::*;

    #[test]
    fn test_rankine_hugoniot_co2_hypersonic_limit() {
        let ratio = rh_density_ratio(25.0, GAMMA_MARS_CO2);
        assert!(ratio > 7.4 && ratio < 7.85, "Unexpected CO2 compression ratio: {}", ratio);
        let t_rat = rh_temp_ratio(25.0, GAMMA_MARS_CO2);
        assert!(t_rat > 80.0, "Hypersonic Mach 25 shock temperature jump too low: {}", t_rat);
    }

    #[test]
    fn test_billig_standoff_and_pack_cell() {
        let delta_r = billig_standoff_ratio(25.0);
        assert!(delta_r > 0.14 && delta_r < 0.16, "Billig standoff out of expected range: {}", delta_r);
        let lam = pack_shock_cell_length(3.4, 2.85);
        assert!(lam > 10.0 && lam < 14.0, "Pack cell length unexpected: {}", lam);
    }
}
