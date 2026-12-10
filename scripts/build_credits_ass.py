"""RED HORIZON V10 GOLD MASTER — IMAX Opening Title Sequence (Chapter 1) &
Scientific Documentary End Credits Crawl (Chapter 5)."""
import argparse
from pathlib import Path

def write_credits_ass(chapter: int, out_path: Path):
    header = """[Script Info]
Title: RED HORIZON V9 IMAX Opening & End Credits
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: MainTitle,DejaVu Sans,68,&H00FFFFFF,&H000000FF,&H90000000,&H00000000,1,0,0,0,100,100,14.0,0,1,1.5,0,5,80,80,80,1
Style: SubTitle,DejaVu Sans,28,&H00CBE8FF,&H000000FF,&H90000000,&H00000000,0,0,0,0,100,100,6.0,0,1,1.0,0,5,80,80,80,1
Style: CreditLine,DejaVu Sans Mono,22,&H00DCE8F8,&H000000FF,&H96000000,&H00000000,0,0,0,0,100,100,2.5,0,1,1.2,0,2,80,80,150,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]

    if chapter == 1:
        lines.append(
            "Dialogue: 3,0:00:00.60,0:00:05.60,MainTitle,,0,0,0,,{\\fad(900,1100)\\pos(960,490)}RED HORIZON\n"
        )
        lines.append(
            "Dialogue: 3,0:00:01.40,0:00:05.80,SubTitle,,0,0,0,,{\\fad(900,1100)\\pos(960,565)}210 DAYS TO DUST  //  A 100% PROCEDURAL IMAX DOCUMENTARY\n"
        )
    elif chapter == 5:
        lines.append(
            "Dialogue: 3,0:00:51.00,0:00:59.60,CreditLine,,0,0,0,,{\\fad(900,800)\\move(960,920,960,210)}"
            "RED HORIZON: 210 DAYS TO DUST (V10 GOLD MASTER)\\N\\N"
            "PHYSICS ENGINE (RUST): 4-BODY RK4  |  J2 LEO  |  240HZ CO2 EDL  |  6,000-PARTICLE REGOLITH\\N"
            "3D VOLUMETRIC CFD (RUST): MACH 28 BOW SHOCK  |  PACK SHOCK DIAMONDS  |  DUST DEVILS  |  EARTH AURORA\\N"
            "PROCEDURAL PBR & HDRI (RUST): 55,000 BLACKBODY STARS  |  4K HEX TPS  |  16-BIT JEZERO DEM  |  LIVE 2K MFD\\N"
            "OPTICAL FINISHING (RUST): PANAVISION 65MM LENS FLARE  |  KODAK HALATION  |  2383 LUT  |  ISO 500T GRAIN\\N"
            "PATH TRACING: BLENDER 4.3 CYCLES + OPENIMAGEDENOISE  |  20x UBUNTU 26.04 WORKERS\\N\\N"
            "18,000 FRAMES  ·  60 FPS  ·  ZERO PRE-BAKED ASSETS  ·  100% PURE CODE\n"
        )

    out_path.write_text("".join(lines), encoding="utf-8")
    print(f"[CREDITS V9] Wrote IMAX title/credits track for Chapter {chapter} -> {out_path}")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--chapter", type=int, required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    write_credits_ass(args.chapter, Path(args.out))

if __name__ == "__main__":
    main()
