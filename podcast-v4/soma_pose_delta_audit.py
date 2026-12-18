#!/usr/bin/env python3
"""Derive SOMA pose delta matrices and audit coordinate scale/basis for Blender retargeting."""
import json,torch
from pathlib import Path
from soma import SOMALayer
out=Path("soma-pose-delta-audit");out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
ident=torch.zeros((1,layer.num_shape_components))
public=list(layer._public_joint_names); pose_idx=public.index("LeftArm")-1
base=torch.zeros((1,77,3))
samples=[]
for angle in (-0.25,0.0,0.25):
 p=base.clone();p[0,pose_idx,2]=angle
 result=layer(p,ident)
 mats=result.transforms[0].detach().cpu().double()
 samples.append({"angle":angle,"transforms":mats.tolist()})
bind=layer.bind_pose_world.detach().cpu().double()
parents=layer.joint_parent_ids.detach().cpu().tolist()
mapping=layer.target_to_public_joint_indices.detach().cpu().tolist()
names=list(layer.target_joint_names)
neutral=torch.tensor(samples[1]["transforms"],dtype=torch.float64)
# Find best uniform scale for public transform translations to match target bind-world translations.
idx=torch.tensor(mapping,dtype=torch.long)
pub_pos=neutral[idx,:3,3]
bind_pos=bind[:,:3,3]
den=float((pub_pos**2).sum())
scale=float((pub_pos*bind_pos).sum()/den) if den else 0.0
scale_err=float(torch.sqrt(torch.mean((pub_pos*scale-bind_pos)**2)))
# Report rotational basis mismatch separately; no assumption that public transform matrices equal bind matrices.
rot_errors=[]
for i,j in enumerate(mapping):
 A=neutral[j,:3,:3];B=bind[i,:3,:3]
 rot_errors.append(float(torch.linalg.norm(A-B)))
report={"public_joint_count":len(public),"target_joint_count":len(names),"pose_tensor_index":pose_idx,
"target_to_public_mapping_valid":len(mapping)==len(names),
"neutral_translation_best_uniform_scale":scale,
"neutral_translation_rms_after_scale":scale_err,
"rotation_matrix_frobenius_error":{"median":float(torch.tensor(rot_errors).median()),"max":max(rot_errors)},
"note":"These are diagnostics only. Do not apply the scale/basis to Blender until independent vertex-space validation confirms it.",
"samples":[{"angle":s["angle"],"transforms":s["transforms"]} for s in samples],
"target_names":names,"parents":parents,"target_to_public":mapping,
"bind_world":bind.tolist()}
(out/"pose-delta-audit.json").write_text(json.dumps(report,separators=(",",":"))+"\n")
print(json.dumps({k:v for k,v in report.items() if k not in ("samples","target_names","parents","target_to_public","bind_world")},indent=2))
