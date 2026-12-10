import json
import sys

def fmt_ass_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60.0
    return f"{h}:{m:02d}:{s:05.2f}"

def main():
    if len(sys.argv) < 3:
        print("Usage: build_hud_ass.py <sim_cache.json> <out.ass>")
        sys.exit(1)

    with open(sys.argv[1], "r", encoding="utf-8") as fp:
        sim = json.load(fp)

    fps = sim["fps"]
    title = sim["chapter_title"]

    header = """[Script Info]
Title: RED HORIZON V4 Telemetry HUD
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Telemetry,DejaVu Sans Mono,19,&H00E8F1FF,&H000000FF,&H80000000,&H60000000,0,0,0,0,100,100,1.2,0,1,1.5,0,7,48,48,34,1
Style: ChapterCard,DejaVu Sans,34,&H00FFFFFF,&H000000FF,&H90000000,&H00000000,1,0,0,0,100,100,6.0,0,1,1.0,0,5,60,60,60,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    # In Ch 1, delay ChapterCard to 06.2s..10.6s so it never overlaps the RED HORIZON Main Opening Title (0.6s..5.8s)!
    ch_num = sim.get("chapter", 1)
    c_t0, c_t1 = ("0:00:06.20", "0:00:10.60") if ch_num == 1 else ("0:00:00.40", "0:00:04.80")
    lines.append(f"Dialogue: 1,{c_t0},{c_t1},ChapterCard,,0,0,0,,{{\\fad(600,900)}}{title}\n")

    frames = sim["frames"]
    step = 6
    for i in range(0, len(frames), step):
        st = frames[i]
        t0 = i / fps
        t1 = min((i + step) / fps, len(frames) / fps)
        alt_km = st["altitude_m"] / 1000.0
        vel_kms = st["velocity_ms"] / 1000.0
        mach = st["mach"]
        temp_k = st["stagnation_temp_k"]
        g_load = st["g_load"]
        q_kpa = st["dynamic_pressure_pa"] / 1000.0

        hud = (
            f"ALT {alt_km:8.2f} km  |  VEL {vel_kms:6.3f} km/s  |  MACH {mach:5.2f}  |  "
            f"STAG {temp_k:6.0f} K  |  G-LOAD {g_load:4.2f} G  |  Q {q_kpa:5.2f} kPa"
        )
        lines.append(f"Dialogue: 0,{fmt_ass_time(t0)},{fmt_ass_time(t1)},Telemetry,,0,0,0,,{hud}\n")

    with open(sys.argv[2], "w", encoding="utf-8") as out:
        out.writelines(lines)

if __name__ == "__main__":
    main()
