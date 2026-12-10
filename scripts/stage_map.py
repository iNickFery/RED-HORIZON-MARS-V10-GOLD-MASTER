"""RED HORIZON V10.6 — Ultra-Light 20-Part Render Map (18,000 Frames @ 60fps = 5:00.00).
Load-balanced across all 5 Chapters so EVERY single part finishes fast (~25-60 min on 1080p):
  - Chapter 1 (Earth LEO + Aurora + TMI):      4 parts (Parts 1..4)
  - Chapter 2 (Fast Deep-Space 4-Body):        3 parts (Parts 5..7)
  - Chapter 3 (Heavy Mach-28 CFD Bow-Shock):   4 parts (Parts 8..11)
  - Chapter 4 (Heavy Jezero DEM + SRP):        4 parts (Parts 12..15)
  - Chapter 5 (Heaviest Regolith/EVA/Habitat): 5 parts (Parts 16..20, just 32..45 f/w!)
Every part is an exact multiple of 20 frames, exact 48kHz sample count, and splits in pure silence."""
import argparse
import json

STAGES = {
    # Chapter 1 (3,600 frames -> 4 parts)
    1:  {"chapter": 1, "start": 1,    "end": 800,  "label": "Part 01 (Ch 1A: LEO Gateway Undocking & Aurora)"},
    2:  {"chapter": 1, "start": 801,  "end": 1600, "label": "Part 02 (Ch 1B: 6-Raptor TMI Ignition & Vacuum Plume)"},
    3:  {"chapter": 1, "start": 1601, "end": 2400, "label": "Part 03 (Ch 1C: Flight Deck 2.5G Pull & Live MFD)"},
    4:  {"chapter": 1, "start": 2401, "end": 3600, "label": "Part 04 (Ch 1D: Leaving Earth's Gravity Well)"},
    # Chapter 2 (3,600 frames -> 3 fast deep-space parts)
    5:  {"chapter": 2, "start": 1,    "end": 1000, "label": "Part 05 (Ch 2A: 4-Body Heliocentric Silence & Milky Way)"},
    6:  {"chapter": 2, "start": 1001, "end": 2400, "label": "Part 06 (Ch 2B: Cryo-Steel 4K Macro Glide)"},
    7:  {"chapter": 2, "start": 2401, "end": 3600, "label": "Part 07 (Ch 2C: Phobos Silhouette & Mars Reveal)"},
    # Chapter 3 (3,600 frames -> 4 parts)
    8:  {"chapter": 3, "start": 1,    "end": 880,  "label": "Part 08 (Ch 3A: Entry Interface 125 km, Mach 28)"},
    9:  {"chapter": 3, "start": 881,  "end": 1720, "label": "Part 09 (Ch 3B: Detached Bow-Shock Plasma Inferno)"},
    10: {"chapter": 3, "start": 1721, "end": 2560, "label": "Part 10 (Ch 3C: Flight Deck Red Alert & Gold Visors)"},
    11: {"chapter": 3, "start": 2561, "end": 3600, "label": "Part 11 (Ch 3D: Incandescent Hex TPS & Blackout End)"},
    # Chapter 4 (3,600 frames -> 4 exact 900-frame quarters)
    12: {"chapter": 4, "start": 1,    "end": 900,  "label": "Part 12 (Ch 4A: 18 km Aerodynamic Flaps over Jezero)"},
    13: {"chapter": 4, "start": 901,  "end": 1800, "label": "Part 13 (Ch 4B: 70-Deg Belly-Flop Flip Maneuver)"},
    14: {"chapter": 4, "start": 1801, "end": 2700, "label": "Part 14 (Ch 4C: Supersonic Retropropulsion Shock Diamonds)"},
    15: {"chapter": 4, "start": 2701, "end": 3600, "label": "Part 15 (Ch 4D: Jezero Delta Mesas & Dust Devils)"},
    # Chapter 5 (3,600 frames -> 5 ultra-light parts, 32..45 f/w!)
    16: {"chapter": 5, "start": 1,    "end": 900,  "label": "Part 16 (Ch 5A: 200m Hover-Slam & Landing Leg Deploy)"},
    17: {"chapter": 5, "start": 901,  "end": 1600, "label": "Part 17 (Ch 5B: Touchdown & 6,000-Particle Regolith)"},
    18: {"chapter": 5, "start": 1601, "end": 2300, "label": "Part 18 (Ch 5C: Flight Deck Silence After Cutoff)"},
    19: {"chapter": 5, "start": 2301, "end": 2960, "label": "Part 19 (Ch 5D: First EVA Footsteps & Mars Habitat Dome)"},
    20: {"chapter": 5, "start": 2961, "end": 3600, "label": "Part 20 (Ch 5E: Martian Blue Sunset & IMAX Credits)"},
}

TOTAL_STAGES = len(STAGES)

def get_stage_info(stage_id: int) -> dict:
    if stage_id not in STAGES:
        raise ValueError(f"Invalid stage {stage_id}: must be 1..{TOTAL_STAGES}")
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
