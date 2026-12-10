"""RED HORIZON V8 MASTERPIECE — 20-Worker GitHub Actions Performance & Render Time Estimator.
Models Cycles CPU + OpenImageDenoise + Rust mars_post wall-clock time per shard on
Ubuntu 26.04 GitHub Runners (4 vCPU, 16 GB RAM, 345 min safety ceiling)."""
import argparse
import json

PRESETS = {
    "preview_720p_60fps": {"res_x": 1280, "res_y": 720, "samples": 20, "base_sec_per_frame_4vcpu": 18.0},
    "cinema_1080p_60fps": {"res_x": 1920, "res_y": 1080, "samples": 44, "base_sec_per_frame_4vcpu": 58.0},
    "master_4k_60fps":    {"res_x": 3840, "res_y": 2160, "samples": 64, "base_sec_per_frame_4vcpu": 195.0},
}

# Volume/terrain raymarch complexity multipliers per chapter
CHAPTER_COMPLEXITY = {
    1: 1.05,  # Earth 3-shell + Orbital Gateway + Vacuum Plume
    2: 0.72,  # Deep space + Mars globe (fastest!)
    3: 1.28,  # 64^3 CFD Mach-28 Bow-Shock Plasma + Cockpit Cutaway
    4: 1.22,  # Jezero 16-bit DEM + 12k boulders + SRP Mach Diamonds + Dust Devils
    5: 1.32,  # Full Jezero DEM + Mie Blue Sunset + Dust Devils + 6k Regolith + EVA Spotlights
}

def estimate_plan(chapter: int, preset_name: str, workers: int = 20, frames: int = 3600):
    p = PRESETS[preset_name]
    mult = CHAPTER_COMPLEXITY.get(chapter, 1.0)
    frames_per_worker = frames // workers

    # Cycles CPU render time + Rust mars_post (Kodak Halation + Panavision Flare + Grain ~0.45s/frame)
    sec_per_frame = p["base_sec_per_frame_4vcpu"] * mult + 0.45
    worker_min = (frames_per_worker * sec_per_frame) / 60.0
    stage1_min = 4.5  # Rust workspace build (cached ~1m) + 4K TexGen + 4 CFD Volumes + Audio
    stage3_min = 3.5  # Download 20 shards + Sidechain Narration + 10-bit x264 Master
    total_wall_min = stage1_min + worker_min + stage3_min
    fits_github_limit = worker_min < 330.0

    return {
        "chapter": chapter,
        "preset": preset_name,
        "resolution": f"{p['res_x']}x{p['res_y']}",
        "samples": p["samples"],
        "workers": workers,
        "frames_per_worker": frames_per_worker,
        "est_sec_per_frame": round(sec_per_frame, 1),
        "est_worker_minutes": round(worker_min, 1),
        "est_total_wall_minutes": round(total_wall_min, 1),
        "github_6h_limit_safe": fits_github_limit,
        "recommended_shards_if_over": workers if fits_github_limit else max(workers, int((frames * sec_per_frame / 60.0) / 260.0) + 1),
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", choices=list(PRESETS.keys()), default="cinema_1080p_60fps")
    ap.add_argument("--workers", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    plans = [estimate_plan(ch, args.preset, args.workers) for ch in range(1, 6)]
    if args.json:
        print(json.dumps(plans, indent=2))
        return

    print(f"RED HORIZON V8 — {args.workers}-Worker Ubuntu 26.04 Render Plan ({args.preset})")
    print("-" * 86)
    print(f"{'Chapter':<10} {'Frames/W':<10} {'Sec/Frame':<12} {'Worker (m)':<12} {'Total Wall':<12} {'6h Safe?'}")
    print("-" * 86)
    for pl in plans:
        safe = "YES" if pl["github_6h_limit_safe"] else f"NO (use {pl['recommended_shards_if_over']} shards)"
        print(
            f"Ch {pl['chapter']:<7} {pl['frames_per_worker']:<10} {pl['est_sec_per_frame']:<12} "
            f"{pl['est_worker_minutes']:<12} {pl['est_total_wall_minutes']:<10}m  {safe}"
        )

if __name__ == "__main__":
    main()
