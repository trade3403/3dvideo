"""New chapter-2 audio candidate and acoustic-phone timing; never a rig approval."""
import argparse, hashlib, json, math, re, shutil, wave
from pathlib import Path

SR=24000
EXPECTED={"timeline.json":"a6ffb26eb7a54776f8d4bf9f497f95e119b7793671301fe06736506adcd8c17f",
          "dialogue.wav":"f699be55e9eddc897a815007e9a87ca9a07cfe2d3c1c83b4797932ba491b7aa0",
          "dialogue.srt":"db850e76e6236a8a7810986b43a8dd065761de465aedbbfcf444a61bcc107f7e",
          "report.json":"dcf40721b59b81184e8f6e3d110027e0e68fb5d26a4b1f9f2b1e7b0795c8b064"}
SCHEDULE_SHA="9af56c37fd0c5c5860f0045660d8dc610b5f81f6cc0a400f6830cb6e5018c15d"
ORIGINAL_AUDIO="59b03802866726abfb5412bfec52d727e6b0a94c3a79bff36bc008829dbc9d25"
FLAGS=dict(original_full_audio_restored=False,original_full_timeline_restored=False,
           scene_retargeted=False,rendered_video=False,phoneme_sync_verified=False,
           listening_verified=False,ready_for_render=False,visual_acceptance=False,
           motion_naturalness_approved=False,new_asset_accepted=False,continuous_collision_verified=False)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
def dump(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")
def pcm(p):
    with wave.open(str(p),"rb") as w:
        assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,SR,"NONE")
        return w.readframes(w.getnframes())
def words(s):
    return re.findall(r"[a-z]+(?:'[a-z]+)?",s.lower().replace("’","'"))
# ARPA -> semantic viseme controls, NOT calibrated MPFB shape-key values.
# Stress is retained in the interval label. Unsupported phones fail closed.
MAP={}
for label,phones,targets in (
    ("closed","M B P",(0.,1.,0.,0.,0.)),
    ("labiodental","F V",(.08,0.,0.,0.,1.)),
    ("round","W UW UH OW OY",(.25,0.,.85,0.,0.)),
    ("wide","IY IH EY Y",(.27,0.,0.,.7,0.)),
    ("open","AA AE AH AO AW AY EH ER",(.75,0.,0.,.15,0.)),
    ("tongue_teeth","TH DH",(.25,0.,0.,0.,0.)),
    ("postalveolar","SH ZH CH JH",(.22,0.,.45,0.,0.)),
    ("alveolar","T D N L S Z R",(.18,0.,0.,.12,0.)),
    ("velar","K G NG HH",(.30,0.,0.,0.,0.)),
):
    for p in phones.split():
        assert p not in MAP
        MAP[p]=(label,targets)
REST=("rest",(0.,0.,0.,0.,0.))
KEYS=("jaw_open","lip_close","lip_round","lip_spread","labiodental")
def viseme(p):
    if p.lower() in ("","sil","sp","<eps>"):return REST
    base=re.sub(r"[012]$","",p.upper())
    assert base in MAP,("unsupported phone",p)
    return MAP[base]
def sample(t):
    assert math.isfinite(t)
    return round(t*SR)
