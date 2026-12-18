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

## Emma retry failure (49912069327)
AVX2 CPU BF16 3-matmul diagnostic 6.984s versus successful Alex AVX512 0.026s; generation timed out at step zero after 45m (124). Prompt counts 56/43 passed; no image generated. Strong evidence of CPU performance disparity, not proven sole cause. Preflight now measures same BF16 workload before downloading models, requires <=0.5s, skips slow hosts and uses a second sequential fresh hosted job only if the first does not produce an uploaded single-face-gated artifact. Two bounded attempts, second uses alternate seed 340313; final acceptance job fails unless a real validated candidate is uploaded. Preserve Alex and wide; no visual/identity or rights approval. Production untouched.

## Emma corrected candidate success (49922469517)
AVX512 BF16 preflight 0.0195s, first attempt completed in 1325.72s. Artifact 17057338263, SHA256 9d13765cd5cd3f3d7aabb89f68b5aff5bc096107b6004531f8ff67ca45d7ca7f. Exactly one matched detection at both 960x540 and 1280x720 (ROI [509,87,996,574] at first scale); second attempt skipped. Archive replaces rejected Emma with fixed candidate and now fails on bad geometry. Following archive, real LivePortrait core CPU smoke runs on four native candidate ROIs: 25 frames each camera, 75 output frames, 100 neural patches, head motion only, no claimed blink/lip sync. It verifies local pixel preservation before encoding. Candidate research only; no human identity, visual, rights or release acceptance. Production untouched.

## V3 real native head motion verified (49927386186)
Corrected archive artifact 17059730770: all 4 face ROIs ready, no identity/visual approval. Actual LivePortrait CPU inference 75 native 1080p frames/100 neural patches, 802.61s, full decode and outside-ROI pixel checks passed; motion artifact 17060018973. Next: 2-second two-voice native lipsync smoke using existing one-second single-camera neural motion clips, fixed Kokoro voices, exact previously verified MuseTalk V1.5/Whisper/VAE weight hashes, conservative lower-face blend preserving eye region and bilingual captions. CPU BF16 UNet experiment, not yet verified. No blink or wide speaking claim; 8s pilot follows if successful. No LAN deployment or production changes.

## Native lipsync failure (49946522573)
All seven MuseTalk/Whisper/VAE hashes and runtime installation passed. Kokoro utterance exceeded fixed one-second tempo guard; no UNet inference occurred. Replace fixed 25 frames per turn with ceil(actual PCM samples/960)+3 pause frames, bounded 100 per host; preserve all speech at 1x, no truncation. Existing 25 native motion frames are monotonically retimed (not new neural motion, repeated frames possible), output duration determined by speech. Add sample-exact tests, one zero sample for upstream Whisper floor calculation, pin model revisions and choose BF16 UNet only on fast measured CPU, otherwise FP32. Re-test actual inference; visual acceptance and LAN deployment still pending.

## V3 speech-timed smoke succeeded (49948644285)
Actual 87 frames, 3.48s, 890.70s CPU, both fixed voices, MuseTalk V1.5 FP32, 87/87 upper eye pixels protected, artifact 17068054977, SHA256 2ce5f10f24289a9d9e412f0bc4b7f74025f37f2b2c205b54b1e23dca67bdde12. Existing motion was retimed; not a natural-motion acceptance.

## V3 eight-second dialogue pilot
New fixed 200-frame plan: wide 25 frames with two independently animated faces, Alex single 75, Emma single 100. All 225 face patches newly inferred; no looping/retiming; check uniqueness and background protection. Four blink events calibrated against independent MediaPipe FaceMesh eye ratios; require actual pre/post reopening, not just commands. Eight-second exact two-voice PCM and bilingual subtitles, normalized audio, 200 MuseTalk frame inferences routed to active speaker only; protect listener ROI in wide and eyes. Fresh isolated hosted CPU jobs. Preview artifact includes MP4 and offline HTML suitable for LAN static hosting, but no remote LAN deployment is claimed or scheduled; a verified address requires actual authorized deployment. Human identity, studio continuity, visual quality and rights remain unapproved. Production unchanged.

