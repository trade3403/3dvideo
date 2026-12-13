"""Read-only matched hand-detail review with explicit render-camera verification."""
import bpy,json,math,re,hashlib,struct
import numpy as np
from pathlib import Path
from mathutils import Vector,Matrix
from bpy_extras.object_utils import world_to_camera_view
out=Path("output").resolve();out.mkdir(exist_ok=True)
sources={"before":Path("coverage/clean-coverage.blend").resolve(),
         "relaxed":Path("previous/inner-hand-candidate.blend").resolve()}
coverage=json.loads(Path("coverage/report.json").read_text())
candidate=json.loads(Path("previous/report.json").read_text())
assert coverage["diagnostic_pass"] and coverage["reload_camera_checks"]==185
assert candidate["diagnostic_pass"] and len(candidate["samples"])==369 and candidate["closeup_checks"]==113
assert all(x["oral_before"]==x["oral_after"] for x in candidate["samples"])
report={"diagnostic_pass":False,"visual_acceptance":False,"frame":93,"measurements":{},"views":{},"renders":[]}
def save():
    (out/"report.json").write_text(json.dumps(report,indent=2))
save()
def load(label):
    bpy.ops.wm.open_mainfile(filepath=str(sources[label]))
    s=bpy.context.scene;s.frame_set(93);bpy.context.view_layer.update()
    assert s.camera and s.camera.name==coverage["frames"][92]["camera"]
    markers=[(m.name,m.frame,m.camera.name if m.camera else None) for m in s.timeline_markers]
    assert sum(m[2] is not None for m in markers)==5
    return s,markers
def hand_region(role,side):
    body=bpy.data.objects[role]
    rig=next(m.object for m in body.modifiers if m.type=="ARMATURE")
    found={}
    for b in rig.pose.bones:
        m=re.fullmatch(r"finger([1-5])[-_]?([123])\."+side,b.name,re.I)
        if m:found[int(m[1]),int(m[2])]=b
    assert len(found)==15,(role,side,list(found))
    segments=np.array([[tuple(rig.matrix_world@b.head),tuple(rig.matrix_world@b.tail)] for b in found.values()])
    a=segments[:,0];v=segments[:,1]-a
    length=np.linalg.norm(v,axis=1)
    assert length.min()>1e-5 and length.max()<.2
    radius=max(.025,float(length.max())*.65)
    group_names={b.name for b in found.values()}
    ev=body.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=ev.to_mesh()
    try:
        lookup={g.index:g.name for g in body.vertex_groups}
        points=[];indices=[]
        for vertex in mesh.vertices:
            dominant=max(((float(g.weight),lookup.get(g.group,"")) for g in vertex.groups),default=(0.,""))
            if dominant[1] in group_names:
                points.append(tuple(ev.matrix_world@vertex.co));indices.append(vertex.index)
        p=np.array(points,dtype=np.float64);idx=np.array(indices)
        assert len(p)>30 and np.isfinite(p).all()
        rel=p[:,None,:]-a[None,:,:]
        t=np.clip(np.sum(rel*v[None,:,:],axis=2)/(length[None,:]**2),0,1)
        dist=np.linalg.norm(rel-t[:,:,None]*v[None,:,:],axis=2).min(1)
        keep=dist<=radius
        assert keep.sum()>30,(role,side,len(p),int(keep.sum()))
        # Bone endpoints ensure the entire articulated finger span stays in view.
        region=np.concatenate([p[keep],segments.reshape(-1,3)])
        return region,dict(dominant_vertices=len(p),included_vertices=int(keep.sum()),
                           excluded_distant_vertices=int((~keep).sum()),distance_limit=radius,
                           bones=sorted(group_names)),{int(i):x for i,x in zip(idx[keep],p[keep])}
    finally:ev.to_mesh_clear()
keys=[(r,side) for r in ("Alex","Emma") for side in ("L","R")]
clouds={};samples={};matrices={}
for label in sources:
    s,markers=load(label)
    matrix=s.camera.matrix_world.copy()
    matrices[label]=matrix
    report["measurements"][label]={"source_markers":markers,"hands":{}}
    clouds[label]={};samples[label]={}
    for role,side in keys:
        key=role+"-"+side
        region,audit,verts=hand_region(role,side)
        clouds[label][key]=region;samples[label][key]=verts
        report["measurements"][label]["hands"][key]=audit
    save()
