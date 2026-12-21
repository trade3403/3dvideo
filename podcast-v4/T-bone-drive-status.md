# T bone drive status — 2026-12-19

CI 50432509483, commit d079a9c25c5a43e166a95eaefbaf8b64b8a59a14: audit success. Artifact 17287145579 downloaded and JSON inspected. 21 frames; worst RMS 0.0008511133, P99 0.0040086472, maximum 0.0121402834 (frame 1). Existing thresholds 0.001 / 0.005 / 0.02 all pass. Frame 11 maximum 4.5428e-8. Units not independently verified. Visual acceptance false; S lighting still pending.

Next T2: reuse R artifact 50420746440, implement actual Blender Armature with rest matrices and mapped vertex groups, evaluate all 21 frames against NumPy reference and original mesh separately, preserve existing thresholds, inspect three views and MP4 before U. Do not change production or MuseTalk. No claim of armature or visual acceptance yet.

## T2 success
CL e5223e906ec28d74fdaab0541863fccac537957e; CI 50435888274 success; artifact 17288511014 downloaded and JSON inspected. 21 frames, 36108 faces. Worst Blender vs NumPy RMS 6.11e-8, P99 1.967e-7, max 3.013e-7; original RMS 0.000851113, P99 0.004008635, max 0.012140283. All gates pass. Blend present; visual acceptance false. Independent joints, not anatomical hierarchy. Next T3: render actual saved rig across 21 frames and three views; verify saved animation replay, investigate authoritative hierarchy before U. Production unchanged.

## T3 success
CL fb573a6f6b208516c72c18767739117ad8239e6c; CI 50441008945 success; artifact 17289883318 inspected. 63 PNGs, three MP4s each 640x640, 21 frames, 0.7 s; all decode without errors. Worst replay maximum 3.1521763e-6; original RMS 0.0008511226, P99 0.0040085874, maximum 0.0121402815. All numeric gates pass. Contact sheet frames 1/11/21 shows body sideways and one view looking from feet; visual acceptance remains false. Next fix camera up axis (SOMA Y-up candidate, verify against mesh bounds) and preserve rig; then authoritative hierarchy audit before U. Production unchanged.

## T3 camera correction success
CL b30bd564217135646e234155d555f8d97c4fb092; CI 50443585549 success; artifact 17290479767 downloaded. 63 PNGs, three MP4s and JSON present. Worst replay max 3.1521763e-6, original RMS 0.0008511226, P99 0.0040085874, max 0.0121402815. Contact sheet frames 1/11/21 confirms upright front, side and oblique views, visible arm movement. Camera orientation gate passes; full motion and lighting acceptance remain pending. Next T4: discover authoritative SOMA public hierarchy from installed model, validate index alignment and build parented rig without guessed anatomy. Production unchanged.

## T4 probe success
CL cd88a955e84dde20cf79e78bc03e92c3cc745599; CI 50446048633 success; artifact 17292373974 downloaded and JSON inspected. 78 public names and 78 transforms; public_joint_parent_ids agrees with procedural_transforms.source_parent_ids and skeleton_transfer.joint_parent_ids. Root self-parent sentinel 0; remaining joints topologically ordered. Target hierarchy includes 32 additional twist joints, not interchangeable with public indices. Next build 78-bone parented public rig, preserve T2 thresholds and verify saved replay. No visual acceptance or full twist implementation claimed.

## T4.2 parented rig success
CL c6b071dfeb4577322f937a5e2bd9a439c8463b25; CI 50448550324 success; artifact 17294016463 downloaded and JSON inspected. 78 public bones, 77 parent links, 36108 faces, 21 frames. Worst reference RMS 1.06968e-7, P99 3.77109e-7, max 4.72173e-7; original RMS 0.00085111097, P99 0.00400852877, max 0.01214020434. All numerical gates pass. Blend present, visual acceptance false. Next T4.3 reload parented rig, verify hierarchy against probe, replay all frames and render three upright views. Additional twist bones not implemented. Production unchanged.

