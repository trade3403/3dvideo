"""Frame-accurate camera planning; audio and subtitle timeline is never modified."""
import argparse,json
from pathlib import Path
def build(timeline,available):
    cues=timeline["cues"]
    if timeline["fps"]!=25 or timeline["frames"]!=1500 or len(cues)!=8:
        raise ValueError("Expected verified 60-second dialogue")
    shots=[]; cursor=0
    for i,c in enumerate(cues):
        host=c["speaker"];a=c["start_frame"];b=c["end_frame"]
        if host!=("Alex" if i%2==0 else "Emma") or a!=cursor or b<=a or c["index"]!=i:
            raise ValueError("Invalid dialogue boundary")
        if host not in available:
            raise ValueError("Missing speaker camera")
        other="Emma" if host=="Alex" else "Alex"
        def add(lo,hi,cam):
            if hi>lo:
                shots.append(dict(start_frame=lo,end_frame=hi,camera=cam,active_speaker=host,cue=i))
        # Wide shows both hosts including the actual active speaker; reaction is optional.
        wide=f"wide_{host}"
        reaction=f"listen_{other}"
        n=b-a
        lead= min(45,n//3) if wide in available and i in (0,4) else 0
        tail= min(30,n//4) if reaction in available and i in (2,5) else 0
        add(a,a+lead,wide)
        add(a+lead,b-tail,host)
        add(b-tail,b,reaction)
        cursor=b
    if cursor!=1500:raise ValueError("Timeline does not span 1500 frames")
    return dict(fps=25,frames=cursor,shots=shots,audio_timeline_unchanged=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--timeline",type=Path,required=True);p.add_argument("--available",nargs="+",required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();a.out.write_text(json.dumps(build(json.loads(a.timeline.read_text()),set(a.available)),indent=2))