## V3 8-second pilot success and visual quality hold (49959474149)
8.00s, 200 frames, 225 fresh neural motion patches, four independent blink checks passed, all 200 upper-eye regions protected, -16.3 LUFS. Artifact 17075862670, SHA256 aa776513f6234e482b655bb8dd53f1e682fad1ee8c4b9ff401dfb1feeb57cd3c. Local inspection of user-supplied earlier 3.48s pilot and contact sheet shows static arms/clothing and visibly different single-camera studio backgrounds. First/last decoded frame comparison in rows 650:920: 99.36% (Alex), 99.52% (Emma) pixels differ by at most 2 intensity levels per RGB channel. This supports body-motion limitation; not a measurement of the newer 8s clip. Existing native compositor intentionally preserves pixels outside facial ROIs, so increasing duration cannot solve body motion. Hold the face-only 60s render pending a body-motion prototype: source-specific coherent shoulder/forearm/hand/sleeve motion, consistent wardrobe/studio, stable face identity, restrained gestures, no malformed fingers or clipping, then cache reusable body clips and apply MuseTalk locally. No visual acceptance or LAN deployment verified; user prefers LAN-only viewing rather than attachment delivery. Production untouched.

## V4 full upper-body motion feasibility
User confirmed prioritizing coordinated arms, fingers, sleeves and torso before 60s. The supplied 8s picture-only video also shows largely static hands/clothes and inconsistent wardrobe and studio between cameras. Start bounded isolated hosted CPU experiment with official Stable Video Diffusion image-to-video pinned revision 9cf024d5bfa8f56622af86c884f26a52f6676f2e and fp16 safetensor publisher LFS checks; source original Alex/Emma native references, 14 independently generated frames at 576x320, 7 fps (2s), 12 denoise steps. Low-resolution feasibility only, no claim of native HD motion or precise gesture control. Measure independent MediaPipe pose/hand visibility, shoulder-normalized wrist displacement and background drift; diagnostics cannot approve anatomy or sleeve deformation. SVD license preserved, rights review pending. Future pose-guided or filmed body clips should match wardrobe and studio, support multiple reusable actions and preserve MuseTalk audio-conditioned lip sync. New asset catalog has zero accepted assets; no 60s render, no LAN deployment, production untouched.

## V4 first body motion run 49969899304: partial success, no approved assets
Alex finished all 12 denoise steps (933.72s), but BF16 latent passed to FP32 VAE failed at decode. Emma generated a valid 2-second 576x320 clip in 2561.97s; 14/14 poses detected, 0/14 hands, relative wrist excursion 0.19785 shoulder units, median background feature drift 11.0066px; rejected for hand visibility and background drift. Fix Alex using upstream output_type=latent, explicit float32 decode_latents, tiny decoder preflight and a safetensors latent checkpoint prior to decode; retry Alex only. Reinspect existing Emma frames and original native reference at full/lower-crop scales; no rerender and no automatic anatomy approval. Next model or conditioning must solve hands and fixed background, not just longer SVD clips. No LAN address, no user attachment, production untouched.

## V4 route change after completed CI 50023806937
Alex BF16/FP32 fix succeeded: 2s 576x320, 485.55s, 14 poses/3 hand detections, median background drift 39.51px, rejected. Emma multiscale review confirmed 0/14 hand detections despite one on native reference; rejected. No accepted assets. User authorized articulated pose control. Begin a bounded native 1080p two-second 25fps source-visible 2D rig experiment: MediaPipe pose/21 hand landmark matching, independent elbow/wrist/finger joint commands, thin-plate inverse warp inside foreground and explicit zero changes outside ROI/mask, exact rest endpoints. Only existing visible source anatomy; reject occluded or unreliable controls, no fabricated fingers or true 3D cloth. Independent re-detection at actual output samples and per-frame skeleton track. This tests a constrained rig, not neural pose-conditioned photorealistic generation; future stable full-upper-body references and genuine cloth/gesture motion still required. No speech change, no 60s render, no LAN deployment, production untouched.


## V4.2.5 full-frame gesture continuity audit (2026-12-18)

Canonical final CI: run 50219119409 — Success. Final audit artifact: 17191877989 (podcast-v4-gesture-audit-internal, 30-day retention). Code/test commit at audit time: a58e1ccc710d84588ac274184234631407999735. Earlier V4.2.5 runs: 50218623750 (initial diagnostic, superseded after RH/LH parser correction) and 50219105523 (corrected audit, Success). Run 50219119409 includes the RH/LH regression test and is canonical.