## T4.3 saved hierarchy replay success
CL 41b6d2f2c0eb0a0bd2231ce7c660e7c19ec6cd62; CI 50450947571 success; artifact 17294792085 downloaded and inspected. 78 bones, 77 links, 21 frames; replay max 4.7217319556e-7, original RMS 0.0008511109676, P99 0.0040085287655, max 0.0121402043405. Three 640x640 MP4s decode cleanly, 21 frames each. Contact sheet upright and arm motion visible; natural motion/lighting acceptance false. Next quantify target twist hierarchy and public mapping before implementing additional bones. Production unchanged.

## T4.4 twist audit success
CL b0880ff7201573eb85959599849a0818cf9561b8; CI 50453413774 success; artifact 17295657886 downloaded and source inspected. 110 target joints, 32 twist helpers; topology assertions pass. Native layer returns only 78 public transforms; internal T_world is passed to batched_skinning.linear_blend_skinning. Next capture native full transforms and bind geometry at this boundary and independently reconstruct LBS. No twist rig or visual acceptance yet.

## T4.5 full native transform export success
CL 6c18df5b07b142f1181047c2a40371a5caf2af82; CI 50458266720 success; artifact 17297551734 downloaded and JSON inspected. 110 joints, 21 frames. Worst RMS 9.837025e-8, P99 2.748488e-7, max 5.747854e-7; pose corrective max 0.04020048 (model units). Next T4.6 parented Blender rig with per-frame corrective shape keys, preserve numerical gates. Visual acceptance pending.

## T4.6 full armature success
CL db1abc52778bad5ca38c7733dd701b4739e5edf1; CI 50460728278 success; artifact 17298532679 downloaded, audit.json and blend present. 110 bones, 109 links, 21 frames. Worst RMS 3.52863057e-7, P99 6.33763697e-7, max 8.22707401e-7, independent reference max 7.62291443e-7. All gates pass after saved reload. Per-frame corrective shape keys, not arbitrary live correction. Next T4.7 render saved rig in three upright views. Visual acceptance pending.

## T4.7 full replay success
CL c2dba0c513881d2c43b1b43fd93d59f190858760; CI 50463063772 success; artifact 17299683387 downloaded. 63 PNGs, 3 MP4s, JSON. Worst reference max 7.62291443e-7, RMS 3.52863057e-7, P99 6.33763697e-7, original max 8.22707401e-7. Contact sheet confirms upright T-pose with small forearm twist; not natural conversational motion. Next U1 multi-joint smooth motion export, then full rig and render. Lighting and natural motion acceptance pending.

## U1 upper body motion export success
CL 88950df090e97826b76aafd034cf129ff15f8712; CI 50465556447 success; artifact 17299984393 downloaded and JSON inspected. 61 frames; worst RMS 1.1697759561e-7, P99 2.9540856872e-7, max 5.4959082263e-7; corrective max 0.0276698787. Numerical gates pass. Next U2 saved full rig and three-view render; natural motion and finger direction not yet visually accepted.

## U2 replay success
CL 0df9fa8ee1040f8346efe70e2b26f555087f2c16; CI 50467950091 success; artifact 17301509174 downloaded. 183 PNGs, three MP4s, saved rig and two audits. Worst reference max 7.6703949346e-7, RMS 3.248069869e-7, P99 6.431512694e-7, original max 8.710490314e-7. Contact sheet frames 1,21,31,61 shows upright A-pose, modest outward arm movement rather than forward conversational gestures. Visual acceptance false. U3 calibrate forward elbow flexion using native FK probes before selecting gesture axes.

## U3 calibrated elbow export success
CL 32dc4f99f4b873d428abde3b429eb0edb9b80921; CI 50470428578 success; artifact 17302851641 downloaded and JSON inspected. Left axis 1 sign -1 forward gain 0.18670018; right axis 1 sign +1 gain 0.18677464 (model units). Worst RMS 1.20146495e-7, P99 2.94141444e-7, max 5.04347099e-7; corrective max 0.01394481. Next U4 saved rig and three-view replay using U3 data. Visual acceptance pending.

