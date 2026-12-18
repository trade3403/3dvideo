#!/usr/bin/env python3
"""Inspect SOMA-X native skeleton hierarchy metadata for safe Blender rig construction."""
import json
from pathlib import Path
import torch
from soma import SOMALayer,SOMAHandLayer

def describe(obj):
    out={}
    for name in dir(obj):
        if any(k in name.lower() for k in ("parent","hier","joint","bone","kinematic","skeleton","name")):
            try:
                value=getattr(obj,name)
                if callable(value): continue
                if torch.is_tensor(value): value=value.detach().cpu().tolist()
                elif hasattr(value,"tolist"): value=value.tolist()
                elif isinstance(value,(str,int,float,bool,list,tuple,dict)): pass
                else: value=repr(value)[:300]
                out[name]=value
            except Exception as e: out[name]="<unavailable: "+type(e).__name__+">"
    return out

def main():
    body=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
    hand=SOMAHandLayer(hand_type="left",identity_model_type="soma",device="cpu",mode="torch",lod="mid")
    report={"body":describe(body),"left_hand":describe(hand),
      "decision":"Do not generate an armature unless parent indices or an authoritative hierarchy are exposed."}
    Path("soma-skeleton-hierarchy-probe.json").write_text(json.dumps(report,indent=2,default=str)+"\n")
    print(json.dumps(report,indent=2,default=str))
if __name__=="__main__":main()