assert matrices["before"]==matrices["relaxed"],"Source camera changed"
assert report["measurements"]["before"]["source_markers"]==report["measurements"]["relaxed"]["source_markers"]
matrix=matrices["before"]
B=np.array([tuple(matrix.to_3x3().col[i].normalized()) for i in range(3)])
specs={}
for role,side in keys:
    key=role+"-"+side
    allp=np.concatenate([clouds[x][key] for x in sources])@B.T
    lo,hi=allp.min(0),allp.max(0)
    extent=float(max((hi-lo)[:2]));width=extent*1.35
    assert .055<width<.50,(key,extent,width)
    center=(lo+hi)/2;target=B.T@center
    common=set(samples["before"][key])&set(samples["relaxed"][key])
    assert len(common)>30
    delta=max(float(np.linalg.norm(samples["before"][key][i]-samples["relaxed"][key][i])) for i in common)
    assert .0005<delta<.04,(key,delta)
    specs[key]=(target,width)
    report["views"][key]={"target":target.tolist(),"ortho_scale":width,"common_vertices":len(common),
                          "max_common_vertex_displacement":delta}
save()
for label in sources:
    s,markers=load(label)
    # Render in an in-memory diagnostic scene. Remove all timeline markers
    # before any render to prevent Blender's frame evaluation from selecting
    # the dialogue camera again. Never save or overwrite either source scene.
    for marker in list(s.timeline_markers):s.timeline_markers.remove(marker)
    assert not len(s.timeline_markers)
    s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=24
    s.cycles.use_denoising=True;s.cycles.seed=19
    s.render.resolution_x=s.render.resolution_y=640;s.render.resolution_percentage=100
    s.render.pixel_aspect_x=s.render.pixel_aspect_y=1
    s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB"
    s.render.use_file_extension=True
    for role,side in keys:
        key=role+"-"+side;target,width=specs[key]
        data=bpy.data.cameras.new("ReviewHand_"+key)
        camera=bpy.data.objects.new(data.name,data);s.collection.objects.link(camera)
        camera.matrix_world=matrix.copy()
        camera.location=Vector(tuple(target))+matrix.to_3x3().col[2].normalized()*2
        data.type="ORTHO";data.ortho_scale=width
        s.camera=camera;s.frame_set(93);bpy.context.view_layer.update()
        assert s.camera==camera
        ndc=np.array([tuple(world_to_camera_view(s,camera,Vector(tuple(v)))) for v in clouds[label][key]])
        lo,hi=ndc.min(0),ndc.max(0)
        assert lo[0]>.06 and lo[1]>.06 and hi[0]<.94 and hi[1]<.94 and lo[2]>0,(key,lo,hi)
        assert .45<float(max((hi-lo)[:2]))<.88,(key,lo,hi)
        observed=[]
        def observe(scene,*args):
            observed.append({"camera":scene.camera.name if scene.camera else None,
                             "frame":scene.frame_current,"markers":len(scene.timeline_markers)})
        path=out/f"{label}-{key}.png";s.render.filepath=str(path)
        bpy.app.handlers.render_pre.append(observe)
        try:bpy.ops.render.render(write_still=True)
        finally:bpy.app.handlers.render_pre.remove(observe)
        assert observed and all(x=={"camera":camera.name,"frame":93,"markers":0} for x in observed),(key,observed)
        assert s.camera==camera and path.stat().st_size>0
        with path.open("rb") as f:header=f.read(24)
        assert header[:8]==b"\x89PNG\r\n\x1a\n" and struct.unpack(">II",header[16:24])==(640,640)
        report["renders"].append({"variant":label,"hand":key,"render_pre":observed,
                                  "projected_min":lo.tolist(),"projected_max":hi.tolist(),
                                  "sha256":hashlib.sha256(path.read_bytes()).hexdigest()})
        save()
        bpy.data.objects.remove(camera,do_unlink=True);bpy.data.cameras.remove(data)
assert len(report["renders"])==8
# Reopen the unmodified candidate and confirm its original five-shot schedule.
s,markers=load("relaxed")
assert markers==[tuple(m) for m in report["measurements"]["relaxed"]["source_markers"]]
for row in coverage["frames"]:
    s.frame_set(row["frame"]);bpy.context.view_layer.update()
    assert s.camera and s.camera.name==row["camera"],row
report["reload_camera_checks"]=185
report["limitations"]="Read-only fixed diagnostic views at frame 93. Bone-near dominant finger vertices and render_pre camera verification establish framing, not visual naturalness, complete hand self-collision or animation acceptance. No new action or saved blend."
report["diagnostic_pass"]=True;save()
print("HAND_DETAIL_RESULT",json.dumps(report),flush=True)