## U4 calibrated replay success
CL bf15e433af174a06a866e012ccd84decd53fd5db; CI 50472839455 success; artifact 17303916837 inspected: 183 PNGs, 3 MP4s, blend, two audits. Worst RMS 3.09907269e-7, P99 6.08580645e-7, max 7.93128215e-7, reference max 7.02175477e-7. Contact sheet frames 1,21,31,61 confirms forward forearm flexion in side view, but hands remain low and gesture amplitude modest. Visual acceptance false. Next U5 calibrate shoulder elevation and elbow flexion jointly using native FK, with wrist position and symmetry gates.

## U5 wrist calibration success
CL 1e1290ccc405a61b153ed772a6d333116900f6d1; CI 50475305903 success; artifact 17304732950 downloaded and JSON inspected. 61 frames; worst RMS 1.1805398259e-7, P99 2.8757696668e-7, max 5.4730082866e-7. Normalized wrist forward L/R .472028/.472216, down .567680/.567518, lateral .127419/.127382. Elbow 1.45 rad; upper arm +/-1.35 rad. Next U6 saved rig and replay with wrist diagnostics. Visual and collision acceptance pending.

## U6 replay success
CL 58fe728a88cd0b37c9d4cb30fc15a0e62bdb19be; CI 50477734083 success; artifact 17306200531 downloaded and inspected. 183 PNGs, 3 MP4s, blend, three audits. Worst RMS 3.037560605e-7, P99 5.397719395e-7, max 7.208436728e-7, reference max 6.581254055e-7; wrist matrix errors L 3.791020582e-7 R 2.602375924e-7. Contact sheet shows forward waist-level hands, modest gestures; no obvious gross intersection in sampled views, collision and natural motion acceptance pending. Next U7 mesh self-intersection diagnostic on all frames before cloth.

## U7 collision diagnostic
CL db05d9c3b46381a46b02bd5142a2773b2ac28b51; CI 50480188516 success; artifact 17306622542. CI log reports 61 frames, 407–439 nonadjacent overlap pairs, peak frame 30. Collision acceptance remains false. U8 compare persistent and newly appearing pairs and localize by dominant skinning bone before cloth.

## U8 collision localization success
CL 0cac4417efb6ecaf0d66ac36364a87c6dc6ca313; CI 50482581541 success; artifact 17307552616 downloaded and JSON inspected. Baseline 407 pairs, persistent 268, union 692, peak new per frame 166. Summed new pair-frame counts: left middle/ring 1145, right middle/ring 1040, chest/right arm twist2 933, chest/left arm twist2 828. U9 isolate finger and arm contributions using native motion variants and BVH; collision acceptance remains false.

## U9 collision variants success
CL 0f8f8f1be3514b4b6c87fd84ddbcd3d299c9265c; CI 50485078463 success; artifact 17308268876 downloaded; CI log reports mean/peak original 424.049/439, finger neutral 396.377/414, arm open 332.426/361, combined 304.770/312. Combined reduces mean 28.13%, but residual intersections remain. U10 export combined candidate with native transform and corrective audit, preserve original numerical gates; visual and collision acceptance false.

## U10 combined motion export success
CL ff0f34f63e672cc5f8d34ecfb72931bd42d807b2; CI 50487558256 success; artifact 17309960344 available. CI log confirms 61 frames, worst RMS 1.1491631823901116e-7, P99 2.8546784847094386e-7, max 4.995779363525799e-7, corrective max .029161464422941208. ZIP not independently inspected. Next U11 saved rig replay and collision comparison against U9 combined mean 304.77049 peak 312. Visual/collision acceptance pending.

## U11 replay success
CL 8f7a4d2042c043c5c5b472aa3c3fc9b4784bce90; CI 50490086061 success; artifact 17310836193 downloaded, 191 entries, four JSON audits, contact sheet inspected at frames 1,21,41,61. Collision mean 304.77049 peak 312, min 294; regression gates pass. Upright forward hands, modest motion, no final visual or collision acceptance. U12 classify residual overlaps against neutral Basis geometry and per-frame evaluated mesh before cloth.

