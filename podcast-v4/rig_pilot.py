"""Locked-camera photo-rig feasibility, NOT a photorealistic cloth simulation.
Only existing visible hand pixels can move. Unseen anatomy is never synthesized.
"""
import argparse,hashlib,json,math,subprocess,time
from pathlib import Path
import cv2
import numpy as np
import mediapipe as mp
from PIL import Image
from scipy.interpolate import RBFInterpolator
from body_motion_candidate import sha,EXPECTED

N=50;FPS=25
CHAINS=((1,2,3,4),(5,6,7,8),(9,10,11,12),(13,14,15,16),(17,18,19,20))

def rotate(points,pivot,angle):
    a=math.radians(angle);m=np.array([[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]])
    return (points-pivot)@m.T+pivot

def drive(elbow,wrist,hand,t):
    # Smooth rest-to-rest. Small motion in the plane of the original photo.
    env=math.sin(math.pi*t)**2
    bend=3.5*env;wrist_angle=-3.*env
    w=rotate(wrist[None],elbow,bend)[0]
    h=rotate(hand,elbow,bend)
    h=rotate(h,w,wrist_angle)
    for j,chain in enumerate(CHAINS):
        base=chain[0]
        # Different finger joint commands, no rigid palm replacement.
        for k in (1,2):
            pivot=chain[k]
            ids=list(chain[k+1:])
            h[ids]=rotate(h[ids],h[pivot],(1.5+j*.9)*env)
        h[list(chain[1:])]=rotate(h[list(chain[1:])],h[base],(-1.0+0.6*j)*env)
    return w,h,dict(elbow_bend_deg=bend,wrist_rotation_deg=wrist_angle,finger_envelope=env)

def detect_pose(arr,pose):
    q=pose.process(arr)
    if not q.pose_landmarks or q.segmentation_mask is None:return None,None
    p=np.array([(v.x*arr.shape[1],v.y*arr.shape[0],v.visibility) for v in q.pose_landmarks.landmark])
    return p,q.segmentation_mask

def detect_hands(arr,hands,regions):
    h,w=arr.shape[:2];found=[]
    for label,(x,y,r,b) in regions:
        crop=arr[y:b,x:r]
        if crop.size==0:continue
        scale=min(2.,960/max(crop.shape[:2]))
        cw,ch=max(1,round(crop.shape[1]*scale)),max(1,round(crop.shape[0]*scale))
        q=hands.process(cv2.resize(crop,(cw,ch),interpolation=cv2.INTER_CUBIC if scale>1 else cv2.INTER_AREA))
        for item in q.multi_hand_landmarks or []:
            pts=np.array([(x+v.x*(r-x),y+v.y*(b-y)) for v in item.landmark])
            if pts.shape==(21,2) and np.isfinite(pts).all() and np.all(pts[:,0]>=0) and np.all(pts[:,0]<w) and np.all(pts[:,1]>=0) and np.all(pts[:,1]<h):
                found.append((label,pts))
    return found

def choose(arr,p,hands):
    h,w=arr.shape[:2]
    if p is None:return None
    shoulder=np.linalg.norm(p[11,:2]-p[12,:2])
    if shoulder<60:return None
    regions=[("full",(0,0,w,h))]
    arms=[]
    for side,sh,el,wr in (("left",11,13,15),("right",12,14,16)):
        if min(p[sh,2],p[el,2],p[wr,2])<.45:continue
        wrist=p[wr,:2];radius=int(max(90,.45*shoulder))
        x,y=np.floor(wrist-radius).astype(int);r,b=np.ceil(wrist+radius).astype(int)
        regions.append((side,(max(0,x),max(0,y),min(w,r),min(h,b))))
        arms.append((side,el,wr))
    best=None
    for label,hp in detect_hands(arr,hands,regions):
        for side,el,wr in arms:
            d=np.linalg.norm(hp[0]-p[wr,:2]);spread=np.linalg.norm(hp[0]-hp[9])
            if d>.35*shoulder or spread<14:continue
            if best is None or d<best[0]:best=(d,side,p[el,:2],p[wr,:2],hp,label,shoulder)
    return best

