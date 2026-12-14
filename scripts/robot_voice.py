"""Generate original six-second English robot PCM and frame-aligned display cues.
The display follows measured audio energy, not phoneme/viseme alignment.
"""
import hashlib,json,math,wave
from pathlib import Path
import numpy as np
from kokoro import KPipeline
FPS=24;SR=24000;N=144;SPF=1000
out=Path("output");out.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def wav(p,a):
    with wave.open(str(p),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes(a.astype("<i2").tobytes())
def stamp(f):
    m=round(f*1000/FPS);h,m=divmod(m,3600000);mi,m=divmod(m,60000);s,ms=divmod(m,1000)
    return f"{h:02d}:{mi:02d}:{s:02d},{ms:03d}"
pipeline=KPipeline(lang_code="a",device="cpu")
voice="am_adam"
texts=["Hello! I'm Pip.","Let's practice English."]
track=np.zeros(N*SPF,dtype=np.int16);mask=np.zeros(N*SPF,dtype=bool)
rows=[]
for i,text in enumerate(texts):
    start=i*72+6;limit=60*SPF
    for speed in (1.,1.05,1.1,1.15):
        a=np.concatenate([np.asarray(x,dtype=np.float32) for _,_,x in pipeline(text,voice=voice,speed=speed)])
        assert a.ndim==1 and np.isfinite(a).all() and len(a)>SR//2
        if len(a)<=limit:break
    assert len(a)<=limit,(i,"speech exceeds slot; no truncation",len(a))
    assert .01<float(np.max(np.abs(a)))<=1.0001
    pcm=np.rint(np.clip(a,-1,1)*32767).astype(np.int16)
    begin=start*SPF;end=begin+len(pcm)
    track[begin:end]=pcm;mask[begin:end]=True
    p=out/f"line{i+1:02d}.wav";wav(p,pcm)
    rows.append({"role":"Pip","voice":voice,"text":text,"speed":speed,
                 "start":start+1,"end":math.ceil(end/SPF),"sample_start":begin,"sample_end":end,
                 "audio":p.name,"audio_sha256":sha(p),"samples":len(pcm)})
assert not np.any(track[~mask])
wav(out/"dialogue.wav",track)
with wave.open(str(out/"dialogue.wav"),"rb") as w:
    assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,SR,N*SPF)
    assert w.readframes(N*SPF)==track.astype("<i2").tobytes()
for row in rows:
    with wave.open(str(out/row["audio"]),"rb") as w:
        assert w.readframes(w.getnframes())==track[row["sample_start"]:row["sample_end"]].astype("<i2").tobytes()
rms=np.sqrt(np.mean((track.reshape(N,SPF).astype(np.float64)/32768)**2,axis=1))
assert np.isfinite(rms).all()
thresholds=[max(.006,.12*float(rms[x["start"]-1:x["end"]].max())) for x in rows]
cues=[]
for f in range(1,N+1):
    idx=next((i for i,x in enumerate(rows) if x["start"]<=f<=x["end"]),None)
    state="open" if idx is not None and rms[f-1]>=thresholds[idx] else "neutral"
    if f>rows[-1]["end"] and f<141:state="smile"
    cues.append({"frame":f,"rms":float(rms[f-1]),"line":idx,"state":state})
for i,row in enumerate(rows):
    selected=[x for x in cues if x["line"]==i]
    count=sum(x["state"]=="open" for x in selected)
    assert 4<=count<len(selected),(i,count,len(selected))
    row["rms_threshold"]=thresholds[i];row["open_frames"]=count
assert set(x["state"] for x in cues)=={"neutral","open","smile"}
assert all(x["line"] is not None for x in cues if x["state"]=="open")
timeline={"story_id":"robot_pip_006","fps":FPS,"sample_rate":SR,"frames":N,
          "lines":rows,"cues":cues,"method":"PCM frame RMS threshold; not phoneme alignment"}
(out/"timeline.json").write_text(json.dumps(timeline,indent=2))
(out/"dialogue.srt").write_text("\n".join(f'{i+1}\n{stamp(x["start"]-1)} --> {stamp(x["end"])}\nPip: {x["text"]}\n' for i,x in enumerate(rows)),encoding="utf-8")
report={"diagnostic_pass":True,"voice":voice,"frames":N,"audio_samples":len(track),
        "audio_sha256":sha(out/"dialogue.wav"),"timeline_sha256":sha(out/"timeline.json"),
        "lines":rows,"speech_seconds":sum(x["samples"] for x in rows)/SR,
        "phoneme_sync_verified":False,"listening_verified":False}
(out/"audio-report.json").write_text(json.dumps(report,indent=2))
print("ROBOT_AUDIO_RESULT",json.dumps(report),flush=True)
