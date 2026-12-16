"""Frame-accurate native scene assembly. Motion patches must already be generated.
No claim of neural inference, source authenticity or visual acceptance is made here.
"""
import argparse
import json
import math
import subprocess
from pathlib import Path
from PIL import Image
from intake import validate, file_in, sha
from render import render_frame
from shots import build

def camera_source(camera):
    if camera in ("Alex", "Emma"):
        return camera
    if camera in ("wide_Alex", "wide_Emma"):
        return "wide"
    if camera in ("listen_Alex", "listen_Emma"):
        return camera.split("_")[1]
    raise ValueError("Unknown camera")

def frame_plan(plan):
    if plan["fps"] != 25:
        raise ValueError("Expected 25 FPS")
    cursor=0
    for shot in plan["shots"]:
        a,b=shot["start_frame"],shot["end_frame"]
        if a!=cursor or type(a) is not int or type(b) is not int or b<=a:
            raise ValueError("Missing or overlapping frames")
        cam=shot["camera"]
        active=shot["active_speaker"]
        if active not in ("Alex","Emma") or (cam in ("Alex","Emma") and cam!=active):
            raise ValueError("Incorrect active speaker")
        if cam.startswith("wide_") and cam!="wide_"+active:
            raise ValueError("Wide camera speaker mismatch")
        if cam.startswith("listen_") and cam=="listen_"+active:
            raise ValueError("Reaction camera must show listener")
        camera_source(cam)
        for index in range(a,b):
            yield index,shot
        cursor=b
    if cursor!=plan["frames"]:
        raise ValueError("Frame count mismatch")

def read_rgb(path):
    with Image.open(path) as im:
        return im.convert("RGB")

def load_alpha(path):
    with Image.open(path) as im:
        if im.mode!="L":
            raise ValueError("Expected grayscale alpha")
        return im.copy()

def iter_frames(plan, verified, motion, root):
    if motion.get("fps")!=25 or motion.get("frames")!=plan["frames"]:
        raise ValueError("Motion timeline mismatch")
    if motion.get("internal_fixture") is not False:
        raise ValueError("Reject fixture motion in real render")
    if motion.get("scene_hashes")!={k:v["sha256"] for k,v in verified.items()}:
        raise ValueError("Motion patches not bound to exact source references")
    scenes={k:read_rgb(Path(v["file"])) for k,v in verified.items()}
    if len({im.size for im in scenes.values()})!=1:
        raise ValueError("Camera resolutions must match; no implicit resize")
    masks={}
    for index,shot in frame_plan(plan):
        camera=shot["camera"]
        source=camera_source(camera)
        faces={h:tuple(b) for h,b in verified[source]["faces"].items()}
        patches={}
        for host in faces:
            role="speaking" if host==shot["active_speaker"] else "listening"
            key=f"{camera}/{host}/{role}"
            stream=motion["streams"].get(key)
            if stream is None:
                raise ValueError("Missing stream "+key)
            if stream.get("source_sha256")!=verified[source]["sha256"]:
                raise ValueError("Stream source hash mismatch")
            if stream.get("role")!=role:
                raise ValueError("Incorrect motion role")
            if key not in masks:
                p=file_in(root,stream["alpha"])
                if sha(p)!=stream["alpha_sha256"]:
                    raise ValueError("Alpha hash mismatch")
                masks[key]=load_alpha(p)
            p=file_in(root,f'{stream["directory"]}/{index:06d}.png')
            expected=stream["frame_hashes"].get(str(index))
            if not expected or sha(p)!=expected:
                raise ValueError(f"Missing or corrupt motion patch at {index}: {key}")
            patches[host]=dict(role=role,image=read_rgb(p),alpha=masks[key])
        yield render_frame(scenes[source],faces,patches,shot["active_speaker"])

def probe(path):
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)]))

