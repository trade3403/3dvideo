"""Localize Emma body/teeth overlap by rigid island and test translations.
Only evaluated vertex arrays are modified; no source mesh or action is changed.
"""
import bpy
import numpy as np
import json
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
out=Path("output");out.mkdir(exist_ok=True)
s=bpy.context.scene
source=json.loads(Path("previous/report.json").read_text())
assert source["diagnostic_pass"] is True
for role,expected in (("Alex",40239),("Emma",41971)):
    r=source["characters"][role]
    assert r["total_pairs"]<=expected*1.01 and r["body_max"]==0
    assert r["geometry_error"]<1e-5 and r["source_animation_drift"]<1e-5
print("VERIFIED_TONGUE_REPORT",json.dumps({r:{k:v for k,v in x.items() if k!="samples"} for r,x in source["characters"].items()}))
def geom(o,dg):
    e=o.evaluated_get(dg);m=e.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(e.matrix_world@v.co) for v in m.vertices])
        t=[tuple(x.vertices) for x in m.loop_triangles]
        assert len(p) and t and np.isfinite(p).all()
        return p,t
    finally:e.to_mesh_clear()
def tree(p,t):
    return BVHTree.FromPolygons([Vector(v) for v in p],t,all_triangles=True,epsilon=0)
body=bpy.data.objects["Emma"]
teeth=bpy.data.objects["Emma.teeth_rigid"]
tongue=bpy.data.objects["Emma.tongue_clearance_baked"]
# Identify independent tooth islands from source topology; the armature
# changes positions but not vertex ordering or connectivity.
adj=[[] for _ in teeth.data.vertices]
for e in teeth.data.edges:
    a,b=e.vertices;adj[a].append(b);adj[b].append(a)
labels=np.full(len(adj),-1,dtype=np.int64);groups=[]
for i in range(len(adj)):
    if labels[i]>=0:continue
    label=len(groups);stack=[i];labels[i]=label;ids=[]
    while stack:
        a=stack.pop();ids.append(a)
        for b in adj[a]:
            if labels[b]<0:labels[b]=label;stack.append(b)
    groups.append(np.array(ids,dtype=np.int64))
assert len(groups)==33
samples=[];frames={};counts=np.zeros(len(groups),dtype=np.int64);peaks=np.zeros(len(groups),dtype=np.int64)
for f in range(1,186):
    s.frame_set(f);bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
    p,t=geom(teeth,dg);b,bt=geom(body,dg);u,ut=geom(tongue,dg)
    assert len(p)==len(labels)
    tri_label=np.array([labels[x[0]] for x in t])
    assert all(all(labels[v]==tri_label[i] for v in x) for i,x in enumerate(t))
    bb=tree(b,bt);tb=tree(u,ut);db=tree(p,t)
    pairs=db.overlap(bb)
    per=np.bincount([tri_label[i] for i,j in pairs],minlength=len(groups))
    counts+=per;peaks=np.maximum(peaks,per)
    frames[f]=(p,t,bb,tb,len(db.overlap(tb)),len(pairs))
    samples.append({"frame":f,"body_teeth":len(pairs),"per_island":per.tolist()})
assert max(x["body_teeth"] for x in samples)==59
assert sum(x["body_teeth"]>0 for x in samples)==185
affected=np.where(counts>0)[0]
assert len(affected)>0
# Apply the independently verified integer-frame solution on a duplicate mesh.
plan=json.loads(Path("dynamic/report.json").read_text())
assert plan["diagnostic_pass"] and plan["candidate_improves"]
assert plan["affected_islands"]==[0] and affected.tolist()==[0]
assert plan["result"]["body_total"]==766 and plan["result"]["tongue_total"]==37777
assert plan["result"]["frames_worse"]==0
rows=plan["frames"]
assert [r["frame"] for r in rows]==list(range(1,186))
ids=groups[0]
targets={}
source_expr={}
def expr():
    k=body.data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return {v.name:float(v.value) for v in k if v.name.startswith("!ex-")}
for r in rows:
    f=r["frame"];s.frame_set(f);bpy.context.view_layer.update()
    p=frames[f][0].copy()
    offset=np.array(r["offset"])
    assert np.linalg.norm(offset)<=.001415
    p[ids]+=offset
    targets[f]=p
    source_expr[f]=expr()
