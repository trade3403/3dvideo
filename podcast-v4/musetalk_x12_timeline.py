"""X12 long dual-speaker timeline using X11 disk-backed replacement."""
import tempfile
from pathlib import Path
from musetalk_x1_contract import plan
from musetalk_x11_video import replace_clip
from musetalk_x5_assembly import assemble

def integrate(videos,turns,clips,masks,audio,subtitles,total,output):
    jobs=plan(turns,total)
    if len(jobs)!=len(clips) or len(jobs)!=len(masks):raise ValueError("missing clip or mask")
    if Path(output).exists():raise ValueError("existing output")
    with tempfile.TemporaryDirectory() as tmp:
        replacements=[]
        for i,(j,c,m) in enumerate(zip(jobs,clips,masks)):
            dest=Path(tmp)/f"{i}.mp4"
            replace_clip(videos[j["speaker"]],c,m,j["start_frame"],j["end_frame"],dest)
            replacements.append(dest)
        assemble(videos,turns,replacements,audio,subtitles,total,output)