def prepare(source,schedule,out,corpus):
    out.mkdir(parents=True,exist_ok=True)
    for name,h in EXPECTED.items():assert sha(source/name)==h,(name,"candidate provenance")
    assert sha(schedule)==SCHEDULE_SHA
    t=read(source/"timeline.json");old=read(schedule);r=read(source/"report.json")
    assert t["story_id"]==old["story_id"]==r["story_id"]=="small_steps_trio_060_part2"
    assert t["frames"]==old["frames"]==720 and t["fps"]==24 and t["sample_rate"]==SR
    assert r["audio_sha256"]==EXPECTED["dialogue.wav"]!=ORIGINAL_AUDIO and r["timeline_sha256"]==EXPECTED["timeline.json"]
    assert len(t["lines"])==len(old["lines"])==6 and len(t["cues"])==len(old["cues"])==720
    data=pcm(source/"dialogue.wav");assert len(data)==1440000
    cursor=0
    for i,(l,o) in enumerate(zip(t["lines"],old["lines"])):
        assert all(l[k]==o[k] for k in ("role","text","start","end","slot_start","slot_end"))
        a,b=l["sample_start"],l["sample_end"]
        assert l["audio"]==f"line{i:02d}.wav" and sha(source/l["audio"])==l["audio_sha256"]
        assert cursor<=a<b<=720000 and a==(l["start"]-1)*1000 and b-a==l["samples"]
        assert (b+999)//1000==l["end"] and not any(data[2*cursor:2*a])
        assert pcm(source/l["audio"])==data[2*a:2*b]
        dest=corpus/l["role"];dest.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source/l["audio"],dest/f"line{i:02d}.wav")
        (dest/f"line{i:02d}.lab").write_text(l["text"]+"\n",encoding="utf-8")
        cursor=b
    assert not any(data[2*cursor:])
    assert all((a["frame"],a["speaker"],a["camera"])==(b["frame"],b["speaker"],b["camera"]) for a,b in zip(t["cues"],old["cues"]))
    assert sum(x["robot_state"]=="open" for x in old["cues"])==66
    assert sum(x["robot_state"]=="open" for x in t["cues"])==65
    assert not any(x["robot_state"]=="open" and x["speaker"]!="Pip" for x in t["cues"])
    for name in EXPECTED:shutil.copyfile(source/name,out/name)
    for l in t["lines"]:shutil.copyfile(source/l["audio"],out/l["audio"])
    shutil.copyfile(schedule,out/"motion-schedule.json")
    dump(out/"alignment-report.json",dict(FLAGS,diagnostic_pass=False,source_verified=True,
         candidate_type="new_full_audio_not_original",source_audio_sha256=EXPECTED["dialogue.wav"],
         source_timeline_sha256=EXPECTED["timeline.json"],source_schedule_sha256=SCHEDULE_SHA,
         original_audio_sha256=ORIGINAL_AUDIO,original_robot_open_frames=66,candidate_robot_open_frames=65))
