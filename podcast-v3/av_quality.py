"""V3 AV quality helpers. Preserve the frame-exact dialogue timeline."""
import argparse
import json
import math
import re
import subprocess
from pathlib import Path

def measure(path):
    command = ["ffmpeg", "-nostdin", "-hide_banner", "-i", str(path), "-vn",
               "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
               "-f", "null", "-"]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    data = json.loads(re.findall(r'\{\s*"input_i".*?\}', result.stderr, re.S)[-1])
    fields = ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")
    values = {k: float(data[k]) for k in fields}
    if not all(math.isfinite(v) for v in values.values()):
        raise ValueError("Silent or invalid input audio")
    return values

def audio_duration(path):
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0",
                                   "-show_entries", "stream=duration", "-of", "json", str(path)])
    duration = float(json.loads(raw)["streams"][0]["duration"])
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Invalid audio duration")
    return duration

def normalize(source, output):
    duration = audio_duration(source)
    before = measure(source)
    keys = {"measured_I": "input_i", "measured_TP": "input_tp",
            "measured_LRA": "input_lra", "measured_thresh": "input_thresh",
            "offset": "target_offset"}
    filt = "loudnorm=I=-16:TP=-1.5:LRA=11:linear=true:" + ":".join(
        f"{k}={before[v]}" for k,v in keys.items())
    # The decoded loudnorm filter can change timestamps and tail length.
    # Rebuild the sample clock and pad/trim to the original audio duration.
    filt += f",aresample=48000,asetpts=N/SR/TB,apad=whole_dur={duration:.9f},atrim=duration={duration:.9f}"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(source),
                    "-af", filt, "-ar", "48000", "-ac", "1",
                    "-c:a", "pcm_s16le", str(output)], check=True)
    after = measure(output)
    if abs(after["input_i"] + 16) > 1 or after["input_tp"] > -0.5:
        raise ValueError("Loudness verification failed")
    actual = audio_duration(output)
    if abs(actual - duration) > 1/48000:
        raise ValueError("Audio duration changed")
    return {"before": before, "after": after, "target_lufs": -16,
            "input_duration_s": duration, "output_duration_s": actual}

def stamp(frame):
    cs = frame * 4
    return f"{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}"

def subtitles(timeline, source_ass):
    """Use ASS auto wrapping at safe margins; keep original highlight tags and timings."""
    if timeline["fps"] != 25 or timeline["frames"] != 1500:
        raise ValueError("Expected 60-second 25 fps timeline")
    cues = timeline["cues"]
    if len(cues) != 8:
        raise ValueError("Expected eight turns")
    rows = []
    events = []
    for line in source_ass.splitlines():
        if line.startswith("Style: English,") or line.startswith("Style: Chinese,"):
            v = line.split(",")
            assert len(v) == 23
            english = v[0] == "Style: English"
            v[2] = "48" if english else "46"
            v[16] = "4"
            v[17] = "1"
            v[19] = v[20] = "120"
            v[21] = "180" if english else "40"
            line = ",".join(v)
        if line.startswith("Dialogue: "):
            fields = line.split(",", 9)
            events.append(tuple(fields[1:4]))
        rows.append(line)
    expected = []
    cursor = 0
    for idx, cue in enumerate(cues):
        a,b = cue["start_frame"],cue["end_frame"]
        if cue["index"] != idx or a != cursor or b <= a:
            raise ValueError("Invalid cue")
        expected += [(stamp(a),stamp(b),"English"),(stamp(a),stamp(b),"Chinese")]
        cursor = b
    if cursor != 1500 or events != expected:
        raise ValueError("ASS timestamps do not match dialogue")
    return "\n".join(rows) + "\n"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--audio", type=Path, required=True)
    p.add_argument("--timeline", type=Path, required=True)
    p.add_argument("--ass", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    result = subtitles(json.loads(a.timeline.read_text()), a.ass.read_text(encoding="utf-8"))
    (a.out/"subtitles.ass").write_text(result,encoding="utf-8")
    report = normalize(a.audio,a.out/"dialogue-normalized.wav")
    (a.out/"report.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report))
if __name__ == "__main__":
    main()
