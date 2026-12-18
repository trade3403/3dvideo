#!/usr/bin/env python3
"""Export native SOMA body skinning inputs for Blender armature binding POC."""
import json, numpy as np, torch
from pathlib import Path
from soma import SOMALayer

out=Path("soma-rig-poc"); out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
pose=torch.zeros((1,77,3)); ident=torch.zeros((1,layer.num_shape_components))
result=layer(pose,ident)
def arr(x): return x.detach().cpu().numpy()
data={
 "vertices":arr(result.vertices[0]),"faces":arr(layer.faces).astype(np.int32),
 "weights":arr(layer.skinning_weights),"parents":arr(layer.joint_parent_ids).astype(np.int32),
 "bind_world":arr(layer.bind_pose_world),"bind_local":arr(layer.bind_pose_local),
 "names":np.asarray(layer.target_joint_names,dtype="U64"),
}
np.savez_compressed(out/"body-rig-data.npz",**data)
report={"vertices":len(data["vertices"]),"faces":len(data["faces"]),"joints":len(data["names"]),
 "weights_shape":list(data["weights"].shape),"parents_shape":list(data["parents"].shape),
 "bind_world_shape":list(data["bind_world"].shape),
 "weight_min":float(data["weights"].min()),"weight_max":float(data["weights"].max()),
 "weight_row_sum_min":float(data["weights"].sum(axis=1).min()),
 "weight_row_sum_max":float(data["weights"].sum(axis=1).max())}
(out/"export-report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
