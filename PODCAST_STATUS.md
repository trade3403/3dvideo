# Podcast Demo CI checkpoint — 2026-12-16

## Verified
- GPU preflight: trade3403/shortvideo-studio run 49765132136 passed; RTX 3060 Laptop, 6144 MiB total, 5793 MiB free at inspection.
- Cloud model cache: run 49766679289 passed; 4,412,354,560-byte archive, all 12 shards verified on a fresh hosted runner.
- TTS: run 49766736039 passed; 60.00 s, 1500 frames at 25 fps, preparation elapsed 32.35 s; artifact 16981489946.
- Cross-repository artifact access: trade3403/shortvideo-studio run 49770402432 passed.

## Active
Run 49770636610, commit b4b7c0375416088895f19634abaa1941f4b72bc3:
- export-model: all 12 shards restored, individually hash-checked and exported; full archive hash check in progress.
- runtime: offline runtime build succeeded; clean offline install/import validation in progress.
- Twelve model artifacts visible; runtime artifact not yet confirmed.
- No duplicate workflow submission while active.

## Next gate
Only after both jobs pass, verify artifact IDs/digests and stage model, runtime and speech on the isolated GPU server directory under existing resource guards. Do not alter production services or main. Host video assets, GPU inference, FFmpeg assembly and visual acceptance remain incomplete. No MP4 deliverable yet.

This status file is deliberately outside workflow path filters.
