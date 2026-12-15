"""Dialogue target selection, with smooth listener and speaker attention."""
import math
def gaze_target(lines,role,f):
    for i,line in enumerate(lines):
        lo,hi=float(line["start"]),float(line["end"])
        if lo<=f<=hi:
            speaker=line["role"]
            if speaker!=role:target=speaker
            else:target=lines[i+1]["role"] if i+1<len(lines) else ("Emma" if role=="Alex" else "Alex")
            if target==role:target="Pip"
            u=(f-lo)/(hi-lo)
            # Smooth gaze entry and release, deliberately different role timing.
            rise=.18 if role=="Alex" else .25
            a=min(1.,u/rise,(1-u)/.16)
            weight=.5-.5*math.cos(math.pi*max(0.,a))
            return target,weight*(1. if speaker!=role else .65)
    return None,0.
if __name__=="__main__":
    lines=[{"role":"Alex","start":1,"end":101},{"role":"Emma","start":121,"end":221},{"role":"Pip","start":241,"end":341}]
    assert gaze_target(lines,"Emma",50)==("Alex",1.)
    assert gaze_target(lines,"Alex",50)==("Emma",.65)
    assert gaze_target(lines,"Alex",290)==("Pip",1.)
    assert gaze_target(lines,"Emma",110)==(None,0.)
    assert gaze_target(lines,"Alex",1)[1]==0.