## U12 residual attribution success
CL d8d9eb17539aa725f35c0fb00dbe6ddb7c99e2d1; CI 50492743028 success; artifact 17311716511 JSON inspected. Basis 198 pairs all persistent; posed persistent 280, union 355, initial 306. Largest non-Basis pair-frame regions: middle/ring second joints 1830 each side, left arm twist1 self 680, ring2 self 549 each side, right arm twist1 self 527. U13 test finger splay and arm angle variants before cloth. No collision acceptance.

## U13 sweep success
CL 8c646a492fe834ba9f5b69d187c13cda04c3606e; CI 50495237374 success; artifact 17312304197 available. CI logs: 16 variants x 61 frames; original mean 304.704918 peak 312 (mean differs from U11 304.770492); arm_0.9 mean/peak 276, arm_0.95 280.04918/290, splay_0_-0.12 and splay_2_0.12 286.704918/294. U14 test combined best arm and splay with wrist displacement and motion preservation diagnostics. No final collision or visual acceptance.

## U14 combined optimization success
CL a7b024955a4cfe64b90135f1e191c75c8068e08a; CI 50497838282 success; artifact 17312789490 available. Logs: original mean 304.77049 peak 312; arm 276/276; combined_x and combined_z 258/258 all 61 frames. Wrist max shift .03823534 model units; original L/R path .12568349/.09489231, candidate .12486868/.09758151. Choose combined_x as tied candidate, U15 export full transforms and verify numerical gates; visual and collision acceptance pending. ZIP not independently inspected.

## U15 selected motion export success
CL e83928f020cba6bccba25e9c95e1324e1373e1e2; CI 50500489289 success; artifact 17314149962 available. Logs confirm 61 frames, worst RMS 1.1448042158690441e-7, P99 2.7980377126368694e-7, max 6.056547476873675e-7, corrective max .02877902053296566; wrist shift gate .039 passed. ZIP not independently inspected. U16 saved Blender rig, three-view replay, collision regression against U14 258 mean/peak; visual and collision acceptance pending.

## U16 selected replay success
CL d8215f6222f156fe0afc1a5558f2e767116d3f61; CI 50503158280 success; artifact 17315577284 downloaded, 191 entries, four JSON audits. Contact sheet inspected at frames 1,21,41,61: upright forward forearms, modest gesture. All 61 frames have 258 overlap pairs per CI logs. Visual and collision acceptance remain false. Proceed V1 experimental garment binding only, not production or final cloth acceptance.

## V1 garment binding success
CL f074ed8cffad8055b0c7bf61e50c1680d9310827; CI 50571374257 success; artifact 17343900880 available. CI logs: shell 1527 vertices, 2866 faces, maximum displacement .033988583795021114 model units; saved binding replay 61 frames passed. ZIP not independently inspected. V2 render and body/shell BVH intersection diagnostics; no cloth simulation or final visual acceptance.

## V2 garment replay success
CL a127de9fa1d4563595649ee15bec1cacc4857e10; CI 50573587675 success; artifact 17345355325 downloaded and inspected, 187 files (183 PNG, 3 MP4, audit). All 61 frames 134 overlap pairs; first/last 72 intersecting garment triangles, mean unsigned distance .013209108. Contact sheet frames 1,21,41,61 shows blue torso shell follows body, jagged hem and shoulder boundary; not tailored clothing. V3 test normal offset variants against V2 baseline, no final visual/collision acceptance.

## V3 clearance sweep success
CL 1bb153bd4093b055b543c9af62a730ca330f346a; CI 50576040038 success; artifact 17345359316 available, ZIP not independently inspected. Logs mean/peak for offsets 0:134/134, .002:145/145, .004:175/175, .008:246.918/250, .012:319.148/323, .016:269.098/273. No positive global offset improves baseline. Retain V1 source; V4 local nearest-surface correction experiment, signed local normal proxy not robust inside/outside test. No visual or collision acceptance.

