"""Exactly 8 seconds at 25 FPS; 4 seconds per speaker."""
import math
SEGMENTS=(("wide","Alex",0,25),("Alex","Alex",25,75),("Emma","Emma",100,100))
TOTAL_FRAMES=200
TURN_FRAMES=100
def fixed_turn(pcm):
    if not pcm or len(pcm)%2 or len(pcm)>((TURN_FRAMES-3)*1920):
        raise ValueError("Full speech must fit four seconds with at least three pause frames")
    return pcm+b"\0"*(TURN_FRAMES*1920-len(pcm))
def blink_envelope(frame,peak):
    d=abs(frame-peak)/4
    return .5*(1+math.cos(math.pi*d)) if d<1 else 0.
def validate_plan():
    cursor=0
    for cam,host,offset,n in SEGMENTS:
        assert offset==cursor and n>0
        assert host==("Alex" if offset<100 else "Emma")
        assert offset+n<=(100 if host=="Alex" else 200)
        cursor+=n
    assert cursor==TOTAL_FRAMES
validate_plan()
