#!/usr/bin/env python3
"""Export reference SOMA meshes for controlled LeftArm rotation calibration."""
import json,torch
from pathlib import Path
from soma import SOMALayer
out=Path("soma-blender-motion-compare");out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
ident=torch.zeros((1,layer.num_shape_components))
public=list(layer._public_joint_names)
pose_index=public.index("LeftArm")-1
assert pose_index==12
frames=[]
for angle in (-0.25,0.0,0.25):
 p=torch.zeros((1,77,3));p[0,pose_index,2]=angle
 result=layer(p,ident)
 frames.append({"angle":angle,"vertices":result.vertices[0].detach().cpu().tolist()})
data={"vertices":layer(torch.zeros((1,77,3)),ident).vertices[0].detach().cpu().tolist(),
"faces":layer.faces.detach().cpu().tolist(),"weights":layer.skinning_weights.detach().cpu().tolist(),
"parents":layer.joint_parent_ids.detach().cpu().tolist(),"bind_world":layer.bind_pose_world.detach().cpu().tolist(),
"names":list(layer.target_joint_names),"pose_joint":"LeftArm","pose_tensor_index":pose_index,
"rotation_axis":"z","frames":frames}
(out/"motion-reference.json").write_text(json.dumps(data,separators=(",",":"))+"\n")
print({"pose_joint":"LeftArm","pose_tensor_index":pose_index,"frames":len(frames),"vertices":len(data["vertices"])})
