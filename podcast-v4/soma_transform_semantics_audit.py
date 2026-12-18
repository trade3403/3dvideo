#!/usr/bin/env python3
"""Classify SOMA result.transforms semantics before applying them to Blender."""
import json,torch
from pathlib import Path
from soma import SOMALayer
out=Path("soma-transform-semantics");out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
ident=torch.zeros((1,layer.num_shape_components)); public=list(layer._public_joint_names)
idx=public.index("LeftArm")-1
parents=layer.joint_parent_ids.detach().cpu().tolist()
mapping=layer.target_to_public_joint_indices.detach().cpu().tolist()
names=list(layer.target_joint_names)
frames=[]
for angle in (-0.25,0.0,0.25):
 p=torch.zeros((1,77,3));p[0,idx,2]=angle
 r=layer(p,ident)
 mats=r.transforms[0].detach().cpu().double()
 joints=r.joints[0].detach().cpu().double()
 # matrix translation vs joints; test both direct and inverse interpretation.
 trans=mats[:,:3,3]
 errs=[]
 for label,x in (("matrix_translation",trans),("inverse_translation",(-mats[:,:3,:3].transpose(1,2)@trans.unsqueeze(-1)).squeeze(-1))):
  n=min(len(x),len(joints))
  errs.append({"candidate":label,"count":n,"rms":float(torch.sqrt(torch.mean((x[:n]-joints[:n])**2)))})
 frames.append({"angle":angle,"transform_count":len(mats),"joint_count":len(joints),
  "matrix_translation_range":[float(trans.min()),float(trans.max())],
  "joint_range":[float(joints.min()),float(joints.max())],"translation_joint_errors":errs,
  "transform_matrices":mats.tolist(),"joint_positions":joints.tolist()})
report={"public_names":public,"target_names":names,"parents":parents,"target_to_public":mapping,
 "pose_tensor_index":idx,"frames":frames,
 "classification":"No transform convention is accepted until translation/joint and parent-child consistency metrics identify the correct interpretation."}
(out/"transform-semantics.json").write_text(json.dumps(report,separators=(",",":"))+"\n")
print(json.dumps({"pose_index":idx,"frames":[{"angle":f["angle"],"transform_count":f["transform_count"],"joint_count":f["joint_count"],"errors":f["translation_joint_errors"]} for f in frames]},indent=2))
