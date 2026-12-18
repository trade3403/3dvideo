#!/usr/bin/env python3
"""V4.2.7-B export SOMA neutral body and wrist-local hands."""
import hashlib,json
from pathlib import Path
import numpy as np, torch
from soma import SOMALayer,SOMAHandLayer
OUT=Path("soma-interchange"); OUT.mkdir(exist_ok=True)
def faces_from_layer(layer):
    for obj in (getattr(layer,"identity_model",None),getattr(layer,"model",None),getattr(layer,"template",None),layer):
        if obj is None: continue
        for key in ("faces","f","triangles","faces_tensor"):
            val=getattr(obj,key,None)
            if val is not None:
                try:
                    a=val.detach().cpu().numpy() if torch.is_tensor(val) else np.asarray(val)
                    a=np.asarray(a,dtype=np.int64).reshape(-1,3)
                    if len(a)>1000:return a
                except Exception:pass
    raise RuntimeError("Native triangle topology not exposed by inspected SOMA layer attributes")
def obj(path,v,faces):
    with path.open("w") as f:
        f.write("# meters; right-handed; +Y up; +Z forward\n")
        for x,y,z in v:f.write(f"v {x:.9g} {y:.9g} {z:.9g}\n")
        for tri in faces:f.write("f "+" ".join(str(int(i)+1) for i in tri)+"\n")
def main():
    body=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
    bo=body(torch.zeros((1,77,3)),torch.zeros((1,body.num_shape_components)))
    bv=bo.vertices[0].detach().cpu().numpy(); bj=bo.joints[0].detach().cpu().numpy()
    bf=faces_from_layer(body); obj(OUT/"body-neutral.obj",bv,bf)
    names=list(body._public_joint_names)[1:]
    (OUT/"body-skeleton.json").write_text(json.dumps({"units":"meters","up":"+Y","forward":"+Z","joint_names":names,"joint_positions_m":bj.tolist()},indent=2)+"\n")
    report={"stage":"V4.2.7-B","body":{"vertices":len(bv),"faces":len(bf),"joints":len(bj)},"hands":{}}
    for side in ("left","right"):
        layer=SOMAHandLayer(hand_type=side,identity_model_type="soma",device="cpu",mode="torch",lod="mid")
        out=layer(torch.zeros((1,25,3)),torch.zeros((1,layer.num_shape_components)))
        v=out.vertices[0].detach().cpu().numpy(); j=out.joints[0].detach().cpu().numpy(); f=faces_from_layer(layer)
        obj(OUT/(side+"-hand-neutral.obj"),v,f)
        (OUT/(side+"-hand-skeleton.json")).write_text(json.dumps({"units":"meters","frame":"wrist-local","joint_positions_m":j.tolist()},indent=2)+"\n")
        report["hands"][side]={"vertices":len(v),"faces":len(f),"joints":len(j)}
    for p in sorted(OUT.iterdir()):
        report.setdefault("files",{})[p.name]={"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
    (OUT/"interchange-report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2),flush=True)
if __name__=="__main__":main()
