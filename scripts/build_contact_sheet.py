"""RED HORIZON V6 — Builds a crisp 3x2 IMAX Hero Contact Sheet from 6 key frames
of a 3,600-frame chapter so you can inspect lighting, shaders, cockpit cutaway & EVA immediately."""
import argparse
import subprocess
from pathlib import Path

def build_contact_sheet(frames_dir: Path, chapter: int, out_png: Path):
    # Pick 6 iconic frames per chapter (including cockpit cutaways & EVA finale!)
    picks = {
        1: [300, 1080, 1850, 2150, 2700, 3400],
        2: [400, 1100, 1750, 2200, 2900, 3500],
        3: [450, 1250, 1900, 2250, 2850, 3450],
        4: [400, 1300, 1850, 2400, 2950, 3500],
        5: [600, 1325, 1800, 2550, 3150, 3550],
    }.get(chapter, [300, 900, 1500, 2100, 2700, 3300])

    existing = [frames_dir / f"frame_{f:04d}.png" for f in picks if (frames_dir / f"frame_{f:04d}.png").exists()]
    if len(existing) < 6:
        all_pngs = sorted(frames_dir.glob("frame_*.png"))
        if not all_pngs:
            print("[CONTACT SHEET] No frames found, skipping.")
            return
        step = max(1, len(all_pngs) // 6)
        existing = all_pngs[::step][:6]

    cmd = ["ffmpeg", "-y"]
    for p in existing:
        cmd.extend(["-i", str(p)])

    n = len(existing)
    scales = [f"[{i}:v]scale=640:-1[s{i}]" for i in range(n)]
    stack_in = "".join(f"[s{i}]" for i in range(n))
    cols = min(3, n)
    rows = (n + cols - 1) // cols
    layout_parts = []
    for i in range(n):
        c = i % cols
        r = i // cols
        x_expr = "0" if c == 0 else "+".join(["w0"] * c)
        y_expr = "0" if r == 0 else "+".join(["h0"] * r)
        layout_parts.append(f"{x_expr}_{y_expr}")
    layout = "|".join(layout_parts)

    fc = ";".join(scales) + f";{stack_in}xstack=inputs={n}:layout={layout}:fill=black[sheet]"
    cmd.extend(["-filter_complex", fc, "-map", "[sheet]", "-frames:v", "1", str(out_png)])
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"[CONTACT SHEET] Built 3x2 IMAX Preview Contact Sheet -> {out_png}")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--frames", required=True)
    p.add_argument("--chapter", type=int, required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    build_contact_sheet(Path(args.frames), args.chapter, Path(args.out))

if __name__ == "__main__":
    main()
