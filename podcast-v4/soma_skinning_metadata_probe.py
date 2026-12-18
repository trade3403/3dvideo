#!/usr/bin/env python3
"""Inspect native SOMA skinning/deformation metadata before constructing Blender armature."""
import json,torch
from pathlib import Path
from soma import SOMALayer,SOMAHandLayer

KEYS=("weight","skin","lbs","joint","parent","pose","blend","shape","template","faces","vertex")
def inspect(obj):
 out={}
 for name in dir(obj):
  if not any(k in name.lower() for k in KEYS): continue
  try:
   v=getattr(obj,name)
   if callable(v): continue
   if torch.is_tensor(v):
    out[name]={"shape":list(v.shape),"dtype":str(v.dtype),"finite":bool(torch.isfinite(v).all()) if v.is_floating_point() else True}
   elif hasattr(v,"shape") and hasattr(v,"dtype"):
    out[name]={"shape":list(v.shape),"dtype":str(v.dtype)}
   elif isinstance(v,(str,int,float,bool,list,tuple,dict)):
    out[name]=v.tolist() if torch.is_tensor(v) else v
  except Exception as e: out[name]="unavailable:"+type(e).__name__
 return out
def main():
 body=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
 left=SOMAHandLayer(hand_type="left",identity_model_type="soma",device="cpu",mode="torch",lod="mid")
 report={"body_layer":inspect(body),"body_identity_model":inspect(getattr(body,"identity_model",body)),
         "left_hand_layer":inspect(left),"left_hand_identity_model":inspect(getattr(left,"identity_model",left))}
 Path("soma-skinning-metadata.json").write_text(json.dumps(report,indent=2,default=str)+"\n")
 print(json.dumps(report,indent=2,default=str))
if __name__=="__main__":main()