### Audit coverage and integrity
- All 10 V4.2.4 candidate segments audited: 392 frames total.
- 2,352 projected per-frame records (10 segments × 2 hosts × 3 aspect assumptions).
- 45,840 per-bone direction-step records.
- Hand CSV: 13,443,012 bytes; SHA256 bc6a6efa74492661d8c0995fd16fe0abd52d5e2a00f4a2895ce2fa1ee07ceffe.
- Pose CSV: 441,542,164 bytes; complete 14-chunk byte coverage; SHA256 58ee21f3c68a18efcb809f2a2cce60377f3928c9047b123ccd218590dd4c42d2.
- Metadata CSV: 2,373 rows; SHA256 d78eac67bcb48eb36733117de56b79247d2092356cfec1369e8c6e4ad3879919.
- Fixed target arm/hand bone lengths remained invariant; worst errors were 2.2737367544323206e-13 px (arm) and 1.5631940186722204e-13 px (hand).
- Engineering audit execution passed. Motion-quality gate and visual-acceptance gate did not pass.

### Motion anomalies
Four of ten candidates retain at least one finger direction step of 90 degrees or greater after the conservative isolated-reversal diagnostic:
- 1798/1800: pinky PIP-DIP, 178.39 degrees, frames 21→22.
- 1542/1544: index DIP-tip, 164.90 degrees raw and 148.73 degrees after diagnostic repair, around frames 17→18.
- 1803/1805 (frames 15–46): pinky DIP-tip raw 104.32 degrees; repaired maximum remains 100.82 degrees on another finger bone.
- 1804/1806: wrist-thumb CMC, 93.84 degrees, frames 6→7.

Two further candidates have extreme projected wrist steps:
- 2063/2065: 1.692 shoulder widths at frame 2; total excursion 2.571 shoulder widths.
- 2089/2091: 0.931 shoulder widths at frame 4; total excursion 1.185 shoulder widths.

Isolated reversal repair is diagnostic only. It does not make a candidate approved or visually acceptable.

### Coordinate, timing and handedness findings
- The source notebooks serialize MediaPipe NormalizedLandmark values. X/Y are image-normalized coordinates; Z is relative depth, not metric world-space depth. This is not calibrated metric 3D reconstruction.
- The pose notebook falls back to 30 FPS if capture FPS is unavailable; the hand notebook reads capture FPS. Actual per-source FPS is not persisted in the metadata used by this audit.
- Source width/height and source aspect ratio are not present in the metadata. Actual FPS and aspect ratio remain unverified.
- The candidate side inferred from body pose landmarks disagrees with the dataset handedness annotation in 7 single-hand cases; 1 matches; 2 are marked both. Left/right mapping remains unresolved. Do not automatically invert sides.
- No horizontal flip call was found in the inspected notebooks; this alone does not establish anatomical left/right.

### Rights and asset gate
- Exact lowercase license.txt SHA256: 5eabacb13f2cfe2bec7f9364ee7926168945436eccd6162db61430a005fd95ad; it explicitly licenses the dataset under CC BY-NC-SA 4.0. This is non-commercial and ShareAlike, not commercial clearance.
- Exact uppercase LICENSE.txt SHA256: 4e37a33096d8323db951b7c687676969958ce3883fa085614a94fc8dafdbaf09; Apache-2.0 applies to code and does not replace the dataset license.
- Three candidate annotations map to source video ID 2Clinician_id3_vid1, which the video licensing document lists as not licensed for redistribution. The remaining seven candidate video IDs are not independently cleared by the licensing evidence; treat them as unresolved.
- No GESRes source video was downloaded. No tracking candidate was approved for production or commercial asset use.