def render(source,seg,elbow,wrist,hand,out):
    h,w=source.shape[:2]
    allp=np.vstack([elbow,wrist,hand]);pad=56
    x,y=np.floor(allp.min(axis=0)-pad).astype(int);r,b=np.ceil(allp.max(axis=0)+pad).astype(int)
    x=max(0,x);y=max(0,y);r=min(w,r);b=min(h,b)
    if r-x<100 or b-y<80:raise ValueError("Degenerate forearm ROI")
    origin=np.array([x,y]);elbow=elbow-origin;wrist=wrist-origin;hand=hand-origin
    rh,rw=b-y,r-x
    # Anchor every border point and elbow; move wrist and each visible finger joint independently.
    boundary=[]
    for u in np.linspace(0,rw-1,9):boundary.extend([(u,0),(u,rh-1)])
    for v in np.linspace(0,rh-1,9)[1:-1]:boundary.extend([(0,v),(rw-1,v)])
    boundary=np.array(boundary)
    # Merge near-duplicate wrist controls by using detected hand root for the wrist.
    hand[0]=wrist
    pts=np.vstack([boundary,elbow,hand])
    for i in range(len(pts)):
        if i and np.min(np.linalg.norm(pts[:i]-pts[i],axis=1))<.5:
            raise ValueError("Overlapping skeleton controls")
    yy,xx=np.mgrid[:rh,:rw].astype(np.float32)
    query=np.stack([xx.ravel(),yy.ravel()],axis=-1)
    # Protect the original silhouette and non-person pixels exactly. This deliberately
    # limits gestures to the existing silhouette; no inpainting of occluded surfaces.
    fg=(seg[y:b,x:r]>.7).astype(np.uint8)
    dist=cv2.distanceTransform(fg,cv2.DIST_L2,3)
    alpha=np.minimum(dist/9,1.).astype(np.float32)
    edge=np.minimum(np.minimum(xx,rw-1-xx),np.minimum(yy,rh-1-yy))
    alpha*=np.clip(edge/12,0,1)
    active=alpha>0
    if int(active.sum())<1000:raise ValueError("Insufficient foreground coverage")
    crop=source[y:b,x:r]
    out.mkdir(parents=True,exist_ok=False)
    frame_dir=out/"frames";frame_dir.mkdir()
    sequence=[];prev=None;changed=[];displacements=[]
    # Coarse inverse map then bilinear upscale for bounded compute.
    gx=np.linspace(0,rw-1,max(2,math.ceil(rw/5)));gy=np.linspace(0,rh-1,max(2,math.ceil(rh/5)))
    mx,my=np.meshgrid(gx,gy);grid=np.column_stack([mx.ravel(),my.ravel()])
    for i in range(N):
        t=i/(N-1);target_w,target_hand,command=drive(elbow,wrist,hand,t)
        target_hand[0]=target_w
        dst=np.vstack([boundary,elbow,target_hand])
        mapping=RBFInterpolator(dst,pts-dst,kernel="thin_plate_spline",smoothing=.35)
        flow=mapping(grid).reshape(len(gy),len(gx),2).astype(np.float32)
        dx=cv2.resize(flow[:,:,0],(rw,rh),interpolation=cv2.INTER_LINEAR)
        dy=cv2.resize(flow[:,:,1],(rw,rh),interpolation=cv2.INTER_LINEAR)
        maxdisp=float(np.max(np.hypot(dx,dy)))
        if maxdisp>40:raise ValueError("Excessive warp; reject instead of distorting sleeve")
        warped=cv2.remap(crop,xx+dx,yy+dy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
        dstframe=source.copy()
        dstframe[y:b,x:r]=np.rint(crop.astype(np.float32)*(1-alpha[:,:,None])+warped.astype(np.float32)*alpha[:,:,None]).astype(np.uint8)
        assert np.array_equal(dstframe[y:b,x:r][~active],crop[~active])
        assert np.array_equal(dstframe[:y],source[:y]) and np.array_equal(dstframe[b:],source[b:])
        assert np.array_equal(dstframe[y:b,:x],source[y:b,:x]) and np.array_equal(dstframe[y:b,r:],source[y:b,r:])
        if prev is not None:changed.append(float(np.mean(np.abs(dstframe[y:b,x:r].astype(np.float32)-prev))))
        prev=dstframe[y:b,x:r].astype(np.float32)
        displacements.append(maxdisp)
        path=frame_dir/f"{i:03}.png";Image.fromarray(dstframe).save(path)
        sequence.append(dict(frame=i,sha256=sha(path),target_wrist=(target_w+origin).tolist(),target_hand=(target_hand+origin).tolist(),**command))
    assert max(displacements)>1 and max(changed)>.01
    assert np.array_equal(np.asarray(Image.open(frame_dir/"000.png")),source)
    assert np.array_equal(np.asarray(Image.open(frame_dir/f"{N-1:03}.png")),source)
    clip=out/"rig-motion-candidate.mp4"
    subprocess.run(["ffmpeg","-nostdin","-v","error","-framerate","25","-i",str(frame_dir/"%03d.png"),"-an","-c:v","libx264","-crf","18","-pix_fmt","yuv420p","-movflags","+faststart",str(clip)],check=True)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(clip),"-f","null","-"],check=True)
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(clip)]))["streams"][0]
    assert (info["width"],info["height"],int(info["nb_frames"]),info["avg_frame_rate"])==(w,h,N,"25/1")
    (out/"skeleton-track.json").write_text(json.dumps(sequence,indent=2))
    return dict(roi=[int(v) for v in (x,y,r,b)],frames=N,fps=25,duration_s=2,clip_sha256=sha(clip),
        max_warp_px=max(displacements),max_local_frame_delta=max(changed),background_pixels_exact_before_encode=True,
        source_rest_endpoints_exact=True,independent_finger_joint_commands=True,actual_2d_pixel_warp=True,
        three_d_cloth_simulation=False,neural_body_motion=False,unseen_anatomy_generated=False)

