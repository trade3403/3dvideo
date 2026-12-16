# Podcast V3 — native widescreen studio
## V2 dynamic baseline (verified 2026-12-16)
60.00 s, 1500 frames, 8 turns, bilingual ASS, 19/19 blink detections, 1500/1500 protected eye regions, 800.10 s wall, GPU peak 2501 MiB. Real sequential LivePortrait and MuseTalk V1.5 GPU inference. Internal prototype only; visual acceptance false. Static comparison: 381.64 s, 2405 MiB. V2 uses 512x512 source and stylized studio, not true half-body.
## V3 plan
Keep existing Alex/Emma identity references, voices, pinned LivePortrait and MuseTalk. Obtain original 1920x1080+ native half-body Alex/Emma singles and a matching two-host wide scene, with rights and visual review. Source should show matching wardrobe, camera axis, desk, microphones, lighting, hands/torso, and inward eyelines. Do not use upscaled V2 portraits as native sources.
- Native scene compositor: only replace aligned local face ROI; preserve every pixel outside it. Explicit alpha mask, no implicit full-frame resize. Current implementation is a geometry/edge test, not a validated neural pasteback.
- Frame-accurate shot plan: keep original speech timeline; wide/reaction shots only if corresponding speaking/listening motion assets exist, otherwise fall back to speaker single.
- Actual V3 GPU test: generate local motion, preserve upper face during MuseTalk, integrate both hosts into wide shot; verify lip sync, identity, seams, shot continuity, subtitle clearance.
- First V3 8-second test, then 60-second render, side-by-side visual acceptance; no publication.
## Licensing and limitations
Core motion research uses no InsightFace detection weights; remaining model and source rights review is still required before commercial production. Actual native studio assets not yet acquired. V3 code unit tests are not human visual acceptance.

## V3 implementation progress
AV and scene CI green (7 tests). Native reference intake and independent two-face compositing now implemented. Candidate evidence must be attested by a reviewer; automated dimensions cannot establish native origin. No actual native references or approved identity/rights records yet. Unit fixtures are not production footage.

Native intake and two-face tests passed (8 tests). Frame-exact assembly now binds each patch to its original camera, frame index, role and SHA256, checks pixel preservation before encoding, and refuses missing frames. Encodes and decodes a two-frame synthetic fixture in CI; full native motion and audio/subtitle mux require real V3 assets and have not yet been exercised on actual footage.

## V3 native reference generation experiment
Frame assembly CI passed (11 tests; AV 2 tests). Asset generation is now the priority. Isolated SDXL + CLIP ViT-H IP-Adapter Plus Face candidate generation (no InsightFace) uses synthetic identity references, recorded immutable model revisions and adapter SHA256. First run is one Alex native 1920x1088 generated candidate cropped to 1920x1080, on standard hosted CPU runner to avoid production GPU contention. The image generator is only for reference assets; motion and lip-sync models unchanged. Native high-resolution generation is experimental and may be slow or exceed memory. Emma and wide modes implemented, not yet scheduled. Output is an unapproved candidate artifact; no identity, rights, motion, visual or release approval claimed.

## First native reference verified
Alex candidate generated on hosted CPU in 669.03s (run 49879482309, artifact 17038346996, candidate SHA256 865615cbb78a21495a5c35019c6e4c2e80f93a1e257bf522bac0f170be229435). Source generation succeeded but positive prompt exceeded both CLIP token limits. Candidate not visually inspected or approved. Shortened common studio and camera prompts, assert token counts for both encoders before inference, pin verified model revisions and both source hashes, and schedule Alex/Emma/wide independent jobs (at most two concurrently). Cross-camera visual continuity and identity still require inspection; no final approval.

## Three-camera batch partial failure (run 49884829814)
Emma succeeded: artifact 17040049060, SHA256 1d11d3bb8438ad59b1085659f9e5945674142c46dcf6d4d81ca970432f768d13, 737.25s. Wide succeeded: artifact 17043983056, SHA256 4143f032025d33b662c4a4c57e4fcd4d1a3a483a2ec581fd2356cb3ecf87fdda, 1857.62s. Both native 1920x1080 crop-only; both unapproved. Alex loaded models and passed 52-token checks, but timed out at denoising step zero (exit 124). Root cause not established; previous Alex and Emma single-view runs finished at roughly 35–39s/step. Retry only Alex on a fresh hosted runner, preserve successful artifacts, log CPU capability, BF16 benchmark, per-step time and peak RSS, constrain interop threads, retain native resolution and 16 steps. Bounded retry, not confirmed fixed until CI passes. No production GPU changes.

## Alex retry success (49901402459)
16/16 steps completed in 1168.92s total, peak RSS 12250256 KiB; artifact 17049771157, SHA256 d4c4845aded6cea53e927fbc16d28ebbe0e35564113899da9233517ac34a9ba4. Three native reference candidates now exist; no visual inspection yet. Archive workflow verifies exact pixel crop and fixed hashes, proposes independent face ROIs with pinned MIT YuNet model, creates comparison sheet and preserves unapproved inputs for 30 days. Human identity, studio continuity, rights and motion validation remain required. No production changes.

## Archive result (49906842935)
Three original native crops and hashes verified, 30-day archive artifact 17049761243. Alex one face (ROI 921,53,1371,503); wide two nonoverlapping faces (291,137,746,592 and 1113,173,1558,618). Emma single candidate has two high-confidence detections, so geometry is not ready despite successful archive CI. Preserve Alex and wide. Regenerate only Emma with strict solo framing, negative duplicate-person cues, seed 340312, unchanged pinned SDXL/IP-Adapter and native resolution. Require exactly one matching face at 960x540 and 1280x720 with same pinned YuNet before successful artifact upload. Failure outputs are diagnostics only. No identity or visual approval inferred. Production untouched.
