"""Reject a candidate with ambiguous face count; report geometry, not identity."""
import argparse,json,hashlib
from pathlib import Path
import cv2
from archive_candidates import MODEL_SHA,square
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--model",type=Path,required=True)
    a=p.parse_args()
    assert hashlib.sha256(a.model.read_bytes()).hexdigest()==MODEL_SHA
    image=cv2.imread(str(a.candidate))
    assert image is not None and image.shape[:2]==(1080,1920)
    results={}
    for width,height in ((960,540),(1280,720)):
        detector=cv2.FaceDetectorYN.create(str(a.model),"",(width,height),score_threshold=.85,nms_threshold=.3,top_k=100)
        _,faces=detector.detect(cv2.resize(image,(width,height),interpolation=cv2.INTER_AREA))
        detections=[]
        for face in [] if faces is None else faces.tolist():
            box=[v*1920/width for v in face[:4]]
            detections.append(dict(bbox=box,confidence=face[-1],roi=square(box,1920,1080)))
        results[f"{width}x{height}"]=detections
    passed=all(len(v)==1 for v in results.values())
    if passed:
        first,second=[v[0]["bbox"] for v in results.values()]
        # Ensure the two scales detected the same face rather than different faces.
        cx=lambda b:b[0]+b[2]/2
        cy=lambda b:b[1]+b[3]/2
        passed=abs(cx(first)-cx(second))<.25*min(first[2],second[2]) and abs(cy(first)-cy(second))<.25*min(first[3],second[3])
    report=dict(geometry_ready=passed,detections=results,identity_review=False,visual_acceptance=False,
                candidate_sha256=hashlib.sha256(a.candidate.read_bytes()).hexdigest(),detector_sha256=MODEL_SHA)
    (a.candidate.parent/"face-gate.json").write_text(json.dumps(report,indent=2))
    print("V3_SINGLE_FACE_GATE",json.dumps(report),flush=True)
    if not passed:raise SystemExit("Candidate does not meet single-face geometry requirement")
if __name__=="__main__":main()
