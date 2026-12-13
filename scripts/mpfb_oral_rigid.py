"""Bounded 185-frame rigid oral component regression and lip isolation.

Reuse NumPy orthogonal Procrustes/Kabsch, Blender armatures and original UVs.
The generated teeth animation is a baked diagnostic candidate, not a reusable
production jaw controller. No source facial action is changed.
"""
import bpy
import numpy as np
import json
from pathlib import Path
from mathutils import Matrix, Vector

out=Path("output").resolve()
out.mkdir(exist_ok=True)
s=bpy.context.scene
roles=("Alex","Emma")
report={"blender":bpy.app.version_string,"frames":185,"visual_acceptance":False,
        "collision_test":False,"production_rig":False,"characters":{},"problems":[]}
def update(f):
    s.frame_set(f)
    bpy.context.view_layer.update()
def points(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return np.asarray([tuple(ev.matrix_world@v.co) for v in ev.data.vertices],dtype=np.float64)
def values(body):
    k=body.data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return {x.name:float(x.value) for x in k if x.name.startswith("!ex-")}
def components(mesh):
    adjacent=[[] for _ in mesh.vertices]
    for e in mesh.edges:
        a,b=e.vertices
        adjacent[a].append(b);adjacent[b].append(a)
    visited=set()
    result=[]
    for i in range(len(adjacent)):
        if i in visited:continue
        stack=[i];visited.add(i);ids=[]
        while stack:
            j=stack.pop();ids.append(j)
            for k in adjacent[j]:
                if k not in visited:visited.add(k);stack.append(k)
        result.append(np.asarray(sorted(ids),dtype=np.int64))
    return result
def rigid(ref,target):
    a=ref.mean(axis=0);b=target.mean(axis=0)
    u,_,vt=np.linalg.svd((ref-a).T@(target-b))
    r=vt.T@u.T
    if np.linalg.det(r)<0:
        vt[-1,:]*=-1
        r=vt.T@u.T
    return r,b-r@a
def render(name):
    s.render.filepath=str(out/(name+".png"))
    bpy.ops.render.render(write_still=True)
cam=s.camera
cm=cam.matrix_world.copy()
cs=cam.data.ortho_scale
def portrait(role,name):
    p=points(bpy.data.objects[role])
    top=float(p[:,2].max())
    height=top-float(p[:,2].min())
    p=p[p[:,2]>top-.145*height]
    lo=p.min(axis=0);hi=p.max(axis=0)
    center=Vector((lo+hi)/2)
    cam.location=center+Vector((0,-2,0))
    cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale=max(float(hi[0]-lo[0]),float(hi[2]-lo[2]))*1.35
    s.render.resolution_x=s.render.resolution_y=768
    bpy.context.view_layer.update()
    render(name)
    cam.matrix_world=cm
    cam.data.ortho_scale=cs
    s.render.resolution_x,s.render.resolution_y=1280,720
    bpy.context.view_layer.update()
s.render.engine="CYCLES"
s.cycles.device="CPU"
s.cycles.samples=32
s.cycles.use_denoising=False
s.render.resolution_percentage=100
s.view_settings.exposure=-.65
s.render.image_settings.file_format="PNG"
samples={role:{} for role in roles}
targets={role:{} for role in roles}
for f in range(1,186):
    update(f)
    for role in roles:
        samples[role][f]=values(bpy.data.objects[role])
        targets[role][f]=points(bpy.data.objects[role+".teeth_base"])
for role in roles:
    body=bpy.data.objects[role]
    original=bpy.data.objects[role+".teeth_base"]
    peak=max(samples[role],key=lambda f:samples[role][f]["!ex-jawOpen"])
    quiet=min(samples[role],key=lambda f:samples[role][f]["!ex-jawOpen"])
    row={"peak":peak,"quiet":quiet,"quiet_expressions":samples[role][quiet]}
    report["characters"][role]=row
    update(peak)
    portrait(role,"before-rigid-"+role)
    update(quiet)
    portrait(role,"quiet-original-"+role)
    oral=[original,bpy.data.objects[role+".tongue01"]]
    hidden=[o.hide_render for o in oral]
    try:
        for o in oral:o.hide_render=True
        portrait(role,"quiet-oral-hidden-"+role)
        k=body.data.shape_keys.key_blocks["!ex-mouthClose"]
        mute=k.mute
        try:
            k.mute=True
            bpy.context.view_layer.update()
            portrait(role,"quiet-mouthClose-muted-"+role)
        finally:
            k.mute=mute
            bpy.context.view_layer.update()
    finally:
        for o,h in zip(oral,hidden):o.hide_render=h
    ref=targets[role][quiet]
    assert len(ref)==len(original.data.vertices)
    groups=components(original.data)
    assert len(groups)>=2,(role,"single connected teeth mesh needs arch segmentation")
    row["islands"]=[len(g) for g in groups]
    row["component_count"]=len(groups)
    # Use the source topology and UV data, neutral geometry in world space.
    mesh=original.data.copy()
    candidate=bpy.data.objects.new(role+".teeth_rigid",mesh)
    s.collection.objects.link(candidate)
    candidate.shape_key_clear()
    assert candidate.data.shape_keys is None
    for v,co in zip(mesh.vertices,ref):v.co=Vector(co)
    mesh.update()
    arm=bpy.data.armatures.new(role+".TeethRigidArmature")
    rig=bpy.data.objects.new(role+".TeethRigidRig",arm)
    s.collection.objects.link(rig)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode="EDIT")
    names=[]
    centers=[]
    for i,ids in enumerate(groups):
        name=f"tooth_island_{i:03d}"
        center=ref[ids].mean(axis=0)
        b=arm.edit_bones.new(name)
        b.head=Vector(center)
        b.tail=b.head+Vector((0,.01,0))
        b.use_deform=True
        centers.append(center);names.append(name)
    bpy.ops.object.mode_set(mode="OBJECT")
    for name,ids in zip(names,groups):
        vg=candidate.vertex_groups.new(name=name)
        vg.add(ids.tolist(),1.0,"REPLACE")
    mod=candidate.modifiers.new("Rigid islands","ARMATURE")
    mod.object=rig
    mod.use_vertex_groups=True
    previous={}
    fitted={}
    corrections=[]
    for f in range(1,186):
        intended=np.empty_like(ref)
        for name,center,ids in zip(names,centers,groups):
            r,t=rigid(ref[ids],targets[role][f][ids])
            intended[ids]=ref[ids]@r.T+t
            pb=rig.pose.bones[name]
            rest=pb.bone.matrix_local
            world=Matrix(r.tolist()).to_4x4()
            world.translation=Vector(t)
            local=rest.inverted()@world@rest
            q=local.to_quaternion()
            if name in previous and q.dot(previous[name])<0:q.negate()
            previous[name]=q.copy()
            pb.rotation_mode="QUATERNION"
            pb.rotation_quaternion=q
            pb.location=local.translation
            pb.keyframe_insert("location",frame=f,group=name)
            pb.keyframe_insert("rotation_quaternion",frame=f,group=name)
        fitted[f]=intended
        corrections.append(float(np.max(np.linalg.norm(intended-targets[role][f],axis=1))))
    original.hide_render=True
    original.hide_viewport=True
    edge=np.asarray([tuple(e.vertices) for e in mesh.edges],dtype=np.int64)
    lengths=np.linalg.norm(ref[edge[:,0]]-ref[edge[:,1]],axis=1)
    valid=lengths>1e-5
    assert valid.any()
    worst_ratio=0.0
    worst_fit=0.0
    source_drift=0.0
    for f in range(1,186):
        update(f)
        actual=points(candidate)
        assert actual.shape==ref.shape and np.isfinite(actual).all()
        actual_lengths=np.linalg.norm(actual[edge[:,0]]-actual[edge[:,1]],axis=1)
        worst_ratio=max(worst_ratio,float(np.max(np.abs(actual_lengths[valid]/lengths[valid]-1))))
        worst_fit=max(worst_fit,float(np.max(np.linalg.norm(actual-fitted[f],axis=1))))
        current=values(body)
        source_drift=max(source_drift,max(abs(v-current[k]) for k,v in samples[role][f].items()))
    row.update({"max_edge_relative_error":worst_ratio,"max_fitted_position_error":worst_fit,
                "max_projection_correction":max(corrections),"source_animation_drift":source_drift,
                "candidate":candidate.name,"reference_hidden":original.hide_render,
                "reference_frame":quiet,"baked_frames":185})
    if worst_ratio>.005 or worst_fit>1e-4 or source_drift>1e-5:
        report["problems"].append(role+" rigid geometry or source animation regression")
    update(peak)
    portrait(role,"after-rigid-"+role)
    update(quiet)
    portrait(role,"quiet-rigid-"+role)
update(13)
render("rigid-dual")
report["diagnostic_pass"]=not report["problems"]
(out/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print("RIGID_ORAL_REPORT",json.dumps(report))
if report["problems"]:raise RuntimeError("; ".join(report["problems"]))
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"oral-rigid.blend"))