## V4 local correction success
CL 6d951cc3ed9df5a59909d47c7cbda225529ec0f6; CI 50578232974 success; artifact 17346418133 available (ZIP not independently inspected). Logs: baseline 134/134 mean/peak; all four corrected variants 0/0 across 61 frames. Max shifts local_002 .0104039256, local_004 .0124039283, local_008 .0150000134, iterative_004 .0124039335. Select local_002 minimum shift. V5 bake corrected shell into saved mesh animation, reopen and verify zero body/shell triangle overlaps, render three views. No robust containment, self-collision, cloth physics or final visual acceptance yet.

## V5 corrected garment replay success
CL 9376130378ff897ac2d6c343552c7113d2f52145; CI 50580553927 success; artifact 17346978084 downloaded and inspected, 188 entries. Audit max replay error 1.862645149230957e-9, 61/61 zero body-shell overlap frames. Contact sheet frames 1,21,41,61 three views shows blue fitted shell, jagged neckline/hem and shoulder edges, modest gestures. V6 audit shell self-overlap, local signed clearance, edge strain and boundary topology; not final clothing or physics acceptance.

## V6 garment audit success
CL 8d923c7d8eca26c247000af00bc1167ef6be1eeb; CI 50582897172 success; artifact 17348582191 available (ZIP not independently inspected). Logs maxima: body overlap 0, self overlap 88, negative signed proxy 0, boundary edges 192, nonmanifold edges 0, strain P99 .2275783, max .9601415. Reported min_signed_proxy maximum .0019999947 is not global minimum. V7 test constrained smoothing with body clearance reprojection; retain baseline and compare self-overlap and strain, no final acceptance.

## V7 smoothing audit success
CL f648773178217767d409fca1a5f0afd66b3b543e; CI 50585144839 success; artifact 17349596576 available (ZIP not independently inspected). Logs baseline mean/peak self 86.163934/88, P99 strain .2275783; smooth_1 85.606557/87, .1833811; smooth_3 82.737705/88, .1332057; smooth_5 67.278689/69, .0910724, max strain .4888001, max shift .02833543. All body overlap zero. V8 sweep stronger smoothing and displacement cap .04 model units, retain smooth_5 reference; no final acceptance.


## V8 — garment smoothing CI passed

- CL: `c36968c893ba09517995a2ca471e3ab1f43368b9`; run: 50587437715; artifact: 17350217325.
- Selected `smooth_8`: body overlap 0, mean self overlap 40.9508196721, peak 42, P99 strain 0.0774158566, max strain 0.2107724186, max shift 0.0370434138.
- Reject smooth_12, smooth_8_fast and smooth_12_fast due to body overlap (12, 12, 52).
- CI passed; visual acceptance pending. V9 must persist optimized animation, reload and verify metrics, and render video before W.


## V9 — optimized garment replay CI passed

CL `fcb92e400e46d560f554af845b065f34044b90de`; run 50589265483; artifact 17350494857 (45826108 bytes). Replay metrics: {"frames":61,"body":0,"mean":40.950819672131146,"peak":42,"p99":0.07741585661815455,"max":0.21077254583754712,"error":1.862645149230957e-9}. Three-view render/encode and upload passed. Visual inspection pending; W asset preflight may proceed without claiming visual acceptance.

## W1 — HD asset inventory CI passed

CL `4aef8ebebd9bed11409feae0d350739555470f36`; CI 50589834959; artifact 17351132913. No tracked model/image candidates in scanned extensions; Alex and Emma lists empty. SOMA 18056 vertices, V9 shell 1527; neither has UV or materials. HD acceptance false. W2 implement explicit external asset intake and validation, test with synthetic fixtures only; actual licensed assets required. Production unchanged.

## W2 — external GLB intake CI passed

CL `bbf90acc34cf4b254d081d418053c17e0883af47`; CI 50593885032; artifact 17353280360. Logs confirm Alex and Emma synthetic fixtures each 1984 vertices, one mesh, UV/material and digest validation passed, bad digest rejected. HD acceptance false; real assets absent. W3 implement external asset package entrypoint and readiness audit; no synthetic substitution. Production unchanged.

## W3 — external asset readiness self-test passed

