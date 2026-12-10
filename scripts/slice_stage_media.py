"""RED HORIZON V10.3 — Sample-Exact 48kHz WAV Slicer & Timestamp-Shifted ASS Overlay Slicer.
Ensures that when a 60-second chapter is rendered in 2 safe sub-stages (e.g. frames 1..1600
and 1601..3600), audio has exact 800 samples/frame (zero A/V drift!) and every HUD, subtitle,
and IMAX title/credit cue aligns to the exact millisecond from 0:00:00.00 of that stage."""
import argparse
import re
import wave
from pathlib import Path

def parse_ass_time(ts: str) -> float:
    h, m, s = ts.strip().split(":")
    return int(h) * 3600.0 + int(m) * 60.0 + float(s)

def fmt_ass_time(seconds: float) -> str:
    sec = max(0.0, seconds)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60.0
    return f"{h}:{m:02d}:{s:05.2f}"

def slice_wav_exact(in_wav: Path, out_wav: Path, start_frame: int, end_frame: int, fps: int = 60):
    with wave.open(str(in_wav), "rb") as wf:
        params = wf.getparams()
        sr = params.framerate
        samp_per_frame = sr // fps  # 48000 / 60 = 800 exact samples per frame!
        start_sample = (start_frame - 1) * samp_per_frame
        n_samples = (end_frame - start_frame + 1) * samp_per_frame
        wf.setpos(min(start_sample, params.nframes))
        raw = wf.readframes(n_samples)

    with wave.open(str(out_wav), "wb") as out:
        out.setparams(params)
        out.writeframes(raw)
    print(f"[SLICE WAV] {in_wav.name} frames {start_frame}..{end_frame} ({n_samples} samples @ {sr}Hz) -> {out_wav.name}")

def slice_ass_file(in_ass: Path, out_ass: Path, start_frame: int, end_frame: int, fps: float = 60.0):
    t_win0 = (start_frame - 1) / fps
    t_win1 = end_frame / fps
    out_lines = []
    kept = 0

    for line in in_ass.read_text(encoding="utf-8").splitlines(keepends=True):
        if not line.startswith("Dialogue:"):
            out_lines.append(line)
            continue
        # Format: Dialogue: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
        parts = line.split(",", 9)
        if len(parts) < 10:
            out_lines.append(line)
            continue
        t0 = parse_ass_time(parts[1])
        t1 = parse_ass_time(parts[2])
        if t1 <= t_win0 + 1e-4 or t0 >= t_win1 - 1e-4:
            continue

        new_t0 = max(t0, t_win0) - t_win0
        new_t1 = min(t1, t_win1) - t_win0
        text = parts[9]

        # If a cue spans a stage boundary, suppress fade-in or fade-out on the split edge so concat is seamless!
        if t0 < t_win0 or t1 > t_win1:
            def _fix_fad(m):
                fin = 0 if t0 < t_win0 else int(m.group(1))
                fout = 0 if t1 > t_win1 else int(m.group(2))
                return f"\\fad({fin},{fout})"
            text = re.sub(r"\\fad\((\d+),(\d+)\)", _fix_fad, text)

        parts[1] = fmt_ass_time(new_t0)
        parts[2] = fmt_ass_time(new_t1)
        parts[9] = text
        out_lines.append(",".join(parts))
        kept += 1

    out_ass.write_text("".join(out_lines), encoding="utf-8")
    print(f"[SLICE ASS] {in_ass.name} [{t_win0:.2f}s..{t_win1:.2f}s] kept {kept} cues -> {out_ass.name}")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--start-frame", type=int, required=True)
    p.add_argument("--end-frame", type=int, required=True)
    p.add_argument("--wav-in", default=None)
    p.add_argument("--wav-out", default=None)
    p.add_argument("--ass-in", action="append", default=[])
    p.add_argument("--ass-out", action="append", default=[])
    args = p.parse_args()

    if args.wav_in and args.wav_out:
        slice_wav_exact(Path(args.wav_in), Path(args.wav_out), args.start_frame, args.end_frame)
    for ai, ao in zip(args.ass_in, args.ass_out):
        if Path(ai).exists():
            slice_ass_file(Path(ai), Path(ao), args.start_frame, args.end_frame)

if __name__ == "__main__":
    main()
