"""Phase-separated shoulder respiration proxy plus dialogue response."""
import math
def shoulder_response(lines,role,f):
    seconds=(f-1)/24
    period=3.7 if role=="Alex" else 4.3
    phase=.0 if role=="Alex" else .31
    breath=.5-.5*math.cos(2*math.pi*(seconds/period+phase))
    response=0.
    for line in lines:
        a,b=float(line["start"]),float(line["end"])
        if a<=f<=b:
            u=(f-a)/(b-a)
            response=math.sin(math.pi*u)**2*(.35 if line["role"]==role else .20)
            break
    return .65*breath+response
if __name__=="__main__":
    lines=[{"role":"Alex","start":1,"end":101}]
    assert all(0<=shoulder_response(lines,r,1+i*.5)<=1 for r in ("Alex","Emma") for i in range(1439))
    assert shoulder_response(lines,"Alex",1)!=shoulder_response(lines,"Emma",1)
    assert abs(shoulder_response(lines,"Alex",30)-shoulder_response(lines,"Alex",30.5))<.1