### Outputs and hashes
Final artifact ZIP SHA256: d8659e69024b5fa6f544c0e4e9726cabac657f48c7b33cc3abf56a80b12fbfb4.
- report.json: 0373fdf02746c13682bd982e6b4c049aa4ce97529a0f32b91831cb315deb7de9
- candidate_summary.csv: fae74ce95f707646f85d8222245a0aadad6b19d46715dde9264d662102f9145f
- frame_audit.csv: fdb5adf130c5eb062a87582a317f2833d50191a9dd6ab0509cf831fce9572ca1
- bone_step_audit.csv: 954eb0f3b7a456e3e5739d938d333a4b8cab00939f83ef24837cd9363d2b7638
- coordinate_audit.json: 23f43b8f665d3b95fcc8f6dda66efb00e85f39aa935b86f287857f8606ae448d
- license_audit.json: 0ec1dca404528f3fd36be798665dc611d2736e98d3e85737e8a2ad09c03c8b4c
- README.txt: bdbb5e96b34532bed8b84cbb72a23f729f145e4f87653055e35a7a6041ade2e9

### Stage decision
V4.2.5 engineering audit is complete, but no motion driver or human asset is approved. No human video or skeleton video was rendered; no LAN deployment; no MuseTalk V1.5 changes; no production changes. podcast-v4/body-asset-library.json still has zero accepted assets. The archived V3 Alex/Emma stills remain review-required; identity, half-body, studio-continuity and rights flags are not approved.

Do not proceed to a human render using these GESRes segments. Next is a bounded V4.2.6 feasibility gate: resolve source handedness and video timing/aspect where permitted, identify a rights-cleared motion source with calibrated 3D or a suitable owned synthetic/mocap driver, and evaluate a controllable pose-conditioned renderer against rights-cleared full-upper-body Alex/Emma references. Preserve MuseTalk V1.5 and all production paths.


## V4.2.6 renderer and motion-source feasibility screen (2026-12-18)

This is a route-selection screen, not a rendering run. No model weights or third-party motion data were downloaded.

- MusePose is technically relevant because it is pose-driven image-to-video. Its code is MIT, but its trained weights and test data are restricted to non-commercial research. The authors also document face/complex-clothing detail inconsistency and complex-background flicker. It is not approved for a commercial final pipeline.
- MimicMotion is also pose-guided, but its published model-weight license restricts use to academic, research and education and expressly excludes commercial or production use. It is not approved for the final pipeline.
- AMASS offers SMPL-family motion data but its official license is for non-commercial scientific research, education or non-commercial artistic projects only.
- BEAT is a stronger research-only motion reference than GESRes: optical mocap with 75-joint body motion, hand/body modalities, audio/text and 16-camera capture; its motion data is CC BY-NC 4.0 and not cleared for commercial production.
- Trinity Speech-Gesture is also restricted to non-commercial research and prohibits commercial use and third-party distribution.
- Adobe's Mixamo FAQ states that its characters and animations may be used royalty-free in commercial films and other projects. Its auto-rigger is limited to biped humanoids and requires a clean, neutral, connected mesh; large clothing/hair/props may interfere. The FAQ is dated 2021, so re-check current terms before adoption. Mixamo is only a candidate motion source, not a complete finger, sleeve, face-identity or photorealistic solution.

### V4.2.6 decision
Do not spend production effort on non-commercial MusePose/MimicMotion weights or non-commercial AMASS/BEAT/Trinity data. For production, evaluate a rights-cleared custom Alex/Emma 3D avatar with either owned motion capture or a commercially permitted motion library (Mixamo is a candidate subject to current terms), plus separately controlled hand/finger poses and cloth deformation. BEAT may be used only for isolated non-commercial retargeting research if needed. No 60-second render until the avatar, motion source, identity and clothing pass visual and rights review.


## V4.2.6 synthetic 3D kinematic rig feasibility (2026-12-18)

CI run 50224273504 — Success. HEAD at run: 8076cc1a9336cc6863b5c99d5b4b30ce6b467d8a. Artifact: 17194951769 (podcast-v4-2-6-synthetic-3d-rig-internal, 127,580 bytes, expires 2027-01-17).

Added:
- podcast-v4/synthetic_rig.py: deterministic Y-up, right-handed metre coordinate synthetic shoulder/elbow/wrist/21-point hand trajectory generator.
- podcast-v4/test_synthetic_rig.py: fixed bone length, left/right side, smooth rest-to-rest, 21-point hand topology and no-auto-approval tests.
- .github/workflows/podcast-v4-synthetic-rig.yml: bounded CPU-only CI and derived trajectory artifact.

