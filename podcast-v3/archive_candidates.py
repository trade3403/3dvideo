"""Archive exact V3 reference candidates and propose face ROIs for review."""
import argparse, hashlib, json, math, shutil
from pathlib import Path
import cv2
from PIL import Image, ImageChops, ImageDraw, ImageOps

EXPECTED={
    "Alex":("d4c4845aded6cea53e927fbc16d28ebbe0e35564113899da9233517ac34a9ba4","205c2a1eeab9ca8c22c3371e01f266478b62b0bcb01d079735e70c45cd5fd771",49901402459,17049771157),
    "Emma":("9d13765cd5cd3f3d7aabb89f68b5aff5bc096107b6004531f8ff67ca45d7ca7f","69f3ef91a2cadf57eea5af66c76f7439400a844eeca9a2cec55eb966ee81eab9",49922469517,17057338263),
    "wide":("4143f032025d33b662c4a4c57e4fcd4d1a3a483a2ec581fd2356cb3ecf87fdda","0a2225238d3e3ef6b8b4d5aaf2567db0cc093929843821e4cab4371a2fdfb607",49884829814,17043983056)
}
MODEL_SHA="8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def square(box,w,h):
    x,y,bw,bh=map(float,box[:4])
    side=max(128,math.ceil(max(bw,bh)*1.75))
    if side>min(w,h):raise ValueError("Face crop cannot fit scene")
    left=max(0,min(w-side,round(x+bw/2-side/2)))
    top=max(0,min(h-side,round(y+bh*.43-side/2)))
    return [left,top,left+side,top+side]
def overlap(a,b):
    return max(a[0],b[0])<min(a[2],b[2]) and max(a[1],b[1])<min(a[3],b[3])
def main():
    p=argparse.ArgumentParser()
    for name in ("inputs","model","license","out"):p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    assert sha(a.model)==MODEL_SHA
    a.out.mkdir(parents=True,exist_ok=False)
    (a.out/"raw").mkdir()
    (a.out/"reports").mkdir()
    (a.out/"face-proposals").mkdir()
    shutil.copyfile(a.license,a.out/"YuNet-LICENSE")
    detector=cv2.FaceDetectorYN.create(str(a.model),"",(960,540),score_threshold=0.85,nms_threshold=0.3,top_k=100)
    records={};manifest=dict(scene_id="studio-tech-v3",cameras={})
    sheet=Image.new("RGB",(1280,3*390),(24,29,36))
    draw=ImageDraw.Draw(sheet)
    for i,(cam,(expected,raw_expected,run,artifact)) in enumerate(EXPECTED.items()):
        src=a.inputs/cam
        f=src/(cam+".png");raw=src/(cam+"-raw.png")
        assert sha(f)==expected and sha(raw)==raw_expected
        r=json.loads((src/"report.json").read_text())
        if cam=="Emma":
            gate=json.loads((src/"face-gate.json").read_text())
            assert gate["geometry_ready"] is True and gate["candidate_sha256"]==expected and gate["detector_sha256"]==MODEL_SHA
        assert r["camera"]==cam and r["candidate_sha256"]==expected and r["raw_sha256"]==raw_expected
        assert r["base_revision"]=="462165984030d82259a11f4367a4eed129e94a7b"
        assert r["adapter_revision"]=="018e402774aeeddd60609b4ecdb7e298259dc729"
        assert r["upscaled_v2"] is False and r["cropped_only"] is True
        assert r["visual_acceptance"] is False and r["rights_review"] is False
        assert all(max(v.values())<=77 for v in r["prompt_token_counts"].values())
        with Image.open(f) as im:scene=im.convert("RGB")
        with Image.open(raw) as im:original=im.convert("RGB")
        assert scene.size==(1920,1080) and original.size==(1920,1088)
        assert ImageChops.difference(scene,original.crop((0,4,1920,1084))).getbbox() is None
        shutil.copyfile(f,a.out/f.name)
        shutil.copyfile(raw,a.out/"raw"/raw.name)
        shutil.copyfile(src/"report.json",a.out/"reports"/(cam+".json"))
        image=cv2.imread(str(f))
        assert image is not None
        detector.setInputSize((960,540))
        _,faces=detector.detect(cv2.resize(image,(960,540),interpolation=cv2.INTER_AREA))
        faces=[] if faces is None else sorted(faces.tolist(),key=lambda b:b[0])
        detections=[]
        for face in faces:
            bbox=[float(v)*2 for v in face[:4]]
            detections.append(dict(bbox=[round(v,2) for v in bbox],confidence=round(float(face[-1]),5),roi=square(bbox,1920,1080)))
        hosts=["Alex","Emma"] if cam=="wide" else [cam]
        usable=len(detections)==len(hosts)
        if usable and cam=="wide":usable=not overlap(detections[0]["roi"],detections[1]["roi"])
        proposed={h:d["roi"] for h,d in zip(hosts,detections)} if usable else {}
        # Position is only a proposal; detection cannot establish identity.
        overlay=scene.copy();od=ImageDraw.Draw(overlay)
        for j,d in enumerate(detections):
            box=d["roi"];od.rectangle(box,outline=(60,240,180),width=6)
            crop=scene.crop(box)
            crop.save(a.out/"face-proposals"/f"{cam}-{j+1}.png")
        x=20;y=i*390+26
        sheet.paste(ImageOps.contain(scene,(610,344)),(x,y))
        sheet.paste(ImageOps.contain(overlay,(610,344)),(650,y))
        draw.text((20,i*390+5),f"{cam} / ORIGINAL",fill="white")
        draw.text((650,i*390+5),f"{cam} / ROI PROPOSALS ({len(detections)} detections)",fill="white")
        records[cam]=dict(run_id=run,artifact_id=artifact,sha256=expected,raw_sha256=raw_expected,
            native_crop_verified=True,face_count=len(detections),expected_faces=len(hosts),
            proposed_regions=proposed,detections=detections,geometry_ready=usable,identity_verified=False)
        manifest["cameras"][cam]=dict(file=f.name,sha256=expected,internal_fixture=False,upscaled_v2=False,
            source_evidence=f"GitHub run {run}, artifact {artifact}; reports/{cam}.json",
            native_origin_evidence=f"Raw hash {raw_expected}; exact 1920x1088 to 1920x1080 crop verified",
            rights_evidence="",reviewer="",review={k:False for k in ("native_origin","identity","half_body","studio_continuity","rights")},faces=proposed)
    sheet.save(a.out/"review-sheet.jpg",quality=92)
    (a.out/"native-manifest.review-required.json").write_text(json.dumps(manifest,indent=2))
    report=dict(cameras=records,all_geometry_ready=all(r["geometry_ready"] for r in records.values()),
        detector="OpenCV YuNet 2023mar",detector_sha256=MODEL_SHA,identity_review=False,
        studio_continuity_review=False,rights_review=False,visual_acceptance=False,final_video=False)
    (a.out/"archive-report.json").write_text(json.dumps(report,indent=2))
    print("V3_ARCHIVED_CANDIDATES",json.dumps(report),flush=True)
    if not report["all_geometry_ready"]:raise SystemExit("Candidate geometry not ready")
if __name__=="__main__":main()
