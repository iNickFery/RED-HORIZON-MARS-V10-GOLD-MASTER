"""RED HORIZON V7 APEX — Automated Scientific & Repository Preflight Audit.
Runs in Stage 1 BEFORE spinning up 20 Ubuntu 26.04 Cycles render workers to guarantee
zero NaNs, exact frame count, physical bounds, and valid Blender 4.3 Python scripts."""
import argparse
import ast
import json
import math
import sys
from pathlib import Path

def audit_sim_cache(sim_path: Path):
    with open(sim_path, "r", encoding="utf-8") as fp:
        sim = json.load(fp)

    ch = sim["chapter"]
    frames = sim["frames"]
    assert len(frames) == 3600, f"Expected 3600 frames, got {len(frames)}"
    assert sim["fps"] == 60.0, f"Expected 60.0 fps, got {sim['fps']}"

    prev_lf = 0
    for f in frames:
        lf = f["local_frame"]
        assert lf == prev_lf + 1, f"Non-sequential local_frame at {lf}"
        prev_lf = lf

        for key in (
            "altitude_m", "velocity_ms", "mach", "g_load",
            "dynamic_pressure_pa", "stagnation_temp_k", "wake_temp_k",
            "solar_irradiance_w_m2", "comms_delay_min"
        ):
            val = f[key]
            assert math.isfinite(val), f"Non-finite {key} at frame {lf}"

        assert f["altitude_m"] >= 0.0, f"Negative altitude at frame {lf}"
        assert 100.0 <= f["stagnation_temp_k"] <= 4000.0, f"Out-of-bounds TPS temp at frame {lf}"
        assert 0.0 <= f["g_load"] <= 15.0, f"Unphysical G-load at frame {lf}: {f['g_load']}"
        assert 0.0 <= f["thrust_norm"] <= 1.001, f"Invalid thrust_norm at frame {lf}"

    if ch == 2:
        track = sim.get("orbital_track", [])
        assert len(track) >= 60, f"Missing 4-body orbital_track in Chapter 2 ({len(track)} pts)"
        # Check orbital energy stability (perturbed 4-body solar-system conservation)
        e0 = frames[0]["specific_energy_mj_kg"]
        e_end = frames[-1]["specific_energy_mj_kg"]
        drift = abs(e_end - e0) / max(1.0, abs(e0))
        assert drift < 0.08, f"4-body orbital energy drift too large: {drift:.4f}"
        print(f"[AUDIT OK] Chapter 2 4-Body Heliocentric Track ({len(track)} pts, dE/E={drift:.4f})")

    if ch == 5:
        reg = sim.get("regolith_cloud", [])
        assert len(reg) == 3600, f"Expected 3600 regolith frames in Ch 5, got {len(reg)}"
        peak_pts = max(len(r["particles"]) for r in reg)
        assert peak_pts >= 1000, f"Too few regolith particles in Ch 5 ({peak_pts})"
        print(f"[AUDIT OK] Chapter 5 Ballistic Regolith Cloud verified (peak {peak_pts} particles/frame)")

    print(f"[AUDIT OK] Chapter {ch} sim_cache passed all 3,600-frame physical invariant checks!")

def audit_repo_python(repo_root: Path):
    py_files = sorted(repo_root.rglob("*.py"))
    for pf in py_files:
        src = pf.read_text(encoding="utf-8")
        assert "\x0c" not in src, f"Corrupted form-feed escape in {pf}"
        ast.parse(src, filename=str(pf))
        if "blender" in pf.parts:
            assert ('inputs[' + '"A"]') not in src and ("inputs[" + "'A']") not in src, f"Unsafe Blender 4.3 Mix socket in {pf}"
    print(f"[AUDIT OK] Validated {len(py_files)} Python scripts (AST + Blender 4.3 safety).")

def audit_mission_config(cfg_path: Path):
    if not cfg_path.exists():
        print("[AUDIT] No mission_config.json found; defaults will be used.")
        return
    with open(cfg_path, "r", encoding="utf-8") as fp:
        cfg = json.load(fp)
    assert "physics" in cfg and "cinematography" in cfg, "Invalid mission_config.json schema"
    assert -18.0 <= cfg["physics"]["entry_flight_path_deg"] <= -8.0
    assert 0.5 <= cfg["physics"]["tps_emissivity"] <= 0.99
    print(f"[AUDIT OK] mission_config.json schema & physical bounds verified.")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sim", required=True)
    p.add_argument("--config", default="mission_config.json")
    p.add_argument("--repo", default=".")
    args = p.parse_args()

    audit_mission_config(Path(args.config))
    audit_repo_python(Path(args.repo))
    audit_sim_cache(Path(args.sim))
    print("[PREFLIGHT V10 GOLD MASTER] ALL CHECKS GREEN — CLEARED FOR 20-WORKER LAUNCH!")

if __name__ == "__main__":
    main()
