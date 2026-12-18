#!/usr/bin/env python3
"""Export SOMA reference mesh, skinning, and aligned public transform matrices."""
import json, torch
from pathlib import Path
from soma import SOMALayer
out=Path("soma-matrix-retarget")
out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
identity=torch.zeros((1,layer.num_shape_components))
public_names=list(layer._public_joint_names)
pose_index=public_names.index("LeftArm")-1
frames=[]
for angle in (-0.25,0.0,0.25):
    pose=torch.zeros((1,77,3))
    pose[0,pose_index,2]=angle
    result=layer(pose,identity)
    frames.append({
        "angle":angle,
        "vertices":result.vertices[0].detach().cpu().tolist(),
        "public_transforms":result.transforms[0].detach().cpu().tolist(),
    })
data={
    "public_names":public_names,
    "pose_index":pose_index,
    "target_names":list(layer.target_joint_names),
    "target_to_public":layer.target_to_public_joint_indices.detach().cpu().tolist(),
    "target_parents":layer.joint_parent_ids.detach().cpu().tolist(),
    "bind_world":layer.bind_pose_world.detach().cpu().tolist(),
    "bind_local":layer.bind_pose_local.detach().cpu().tolist(),
    "faces":layer.faces.detach().cpu().tolist(),
    "weights":layer.skinning_weights.detach().cpu().tolist(),
    "frames":frames,
}
(out/"matrix-retarget-data.json").write_text(json.dumps(data,separators=(",",":"))+"\\n")
print(json.dumps({
    "public_joints":len(public_names),
    "target_joints":len(data["target_names"]),
    "pose_index":pose_index,
    "frames":len(frames),
    "vertices":len(frames[0]["vertices"]),
    "faces":len(data["faces"]),
    "weights_shape":[len(data["weights"]),len(data["weights"][0])],
},indent=2))