def encode(frames, count, size, output):
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    w,h=size
    temp=output.with_name(output.stem+".partial.mp4")
    if temp.exists():
        raise FileExistsError(temp)
    cmd=["ffmpeg","-nostdin","-v","error","-n","-f","rawvideo","-pixel_format","rgb24",
         "-video_size",f"{w}x{h}","-framerate","25","-i","pipe:0","-an",
         "-c:v","libx264","-preset","fast","-crf","19","-threads","4","-pix_fmt","yuv420p",
         "-movflags","+faststart",str(temp)]
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    n=0
    try:
        for frame in frames:
            if frame.mode!="RGB" or frame.size!=size or n>=count:
                raise ValueError("Unexpected frame size, mode or count")
            p.stdin.write(frame.tobytes())
            n+=1
        p.stdin.close()
        if p.wait()!=0 or n!=count:
            raise ValueError("Incomplete encode")
        info=probe(temp)
        v=next(s for s in info["streams"] if s["codec_type"]=="video")
        if (v["width"],v["height"],v["avg_frame_rate"],int(v["nb_frames"]))!=(w,h,"25/1",count):
            raise ValueError("Encoded stream mismatch")
        subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(temp),"-f","null","-"],check=True)
        temp.rename(output)
    except BaseException:
        if p.poll() is None:
            p.kill()
        p.wait()
        if p.stdin and not p.stdin.closed:
            try:p.stdin.close()
            except BrokenPipeError:pass
        if temp.exists():temp.unlink()
        raise

def mux(picture,audio,ass,output,count):
    output=Path(output)
    if output.exists():raise FileExistsError(output)
    info=probe(audio)
    a=next(s for s in info["streams"] if s["codec_type"]=="audio")
    if abs(float(a["duration"])-count/25)>1/48000:
        raise ValueError("Audio is not frame-aligned")
    # Copy ASS to a controlled relative filename so path punctuation cannot alter filters.
    tmp=output.with_name(output.stem+".partial.mp4")
    if tmp.exists():raise FileExistsError(tmp)
    import tempfile, shutil
    try:
        with tempfile.TemporaryDirectory() as directory:
            shutil.copyfile(ass,Path(directory)/"captions.ass")
            subprocess.run(["ffmpeg","-nostdin","-v","error","-n","-i",str(Path(picture).resolve()),
                "-i",str(Path(audio).resolve()),"-vf","ass=captions.ass","-map","0:v:0","-map","1:a:0",
                "-c:v","libx264","-preset","fast","-crf","19","-pix_fmt","yuv420p","-threads","4",
                "-c:a","aac","-ar","48000","-b:a","160k","-movflags","+faststart",str(tmp.resolve())],
                cwd=directory,check=True)
        info=probe(tmp)
        v=next(s for s in info["streams"] if s["codec_type"]=="video")
        if int(v["nb_frames"])!=count or v["avg_frame_rate"]!="25/1" or abs(float(info["format"]["duration"])-count/25)>0.04:
            raise ValueError("Mux changed the video timeline")
        subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(tmp),"-f","null","-"],check=True)
        tmp.rename(output)
    finally:
        if tmp.exists():tmp.unlink()

def main():
    p=argparse.ArgumentParser()
    for key in ("manifest","motion","timeline","audio","ass","out"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    verified=validate(json.loads(a.manifest.read_text()),a.manifest.resolve().parent)
    motion=json.loads(a.motion.read_text())
    timeline=json.loads(a.timeline.read_text())
    plan=build(timeline,set(motion["available_cameras"]))
    a.out.mkdir(parents=True,exist_ok=False)
    picture=a.out/"picture.mp4"
    size=tuple(verified["Alex"]["size"])
    encode(iter_frames(plan,verified,motion,a.motion.resolve().parent),plan["frames"],size,picture)
    final=a.out/"podcast-v3-candidate.mp4"
    mux(picture,a.audio,a.ass,final,plan["frames"])
    (a.out/"report.json").write_text(json.dumps(dict(frames=plan["frames"],fps=25,
        duration_s=plan["frames"]/25,shots=plan["shots"],source_hashes=motion["scene_hashes"],
        pixel_protection_before_encoding=True,neural_inference_performed=False,
        visual_acceptance=False,final_video=False,sha256=sha(final)),indent=2))
if __name__=="__main__":main()
