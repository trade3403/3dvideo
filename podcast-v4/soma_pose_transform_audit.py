#!/usr/bin/env python3
"""Export SOMA per-joint local/global transforms for exact pose-delta mapping."""
import json,torch
from pathlib import Path
from soma import SOMALayer
out=Path("soma-pose-transform-audit");out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
ident=torch.zeros((1,layer.num_shape_components))
base=torch.zeros((1,77,3))
public=list(layer._public_joint_names)
idx=public.index("LeftArm")-1
frames=[]
for angle in (-0.25,0.0,0.25):
 p=base.clone();p[0,idx,2]=angle
 result=layer(p,ident)
 entry={"angle":angle}
 for attr in ("transforms","joint_transforms","posed_transforms","global_transforms","local_transforms","joints"):
  v=getattr(result,attr,None)
  if torch.is_tensor(v):entry[attr]=v.detach().cpu().tolist()
 frames.append(entry)
data={"joint_names":public,"pose_index":idx,
"target_names":list(layer.target_joint_names),
"target_to_public":layer.target_to_public_joint_indices.detach().cpu().tolist(),
"parents":layer.joint_parent_ids.detach().cpu().tolist(),
"bind_local":layer.bind_pose_local.detach().cpu().tolist(),
"bind_world":layer.bind_pose_world.detach().cpu().tolist(),
"tpose_local":layer.t_pose_local.detach().cpu().tolist(),
"tpose_world":layer.t_pose_world.detach().cpu().tolist(),
"frames":frames}
(out/"pose-transform-data.json").write_text(json.dumps(data,separators=(",",":"))+"\n")
print(json.dumps({"pose_index":idx,"frame_count":len(frames),
"frame_fields":[list(f.keys()) for f in frames],
"target_bones":len(data["target_names"])},indent=2))
