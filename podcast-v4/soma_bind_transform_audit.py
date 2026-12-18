#!/usr/bin/env python3
"""Audit SOMA bind/T-pose transforms and coordinate conventions before rig calibration."""
import json, math, torch
from pathlib import Path
from soma import SOMALayer
out=Path("soma-bind-audit"); out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
def arr(x): return x.detach().cpu().tolist()
report={"stage":"V4.2.7-F-bind-transform-audit","lod":"mid","checks":{}}
for key in ("bind_pose_local","bind_pose_world","t_pose_local","t_pose_world"):
 m=getattr(layer,key)
 t=m.detach().cpu().double()
 assert t.ndim==3 and t.shape[-2:]==(4,4), (key,list(t.shape))
 finite=bool(torch.isfinite(t).all())
 det=torch.linalg.det(t[:,:3,:3])
 inv_err=torch.max(torch.abs(t@torch.linalg.inv(t)-torch.eye(4,dtype=t.dtype)))
 report["checks"][key]={"shape":list(t.shape),"finite":finite,
  "det_min":float(det.min()),"det_max":float(det.max()),
  "max_inverse_identity_error":float(inv_err)}
 assert finite and bool((det.abs()>1e-8).all()),key+" invalid transforms"
 assert float(inv_err)<1e-5,key+" inverse instability"
parents=layer.joint_parent_ids.detach().cpu().tolist()
names=list(layer.target_joint_names)
assert len(parents)==len(names)==110
assert all(int(p)<len(names) and int(p)>=-1 for p in parents)
roots=[i for i,p in enumerate(parents) if int(p)<0 or int(p)==i]
assert len(roots)==1,("expected one root encoded as negative or self-parent",roots)
# Validate parent graph is acyclic and every non-root reaches root.
for start in range(len(parents)):
 seen=set(); cur=start
 while cur>=0 and int(parents[cur])!=cur:
  assert cur not in seen,("parent cycle",start,cur)
  seen.add(cur); cur=int(parents[cur])
  assert len(seen)<=len(parents)
 assert cur==roots[0],("joint does not reach declared root",start,cur,roots)
report["hierarchy"]={"joint_count":len(names),"root_indices":roots,
 "root_name":names[roots[0]],"parent_indices_valid":True,"acyclic":True,"root_encoding":"self-parent or negative sentinel"}
# Compare bind and T-pose translations; record scale of motion without asserting arbitrary thresholds.
bw=layer.bind_pose_world.detach().cpu().double()
tw=layer.t_pose_world.detach().cpu().double()
delta=torch.linalg.vector_norm(bw[:,:3,3]-tw[:,:3,3],dim=1)
report["bind_to_tpose_translation_delta"]={"min":float(delta.min()),"median":float(delta.median()),"max":float(delta.max())}
report["decision"]="Use exact 4x4 bind matrices and their inverses for Blender calibration; do not infer bone orientation from child position alone."
(out/"bind-audit.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
