#!/usr/bin/env python3
"""Generate controlled SOMA upper-arm pose outputs and inspect forward result fields."""
import json,torch
from pathlib import Path
from soma import SOMALayer
out=Path("soma-pose-motion");out.mkdir(exist_ok=True)
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
ident=torch.zeros((1,layer.num_shape_components))
def inspect(obj):
 r={}
 for n in dir(obj):
  if n.startswith("_"):continue
  try:
   v=getattr(obj,n)
   if callable(v):continue
   if torch.is_tensor(v):r[n]={"shape":list(v.shape),"dtype":str(v.dtype),"finite":bool(torch.isfinite(v).all()) if v.is_floating_point() else True}
  except Exception:pass
 return r
base=torch.zeros((1,77,3))
neutral=layer(base,ident)
# Public joint names include Root at index 0; pose tensor excludes Root.
public=list(layer._public_joint_names)
targets={n:public.index(n)-1 for n in ("LeftArm","LeftForeArm","RightArm","RightForeArm")}
frames=[]
for angle in (-0.25,0.0,0.25):
 p=base.clone()
 p[0,targets["LeftArm"],2]=angle
 result=layer(p,ident)
 vertices=result.vertices[0].detach().cpu()
 frames.append({"angle":angle,"vertices":vertices.tolist(),
                "joints":result.joints[0].detach().cpu().tolist()})
report={"public_joint_names":public,"pose_tensor_joint_indices":targets,
        "result_fields":inspect(neutral),"frame_count":len(frames),
        "neutral_vertices":neutral.vertices[0].detach().cpu().tolist(),
        "frames":frames}
(out/"controlled-arm-motion.json").write_text(json.dumps(report,separators=(",",":"))+"\n")
print(json.dumps({"pose_tensor_joint_indices":targets,"result_fields":report["result_fields"],
"frame_count":len(frames),"neutral_vertex_count":len(report["neutral_vertices"])},indent=2))
