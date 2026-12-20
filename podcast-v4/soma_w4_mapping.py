"""Explicit rig mapping validation; no inferred anatomy or real asset acceptance."""
import bpy
import json
from pathlib import Path
from mathutils import Matrix

def validate(source,target,mapping,required):
    assert set(mapping)==set(required), "missing or unexpected semantic roles"
    assert len(set(mapping.values()))==len(mapping), "duplicate target bone"
    for role in required:
        assert role in source.data.bones and mapping[role] in target.data.bones
        a=source.data.bones[role]; b=target.data.bones[mapping[role]]
        if a.parent and a.parent.name in mapping:
            assert b.parent and b.parent.name==mapping[a.parent.name], "hierarchy mismatch"
        assert a.length>0 and b.length>0
    return dict(mapped=len(mapping),roles=sorted(mapping))

def rig(name,names):
    data=bpy.data.armatures.new(name)
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    prev=None
    for i,n in enumerate(names):
        b=data.edit_bones.new(n); b.head=(0,0,i); b.tail=(0,0,i+1)
        if prev: b.parent=prev
        prev=b
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.select_set(False)
    return obj

bpy.ops.wm.read_factory_settings(use_empty=True)
roles=["root","spine","head"]
source=rig("fixture_source",roles)
target=rig("fixture_target",["base","torso","skull"])
mapping=dict(zip(roles,["base","torso","skull"]))
report=validate(source,target,mapping,roles)
for bad in [{"root":"base","spine":"torso"},dict(root="base",spine="base",head="skull"),dict(root="base",spine="skull",head="torso")]:
    try: validate(source,target,bad,roles)
    except AssertionError: pass
    else: raise AssertionError("invalid mapping accepted")
out=Path("w4-output");out.mkdir(exist_ok=True)
report.update(negative_tests=3,synthetic=True,hd_acceptance=False)
(out/"audit.json").write_text(json.dumps(report,indent=2))
print("W4 mapping",json.dumps(report))