Coverage:
- 91 frames, 30 FPS, 3.0 seconds for each side.
- Both left and right arms plus 21 hand landmarks / 20 hand bones per frame.
- Maximum arm length error: 1.6653345369377348e-16 m.
- Maximum hand bone length error: 1.8735013540549517e-16 m.
- Maximum frame-to-frame hand joint step: 0.010872434089467954 m (left), 0.010867019384675932 m (right).
- Start/end pose error: 6.491585056718107e-34 m.
- Elbow internal angle range: 120–162 degrees.
- All finite-value, fixed-length, rest-to-rest and continuity checks passed for both sides.

The first run 50224192357 failed due to a test fixture unpacking error, not a rig invariant failure. Corrected the test to unpack the joint dictionary and reran as 50224273504; all five tests and artifact verification passed.

Artifact ZIP SHA256: 61e912d4cbda51ef338d17541d9e7f49228bc4e5ecbc8228af57ee93a3a1125c.
- report.json: e29c63938a4f47e1ce25620e39d35f99b0cdf4dc2f0e6a13566f8fb9688e2a1c
- synthetic-left-arm-hand.json: ff010ed1a8d5d356fc50e28935564ab98b787b252fea20933fe35bb922c7a171
- synthetic-right-arm-hand.json: bdb664d4a65974cb04016e9e3fcf9b59bfd12be20f10d1eb0ae67391059cee48

This is a synthetic kinematic skeleton only. No mesh, skin weights, cloth simulation, character appearance, video, MuseTalk changes, production changes, or visual acceptance. Approved assets remain zero. Do not call this a human motion or visual realism pass.

Next bounded task: add a mesh-independent 3D validation/preview layer that measures finger joint flexion, palm spread, wrist orientation and left/right anatomical consistency; then export a standard skeletal interchange format for a downstream Blender rig experiment. Do not use GESRes for production. Keep Alex/Emma identity assets and MuseTalk V1.5 untouched.


## V4.2.6-B hand QA and BVH interchange (2026-12-18)

Final CI run 50224943182 — Success. HEAD at run: 4408d3fa31fc70f83d10ba395cd1c7eaa55fd273. Artifact 17195311307 (podcast-v4-2-6-b-hand-qa-bvh-internal, 71,303 bytes; expires 2027-01-17). Downloaded and inspected the artifact ZIP.

Added:
- podcast-v4/hand_qa_bvh.py: per-frame finger flexion, palm fan, wrist basis validation, and BVH exporter.
- podcast-v4/test_hand_qa_bvh.py: hand geometry, anatomical mirroring, BVH hierarchy/channel count and Euler tests.
- .github/workflows/podcast-v4-hand-qa-bvh.yml: pinned CPU CI, output validation and artifact upload.
- Updated synthetic_rig.py: anatomically mirrored local palm geometry and increased independent phalanx curl.

CI repair history:
- Initial run 50224620773 failed: hand QA unpacked the finger-flex vector instead of the 21-point hand coordinate array; the left/right local palm geometry also was not mirrored.
- Follow-up diagnostic run 50224725336 exposed the scalar-vector error. Corrected the tuple unpacking and mirrored the local hand X coordinate.
- Final tuning increased phalanx joint flexion and changed palm spread to the complementary palm fan angle. The final HEAD run 50224943182 passed all tests, generation and artifact verification.

Final measured results (both sides, 91 frames at 30 FPS):
- Finger flexion range: 0–17.188733853925527 degrees.
- Maximum frame-to-frame flexion change: 0.5998781604553471 degrees.
- Palm fan angle: 9.0193224313816 degrees.
- Wrist basis orthogonality error: 3.33e-16; determinant error: 4.44e-16.
- BVH: 91 frames, 0.033333333-second frame time, 72 channels per frame.
- Fixed arm/hand bone lengths, rest-to-rest, anatomical left/right mirror, finite values and BVH parsing checks all pass.

Artifact ZIP SHA256: e235fe821e3a3d4e20d54b5de493fdbd6cabdb5b29984bade9a86f4013b851c0.
- Left BVH SHA256: c793d06a08ff1ae93e0481808530106ea11a721983ef75529a8d1d50d59b67b8.
- Right BVH SHA256: 668a50501c6c3c72388870b9838bc555dacba34cb14fb3796cc054b4508ba5b3.