CL `056b78eb47878d6d950a6d43026b28a4050edc71`; CI 50596307313; artifact 17353394068. Logs confirm synthetic_rejection=true, status=blocked_missing_real_assets, hd_acceptance=false. Real asset audit not exercised. W4 develop explicit bone mapping validation using synthetic rigs, not actual character acceptance. Production unchanged.

## W4 — rig mapping fixture CI passed

CL `15ae0a8881f58e1f97593ccaf536cf11d4415ff2`; CI 50598626700; artifact 17355010859. Three roles root/spine/head mapped, three negative tests passed. Synthetic only; HD acceptance false. W5 test local rotation transfer and replay on synthetic rigs. Actual assets still missing; production unchanged.

## W5 — local rotation replay fixture CI passed

CL `e3291a3a48f8429d6ead4266a2f8c4968769db11`; CI 50601068952; artifact 17355946152. 61 frames, 3 mapped bones, max quaternion replay error 0. Synthetic only; HD acceptance false. W6 test rest-basis rotation conversion with nonaligned synthetic bones. Real assets missing; production unchanged.

## W6 — rest basis conversion fixture CI passed

CL `d838e69b5a3395965504d53f6a77ade87cc0c8c3`; CI 50603561955; artifact 17356542337. 61 frames, maximum basis vector error 3.674277068954096e-7 vs naive 0.8321803670040905; threshold 1e-5 passed. Single synthetic bone, aligned armature object spaces; HD acceptance false. W7 hierarchical orientation transfer fixture. Real assets missing; production unchanged.

## W7 — hierarchical rotation replay fixture CI passed

CL `4fe2ef43ba9cf4b4cee5a2b31b0d03521b2287c1`; CI 50606082496; artifact 17358206281. 61 frames, 3 bones, maximum hierarchy replay error 5.405651672845201e-7 below 1e-5. Synthetic only; HD acceptance false. W8 verify evaluated mesh deformation against linear blend skinning reference. Real assets missing; production unchanged.

## W8 — skin deformation replay fixture CI passed

CL `75d2a3c3786a95e7461332abb5732aac875913bc`; CI 50607243598; artifact 17358645768. 61 frames, 10 vertices, maximum skin error 1.3328003749250113e-7, maximum motion 1.2740532638377828. Synthetic only; HD acceptance false. W9 integrate external package audit with isolated character scene assembly; real assets remain missing. Production unchanged.

## W9 — isolated dual character assembly fixture CI passed

CL `368c6983a651f2a2359630b26c8ef5765678d585`; CI 50608671237; artifact 17359390487. Alex and Emma each one synthetic imported object; provenance rejection and collection positioning passed. HD acceptance false; real assets missing. W1–W9 fixture CI complete, not real asset acceptance. X1 implement isolated MuseTalk audio/frame job contract; no production changes.

## X1 — audio frame contract CI passed

CL `ac20e7365fabfc00efa2fdcd632b2440509ae43c`; CI 50611217355; artifact 17359064688. Two unit tests passed, exact audio slice and invalid turns rejected. 1800-frame timeline contract; no GPU inference. X2 isolated subprocess adapter and output validation. Real assets missing; production unchanged.

## X2 — isolated inference adapter CI passed

CL `19eba26341ba995f27ba87d1f934f22e406c4a0a`; CI 50613834136; artifact 17361236659. Mock worker test passed, including input timeline rejection, existing output rejection and subprocess failure isolation. No real inference. X3 integrate speaker-specific frame slicing and worker dispatch. Real assets missing; production unchanged.

## X3 — speaker dispatch CI passed

CL `c93d53be3966e501fe2f0682a839108678042d6d`; CI 50616351956; artifact 17362395892. Mock worker integration passed speaker routing, 15/24 frame clips and failure isolation. No real inference. X4 implement spatial mask and temporal boundary blending. Real assets missing; production unchanged.

## X4 — spatial temporal blending CI passed

CL `6eb97f2be15eb783223ec7ef4ff74fea433e632a`; CI 50618997079; artifact 17363431088. Two tests passed, spatial alpha, temporal boundaries, background preservation and invalid masks. Synthetic only, no real inference or HD acceptance. X5 integrate speaker clips into full timeline with audio and subtitle tracks. Real assets missing; production unchanged.

