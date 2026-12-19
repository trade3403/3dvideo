import json, math
from pathlib import Path
import torch
from soma import SOMALayer
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
skin=layer.batched_skinning
original=skin.linear_blend_skinning
captured=[]
rebound=[]
original_rebind=skin.rebind
def capture_rebind(bind,rest,*args,**kwargs):
    rebound.append((bind.detach().clone(),rest.detach().clone()))
    return original_rebind(bind,rest,*args,**kwargs)
skin.rebind=capture_rebind
def capture(world,*args,**kwargs):
    captured.append(world.detach().clone())
    return original(world,*args,**kwargs)
skin.linear_blend_skinning=capture
names=list(layer.procedural_transforms.target_joint_names)
parents=layer.procedural_transforms.target_joint_parent_ids.cpu().tolist()
public=list(layer._public_joint_names)
indices=[names.index(n) for n in public]
weights=layer.skinning_weights.detach().cpu()
assert weights.shape[-1]==len(names)==110
identity=torch.zeros((1,layer.num_shape_components))
# Calibrate elbow flexion in model coordinates from native FK.
# Front direction inferred from feet relative to ankle joints.
def probe(p):
    with torch.no_grad():
        return layer(p,identity).transforms[0,:,:3,3].detach().cpu()
def idx(n): return public.index(n)
base=torch.zeros((1,77,3))
for side,sign in (("Left",1),("Right",-1)):
    base[0,idx(side+"Arm")-1,2]=-sign*1.15
j=probe(base)
front=(j[idx("LeftToeBase")]-j[idx("LeftFoot")])[2].sign().item()
assert abs(front)==1
calibration={}
for side in ("Left","Right"):
    candidates=[]
    for axis in range(3):
        for sign in (-1,1):
            p=base.clone();p[0,idx(side+"ForeArm")-1,axis]=sign*.85
            q=probe(p)
            shift=q[idx(side+"Hand")]-j[idx(side+"Hand")]
            candidates.append((float(shift[2])*front,axis,sign))
    gain,axis,sign=max(candidates)
    assert gain>.03,(side,candidates)
    calibration[side]=dict(axis=axis,sign=sign,forward_gain=gain,candidates=candidates)
# Search bounded upper-arm and elbow combinations for waist-height forward wrists.
targets={}
for side,sign in (("Left",1),("Right",-1)):
    cal=calibration[side]
    candidates=[]
    shoulder=j[idx(side+"Arm")]
    length=float((j[idx(side+"ForeArm")]-shoulder).norm()+(j[idx(side+"Hand")]-j[idx(side+"ForeArm")]).norm())
    assert length>0
    for a in (.9,1.15,1.35):
        for b in (-.35,0.,.35):
            for e in (.85,1.15,1.45):
                p=base.clone()
                p[0,idx(side+"Arm")-1]=torch.tensor([b,0.,-sign*a])
                p[0,idx(side+"ForeArm")-1,cal["axis"]]=cal["sign"]*e
                q=probe(p)
                wrist=(q[idx(side+"Hand")]-q[idx(side+"Arm")])/length
                forward=float(wrist[2])*front
                down=-float(wrist[1])
                lateral=abs(float(wrist[0]))
                score=(forward-.48)**2+(down-.58)**2+(lateral-.18)**2
                candidates.append(dict(score=score,arm=[b,0.,-sign*a],elbow=e,forward=forward,down=down,lateral=lateral))
    valid=[x for x in candidates if x["forward"]>.25 and .25<x["down"]<.85 and x["lateral"]<.65]
    assert valid,(side,candidates)
    targets[side]=min(valid,key=lambda x:x["score"])
assert abs(targets["Left"]["forward"]-targets["Right"]["forward"])<.2
frames=[]
for i in range(61):
    pose=torch.zeros((1,77,3))
    t=i/60
    envelope=math.sin(math.pi*t)**2
    gesture={}
    for side,sign,phase in (("Left",1,0),("Right",-1,.7)):
        wave=envelope*(.65+.35*math.sin(2*math.pi*t+phase))
        gesture[side+"Shoulder"]=[0,0,sign*.08*wave]
        target=targets[side]
        gesture[side+"Arm"]=list(target["arm"])
        gesture[side+"Arm"][1]=.06*sign*wave
        gesture[side+"ForeArm"]=[0.,0.,0.]
        cal=calibration[side]
        gesture[side+"ForeArm"][cal["axis"]]=cal["sign"]*(target["elbow"]-.12+.24*wave)
        gesture[side+"Hand"]=[.12*sign*wave,.10*wave,0]
        for finger in ("Index","Middle","Ring","Pinky"):
            for joint in (1,2,3):
                gesture[f"{side}Hand{finger}{joint}"]=[0,0,sign*.18*wave]
    gesture["Chest"]=[0,.06*envelope,0]
    gesture["Head"]=[.04*envelope,0,0]
    for name in gesture:
        if any(x in name for x in ("Index","Middle","Ring","Pinky")):
            gesture[name]=[0.,0.,0.]
        if name in ("LeftArm","RightArm"):
            gesture[name][2]*=.85
    for name,angles in gesture.items():
        pose[0,public.index(name)-1]=torch.tensor(angles)
    assert torch.isfinite(pose).all()
    captured.clear()
    rebound.clear()
    with torch.no_grad():
        result=layer(pose,identity)
    joints=result.transforms[0,:,:3,3].detach().cpu()
    wrist_positions={side:joints[idx(side+"Hand")].tolist() for side in ("Left","Right")}
    assert captured
    world=captured[-1].cpu()
    assert rebound, 'Missing effective skinning bind inputs'
    bind,rest=(x.cpu() for x in rebound[-1])
    identity_rest=layer._cached_rest_shape.detach().cpu()
    corrective_max=float(torch.linalg.vector_norm(rest-identity_rest,dim=-1).max())
    assert world.shape==(1,110,4,4)
    assert torch.allclose(world[:,indices],result.transforms.cpu(),atol=1e-5,rtol=0)
    delta=world@torch.linalg.inv(bind)
    rest=rest.reshape(-1,3)
    hom=torch.cat([rest,torch.ones_like(rest[:,:1])],dim=-1)
    expected=torch.einsum("vj,jab,vb->va",weights,delta[0],hom)[:,:3]
    error=torch.linalg.vector_norm(expected-result.vertices[0].cpu(),dim=-1)
    metrics=dict(corrective_max=corrective_max,rms=float(error.square().mean().sqrt()),p99=float(torch.quantile(error,.99)),maximum=float(error.max()))
    frames.append(dict(frame=i+1,world=world[0].tolist(),bind=bind[0].tolist(),rest=rest.tolist(),vertices=result.vertices[0].cpu().tolist(),metrics=metrics,pose=gesture,wrist_positions=wrist_positions))
out=Path("u10-motion-export");out.mkdir(exist_ok=True)
(out/"full-transforms.json").write_text(json.dumps(dict(names=names,parents=parents,weights=weights.tolist(),faces=layer.faces.cpu().tolist(),frames=frames,fps=30,calibration=calibration,targets=targets,front_sign=front,visual_acceptance=False),separators=(",",":")))
assert len(frames)==61
assert frames[0]["pose"]==frames[-1]["pose"] or all(abs(a-b)<1e-8 for n in frames[0]["pose"] for a,b in zip(frames[0]["pose"][n],frames[-1]["pose"][n]))
print(json.dumps([f["metrics"] for f in frames]))
assert all(f["metrics"]["rms"]<=.001 and f["metrics"]["p99"]<=.005 and f["metrics"]["maximum"]<=.02 for f in frames)
