"""Prepare real CPU TTS, frame-aligned audio and bilingual ASS. No video placeholders."""
import argparse
import json
import math
import re
import subprocess
import time
import wave
from pathlib import Path

FPS, SR = 25, 24000
VOICES = {"Alex": "am_michael", "Emma": "af_heart"}

def run(*args):
    subprocess.run([str(x) for x in args], check=True)

def stamp(frame):
    cs = frame * 100 // FPS
    return f"{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}"

def write_wav(path, data):
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, SR, 0, "NONE", "not compressed"))
        w.writeframes(data)

def read_wav(path):
    with wave.open(str(path), "rb") as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, SR)
        return w.readframes(w.getnframes())

def ass_text(text):
    if any(c in text for c in "{}\\\n\r"):
        raise ValueError("unsafe subtitle text")
    return text

def write_ass(path, entries):
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: English,Noto Sans,43,&H00FFFFFF,&H0000FFFF,&H00141414,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,110,110,117,1
Style: Chinese,Noto Sans CJK SC,38,&H00FFFFFF,&H0000FFFF,&H00141414,&H80000000,0,0,0,0,100,100,0,0,1,3,1,2,110,110,55,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for e in entries:
        en, zh, key = map(ass_text, (e["en"], e["zh"], e["highlight"]))
        assert key in en
        en = en.replace(key, r"{\c&H00D7FF&}"+key+r"{\c&HFFFFFF&}", 1)
        timing = f'{stamp(e["start_frame"])},{stamp(e["end_frame"])}'
        lines += [f"Dialogue: 0,{timing},English,,0,0,0,,{en}",
                  f"Dialogue: 0,{timing},Chinese,,0,0,0,,{zh}"]
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")

def main():
    import numpy as np
    from kokoro import KPipeline
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    cues = json.loads(Path(__file__).with_name("dialogue.json").read_text(encoding="utf-8"))
    assert len(cues) == 8 and all(e["speaker"] == ("Alex" if i%2 == 0 else "Emma") for i,e in enumerate(cues))
    pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M", device="cpu")
    raw = []
    for i, cue in enumerate(cues):
        audio = [a.detach().cpu().numpy() if hasattr(a, "detach") else np.asarray(a)
                 for _, _, a in pipeline(cue["en"], voice=VOICES[cue["speaker"]], speed=1.0)]
        assert audio
        samples = np.concatenate(audio).reshape(-1)
        assert np.isfinite(samples).all() and np.max(np.abs(samples)) > 0.01
        pcm = (np.clip(samples, -1, 1)*32767).astype("<i2").tobytes()
        name = out / f"raw_{i:02}.wav"
        write_wav(name, pcm)
        raw.append((name, len(pcm)//2))
    # Adjust all turns by one global tempo, leaving a short silence at each cut.
    gap_frames = 5
    target_frames = 60 * FPS
    tempo = sum(n for _, n in raw) / ((target_frames-len(cues)*gap_frames)*SR/FPS)
    if not 0.75 <= tempo <= 1.35:
        raise RuntimeError(f"Unnatural tempo {tempo:.3f}; revise script before rendering")
    entries, pcm_parts, frame = [], [], 0
    samples_per_frame = SR // FPS
    for i, (cue, (name, _)) in enumerate(zip(cues, raw)):
        scaled = out / f"scaled_{i:02}.wav"
        run("ffmpeg", "-v", "error", "-y", "-i", name, "-af", f"atempo={tempo:.9f}", "-ac", "1", "-ar", SR, "-c:a", "pcm_s16le", scaled)
        pcm = read_wav(scaled)
        frames = math.ceil(len(pcm)/2/samples_per_frame) + gap_frames
        pcm += b"\0" * (frames*samples_per_frame*2-len(pcm))
        turn = f"turn_{i:02}.wav"
        write_wav(out/turn, pcm)
        run("ffmpeg","-v","error","-y","-i",out/turn,"-ar","16000","-ac","1","-c:a","pcm_s16le",out/f"infer_{i:02}.wav")
        entries.append(dict(cue, index=i, voice=VOICES[cue["speaker"]], audio=turn,
                            inference_audio=f"infer_{i:02}.wav", start_frame=frame, end_frame=frame+frames))
        pcm_parts.append(pcm)
        frame += frames
    if not 57*FPS <= frame <= 63*FPS:
        raise RuntimeError(f"Duration outside 57-63 seconds: {frame/FPS}")
    write_wav(out/"dialogue.wav", b"".join(pcm_parts))
    write_ass(out/"subtitles.ass", entries)
    manifest = dict(fps=FPS, sample_rate=SR, frames=frame, duration_s=frame/FPS, tempo=tempo,
                    elapsed_s=time.monotonic()-start, tts="hexgrad/Kokoro-82M", cues=entries,
                    gpu_inference=False, final_video=False)
    (out/"timeline.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k:v for k,v in manifest.items() if k!="cues"}, indent=2))
if __name__ == "__main__":
    main()
