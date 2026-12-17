"""Reinspect existing Emma output at several scales without generating new frames."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image
import mediapipe as mp
from body_motion_candidate import sha,EXPECTED
def inspect(im,hands):
    result={}
    for label,box in (("full",(0,0,im.width,im.height)),("lower",(0,int(im.height*.42),im.width,im.height))):
        crop=im.crop(box)
        scale=max(1,960/crop.width)
        crop=crop.resize((round(crop.width*scale),round(crop.height*scale)),Image.Resampling.LANCZOS)
        r=hands.process(np.array(crop))
        result[label]=len(r.multi_hand_landmarks or [])
    return result
def main():
    p=argparse.ArgumentParser()
    for k in ("archive","candidate","out"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    r=json.loads((a.candidate/"report.json").read_text())
    assert r["host"]=="Emma" and r["generated_frames"]==14 and not r["asset_approved"]
    assert sha(a.candidate/"Emma-body-motion-candidate.mp4")==r["clip_sha256"]=="4eee30adf3f418b356b9c62c51e7ca19c007523bc2e92ea50481c539bf39106f"
    manifest=json.loads((a.archive/"native-manifest.review-required.json").read_text())
    path=a.archive/manifest["cameras"]["Emma"]["file"]
    assert sha(path)==EXPECTED["Emma"]
    with mp.solutions.hands.Hands(static_image_mode=True,max_num_hands=2,min_detection_confidence=.5) as hands:
        with Image.open(path) as im:source=inspect(im.convert("RGB"),hands)
        observations=[]
        for i,expected in enumerate(r["frame_sha256"]):
            path=a.candidate/"frames"/f"{i:03d}.png"
            assert sha(path)==expected
            with Image.open(path) as im:observations.append(inspect(im.convert("RGB"),hands))
    result=dict(source_native_hd_hand_counts=source,generated_frame_hand_counts=observations,
        any_hand_detected_frames=sum(max(x.values())>0 for x in observations),
        original_background_drift_px=r["diagnostics"]["median_background_drift_px"],
        diagnostic_only=True,finger_anatomy_review=False,sleeve_motion_review=False,asset_approved=False)
    (a.out/"report.json").write_text(json.dumps(result,indent=2))
    print("V4_EMMA_HAND_REVIEW",json.dumps(result),flush=True)
if __name__=="__main__":main()
