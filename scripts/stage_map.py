"""RED HORIZON V10.4 — Ultra-Safe 10-Stage Render Map (18,000 Frames @ 60fps = 5:00.00).
Every single chapter (3,600 frames) is split into 2 balanced halves so EVERY stage runs
at <= 100 frames/worker across 20 Ubuntu 26.04 workers (80, 90, or 100 frames/worker).
Every split falls on an exact multiple of 20 frames, exact 48kHz audio sample boundary,
and pure narration silence (zero mid-sentence or mid-cockpit cutaway splits)."""
import argparse
import json

STAGES = {
    1:  {"chapter": 1, "start": 1,    "end": 1600, "label": "Stage 01 (Ch 1A: LEO Gateway, Aurora & TMI Ignition)"},
    2:  {"chapter": 1, "start": 1601, "end": 3600, "label": "Stage 02 (Ch 1B: Flight Deck 2.5G Pull & Earth Escape)"},
    3:  {"chapter": 2, "start": 1,    "end": 1800, "label": "Stage 03 (Ch 2A: 4-Body Heliocentric Silence & Cryo-Steel)"},
    4:  {"chapter": 2, "start": 1801, "end": 3600, "label": "Stage 04 (Ch 2B: Deep-Space Glide, Phobos & Mars Reveal)"},
    5:  {"chapter": 3, "start": 1,    "end": 1600, "label": "Stage 05 (Ch 3A: Mach 28 Entry & Detached Bow-Shock Inferno)"},
    6:  {"chapter": 3, "start": 1601, "end": 3600, "label": "Stage 06 (Ch 3B: Flight Deck Plasma Alert & Hex TPS Glow)"},
    7:  {"chapter": 4, "start": 1,    "end": 1800, "label": "Stage 07 (Ch 4A: 18 km Aero Flaps & Belly-Flop Flip)"},
    8:  {"chapter": 4, "start": 1801, "end": 3600, "label": "Stage 08 (Ch 4B: Supersonic Retropropulsion & Jezero Delta)"},
    9:  {"chapter": 5, "start": 1,    "end": 1600, "label": "Stage 09 (Ch 5A: Final Hover-Slam, Touchdown & 6k Regolith)"},
    10: {"chapter": 5, "start": 1601, "end": 3600, "label": "Stage 10 (Ch 5B: Cockpit Silence, EVA, Habitat & Blue Sunset)"},
}

def get_stage_info(stage_id: int) -> dict:
    if stage_id not in STAGES:
        raise ValueError(f"Invalid stage {stage_id}: must be 1..10")
    info = dict(STAGES[stage_id])
    info["stage"] = stage_id
    info["frames"] = info["end"] - info["start"] + 1
    info["start_sec"] = (info["start"] - 1) / 60.0
    info["duration_sec"] = info["frames"] / 60.0
    return info

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--stage", type=int, required=True)
    p.add_argument("--shell", action="store_true", help="Print KEY=VALUE lines for POSIX shell eval")
    args = p.parse_args()
    info = get_stage_info(args.stage)
    if args.shell:
        print(f"STAGE={info['stage']}")
        print(f"CHAPTER={info['chapter']}")
        print(f"STAGE_START={info['start']}")
        print(f"STAGE_END={info['end']}")
        print(f"STAGE_FRAMES={info['frames']}")
        print(f"STAGE_START_SEC={info['start_sec']:.6f}")
        print(f"STAGE_DUR_SEC={info['duration_sec']:.6f}")
    else:
        print(json.dumps(info, indent=2))

if __name__ == "__main__":
    main()
