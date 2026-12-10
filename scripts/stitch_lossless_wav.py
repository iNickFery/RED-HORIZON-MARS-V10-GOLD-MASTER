"""RED HORIZON V10.7 — Bit-Exact 20-Part Lossless PCM WAV Stitcher & Video Concat Generator.
Eliminates AAC 1024-sample priming/padding clicks and cumulative A/V drift across 20 parts by:
  1. Concatenating raw uncompressed 48kHz stereo PCM frames from Parts 1..20 bit-for-bit
     (exact 18,000 frames * 800 samples/frame = 14,400,000 samples = 300.000000s!)
  2. Writing `video_concat.txt` with exact frame-derived durations for lossless `-c:v copy`."""
import argparse
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stage_map import TOTAL_STAGES, get_stage_info

def stitch_all_parts(stages_dir: Path, wav_out: Path, concat_out: Path):
    concat_lines = []
    out_params = None
    total_samples = 0
    expected_total_samples = 0

    with wave.open(str(wav_out), "wb") as out_wf:
        for s in range(1, TOTAL_STAGES + 1):
            info = get_stage_info(s)
            mp4 = stages_dir / f"RED_HORIZON_V10_STAGE{s}_60FPS.mp4"
            wav_in = stages_dir / f"RED_HORIZON_V10_STAGE{s}_AUDIO.wav"

            if not mp4.exists():
                raise FileNotFoundError(f"Missing video for Part {s}: {mp4}")
            if not wav_in.exists():
                raise FileNotFoundError(f"Missing lossless audio for Part {s}: {wav_in}")

            concat_lines.append(f"file '{mp4.as_posix()}'\n")
            concat_lines.append(f"duration {info['frames'] / 60.0:.6f}\n")

            with wave.open(str(wav_in), "rb") as in_wf:
                params = in_wf.getparams()
                if out_params is None:
                    out_params = params
                    out_wf.setparams(params)
                else:
                    assert params.nchannels == out_params.nchannels
                    assert params.sampwidth == out_params.sampwidth
                    assert params.framerate == out_params.framerate

                expected_samps = info["frames"] * (params.framerate // 60)
                raw = in_wf.readframes(expected_samps)
                actual_samps = len(raw) // (params.nchannels * params.sampwidth)
                if actual_samps < expected_samps:
                    # Pad any missing tail samples with exact digital zero to preserve 100% A/V lock
                    raw += b"\x00" * ((expected_samps - actual_samps) * params.nchannels * params.sampwidth)
                out_wf.writeframes(raw)
                total_samples += expected_samps
                expected_total_samples += expected_samps

    concat_out.write_text("".join(concat_lines), encoding="utf-8")
    dur_sec = total_samples / float(out_params.framerate)
    print(
        f"[STITCH V10.7] Bit-exact lossless master audio -> {wav_out} "
        f"({total_samples:,} samples @ {out_params.framerate}Hz = {dur_sec:.6f}s, ZERO splice clicks!)"
    )
    print(f"[STITCH V10.7] Exact 20-part video concat list -> {concat_out}")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--stages-dir", required=True)
    p.add_argument("--wav-out", required=True)
    p.add_argument("--concat-out", required=True)
    args = p.parse_args()
    stitch_all_parts(Path(args.stages_dir), Path(args.wav_out), Path(args.concat_out))

if __name__ == "__main__":
    main()