assert np.linalg.norm(rows[0]["offset"])==np.linalg.norm(rows[-1]["offset"])==0
assert max(np.linalg.norm(np.array(a["offset"])-np.array(b["offset"])) for a,b in zip(rows,rows[1:]))<=.00014143
cam=s.camera;cm=cam.matrix_world.copy();cs=cam.data.ortho_scale
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=24;s.cycles.use_denoising=True
s.render.resolution_percentage=100;s.render.image_settings.file_format="PNG"
def portrait(f,name):
    s.frame_set(f);bpy.context.view_layer.update()
    p,_=geom(body,bpy.context.evaluated_depsgraph_get())
    top=p[:,2].max();head=p[p[:,2]>top-.145*(top-p[:,2].min())]
    lo=head.min(0);hi=head.max(0);center=Vector((lo+hi)/2)
    cam.location=center+Vector((0,-2,0));cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale=max(hi[0]-lo[0],hi[2]-lo[2])*1.35
    s.render.resolution_x=s.render.resolution_y=768
    bpy.context.view_layer.update();s.render.filepath=str(out/(name+".png"))
    bpy.ops.render.render(write_still=True)
    cam.matrix_world=cm;cam.data.ortho_scale=cs;bpy.context.view_layer.update()
review_frames=sorted(set([129,max(rows,key=lambda r:np.linalg.norm(r["offset"]))["frame"]]))
for f in review_frames:portrait(f,f"before-{f:03d}")
mesh=teeth.data.copy()
ob=bpy.data.objects.new("Emma.teeth_contact_baked",mesh);s.collection.objects.link(ob)
if mesh.shape_keys:ob.shape_key_clear()
assert mesh.shape_keys is None
for v,p in zip(mesh.vertices,targets[1]):v.co=Vector(p)
ob.shape_key_add(name="Basis")
for f in range(2,186):
    k=ob.shape_key_add(name=f"Frame_{f:04d}",from_mix=False)
    for v,p in zip(k.data,targets[f]):v.co=Vector(p)
    for at,val in ((f-1,0),(f,1),(f+1,0)):
        k.value=val;k.keyframe_insert(data_path="value",frame=at)
    k.value=0
teeth.hide_render=True;teeth.hide_viewport=True
edges=np.array([tuple(e.vertices) for e in mesh.edges])
assert np.all(labels[edges[:,0]]==labels[edges[:,1]])
other=np.where(labels!=0)[0]
stats=[];err=drift=edge_err=other_err=0.
for r in rows:
    f=r["frame"];s.frame_set(f);bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    p,t=geom(ob,dg);original,tri,bb,tb,base_tongue,base_body=frames[f]
    assert t==tri and p.shape==original.shape
    err=max(err,float(np.linalg.norm(p-targets[f],axis=1).max()))
    other_err=max(other_err,float(np.linalg.norm(p[other]-original[other],axis=1).max()))
    before=np.linalg.norm(original[edges[:,0]]-original[edges[:,1]],axis=1)
    after=np.linalg.norm(p[edges[:,0]]-p[edges[:,1]],axis=1)
    edge_err=max(edge_err,float(np.abs(before-after).max()))
    current=expr();drift=max(drift,max(abs(current[k]-x) for k,x in source_expr[f].items()))
    db=tree(p,t);bc=len(db.overlap(bb));tc=len(db.overlap(tb))
    assert bc<=base_body and tc<=base_tongue,(f,bc,tc,base_body,base_tongue)
    stats.append({"frame":f,"body":bc,"tongue":tc})
assert err<1e-5 and other_err<1e-5 and edge_err<1e-5 and drift<1e-5
assert sum(r["body"] for r in stats)<=766*1.01
assert sum(r["tongue"] for r in stats)<=37777*1.01
for f in review_frames:portrait(f,f"after-{f:03d}")
s.frame_set(13);s.render.resolution_x=1280;s.render.resolution_y=720
s.render.filepath=str(out/"dual.png");bpy.ops.render.render(write_still=True)
report={"diagnostic_pass":True,"visual_acceptance":False,"collision_acceptance":False,"production_rig":False,"body_total":sum(r["body"] for r in stats),"tongue_total":sum(r["tongue"] for r in stats),"frames_worse":0,"geometry_error":err,"source_animation_drift":drift,"edge_length_error":edge_err,"unchanged_island_error":other_err,"samples":stats,"limitations":"185 integer frame world-space bake, no production rig, tooth-to-tooth or subframe acceptance. Visual and phoneme review required."}
(out/"report.json").write_text(json.dumps(report,indent=2))
print("ORAL_INTEGRATION",json.dumps({k:v for k,v in report.items() if k!="samples"}))
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str((out/"oral-integrated.blend").resolve()))
