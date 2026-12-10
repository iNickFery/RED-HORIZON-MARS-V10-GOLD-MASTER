"""RED HORIZON V10.6 — Ultra-Light 20-Part × 20-Worker GitHub Actions Render Time Estimator.
Models Cycles CPU + OpenImageDenoise + Rust mars_post wall-clock time per shard on
Ubuntu 26.04 GitHub Runners (4 vCPU, 16 GB RAM, 345 min safety ceiling)."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stage_map import STAGES, get_stage_info

PRESETS = {
    "preview_720p_60fps": {"res_x": 1280, "res_y": 720,  "samples": 20, "base_sec_per_frame_4vcpu": 18.0},
    "fast_1080p_60fps":   {"res_x": 1920, "res_y": 1080, "samples": 24, "base_sec_per_frame_4vcpu": 31.0},
    "cinema_1080p_60fps": {"res_x": 1920, "res_y": 1080, "samples": 44, "base_sec_per_frame_4vcpu": 58.0},
    "master_4k_60fps":    {"res_x": 3840, "res_y": 2160, "samples": 64, "base_sec_per_frame_4vcpu": 195.0},
}

CHAPTER_COMPLEXITY = {
    1: 1.12,  # Earth 3-shell + Orbital Gateway + Aurora + Vacuum Plume
    2: 0.72,  # Deep space + Mars globe + Phobos (fastest!)
    3: 1.28,  # 64^3 CFD Mach-28 Bow-Shock Plasma + Cockpit Cutaway
    4: 1.22,  # Jezero 16-bit DEM + 12k boulders + SRP Mach Diamonds + Dust Devils
    5: 1.32,  # Full Jezero DEM + Mie Blue Sunset + Dust Devils + 6k Regolith + EVA + Habitat
}

def estimate_stage(stage_id: int, preset_name: str, workers: int = 20):
    info = get_stage_info(stage_id)
    p = PRESETS[preset_name]
    mult = CHAPTER_COMPLEXITY[info["chapter"]]
    frames_per_worker = info["frames"] // workers

    sec_per_frame = p["base_sec_per_frame_4vcpu"] * mult + 0.45
    worker_min = (frames_per_worker * sec_per_frame) / 60.0
    total_wall_min = 4.0 + worker_min + 2.5
    fits_github_limit = worker_min < 330.0

    return {
        "stage": stage_id,
        "chapter": info["chapter"],
        "frame_range": f"{info['start']}..{info['end']}",
        "stage_frames": info["frames"],
        "duration_sec": round(info["duration_sec"], 1),
        "frames_per_worker": frames_per_worker,
        "est_sec_per_frame": round(sec_per_frame, 1),
        "est_worker_minutes": round(worker_min, 1),
        "est_total_wall_minutes": round(total_wall_min, 1),
        "github_6h_limit_safe": fits_github_limit,
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", choices=list(PRESETS.keys()), default="cinema_1080p_60fps")
    ap.add_argument("--workers", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    plans = [estimate_stage(s, args.preset, args.workers) for s in sorted(STAGES.keys())]
    if args.json:
        print(json.dumps(plans, indent=2))
        return

    print(f"RED HORIZON V10.6 — Ultra-Light 20-Part × {args.workers}-Worker Ubuntu 26.04 Plan ({args.preset})")
    print("-" * 92)
    print(f"{'Part':<8} {'Ch':<4} {'Frames':<12} {'F/Worker':<10} {'Sec/F':<8} {'Worker (m)':<12} {'Total':<10} {'6h Safe?'}")
    print("-" * 92)
    for pl in plans:
        safe = "YES (FAST)" if pl["est_worker_minutes"] < 90.0 else ("YES (SAFE)" if pl["github_6h_limit_safe"] else "NO")
        print(
            f"Pt {pl['stage']:02d}    {pl['chapter']:<4} {pl['frame_range']:<12} {pl['frames_per_worker']:<10} "
            f"{pl['est_sec_per_frame']:<8} {pl['est_worker_minutes']:<12} {pl['est_total_wall_minutes']:<8}m  {safe}"
        )

if __name__ == "__main__":
    main()
