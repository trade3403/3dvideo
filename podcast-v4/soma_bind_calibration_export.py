#!/usr/bin/env python3
"""Export exact SOMA bind matrices and neutral mesh for Blender calibration."""
import json,torch
from pathlib import Path
from soma import SOMALayer
out=Path("soma-bind-calibration");out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
res=layer(torch.zeros((1,77,3)),torch.zeros((1,layer.num_shape_components)))
def a(x):return x.detach().cpu().tolist()
data={"vertices":a(res.vertices[0]),"faces":a(layer.faces),"weights":a(layer.skinning_weights),
"parents":a(layer.joint_parent_ids),"bind_world":a(layer.bind_pose_world),
"bind_local":a(layer.bind_pose_local),"tpose_world":a(layer.t_pose_world),
"names":list(layer.target_joint_names)}
(out/"bind-calibration-data.json").write_text(json.dumps(data,separators=(",",":"))+"\n")
print(json.dumps({"vertices":len(data["vertices"]),"faces":len(data["faces"]),
"bones":len(data["names"]),"weights":[len(data["weights"]),len(data["weights"][0])],
"bind_world":[len(data["bind_world"]),4,4],"root":data["names"][0]},indent=2))