def main():
    p=argparse.ArgumentParser()
    for key in ("archive","out"):p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args();root=a.archive.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    manifest=json.loads((root/"native-manifest.review-required.json").read_text())
    reports=[]
    with mp.solutions.pose.Pose(static_image_mode=True,model_complexity=1,enable_segmentation=True,min_detection_confidence=.5) as pose,mp.solutions.hands.Hands(static_image_mode=True,max_num_hands=2,min_detection_confidence=.5) as hands:
        for host in ("Alex","Emma"):
            e=manifest["cameras"][host];path=root/e["file"]
            assert sha(path)==EXPECTED[host]==e["sha256"]
            with Image.open(path) as im:arr=np.asarray(im.convert("RGB")).copy()
            assert arr.shape==(1080,1920,3)
            pts,seg=detect_pose(arr,pose)
            selected=choose(arr,pts,hands)
            report=dict(host=host,source_sha256=e["sha256"],source_pose_detected=pts is not None,matched_visible_hand=selected is not None,
                asset_approved=False,identity_review=False,sleeve_motion_review=False,finger_anatomy_review=False,
                studio_continuity_review=False,rights_review=False,visual_acceptance=False,lan_deployed=False)
            if selected is None:
                report["rejection"]="No reliable visible hand matched to shoulder/elbow/wrist. Need an unobstructed reference."
            else:
                d,side,elbow,wrist,hand,label,shoulder=selected
                report.update(side=side,hand_detection_region=label,hand_root_distance_px=float(d),shoulder_span_px=float(shoulder))
                try:
                    # Match root precisely to actual hand; pose wrist is only the association gate.
                    result=render(arr,seg,elbow,hand[0],hand.copy(),out/host)
                    report.update(result)
                    # Independently redetect visible hand at three actual output frames.
                    checks=[]
                    for i in (0,N//2,N-1):
                        with Image.open(out/host/"frames"/f"{i:03}.png") as im:frame=np.asarray(im.convert("RGB")).copy()
                        pp,_=detect_pose(frame,pose);hh=choose(frame,pp,hands)
                        checks.append(dict(frame=i,matched_hand=hh is not None))
                    report["redetection"]=checks
                    report["diagnostic_pass"]=all(v["matched_hand"] for v in checks)
                except (ValueError,AssertionError) as ex:report["rejection"]=str(ex) or type(ex).__name__
            reports.append(report)
            print("V4_RIG_PILOT",json.dumps(report),flush=True)
    (out/"report.json").write_text(json.dumps(dict(reports=reports,approved_assets=0,final_video=False),indent=2))
    # A diagnostic run can finish with no usable sources; do not auto-promote.
if __name__=="__main__":main()
