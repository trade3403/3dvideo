# Podcast Demo CI checkpoint — 2026-12-16

## Verified
- GPU preflight: trade3403/shortvideo-studio run 49765132136 passed; RTX 3060 Laptop, 6144 MiB total, 5793 MiB free at inspection.
- Cloud model cache: run 49766679289 passed; 4,412,354,560-byte archive, all 12 shards verified on a fresh hosted runner.
- TTS: run 49766736039 passed; 60.00 s, 1500 frames at 25 fps, preparation elapsed 32.35 s; artifact 16981489946.
- Cross-repository artifact access: trade3403/shortvideo-studio run 49770402432 passed.
- Offline bundle CI 49770636610 passed both export-model and runtime jobs. Twelve model shard artifacts and runtime artifact 16984964689 (2,891,644,814 bytes) exported. Clean cloud offline imports verified with Python 3.10 and PyTorch 2.0.1+cu118. Runtime cache save skipped to preserve cache capacity; runtime delivered as verified artifact.

## Active
- trade3403/shortvideo-studio run 49772008745, commit 393763c6e682ea50a2475b56776733e28666ee11, branch experiment/podcast-gpu-preflight.
- Deployment job 153332886784: setup succeeded; download pinned verified cloud artifacts and stage isolated payload in progress at check.
- Live job log endpoint returned 404; individual download progress and GPU installation cannot be confirmed yet.
- No duplicate workflow submission while active.

## Next gate
After deployment success, confirm actual CUDA smoke report and isolated directory, then prepare approved host video assets and a short MuseTalk inference pilot. Full 1080p assembly and visual acceptance remain incomplete. No MP4 deliverable yet. No production service changes or main merge.

This status file is deliberately outside workflow path filters.