## X5 — dual video assembly CI passed

CL `93f81ca6db5877d00335e145c2d9fef4bc3cb3a5`; CI 50621539846; artifact 17364241426. Synthetic 60-frame 128x64 assembly, speaker replacement, audio and two subtitle tracks passed. X4 blend not integrated; no real inference or HD acceptance. X6 GPU runtime preflight and explicit external worker configuration. Real assets missing; production unchanged.

## X6 — GPU runtime gate CI passed

CL `0e8318f4ebc071eff06b5da32ae6402cf11f6bd5`; CI 50624217050. Missing runtime, empty manifest and invalid digest rejected. CPU negative tests only; no CUDA or real inference acceptance. X7 external MuseTalk v1.5 CLI adapter. Production unchanged.

## X7 — external MuseTalk CLI adapter CI passed

CL `6e92e85091bb3078b75df1cd64e7d9fbc5349b87`; CI 50626971897. Mock external CLI test passed, output timeline and failure isolation verified. Actual upstream CLI and GPU remain unverified. X8 explicit GPU smoke runner with evidence and manual workflow. Production unchanged.

## X8 — GPU smoke entry CI passed (GPU skipped)

CL `68030be7319e63f78e470269a2c1b1738aa8dca3`; CI 50629664526; syntax and help passed; GPU job 156225351779 skipped. No real inference or visual acceptance. Connector cannot dispatch workflow or inspect runner inventory. X9 integrate X4 blend into X5 timeline with explicit masks, while GPU execution remains blocked. Production unchanged.

## X9 — masked timeline integration CI passed

CL `1c97cee35b889d4330a3448ccae631005b3990be`; CI 50632408749; artifact 17368179183. Synthetic 30-frame integration passed mask, boundary and listener checks. No real inference or HD acceptance. X10 bounded-memory chunk blending with global temporal ramp; GPU and real assets remain blocked.

## X10 — bounded chunk blend CI passed

CL `123b0ca56c8be24ebc10caeb1fa2bdc5ee56de7b`; CI 50724416744; artifact 17405394796. Two tests passed: 601-frame equivalence and 1800-frame 32x32 memory-mapped fixture, invalid mask rejection. No HD or GPU acceptance. X11 disk-backed video decode and chunk encode integration. Production unchanged.

## X11 — disk-backed video blend CI passed

CL `4c0bd61d79cc9fa48f6ccbb06702b771ec395648`; CI 50727634450; artifact 17407226935. 330-frame 64x64 synthetic clip, chunk continuity and invalid mask failure isolation passed. No HD or GPU acceptance. X12 integrate long clips into 1800-frame dual timeline. Production unchanged.

## X12 — 60-second dual timeline CI passed

CL `f8af1486a80b4be357fff50d6b3ef5d11f532d99`; CI 50730750345; artifact 17408168511. Synthetic 128x64, 1800 frames, 30fps, three long turns, listener and boundary checks, silent audio and two subtitle tracks passed. No real inference or HD acceptance. X13 short 1920x1080 synthetic performance benchmark with resource audit; full 60-second HD remains pending. Production unchanged.

## X13 — short HD synthetic benchmark CI passed

CL `7de106d894083abfe3ff54e06d5045470cae7ff4`; CI 50733907168; artifact 17409209882. 1920x1080, 90 frames, 30fps, 3s. Assembly 10.369s, total 12.699s, Python and child reported peak RSS each 1010048 KiB (not additive process-tree peak). Pixel and stream checks passed. Synthetic only, no inference or visual HD acceptance. X14 1800-frame HD stress test with sampled disk usage. Production unchanged.

## X14 — full HD synthetic stress CI passed

CL `81b4cd8b36d2879304fafaeb1a55598d337da286`; CI 50737325771; artifact 17410968358. 1920x1080, 1800 frames, 30fps, 60s. Assembly 219.675s, total 252.563s, reported Python and child peak RSS each 6843128 KiB (not additive), sampled assembly disk delta 5598822400 bytes. Pixel and stream checks passed. Synthetic silent fixture only; no real inference or visual acceptance. X15 GPU dispatch integration; actual runner and licensed assets remain required.

