"""Deterministic dialogue-driven smooth motion envelopes, in source-frame units."""
import math

def pulse(f,lo,hi):
    if not lo<f<hi:return 0.
    return math.sin(math.pi*(f-lo)/(hi-lo))**2

def envelope(lines,role,f):
    # Two asymmetrical emphasis beats per speaking line; smaller delayed
    # listener response on a partner's line. All pulses begin/end at rest.
    val=0.
    for i,line in enumerate(lines):
        lo,hi=float(line["start"]),float(line["end"])
        assert hi>lo
        span=hi-lo
        if line["role"]==role:
            val+=.70*pulse(f,lo,lo+.68*span)+.30*pulse(f,lo+.48*span,hi)
        elif role in ("Alex","Emma"):
            offset=.42 if role=="Alex" else .57
            val+=.20*pulse(f,lo+offset*span,lo+min(offset+.30,.98)*span)
    return min(1.,val)

if __name__=="__main__":
    lines=[{"role":"Alex","start":1,"end":101},{"role":"Emma","start":121,"end":221},{"role":"Pip","start":241,"end":341}]
    for r in ("Alex","Emma"):
        vals=[envelope(lines,r,i/2) for i in range(2,721)]
        assert min(vals)==0 and .5<max(vals)<=1 and max(abs(x-y) for x,y in zip(vals,vals[1:]))<.05
        assert envelope(lines,r,1)==envelope(lines,r,101)==0
    assert envelope(lines,"Alex",160)!=envelope(lines,"Emma",160)
