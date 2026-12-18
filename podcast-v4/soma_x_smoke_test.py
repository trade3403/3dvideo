#!/usr/bin/env python3
"""CPU smoke test for NVIDIA SOMA-X native body and hand layers."""
from __future__ import annotations
import hashlib, importlib.metadata, json, platform, sys
from pathlib import Path
import torch
from soma import SOMALayer, SOMAHandLayer

def info(t):
    t=t.detach().cpu()
    return {"shape":list(t.shape),"finite":bool(torch.isfinite(t).all().item()),
            "min":float(t.min().item()),"max":float(t.max().item())}

def validate(label,out,nj):
    v,j=out.vertices,out.joints
    assert v.ndim==3 and v.shape[0]==1 and v.shape[-1]==3,(label,v.shape)
    assert j.ndim==3 and j.shape[0]==1 and j.shape[1]==nj and j.shape[-1]==3,(label,j.shape)
    assert torch.isfinite(v).all() and torch.isfinite(j).all(),label+" non-finite geometry"
    assert v.shape[1]>nj,(label,"implausible vertex count")
    return {"vertices":info(v),"joints":info(j)}

def main():
    report={"stage":"V4.2.7-A-SOMA-X-native-cpu-smoke","python":sys.version,
            "platform":platform.platform(),"torch":torch.__version__,
            "package":importlib.metadata.version("py-soma-x"),"device":"cpu","checks":{},
            "scope":{"native_soma_assets_only":True,"third_party_smpl_mano_assets":False,
                     "real_character_asset":False,"motion_retargeting":False,
                     "visual_acceptance":False,"production_asset_approved":False}}
    body=SOMALayer(identity_model_type="soma",device="cpu",mode="torch")
    out=body(torch.zeros((1,77,3)),torch.zeros((1,body.num_shape_components)))
    report["checks"]["body"]=validate("body",out,78)
    report["checks"]["body"]["shape_components"]=int(body.num_shape_components)
    for side in ("left","right"):
        hand=SOMAHandLayer(hand_type=side,identity_model_type="soma",device="cpu",mode="torch",lod="mid")
        out=hand(torch.zeros((1,25,3)),torch.zeros((1,hand.num_shape_components)))
        report["checks"][side+"_hand"]=validate(side+"_hand",out,25)
        report["checks"][side+"_hand"]["shape_components"]=int(hand.num_shape_components)
    payload=json.dumps(report,indent=2,sort_keys=True)+"\n"
    path=Path("soma-x-smoke-report.json"); path.write_text(payload)
    print("SOMA_X_SMOKE_REPORT="+payload,flush=True)
    print("SOMA_X_SMOKE_SHA256="+hashlib.sha256(path.read_bytes()).hexdigest(),flush=True)
if __name__=="__main__": main()
