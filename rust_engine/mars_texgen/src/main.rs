mod cockpit_mfd;
mod io_formats;
mod jezero_dem;
mod noise;
mod planets_pbr;
mod spacecraft_pbr;
mod starfield_hdri;
mod station_eva_pbr;

use std::env;
use std::fs;
use std::path::PathBuf;
use std::time::Instant;

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut chapter: usize = 1;
    let mut out_dir = PathBuf::from("textures");
    let mut preset = String::from("4k");
    let mut sim_path: Option<PathBuf> = None;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--chapter" => {
                i += 1;
                chapter = args[i].parse().expect("Invalid --chapter (1..5)");
            }
            "--outdir" => {
                i += 1;
                out_dir = PathBuf::from(&args[i]);
            }
            "--preset" => {
                i += 1;
                preset = args[i].clone();
            }
            "--sim" => {
                i += 1;
                sim_path = Some(PathBuf::from(&args[i]));
            }
            _ => {}
        }
        i += 1;
    }

    fs::create_dir_all(&out_dir).expect("Failed to create texture output directory");

    let (sq_res, eq_w, eq_h, dem_res, prop_res) = match preset.as_str() {
        "2k" => (2048usize, 2048usize, 1024usize, 1024usize, 1024usize),
        "8k" => (4096usize, 8192usize, 4096usize, 2048usize, 2048usize),
        _ => (4096usize, 4096usize, 2048usize, 2048usize, 2048usize),
    };

    let t0 = Instant::now();
    println!(
        "[MARS_TEXGEN V6] Baking Chapter {} Complete PBR + HDRI + Live Animated MFD Suite (preset={})...",
        chapter, preset
    );

    starfield_hdri::bake_starfield_hdri(&out_dir, eq_w, eq_h);
    spacecraft_pbr::bake_hull_steel_pbr(&out_dir, sq_res);
    spacecraft_pbr::bake_tps_hex_pbr(&out_dir, sq_res);
    cockpit_mfd::bake_cockpit_mfd_suite(&out_dir, chapter, sim_path.as_deref());

    match chapter {
        1 => {
            planets_pbr::bake_earth_pbr(&out_dir, eq_w, eq_h);
            station_eva_pbr::bake_kapton_gold_foil(&out_dir, prop_res);
            station_eva_pbr::bake_solar_array_pbr(&out_dir, prop_res);
        }
        2 | 3 => {
            planets_pbr::bake_mars_orbital_pbr(&out_dir, eq_w, eq_h);
        }
        4 => {
            jezero_dem::bake_jezero_terrain_pbr(&out_dir, dem_res, sq_res);
        }
        5 => {
            jezero_dem::bake_jezero_terrain_pbr(&out_dir, dem_res, sq_res);
            station_eva_pbr::bake_kapton_gold_foil(&out_dir, prop_res);
            station_eva_pbr::bake_solar_array_pbr(&out_dir, prop_res);
            station_eva_pbr::bake_eva_suit_fabric(&out_dir, prop_res);
            station_eva_pbr::bake_habitat_kevlar_pbr(&out_dir, prop_res);
        }
        _ => panic!("Chapter must be 1..=5"),
    }

    println!(
        "[MARS_TEXGEN V6] Completed all PBR maps + Live MFD sequence in {:.2}s!",
        t0.elapsed().as_secs_f64()
    );
}


#[cfg(test)]
mod tests {
    use super::noise::{blackbody_rgb, fbm3, ridged3};

    #[test]
    fn test_blackbody_and_noise_bounds() {
        let hot = blackbody_rgb(12000.0);
        let cool = blackbody_rgb(3200.0);
        assert!(hot[2] > cool[2], "Hot O/B star must have stronger blue emission than M star");
        assert!(cool[0] > cool[2], "Cool M star must be redder than blue");
        let n = fbm3(1.2, 3.4, 5.6, 5, 2.0, 0.5);
        assert!((0.0..=1.0).contains(&n));
        let r = ridged3(2.1, -0.4, 1.7, 4);
        assert!((0.0..=1.0).contains(&r));
    }
}
