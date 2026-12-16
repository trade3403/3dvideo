# Experimental AI podcast V1
This branch is isolated from existing production and 3D workflows. No publication.
- prepare.py: real Kokoro CPU TTS (am_michael and af_heart), 25fps timeline, 24kHz dialogue plus 16kHz inference WAVs, bilingual ASS.
- infer.py: adapter for official MuseTalk V1.5; runs only with CUDA and explicit approved MP4 host-source rights records. It does not install packages or start a service.
- GPU pilot requires an independent Python 3.10 environment, official pinned source/weights and the existing production/GPU locks. The 6GB GPU must pass an actual short pilot first. Source frames currently normalized to 720p to reduce resource use; final target 1080p is not yet implemented/accepted.
- Asset manifest per host: path, sha256, rights_approved (true only after actual rights verification), rights_evidence. No sample footage of real people is bundled.
- Official sources: https://github.com/TMElyralab/MuseTalk and https://huggingface.co/hexgrad/Kokoro-82M. Review NOTICE and all model/asset licenses before any public use.
- Status: audio CI and GPU adapter only; no real rendered video, no peak-memory measurement, no visual acceptance. Final FFmpeg stitching and video QA pending.
