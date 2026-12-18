#!/usr/bin/env python3
"""Export SOMA neutral and controlled single-joint pose samples for Blender comparison."""
import json,torch
from pathlib import Path
from soma import SOMALayer
out=Path("soma-pose-calibration");out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
ident=torch.zeros((1,layer.num_shape_components))
pose0=torch.zeros((1,77,3))
neutral=layer(pose0,ident)
# Export all public pose parameter names and mappings; choose candidate upper-arm entries from authoritative names.
names=list(layer._public_joint_names)
mapping=getattr(layer,"public_transform_joint_indices",None)
if torch.is_tensor(mapping):mapping=mapping.detach().cpu().tolist()
elif hasattr(mapping,"tolist"):mapping=mapping.tolist()
report={"public_joint_names":names,"public_transform_joint_indices":mapping,
        "target_joint_names":list(layer.target_joint_names),
        "target_to_public_joint_indices":layer.target_to_public_joint_indices.detach().cpu().tolist(),
        "pose_parameter_shape":[1,77,3]}
(out/"pose-index-report.json").write_text(json.dumps(report,indent=2)+"\n")
def arr(x):return x.detach().cpu().tolist()
data={"neutral_vertices":arr(neutral.vertices[0]),"faces":arr(layer.faces),
      "bind_world":arr(layer.bind_pose_world),"parents":arr(layer.joint_parent_ids),
      "weights":arr(layer.skinning_weights),"target_names":list(layer.target_joint_names)}
# Export named upper-arm pose parameter candidates only; later select exact target index after report review.
candidates=[(i,n) for i,n in enumerate(names) if any(k in n.lower() for k in ("upperarm","upper_arm","shoulder","arm"))]
data["pose_candidates"]=candidates
(out/"pose-calibration-data.json").write_text(json.dumps(data,separators=(",",":"))+"\n")
print(json.dumps({"public_joint_count":len(names),"candidate_pose_joints":candidates[:30],
 "target_bones":len(data["target_names"])},indent=2))
