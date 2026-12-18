#!/usr/bin/env python3
"""Export exact SOMA matrices and vertices for direct Blender-space skinning verification."""
import json,torch
from pathlib import Path
from soma import SOMALayer
out=Path("soma-direct-skinning");out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
identity=torch.zeros((1,layer.num_shape_components))
names=list(layer._public_joint_names)
pose_index=names.index("LeftArm")-1
frames=[]
for angle in (-0.25,0.0,0.25):
 pose=torch.zeros((1,77,3));pose[0,pose_index,2]=angle
 result=layer(pose,identity)
 frames.append({"angle":angle,"vertices":result.vertices[0].detach().cpu().tolist(),
                "transforms":result.transforms[0].detach().cpu().tolist()})
data={"vertices":layer(torch.zeros((1,77,3)),identity).vertices[0].detach().cpu().tolist(),
"faces":layer.faces.detach().cpu().tolist(),
"weights":layer.skinning_weights.detach().cpu().tolist(),
"target_to_public":layer.target_to_public_joint_indices.detach().cpu().tolist(),
"public_names":names,"pose_index":pose_index,"frames":frames}
(out/"direct-skinning-data.json").write_text(json.dumps(data,separators=(",",":"))+"\n")
print({"vertices":len(data["vertices"]),"bones":len(data["weights"][0]),"frames":len(frames)})