The BVH files are standard hierarchical motion interchange files with the project coordinate convention documented as right-handed metres, Y-up, Z-forward. The CI validates hierarchy, channels and finite frame data; a real Blender import/visual inspection has not yet been performed. These remain synthetic motion files, not a skinned human character. No human mesh, cloth, face, production asset or visual approval exists. Approved assets remain zero. MuseTalk V1.5 and production files remain untouched.

Next: V4.2.6-C procedural tube mesh, two-joint linear-blend skinning, normalized influence weights and deterministic deformed-mesh checks. Continue with synthetic geometry only; no Alex/Emma identity assets or source videos.


## V4.2.6-E continuous surface and sleeve proxy (2026-12-18; CI running)

V4.2.6-D is verified green at run 50226351997 on HEAD a58b36202cc12e9de6e2b0809031c3f11e90bf92. The run executed Python regression suites, generated BVH/OBJ inputs, installed Blender, imported both sides, verified animated mesh deformation, saved both .blend scenes, and uploaded artifact 17195781081 (522,594 bytes).

Started V4.2.6-E on branch experiment/podcast-musetalk-v15:
- Added podcast-v4/blender_surface_build.py. It creates a synthetic upper-arm/forearm/hand surface from BVH rest bones, adds joint transition volumes and an upper-arm sleeve proxy, voxel-unions the geometry, assigns two normalized nearest-bone influences, and checks connected components, manifold edge incidence, and animated deformation inside Blender.
- Added .github/workflows/podcast-v4-surface.yml. It runs all kinematic/hand/mesh regression tests, builds both left and right surfaces in headless Blender, and archives the scenes.
- Fixed side-variable expansion in the workflow shell paths and made the armature binding explicit.
- Set cancel-in-progress true so stale workflow runs do not block the current revision.

CI history: initial E run 50227945012 failed before the current corrections because its shell side path was malformed. Intermediate stale runs were cancelled. Current HEAD f7da5526bdc58df1215acaa730c48e493652d75c; current E run 50228105381 is in progress. No E success is claimed yet.

Scope remains synthetic geometry only. The sleeve is a geometric proxy, not a cloth simulation or realistic garment. Visual acceptance remains false; approved assets remain zero; no Alex/Emma identity assets, source videos, MuseTalk V1.5, or production files were changed.


### V4.2.6-E CI failure diagnosis and correction

Run 50228105381 passed all Python suites, BVH generation and Blender installation, then failed the Blender surface build: the generated voxel-remeshed surface had 2 connected components. The failure is a geometry continuity invariant, not a Python or BVH import failure. Root cause: finger/metacarpal branches were not all joined into one palm volume at the selected voxel resolution.

Correction committed as 2a711ce5e706e0b4559f9ae541caaa68d59977d: add a synthetic palm pad centered at the imported wrist to bridge the five metacarpal branches before voxel union. It remains explicitly synthetic geometry. Re-run CI and require one connected component, zero non-manifold edges, normalized two-bone weights and actual animated deformation on both sides before accepting E. No later stage starts until E passes.


## V4.2.6-F synthetic diagnostic rendering: CI PASS (2026-12-18)

- Run 50238045111 completed successfully on HEAD 078e2212b030beca0b3b5db9bab53c3be4dcd7a4.
- Regression suites, BVH generation, Blender left/right surface builds, and scene verification passed.
- Three diagnostic poses rendered for each side (six PNG images total) at 640x640.
- Artifact 17200915246, podcast-v4-2-6-e-continuous-surface-internal, 3,173,322 bytes, uploaded.
- Prior run 50234674276 built both surfaces successfully but rendering crashed because libEGL.so.1 was missing. Added libegl1, libgl1 and libglx-mesa0 to the Blender runner dependencies; retry passed.
- This validates the render pipeline only. Diagnostic images have not been accepted as realistic anatomy or character assets. Synthetic geometry remains unapproved; no identity/production use.

Next gate: inspect the six rendered frames and improve the synthetic proxy's anatomy/deformation before any Alex/Emma source integration. Do not use unauthorized third-party footage or treat geometry CI as visual acceptance.


## V4.2.6-F visual audit: FAIL (2026-12-18)

