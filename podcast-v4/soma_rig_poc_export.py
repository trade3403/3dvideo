#!/usr/bin/env python3
"""Export SOMA body rig data as Blender-stdlib-readable JSON and OBJ."""
import json, torch
from pathlib import Path
from soma import SOMALayer
out=Path("soma-rig-poc"); out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
result=layer(torch.zeros((1,77,3)),torch.zeros((1,layer.num_shape_components)))
def arr(x): return x.detach().cpu().tolist()
vertices=arr(result.vertices[0]); faces=arr(layer.faces); weights=arr(layer.skinning_weights)
parents=arr(layer.joint_parent_ids); bind=arr(layer.bind_pose_world); names=list(layer.target_joint_names)
with (out/"body-neutral.obj").open("w") as f:
 f.write("# SOMA-X native mesh\n")
 for x,y,z in vertices:f.write(f"v {x:.9g} {y:.9g} {z:.9g}\n")
 for tri in faces:f.write("f "+" ".join(str(int(i)+1) for i in tri)+"\n")
data={"vertices":vertices,"faces":faces,"weights":weights,"parents":parents,"bind_world":bind,"names":names}
(out/"body-rig-data.json").write_text(json.dumps(data,separators=(",",":"))+"\n")
report={"vertices":len(vertices),"faces":len(faces),"bones":len(names),"weights_shape":[len(weights),len(weights[0])],
 "parents":len(parents),"bind_matrices":len(bind),"weight_min":min(min(r) for r in weights),
 "weight_max":max(max(r) for r in weights),"weight_row_sum_min":min(sum(r) for r in weights),
 "weight_row_sum_max":max(sum(r) for r in weights)}
(out/"export-report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
