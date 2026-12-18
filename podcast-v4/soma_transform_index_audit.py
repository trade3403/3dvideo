#!/usr/bin/env python3
"""Correctly align 78 public transform matrices with 77 non-root joint positions."""
import json,torch
from pathlib import Path
from soma import SOMALayer
out=Path("soma-transform-index-audit");out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
ident=torch.zeros((1,layer.num_shape_components)); names=list(layer._public_joint_names)
pose_idx=names.index("LeftArm")-1
frames=[]
for angle in (-0.25,0.0,0.25):
 p=torch.zeros((1,77,3));p[0,pose_idx,2]=angle
 r=layer(p,ident)
 T=r.transforms[0].detach().cpu().double()
 J=r.joints[0].detach().cpu().double()
 # Root is public transform index 0; joint positions exclude Root.
 assert len(T)==78 and len(J)==77
 candidates=[]
 for offset in (0,1):
  X=T[offset:offset+len(J),:3,3]
  if len(X)!=len(J):continue
  err=torch.linalg.vector_norm(X-J,dim=1)
  candidates.append({"transform_offset":offset,"rms":float(torch.sqrt(torch.mean(err**2))),
   "median":float(err.median()),"max":float(err.max())})
 frames.append({"angle":angle,"candidates":candidates})
report={"public_joint_count":len(names),"transform_count":78,"joint_position_count":77,
"pose_tensor_index":pose_idx,"root_transform_name":names[0],
"frames":frames,"decision":"Use the empirically verified transform/joint index offset; do not infer the skinning matrix convention from translation agreement alone."}
(out/"transform-index-report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
