#!/usr/bin/env python3
"""Numerically test candidate SOMA transform conventions with weighted skinning."""
import json, math
from pathlib import Path
import numpy as np
from soma import SOMALayer
import torch
out=Path("soma-skinning-convention-audit");out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
identity=torch.zeros((1,layer.num_shape_components))
names=list(layer._public_joint_names)
pose_index=names.index("LeftArm")-1
poses=[]
for angle in (-0.25,0.0,0.25):
 p=torch.zeros((1,77,3));p[0,pose_index,2]=angle
 r=layer(p,identity)
 poses.append((angle,r.vertices[0].detach().cpu().numpy(),r.transforms[0].detach().cpu().numpy()))
base=layer(torch.zeros((1,77,3)),identity).vertices[0].detach().cpu().numpy()
W=layer.skinning_weights.detach().cpu().numpy()
mapping=layer.target_to_public_joint_indices.detach().cpu().numpy().astype(int)
assert W.shape==(len(base),110) and len(mapping)==110
T0=poses[1][2][mapping]
Vh=np.concatenate([base,np.ones((len(base),1))],axis=1)
candidates={}
for label,fn in [
 ("current_times_inverse_neutral",lambda C,N:C@np.linalg.inv(N)),
 ("inverse_neutral_times_current",lambda C,N:np.linalg.inv(N)@C),
 ("neutral_times_inverse_current",lambda C,N:N@np.linalg.inv(C)),
 ("inverse_current_times_neutral",lambda C,N:np.linalg.inv(C)@N),
]:
 frame_scores=[]
 for angle,ref,_ in poses:
  if angle==0:continue
  C=poses[0 if angle<0 else 2][2][mapping] if angle else T0
  S=fn(C,T0)
  # Row-vector candidate versus column-vector candidate; evaluate both matrix conventions.
  for transpose in (False,True):
   M=S.transpose(0,2,1) if transpose else S
   posed=np.einsum("vj,jk->vk",Vh,M.transpose(0,2,1))[:,:,:3] if False else None
   transformed=np.einsum("vjk,vk->vj",M[None,:,:,:] if False else M, Vh[:,None,:])
   blend=np.einsum("vj,vjk->vk",W,transformed)[:,:3]
   err=np.linalg.norm(blend-ref,axis=1)
   frame_scores.append({"angle":angle,"transpose":transpose,"rms":float(np.sqrt(np.mean(err**2))),
      "max":float(err.max()),"median":float(np.median(err))})
 candidates[label]=frame_scores
report={"vertices":len(base),"weights_shape":list(W.shape),"target_joints":len(mapping),
 "public_joints":len(names),"pose_index":pose_index,"candidate_scores":candidates,
 "decision":"Only use a convention if both non-neutral frames closely match SOMA reference vertices; otherwise inspect coordinate spaces and deformation model.",
 "visual_acceptance":False,"production_approved":False}
(out/"skinning-convention-report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps({"candidate_scores":candidates},indent=2))
