#!/usr/bin/env python3
"""Build a temporally sampled SOMA arm-motion sequence and Blender mesh-cache preview."""
import json, math, torch
from pathlib import Path
from soma import SOMALayer
out=Path("soma-continuous-motion");out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
identity=torch.zeros((1,layer.num_shape_components))
names=list(layer._public_joint_names)
pose_index=names.index("LeftArm")-1
angles=[-0.25 + 0.5*i/20 for i in range(21)]
frames=[]
for i,angle in enumerate(angles):
    pose=torch.zeros((1,77,3))
    pose[0,pose_index,2]=angle
    result=layer(pose,identity)
    frames.append({"frame":i+1,"angle":angle,
      "vertices":result.vertices[0].detach().cpu().tolist(),
      "transforms":result.transforms[0].detach().cpu().tolist()})
data={"fps":30,"pose_joint":"LeftArm","pose_index":pose_index,
 "vertices_count":len(frames[0]["vertices"]),
 "faces":layer.faces.detach().cpu().tolist(),
 "weights":layer.skinning_weights.detach().cpu().tolist(),
 "target_to_public":layer.target_to_public_joint_indices.detach().cpu().tolist(),
 "frames":frames}
(out/"continuous-motion-data.json").write_text(json.dumps(data,separators=(",",":"))+"\n")
print({"frames":len(frames),"fps":30,"vertices":data["vertices_count"],
 "duration_seconds":len(frames)/30,"angle_range":[angles[0],angles[-1]]})
