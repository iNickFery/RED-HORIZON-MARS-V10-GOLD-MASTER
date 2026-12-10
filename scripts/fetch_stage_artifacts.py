"""RED HORIZON V10.6 — Automatic 20-Part GitHub Artifact Collector.
Queries GitHub Actions API via `gh api` to automatically locate and download the latest
non-expired `RED_HORIZON_V10_STAGE{1..20}_60FPS_MASTER` artifact for all 20 parts
(with optional per-stage `stage=run_id` or 20-CSV Run ID override)."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

def parse_overrides(override_str: str, total_stages: int) -> dict:
    overrides = {}
    raw = (override_str or "").strip()
    if not raw:
        return overrides
    tokens = [t.strip() for t in raw.split(",") if t.strip()]
    if all("=" in t for t in tokens):
        for tok in tokens:
            k, v = tok.split("=", 1)
            overrides[int(k.strip())] = int(v.strip())
    elif len(tokens) == total_stages:
        for idx, tok in enumerate(tokens, start=1):
            overrides[idx] = int(tok)
    else:
        raise ValueError(
            f"stage_run_ids_override must be empty, 'stage=run_id,...' pairs, or exactly {total_stages} comma-separated Run IDs."
        )
    return overrides

def gh_api_json(endpoint: str) -> dict:
    out = subprocess.check_output(["gh", "api", endpoint], text=True)
    return json.loads(out)

def fetch_all_stages(repo: str, out_dir: Path, total_stages: int, overrides: dict):
    out_dir.mkdir(parents=True, exist_ok=True)
    missing = []
    downloaded_summary = []

    for stage in range(1, total_stages + 1):
        art_name = f"RED_HORIZON_V10_STAGE{stage}_60FPS_MASTER"
        pinned_run = overrides.get(stage)

        if pinned_run is not None:
            data = gh_api_json(f"repos/{repo}/actions/runs/{pinned_run}/artifacts?per_page=100")
            candidates = [
                a for a in data.get("artifacts", [])
                if a.get("name") == art_name and not a.get("expired", False)
            ]
        else:
            data = gh_api_json(f"repos/{repo}/actions/artifacts?name={art_name}&per_page=30")
            candidates = [
                a for a in data.get("artifacts", [])
                if a.get("name") == art_name and not a.get("expired", False)
            ]

        if not candidates:
            missing.append((stage, art_name, pinned_run))
            continue

        # Sort newest first
        candidates.sort(key=lambda a: a.get("created_at", ""), reverse=True)
        chosen = candidates[0]
        art_id = chosen["id"]
        run_id = chosen.get("workflow_run", {}).get("id", "?")
        size_mb = chosen.get("size_in_bytes", 0) / (1024.0 * 1024.0)

        with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tf:
            tmp_zip = Path(tf.name)
        try:
            with open(tmp_zip, "wb") as out_f:
                subprocess.run(
                    ["gh", "api", f"repos/{repo}/actions/artifacts/{art_id}/zip"],
                    check=True,
                    stdout=out_f,
                )
            with zipfile.ZipFile(tmp_zip, "r") as zf:
                zf.extractall(out_dir)
        finally:
            if tmp_zip.exists():
                tmp_zip.unlink()

        mp4_path = out_dir / f"RED_HORIZON_V10_STAGE{stage}_60FPS.mp4"
        if not mp4_path.exists():
            raise FileNotFoundError(f"Downloaded {art_name} (id={art_id}) did not contain {mp4_path.name}!")

        downloaded_summary.append((stage, run_id, art_id, size_mb))
        print(f"  [OK] Part {stage:02d}/{total_stages}: run={run_id} artifact={art_id} ({size_mb:.1f} MB) -> {mp4_path.name}")

    if missing:
        print("\n[FATAL] Missing or expired stage artifacts:")
        for st, name, pr in missing:
            pin_txt = f" (pinned run_id={pr})" if pr else ""
            print(f"  - Part {st:02d}: expected artifact `{name}`{pin_txt}")
        print("Render the missing part(s) first, then re-run Assemble Full 5-Minute Master.")
        sys.exit(1)

    print(f"\n[COLLECTOR OK] Successfully downloaded all {len(downloaded_summary)}/{total_stages} stage masters into {out_dir}/")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repo", required=True, help="GitHub owner/repo")
    p.add_argument("--outdir", required=True)
    p.add_argument("--total-stages", type=int, default=20)
    p.add_argument("--overrides", default="")
    args = p.parse_args()

    overrides = parse_overrides(args.overrides, args.total_stages)
    fetch_all_stages(args.repo, Path(args.outdir), args.total_stages, overrides)

if __name__ == "__main__":
    main()
