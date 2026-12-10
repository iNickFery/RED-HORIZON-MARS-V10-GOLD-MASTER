use serde::Deserialize;
use std::fs::File;
use std::io::BufReader;
use std::path::Path;

#[derive(Deserialize, Clone, Debug)]
pub struct PhysicsParams {
    pub leo_altitude_km: f64,
    pub transfer_days: f64,
    pub entry_velocity_ms: f64,
    pub entry_flight_path_deg: f64,
    pub entry_mass_kg: f64,
    pub tps_emissivity: f64,
    pub nose_radius_m: f64,
    pub regolith_particles: usize,
}

#[derive(Deserialize, Clone, Debug)]
pub struct MissionConfig {
    pub physics: PhysicsParams,
}

impl Default for PhysicsParams {
    fn default() -> Self {
        Self {
            leo_altitude_km: 408.0,
            transfer_days: 210.0,
            entry_velocity_ms: 7250.0,
            entry_flight_path_deg: -12.8,
            entry_mass_kg: 165_000.0,
            tps_emissivity: 0.86,
            nose_radius_m: 4.5,
            regolith_particles: 6000,
        }
    }
}

pub fn load_physics_params(path: Option<&Path>) -> PhysicsParams {
    if let Some(p) = path {
        if let Ok(file) = File::open(p) {
            if let Ok(cfg) = serde_json::from_reader::<_, MissionConfig>(BufReader::new(file)) {
                println!("[MARS_PHYSICS V7] Loaded custom mission config from {}", p.display());
                return cfg.physics;
            }
        }
    }
    PhysicsParams::default()
}
