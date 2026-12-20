"""Audit externally supplied character packages without claiming HD acceptance."""
import argparse, json, sys
from pathlib import Path
import bpy
from soma_w2_assets import validate

def audit(root, manifest):
    data=json.loads(manifest.read_text())
    if any(item.get("synthetic") is not False for item in data.values()):
        raise ValueError("Explicit non-synthetic provenance required")
    report=validate(root,manifest)
    for name,item in data.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str((root/item["file"]).resolve()))
        meshes=[o for o in bpy.data.objects if o.type=="MESH"]
        rigs=[o for o in bpy.data.objects if o.type=="ARMATURE"]
        report[name].update(bones=sum(len(o.data.bones) for o in rigs),
            skinned_meshes=sum(any(m.type=="ARMATURE" and m.object for m in o.modifiers) for o in meshes),
            shape_keys=sorted({k.name for o in meshes if o.data.shape_keys for k in o.data.shape_keys.key_blocks}),
            textures=[dict(name=i.name,width=i.size[0],height=i.size[1]) for i in bpy.data.images if i.size[0]>0 and i.size[1]>0])
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--manifest",type=Path)
    p.add_argument("--self-test",action="store_true")
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    out=Path("w3-output");out.mkdir(exist_ok=True)
    if args.self_test:
        args.root.mkdir(exist_ok=True,parents=True)
        manifest=args.root/"synthetic.json"
        manifest.write_text(json.dumps({"Alex":{"synthetic":True},"Emma":{"synthetic":True}}))
        try: audit(args.root,manifest)
        except ValueError as e: assert "non-synthetic" in str(e)
        else: raise AssertionError("synthetic package accepted")
        result=dict(status="blocked_missing_real_assets",synthetic_rejection=True,hd_acceptance=False)
    else:
        assert args.manifest and args.manifest.is_file(), "Real asset manifest required"
        result=dict(status="imported_pending_review",characters=audit(args.root,args.manifest),hd_acceptance=False)
    (out/"audit.json").write_text(json.dumps(result,indent=2))
    print("W3 asset readiness",json.dumps(result))
