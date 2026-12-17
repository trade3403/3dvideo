"""Bounded, sample-exact pilot timing, independent of ML dependencies."""
def pad_turn(pcm, pause_frames=3, max_frames=100):
    if not pcm or len(pcm)%2:raise ValueError("Expected nonempty 24kHz PCM16")
    samples=len(pcm)//2
    count=(samples+959)//960+pause_frames
    if not 1<=count<=max_frames:raise ValueError(f"Pilot utterance exceeds bounded frame count: {count}")
    return pcm+b"\0"*(count*960*2-len(pcm)),count

def source_index(index,count,source_count=25):
    if not 0<=index<count or source_count<1:raise ValueError("Invalid frame index")
    return 0 if count==1 else (index*(source_count-1)+(count-1)//2)//(count-1)
