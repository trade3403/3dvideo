"""Smooth, deterministic head responses in dialogue frame units."""
from trio_dialogue_motion import pulse

def head_response(lines,role,f):
    nod=turn=0.
    for line in lines:
        lo,hi=float(line["start"]),float(line["end"])
        span=hi-lo
        assert span>0
        if line["role"]==role:
            nod+=.65*pulse(f,lo+.08*span,lo+.58*span)
        else:
            offset=.32 if role=="Alex" else .47
            nod+=pulse(f,lo+offset*span,lo+min(offset+.38,.98)*span)
            side=1 if role=="Alex" or line["role"]=="Pip" else -1
            turn+=side*pulse(f,lo+.04*span,hi)
    return max(0.,min(1.,nod)),max(-1.,min(1.,turn))

if __name__=="__main__":
    lines=[{"role":"Alex","start":1,"end":101},{"role":"Emma","start":121,"end":221},{"role":"Pip","start":241,"end":341}]
    for role in ("Alex","Emma"):
        vals=[head_response(lines,role,i/2) for i in range(2,721)]
        assert all(0<=n<=1 and -1<=y<=1 for n,y in vals)
        assert max(n for n,y in vals)>.9 and max(abs(y) for n,y in vals)>.9
        assert max(max(abs(x-y) for x,y in zip(a,b)) for a,b in zip(vals,vals[1:]))<.1
    assert head_response(lines,"Emma",50)[1]<0 and head_response(lines,"Emma",290)[1]>0
