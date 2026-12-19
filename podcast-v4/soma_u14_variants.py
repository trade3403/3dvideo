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
# Controlled finger splay and arm-angle sweep on U10 poses.
import numpy as np
source=json.loads(Path("u10-motion-export/full-transforms.json").read_text())
assert len(source["frames"])==61
out=Path("u14-variants");out.mkdir(exist_ok=True)
variants={"original":(0,0.,1.),"arm":(0,0.,.9),"combined_x":(0,-.12,.9),"combined_z":(2,.12,.9)}
diagnostics={}
for variant,(axis,angle,scale) in variants.items():
    samples=[]
    wrists=[]
    deviations=[]
    for f in source["frames"]:
        pose=torch.zeros((1,77,3))
        for name,angles in f["pose"].items():
            a=list(angles)
            if name in ("LeftArm","RightArm"): a[2]*=scale
            for side,sign in (("Left",1),("Right",-1)):
                for finger,direction in (("Middle",-1),("Ring",1)):
                    if name==side+"Hand"+finger+"1": a[axis]+=sign*direction*angle
            pose[0,public.index(name)-1]=torch.tensor(a)
        captured.clear();rebound.clear()
        with torch.no_grad(): result=layer(pose,identity)
        v=result.vertices[0].cpu()
        assert torch.isfinite(v).all()
        if variant=="original": assert float((v-torch.tensor(f["vertices"])).norm(dim=-1).max())<=1e-4
        joints=result.transforms[0,:,:3,3].detach().cpu()
        w=torch.stack([joints[idx(s+"Hand")] for s in ("Left","Right")])
        ref=torch.tensor([f["wrist_positions"][s] for s in ("Left","Right")])
        wrists.append(w)
        deviations.append(float((w-ref).norm(dim=-1).max()))
        samples.append(v)
    np.save(out/(variant+".npy"),torch.stack(samples).numpy())
    w=torch.stack(wrists)
    diagnostics[variant]=dict(max_wrist_shift=max(deviations),wrist_path_length=(w[1:]-w[:-1]).norm(dim=-1).sum(0).tolist())
np.save(out/"faces.npy",layer.faces.cpu().numpy())

(out/"motion.json").write_text(json.dumps(diagnostics,indent=2))
print(json.dumps(diagnostics))
