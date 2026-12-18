#!/usr/bin/env python3
"""Export aligned SOMA public-joint transform matrices and reference meshes."""
import json,torch
from pathlib import Path
from soma import SOMALayer
out=Path("soma-matrix-retarget");out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
ident=torch.zeros((1,layer.num_shape_components)); names=list(layer._public_joint_names)
pose_idx=names.index("LeftArm")-1
frames=[]
for angle in (-0.25,0.0,0.25):
 p=torch.zeros((1,77,3));p[0,pose_idx,2]=angle
 r=layer(p,ident)
 frames.append({"angle":angle,"vertices":r.vertices[0].detach().cpu().tolist(),
  "public_transforms":r.transforms[0].detach().cpu().tolist()})
data={"public_names":names,"pose_index":pose_idx,
"target_names":list(layer.target_joint_names),
"target_to_public":layer.target_to_public_joint_indices.detach().cpu().tolist(),
"target_parents":layer.joint_parent_ids.detach().cpu().tolist(),
"bind_world":layer.bind_pose_world.detach().cpu().tolist(),
"bind_local":layer.bind_pose_local.detach().cpu().tolist(),\n"faces":layer.faces.detach().cpu().tolist(),"weights":layer.skinning_weights.detach().cpu().tolist(),
"frames":frames}
(out/"matrix-retarget-data.json").write_text(json.dumps(data,separators=(",",":"))+"\n")
print({"public_joints":len(names),"target_joints":len(data["target_names"]),
"pose_index":pose_idx,"frames":len(frames),"vertices":len(data["frames"][0]["vertices"])})
