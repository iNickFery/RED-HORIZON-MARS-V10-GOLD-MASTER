"""RED HORIZON V6 — Documentary Voiceover Synthesizer & Broadcast Sidechain Audio Mixer.
Generates neural documentary narration (`en-GB-RyanNeural` or `fa-IR-FaridNeural`) via edge-tts
with graceful offline espeak-ng fallback, aligns every cue to its exact chapter timestamp,
and mixes onto the Rust Hans Zimmer WAV score using FFmpeg sidechaincompress ducking!"""
import argparse
import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from documentary_script import SCRIPT_BY_CHAPTER

async def _synth_edge_tts(text: str, voice: str, rate: str, out_mp3: Path):
    import edge_tts
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await comm.save(str(out_mp3))

def _synth_cue(text: str, lang: str, out_wav: Path):
    voice = "en-GB-RyanNeural" if lang == "en" else "fa-IR-FaridNeural"
    rate = "-8%" if lang == "en" else "-6%"
    tmp_mp3 = out_wav.with_suffix(".mp3")
    try:
        asyncio.run(_synth_edge_tts(text, voice, rate, tmp_mp3))
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(tmp_mp3), "-ar", "48000", "-ac", "2", str(out_wav)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        return True
    except Exception as exc:
        print(f"[NARRATION] edge-tts unavailable ({exc}), attempting espeak-ng fallback...")
        if shutil.which("espeak-ng"):
            es_voice = "en-gb" if lang == "en" else "fa"
            subprocess.run(
                ["espeak-ng", "-v", es_voice, "-s", "138", "-w", str(out_wav), text],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            return True
        return False

def mix_chapter_audio(chapter: int, lang: str, score_wav: Path, out_wav: Path):
    if lang == "none":
        shutil.copy2(score_wav, out_wav)
        print(f"[NARRATION] Narration disabled; copied clean Rust score -> {out_wav}")
        return

    cues = SCRIPT_BY_CHAPTER[chapter]
    with tempfile.TemporaryDirectory() as tmpd:
        tmp = Path(tmpd)
        cue_files = []
        for idx, (t0, _t1, en, fa) in enumerate(cues):
            text = en if lang == "en" else fa
            cw = tmp / f"cue_{idx:02d}.wav"
            ok = _synth_cue(text, lang, cw)
            if ok and cw.exists() and cw.stat().st_size > 256:
                cue_files.append((t0, cw))

        if not cue_files:
            print("[NARRATION] Warning: No TTS engine produced audio; falling back to pure Rust score.")
            shutil.copy2(score_wav, out_wav)
            return

        # Step 1: Assemble time-aligned 60-second stereo narration stem
        voice_stem = tmp / "voice_stem.wav"
        cmd = ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=60"]
        filters = []
        mix_inputs = ["[0:a]"]
        for i, (t0, cw) in enumerate(cue_files, start=1):
            cmd.extend(["-i", str(cw)])
            ms = int(t0 * 1000)
            # Crisp documentary broadcast EQ (warm chest boost + gentle de-ess + highpass rumble cut)
            filters.append(
                f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"highpass=f=85,equalizer=f=180:width_type=q:w=1.2:g=2.5,"
                f"acompressor=threshold=-18dB:ratio=3:attack=8:release=120,"
                f"adelay={ms}|{ms}[v{i}]"
            )
            mix_inputs.append(f"[v{i}]")
        filters.append(
            f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:normalize=0,"
            f"volume=1.35[vout]"
        )
        cmd.extend(["-filter_complex", ";".join(filters), "-map", "[vout]", "-t", "60", str(voice_stem)])
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # Step 2: True Broadcast Sidechain Ducking — Hans Zimmer Score ducks smoothly beneath Narrator!
        duck_filter = (
            "[1:a]asplit=2[voice_sc][voice_mix];"
            "[0:a][voice_sc]sidechaincompress=threshold=0.02:ratio=4.5:attack=35:release=420:makeup=1[score_ducked];"
            "[score_ducked][voice_mix]amix=inputs=2:duration=first:normalize=0,"
            "alimiter=limit=0.96[master]"
        )
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(score_wav),
                "-i", str(voice_stem),
                "-filter_complex", duck_filter,
                "-map", "[master]",
                "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                str(out_wav),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        print(f"[NARRATION] Mastered sidechain-ducked {lang.upper()} voiceover + Zimmer score -> {out_wav}")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--chapter", type=int, required=True)
    p.add_argument("--lang", choices=["en", "fa", "none"], default="en")
    p.add_argument("--score", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    mix_chapter_audio(args.chapter, args.lang, Path(args.score), Path(args.out))

if __name__ == "__main__":
    main()