def finish(out,aligned,models):
    from praatio import textgrid
    report=read(out/"alignment-report.json");assert report["source_verified"]
    t=read(out/"timeline.json")
    assert all(sha(out/name)==h for name,h in EXPECTED.items())
    assert sha(out/"motion-schedule.json")==SCHEDULE_SHA
    report["model_provenance"]={
      "aligner":"Montreal Forced Aligner 3.3.9","acoustic":"english_us_arpa v3.0.0",
      "dictionary":"english_us_arpa v3.0.0","license":"CC BY 4.0 (acoustic and dictionary)",
      "acoustic_sha256":sha(models/"english_us_arpa.zip"),
      "dictionary_sha256":sha(models/"english_us_arpa.dict"),
      "acoustic_url":"https://github.com/MontrealCorpusTools/mfa-models/releases/tag/acoustic-english_us_arpa-v3.0.0",
      "dictionary_url":"https://github.com/MontrealCorpusTools/mfa-models/releases/tag/dictionary-english_us_arpa-v3.0.0",
      "attribution":"Michael McAuliffe and Morgan Sonderegger; Kyle Gorman, Jonathan Howell and Michael Wagner"}
    events=[];word_events=[];line_reports=[];closure=[]
    tgdir=out/"textgrids";tgdir.mkdir(exist_ok=True)
    for i,l in enumerate(t["lines"]):
        p=aligned/l["role"]/f"line{i:02d}.TextGrid"
        assert p.is_file(),str(p)
        tg=textgrid.openTextgrid(str(p),includeEmptyIntervals=True)
        def tier(kind):
            names=[n for n in tg.tierNames if n.lower().split(" - ")[-1]==kind]
            assert len(names)==1,(p,kind,tg.tierNames)
            return tg.getTier(names[0]).entries
        n=l["samples"];offset=l["sample_start"]
        assert abs(sample(tg.maxTimestamp)-n)<=240,(p,"grid length")
        actual_words=[];phones=[];line_words=[]
        def interval(a,b,tag):
            a,b=sample(a),sample(b)
            assert -240<=a<b<=n+240,(p,tag,a,b,n)
            a,b=max(0,a),min(n,b)
            assert a<b
            return a+offset,b+offset
        for e in tier("words"):
            if not e.label.strip():continue
            assert e.label not in ("<unk>","<eps>","<oov>","spn"),(p,e.label)
            a,b=interval(e.start,e.end,e.label)
            actual_words.extend(words(e.label))
            line_words.append(dict(line=i,role=l["role"],word=e.label,start_sample=a,end_sample=b))
        assert actual_words==words(l["text"]),(p,actual_words,words(l["text"]))
        previous=offset
        for e in tier("phones"):
            if not e.label.strip():continue
            a,b=interval(e.start,e.end,e.label)
            assert a>=previous,(p,"overlapping phones",a,previous)
            previous=b
            label,target=viseme(e.label)
            if label=="rest":continue
            assert b-a>=120,(p,"phone too short",e.label,b-a)
            row=dict(line=i,role=l["role"],phone=e.label,viseme=label,start_sample=a,end_sample=b,
                     start_seconds=a/SR,end_seconds=b/SR,targets=dict(zip(KEYS,target)))
            phones.append(row)
            if label=="closed":
                closure.append(dict(line=i,role=l["role"],phone=e.label,start_sample=a,end_sample=b,
                                    peak_sample=(a+b)//2,lip_close=1.,jaw_open=0.))
        assert len(phones)>=len(actual_words) and len(line_words)>0
        for word in line_words:
            assert any(min(word["end_sample"],x["end_sample"])-max(word["start_sample"],x["start_sample"])>0 for x in phones),(p,word)
        for phone in phones:
            assert any(min(word["end_sample"],phone["end_sample"])-max(word["start_sample"],phone["start_sample"])>0 for word in line_words),(p,phone)
        word_events.extend(line_words);events.extend(phones)
        shutil.copyfile(p,tgdir/p.name)
        line_reports.append(dict(line=i,role=l["role"],word_count=len(line_words),phone_count=len(phones),
             line_pcm_sha256=l["audio_sha256"],textgrid_sha256=sha(p),
             phone_start_sample=phones[0]["start_sample"],phone_end_sample=phones[-1]["end_sample"]))
    assert len(events)>60 and len(closure)>0
    assert all(a["end_sample"]<=b["start_sample"] for a,b in zip(events,events[1:]))
    assert all(a["start_sample"]<a["peak_sample"]<a["end_sample"] for a in closure)
    assert {x["role"] for x in events}=={"Alex","Emma","Pip"}
    assert {x["role"] for x in closure}>={"Alex","Emma"}
    dump(out/"phoneme-events.json",dict(sample_rate=SR,phone_events=events,word_events=word_events,bilabial_closures=closure))
    # 60 Hz target previews are sample-indexed, not smoothed rig keys.
    # Keep the precise closure anchors even when shorter than a video frame.
    frames=[];cursor=0
    for j in range(1800):
        q=400*j+200
        while cursor<len(events) and events[cursor]["end_sample"]<=q:cursor+=1
        e=events[cursor] if cursor<len(events) and events[cursor]["start_sample"]<=q<events[cursor]["end_sample"] else None
        target={r:dict(zip(KEYS,REST[1])) for r in ("Alex","Emma","Pip")}
        if e:target[e["role"]]=e["targets"]
        frames.append(dict(index=j,sample=q,seconds=q/SR,role=e["role"] if e else None,
                           phone=e["phone"] if e else None,targets=target))
        assert all(0<=v<=1 for values in target.values() for v in values.values())
    assert len(frames)==1800 and all(sum(any(v>0 for v in row.values()) for row in f["targets"].values())<=1 for f in frames)
    dump(out/"viseme-targets-60hz.json",dict(fps=60,sample_rate=SR,frames=frames,precise_closure_events=closure,
         note="Semantic targets only; rig calibration, coarticulation, anatomical clearance and visual sync pending."))
    report.update(diagnostic_pass=True,forced_alignment_generated=True,transcript_coverage_verified=True,
                  duration_seconds=30,audio_samples=720000,line_count=6,phone_count=len(events),
                  word_count=len(word_events),closure_count=len(closure),target_frames=len(frames),
                  lines=line_reports,phoneme_events_sha256=sha(out/"phoneme-events.json"),
                  viseme_targets_sha256=sha(out/"viseme-targets-60hz.json"),
                  limitations="New candidate audio, not original recovery; model-derived phone boundaries require listening and visual verification. No Blender binding or geometry/production approval.")
    dump(out/"alignment-report.json",report)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("prepare","finish","self-test"))
    p.add_argument("--source",type=Path,default=Path("candidate"))
    p.add_argument("--schedule",type=Path,default=Path("body/output/motion-schedule.json"))
    p.add_argument("--out",type=Path,default=Path("output"))
    p.add_argument("--corpus",type=Path,default=Path("corpus"))
    p.add_argument("--aligned",type=Path,default=Path("aligned"))
    p.add_argument("--models",type=Path,default=Path("models"))
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.source,a.schedule,a.out,a.corpus)
    elif a.mode=="finish":finish(a.out,a.aligned,a.models)
    else:
        assert viseme("M")[1][1]==1 and viseme("P")[1][0]==0
        assert viseme("AA1")[0]=="open" and viseme("sil")==REST
        assert words("What if I forget a word?")==["what","if","i","forget","a","word"]
        assert sample(1.5)==36000
        try:viseme("spn")
        except AssertionError:pass
        else:raise AssertionError("unknown phone accepted")
        print("TRIO_ALIGNMENT_SELF_TEST_OK")
if __name__=="__main__":main()
