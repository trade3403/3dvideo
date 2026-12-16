# Podcast V2 — dynamic hosts
## Baseline (verified)
60.00 seconds / 1500 frames / 8 turns / bilingual ASS burned in, 381.637 seconds total, nvidia-smi peak 2405 MiB. GPU run 49810208616. This is a static-portrait baseline, not approved final video.
## Sequence
1. Preserve Alex/Emma identity references and Kokoro voice IDs. Current portraits are only internal synthetic references, not approved motion footage.
2. Unified studio design: native widescreen medium close-ups, matching warm/cool lighting and desk microphones.
3. Acquire or create two approved dynamic source clips (minimum 12 seconds), stable identity, natural blinking, breathing, small head turns, and matching studio. Record actual rights evidence, SHA256, and human review. No real clips yet.
4. Normalize and validate; reject frozen sources. Build per-frame landmark, latent and blend pipeline on existing MuseTalk V1.5 GPU environment. No model replacement.
5. Alternate eight speaking turns, add reaction shots only if approved footage supports them, maintain subtitles and audio timeline.
6. Render and compare 60s against baseline; decode and visual QA, local preview, no publication.
## Licensing
LivePortrait official repository KlingAIResearch/LivePortrait pinned 9b294b3d0536135442ea73cb01e6cb3ca7029dd3 includes InsightFace model noncommercial-only caveat. Do not include restricted weights in release pipeline; motion generator selection remains open. Existing MuseTalk installation unchanged.
## Blockers
Approved dynamic footage and matching studio assets are not yet available. The automated source-gate tests do not certify human realism. No final visual acceptance.
