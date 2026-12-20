"""Synthetic local rotation transfer and replay; not full anatomical retargeting."""
import bpy, math, json
from pathlib import Path
from mathutils import Quaternion

def rig(name,names,length):
    data=bpy.data.armatures.new(name)
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    prev=None
    for i,n in enumerate(names):
        bone=data.edit_bones.new(n)
        bone.head=(0,0,i*length);bone.tail=(0,0,(i+1)*length)
        if prev: bone.parent=prev
        prev=bone
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.select_set(False)
    for p in obj.pose.bones: p.rotation_mode="QUATERNION"
    return obj

def transfer(source,target,mapping):
    for a,b in mapping.items():
        target.pose.bones[b].rotation_quaternion=source.pose.bones[a].rotation_quaternion.normalized()

bpy.ops.wm.read_factory_settings(use_empty=True)
roles=["root","spine","head"]
names=["base","torso","skull"]
source=rig("source",roles,1)
target=rig("target",names,1.3)
mapping=dict(zip(roles,names))
scene=bpy.context.scene
scene.render.fps=30
scene.frame_end=61
expected={}
for frame in range(1,62):
    scene.frame_set(frame)
    for i,n in enumerate(roles):
        q=Quaternion((1,0,0),.2*(i+1)*math.sin((frame-1)*math.pi/30))
        source.pose.bones[n].rotation_quaternion=q
    transfer(source,target,mapping)
    expected[frame]={n:target.pose.bones[n].rotation_quaternion.copy() for n in names}
    for n in names: target.pose.bones[n].keyframe_insert(data_path="rotation_quaternion",frame=frame)
out=Path("w5-output");out.mkdir(exist_ok=True)
file=(out/"fixture.blend").resolve()
bpy.ops.wm.save_as_mainfile(filepath=str(file))
bpy.ops.wm.open_mainfile(filepath=str(file))
target=bpy.data.objects["target"]
scene=bpy.context.scene
max_error=0
for frame in range(1,62):
    scene.frame_set(frame)
    for n in names:
        a=expected[frame][n];q=target.pose.bones[n].rotation_quaternion
        err=min(math.sqrt(sum((x-y)**2 for x,y in zip(a,q))),math.sqrt(sum((x+y)**2 for x,y in zip(a,q))))
        max_error=max(max_error,err)
assert max_error<1e-5,max_error
assert abs(expected[16]["skull"].x)>.1
report=dict(frames=61,mapped=3,max_quaternion_replay_error=max_error,synthetic=True,hd_acceptance=False)
(out/"audit.json").write_text(json.dumps(report,indent=2))
print("W5 replay",json.dumps(report))