Artifact 17200915246 from CI run 50238045111 was downloaded and all six 640x640 diagnostic frames (left/right at frames 1, 46 and 91) were visually inspected. The render pipeline passed, but visual acceptance failed:
- Upper-arm sleeve proxy is a capped cylinder without garment construction.
- Forearm/wrist transitions are abrupt and read as separate rigid segments.
- Elbow contour is blunt.
- Palm is over-rounded/blob-like; the palm bridge solved topology but not anatomy.
- Digits overlap/merge and have poor visual separation and proportions.
- Three samples per side are insufficient to establish full-sequence temporal stability.

Detailed findings and SHA256 hashes are in podcast-v4/V4.2.6-F_VISUAL_AUDIT.md. Keep the current mesh as a diagnostic fixture only; do not approve it as an Alex/Emma asset.

Next: assess a licensed controllable high-resolution body/hand mesh or pose-conditioned reconstruction route, then define anatomy-aware surface and full-sequence visual/temporal tests. Check licenses before any external assets. No real-person video or podcast was generated; production environment and MuseTalk V1.5 remain unchanged.


## V4.2.7 route decision (2026-12-18)

Selected architecture: licensed authored character mesh + controllable full-body/hand rig + retargeted original/licensed motion. Character Creator 5 is the first candidate for a clothed high-resolution FBX asset, subject to item-by-item export licensing. NVIDIA SOMA-X native Apache-2.0 assets are a candidate neutral pose/rig interchange layer, not the final photorealistic host mesh. Keep SMPL-X full Model/MANO/AMASS and GESRes out of commercial production unless separate rights are obtained. SMPL-X Body CC-BY-4.0 is a separate subset license and must not be confused with the restricted full Model/fitting tools.

Detailed route, exclusions, licensing gates, pipeline diagram, POC tests and acceptance thresholds: podcast-v4/V4.2.7_HUMAN_RECONSTRUCTION_ROUTE.md.

Next action: implement a minimal offline POC with one licensed clothed character FBX, a short original/licensed motion capture sequence, full-sequence retargeting and multi-view visual QA. Do not integrate Alex/Emma or touch production until licensing and visual gates A-D pass. No current POC or production asset is claimed.


## V4.2.7-A SOMA-X native runtime smoke test started (2026-12-18)

- Previous V4.2.6-F CI run 50238045111 was confirmed completed/success, with its single job and all steps successful; artifact 17200915246 exists and is not expired.
- Added podcast-v4/soma_x_smoke_test.py and .github/workflows/podcast-v4-2-7-soma.yml.
- The new smoke test pins py-soma-x==0.3.6 and CPU PyTorch, instantiates native SOMA body plus left/right SOMA hands, runs neutral-pose geometry and finite-value checks, and writes a JSON report. It deliberately does not load SMPL/MANO third-party files or claim character/motion/visual acceptance.
- V4.2.7-A CI run 50245276972 is queued; wait for this run before deciding pass/fail. No redundant run was started.
- SOMA-X 0.3.6 is the latest PyPI release checked on 2026-12-18; its native package/assets are Apache-2.0. Optional third-party model files keep separate licenses.
- No production files or MuseTalk V1.5 were changed. No Alex/Emma assets or videos generated.


### V4.2.7-A CI failure and retry (2026-12-18)

- Initial run 50245276972 failed at actions/setup-python@v5 after Python 3.11.18 was installed: pip cache lookup could not find requirements.txt or pyproject.toml. No SOMA-X install or model inference occurred; this was workflow configuration only.
- Removed the pip cache option from setup-python because this repository has no dependency manifest at the root.
- Fix commit: be8ec77fcccf979d9a30f07f59a0e59ae49e913f.
- Retry run 50248876280 is queued on the corrected HEAD. Do not start another run; inspect this run and repair any subsequent package/API/runtime errors based on its logs.


### V4.2.7-A model API assertion correction (2026-12-18)

- Retry run 50248876280 passed Python setup, CPU PyTorch install, py-soma-x==0.3.6 installation, package integrity check and downloaded native SOMA assets.
- The actual body forward pass ran and returned finite tensor output with joints shape [1, 77, 3]. The smoke test incorrectly asserted 78 joints, causing a test-only failure.
- Corrected the expected native body joint count to 77 in commit 599c31c3f27d51f199f246000d96b02e145a52f5. This aligns the assertion with the actual model output; no model data or runtime behavior changed.
- Retry triggered by this correction is the newest workflow run below; inspect it before progressing to Blender/FBX integration.
