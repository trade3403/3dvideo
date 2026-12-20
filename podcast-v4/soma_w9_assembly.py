"""Assemble two audited external GLBs in isolated collections. No HD acceptance."""
import bpy, json, sys, argparse
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from soma_w3_assets import audit

def assemble(root,manifest,fixture=False):
    if not fixture:
        report=audit(root,manifest)
        for name,item in report.items():
            if not item["bones"] or not item["skinned_meshes"]:
                raise ValueError(name+" missing rig or skin")
    data=json.loads(manifest.read_text())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    counts={}
    for name,x in (("Alex",-1.5),("Emma",1.5)):
        before=set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str((root/data[name]["file"]).resolve()))
        imported=set(bpy.data.objects)-before
        assert imported
        collection=bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(collection)
        anchor=bpy.data.objects.new(name+"_anchor",None)
        collection.objects.link(anchor)
        for obj in imported:
            for c in list(obj.users_collection): c.objects.unlink(obj)
            collection.objects.link(obj)
            if obj.parent is None:
                world=obj.matrix_world.copy()
                obj.parent=anchor;obj.matrix_world=world
        anchor.location.x=x
        counts[name]=len(imported)
    bpy.context.view_layer.update()
    return counts

def selftest(root):
    from soma_w2_assets import fixture
    manifest=fixture(root)
    try: assemble(root,manifest)
    except ValueError as e: assert "non-synthetic" in str(e)
    else: raise AssertionError("synthetic accepted in real mode")
    counts=assemble(root,manifest,fixture=True)
    for name,x in (("Alex",-1.5),("Emma",1.5)):
        c=bpy.data.collections[name]
        anchor=bpy.data.objects[name+"_anchor"]
        assert abs(anchor.location.x-x)<1e-6
        meshes=[o for o in c.objects if o.type=="MESH"]
        assert meshes and all(o.parent==anchor for o in meshes)
        assert all(abs(o.matrix_world.translation.x-x)<1e-5 for o in meshes)
    return counts

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--manifest",type=Path)
    p.add_argument("--self-test",action="store_true")
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    a.root=a.root.resolve()
    a.root.mkdir(parents=True,exist_ok=True)
    if a.self_test: counts=selftest(a.root)
    else:
        assert a.manifest and a.manifest.is_file()
        counts=assemble(a.root,a.manifest)
    out=Path("w9-output");out.mkdir(exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str((out/"scene.blend").resolve()))
    result=dict(objects=counts,synthetic=a.self_test,hd_acceptance=False,status="blocked_missing_real_assets" if a.self_test else "assembled_pending_review")
    (out/"audit.json").write_text(json.dumps(result,indent=2))
    print("W9 assembly",json.dumps(result))
