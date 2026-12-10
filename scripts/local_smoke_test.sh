#!/usr/bin/env bash
set -euo pipefail

CHAPTER="${1:-3}"
PRESET="${2:-2k}"
echo "[SMOKE TEST V10 GOLD MASTER] Building & testing all 5 Rust engines..."
(cd rust_engine && cargo test --workspace && cargo build --release --workspace)
mkdir -p smoke_out/textures smoke_out/volumes smoke_out/frames

./rust_engine/target/release/mars_physics --chapter "${CHAPTER}" --config mission_config.json --out "smoke_out/sim_ch${CHAPTER}.json"
python3 scripts/preflight_audit.py --sim "smoke_out/sim_ch${CHAPTER}.json" --config mission_config.json --repo .
./rust_engine/target/release/mars_texgen --chapter "${CHAPTER}" --sim "smoke_out/sim_ch${CHAPTER}.json" --outdir "smoke_out/textures" --preset "${PRESET}"
./rust_engine/target/release/mars_volume --outdir "smoke_out/volumes"
./rust_engine/target/release/mars_audio --sim "smoke_out/sim_ch${CHAPTER}.json" --out "smoke_out/score_ch${CHAPTER}.wav"

python3 scripts/build_hud_ass.py "smoke_out/sim_ch${CHAPTER}.json" "smoke_out/hud_ch${CHAPTER}.ass"
python3 scripts/documentary_script.py --chapter "${CHAPTER}" --mode dual_en_fa --out "smoke_out/subs_ch${CHAPTER}.ass" --export-md "smoke_out/SCREENPLAY_5MIN.md"
python3 scripts/build_credits_ass.py --chapter "${CHAPTER}" --out "smoke_out/credits_ch${CHAPTER}.ass"
python3 scripts/generate_mission_report.py --sim "smoke_out/sim_ch${CHAPTER}.json" --out "smoke_out/PHYSICS_DOSSIER_CH${CHAPTER}.pdf"

echo "[SMOKE TEST V10 GOLD MASTER] Rendering 3 sample frames + Panavision Lens Flare & Kodak 65mm Grading..."
blender -b --factory-startup --python-exit-code 1 -t 0 \
  --python blender/scene_director.py -- \
  --sim "smoke_out/sim_ch${CHAPTER}.json" \
  --texdir "smoke_out/textures" \
  --voldir "smoke_out/volumes" \
  --config mission_config.json \
  --chapter "${CHAPTER}" \
  --start 1749 --end 1751 \
  --outdir "smoke_out/frames" \
  --samples 32 --res-x 1280 --res-y 720

./rust_engine/target/release/mars_post --dir "smoke_out/frames" --grain 0.015 --halation 0.24 --flare 0.22
echo "[SMOKE TEST V10 GOLD MASTER] Done! Inspect smoke_out/frames and smoke_out/PHYSICS_DOSSIER_CH${CHAPTER}.pdf."