## X15 — GPU pipeline contract CI passed

CL `bdf9a191fa7b997be9d7613283bc033370eef175`; CI 50740692174; contract job 156574945617 passed missing-input protection and CLI help. GPU job 156575032174 skipped on push; real inference remains unverified. Manual dispatch requires self-hosted Linux GPU runner and MUSE_X15_CONFIG/MUSE_X15_MANIFEST. X16 validates real-source input manifest and provenance before GPU dispatch. No visual acceptance.

## X16 — real-source intake contract CI passed

CL `6331ee084b592c143df3ee73c89e54dbaf6ec63e`; CI 50744238558. Negative manifest tests passed; real intake not executed on push. Actual assets, GPU inference and visual acceptance remain pending. X16 gate is standalone and not enforced by X15 yet.

## X17 — gated acceptance contract CI passed

CL `b85dd7f73d49779b92833a1975701f056569ba0b`; CI 50747852895; contract job 156597673857 passed. Real job 156597787784 skipped. No actual GPU or visual acceptance. Next: X18 read-only local runtime and candidate media audit for existing RTX 3060 6 GiB deployment; no production changes.

## X18 — local runtime audit contract CI passed

CL `e9e8eea463c8a32e581510e5fc7896932b2e1f95`; CI 50777125840, job 156693951342. Mock audit and CLI help passed. Local CUDA and actual media remain unverified. X19 adds opt-in low-memory CLI flags and capability checks; no production changes.

## X19 — low-memory contract CI passed

CL `026f0f47b0bff7a2c36d6a26e8ee271dea49483d`; CI 50781750963 passed. Opt-in FP16/batch-one capability gate and X7 regression workflow succeeded. Actual 6 GiB GPU inference remains unverified. X20 provides local short real inference entry point without a Runner.

## X20 — local smoke preparation CI passed

CL `89de64f072afc3a968bd67edd48a19b1adb1e8db`; CI 50786150661 passed. Real FFmpeg preparation with mocked inference and failure isolation. Actual GPU inference pending. Next X21 explicit local model config generation and integrity inventory; no production changes.

## X21 — local config contract CI passed

CL `1a74972cc481ec0312843763fad6f97b82a5c725`; CI 50790746088 passed. Explicit model paths and local SHA256 inventory contract passed; no actual GPU or model authenticity verification. Next: run X18/X21/X20 on existing server, not another synthetic stage. RTX 3060 Laptop 6 GiB, existing cache `/data/podcast-demo-cache/deploy-49772008745-1`; actual runtime and candidate quality pending.

## X22 — local orchestration contract CI passed

CL `a44cb72325caa4955bd7508fe343a8e5a86ed0c8`; CI 50808926720 passed. Unified local config/smoke publication tested with mocks; real GPU remains pending. Next X23 configurable worker timeout for slow GPU inference.

## X23 — worker timeout contract CI passed

CL `0ee3f3647389b0566de11bbfa6e0b5770a1f18d2`; CI 50813788800 and regression runs 50813774796, 50813774806, 50813774744, 50813774781, 50813768231, 50813768232, 50813768322 passed. X15 default worker timeout 2100s, bounded 1–3600s; X3 default unchanged. Actual GPU inference pending. Next X24 preserve virtualenv interpreter symlink path.

## X24 — virtualenv interpreter CI passed

CL `2a6a863945876e50849e7f3638155f8ddd4a5a2c`; CI 50818694449 and regressions 50818662208, 50818662207, 50818662696, 50818662157 passed. Real symlink virtualenv with fixture torch; actual CUDA remains unverified. Next verify local smoke output contract and run on server.

## X25 — audible preview CI passed

CL `d7ccfe9aabadf8203452752c99a33f119f461295`; CI 50823908220 passed. Synthetic FFmpeg preview mux and digest protection tested. Actual matching source audio, GPU inference and visual acceptance remain pending. Prioritize real server smoke before further feature stages.
