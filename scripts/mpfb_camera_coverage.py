"""Dialogue coverage candidate: fixed dual camera and two measured medium close-ups."""
import bpy,json,math,re,hashlib
import numpy as np
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
s=bpy.context.scene
out=Path("output").resolve();out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
preview=json.loads(Path("preview/report.json").read_text())
preflight=json.loads(Path("preview/preflight/report.json").read_text())
assert source["diagnostic_pass"] and preflight["diagnostic_pass"] and not preflight["reload_mismatches"]
assert preview["decoded"] and preview["frames"]==185 and preview["fps"]==24
roles=("Alex","Emma")
report={"diagnostic_pass":False,"visual_acceptance":False,"geometry_checks":[],
        "frames":[],"renders":[]}
def save():
    (out/"report.json").write_text(json.dumps(report,indent=2))
save()
# Parse the actual muxed subtitle timing from the pinned integrated preview.
def seconds(stamp):
    h,m,sec=stamp.replace(",",".").split(":")
    return 3600*int(h)+60*int(m)+float(sec)
lines={}
for block in Path("preview/dialogue.srt").read_text().strip().split("\n\n"):
    parts=block.splitlines()
    assert len(parts)>=3
    start,end=parts[1].split(" --> ")
    role=parts[2].split(":",1)[0]
    assert role in roles and role not in lines
    lines[role]={"start":round(seconds(start)*24)+1,"end":round(seconds(end)*24)}
assert lines=={"Alex":{"start":13,"end":78},"Emma":{"start":103,"end":161}},lines
# Keep a short establishing shot, each speaker's coverage, and reaction/closing two-shots.
schedule=[(1,"dual"),(lines["Alex"]["start"]+6,"Alex"),(lines["Alex"]["end"]+1,"dual"),
          (lines["Emma"]["start"]+6,"Emma"),(lines["Emma"]["end"]+1,"dual")]
assert all(a[0]<b[0] for a,b in zip(schedule,schedule[1:]))
report["dialogue_frames"]=lines
report["shots"]=[{"start":f,"end":schedule[i+1][0]-1 if i+1<len(schedule) else 185,"view":view}
                 for i,(f,view) in enumerate(schedule)]
def active(f):
    return next(row["view"] for row in report["shots"] if row["start"]<=f<=row["end"])
def update(f):
    s.frame_set(f);bpy.context.view_layer.update()
def points(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        assert len(p) and np.isfinite(p).all(),o.name
        return p
    finally:ev.to_mesh_clear()
def expr(r):
    k=bpy.data.objects[r].data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return {v.name:float(v.value) for v in k if v.name.startswith("!ex-")}
visible=[o for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(roles)]
assert all(bpy.data.objects[r] in visible for r in roles)
assert len(visible)==16
original=s.camera
assert original and original.data.type=="ORTHO"
assert not any(m.camera for m in s.timeline_markers),"Existing camera markers require explicit migration"
s.render.resolution_x=1280;s.render.resolution_y=720;s.render.resolution_percentage=100
s.cycles.samples=24;s.cycles.use_denoising=True;s.cycles.device="CPU"
s.render.engine="CYCLES";s.render.image_settings.file_format="PNG"
s.render.image_settings.color_mode="RGB";s.render.use_file_extension=True
update(1)
matrix=original.matrix_world.copy();scale=original.data.ortho_scale
right=matrix.to_3x3().col[0].normalized()
up=matrix.to_3x3().col[1].normalized()
toward=matrix.to_3x3().col[2].normalized()
# Head bounds are based on body upper 16% plus visible hair vertices above that cutoff.
def regions(r):
    body=points(bpy.data.objects[r])
    lo,hi=body.min(0),body.max(0);height=hi[2]-lo[2]
    assert height>0
    cutoff=hi[2]-.16*height
    hair=points(bpy.data.objects[r+(".short01" if r=="Alex" else ".long01")])
    head=np.concatenate([body[body[:,2]>=cutoff],hair[hair[:,2]>=cutoff]])
    chest=body[body[:,2]>=hi[2]-.29*height]
    assert len(head)>100 and len(chest)>100
    return head,chest
def geom_hash():
    return {o.name:hashlib.sha256(points(o).tobytes()).hexdigest() for o in visible}
checks=(1,35,65,93,130,150,185)
baseline={}
for f in checks:
    update(f);baseline[f]=(geom_hash(),{r:expr(r) for r in roles})
# Measure framing over the entire intended close-up interval, rather than tracking
# the head frame-by-frame (which would introduce unwanted camera jitter).
clouds={r:[] for r in roles}
heads={r:[] for r in roles}
for f in range(1,186):
    update(f);view=active(f)
    if view!="dual":
        h,c=regions(view);clouds[view].append(c);heads[view].append(h)
cameras={"dual":original}
basis=np.array([tuple(right),tuple(up),tuple(toward)])
for r in roles:
    c=np.concatenate(clouds[r])@basis.T
    h=np.concatenate(heads[r])@basis.T
    region=np.concatenate([c,h]);lo,hi=region.min(0),region.max(0)
    hlo,hhi=h.min(0),h.max(0)
    # Keep head and upper torso inside a fixed safe frame with mild look room.
    width=max((hi[0]-lo[0])/.84,(hi[1]-lo[1])*16/9/.82)
    assert width>0 and width<scale,(r,width,scale)
    center=(lo+hi)/2
    other=next(x for x in roles if x!=r)
    update(1)
    other_center=Vector(tuple(points(bpy.data.objects[other]).mean(0))).dot(right)
    center[0]+=math.copysign(.035*width,other_center-center[0])
    target=right*float(center[0])+up*float(center[1])+toward*float(center[2])
    camera=original.copy();camera.data=original.data.copy()
    camera.name="Dialogue_CU_"+r;camera.data.name=camera.name
    camera.animation_data_clear();camera.data.animation_data_clear()
    s.collection.objects.link(camera)
    camera.parent=None;camera.matrix_world=matrix.copy()
    camera.location=target+toward*max(2.0,scale)
    camera.data.ortho_scale=width
    camera.data.shift_x=0;camera.data.shift_y=0
    cameras[r]=camera
    report.setdefault("camera_setup",{})[r]={"name":camera.name,"ortho_scale":width,
        "target":list(target),"source_scale":scale}
for f,view in schedule:
    marker=s.timeline_markers.new("Dialogue_"+view+"_"+str(f),frame=f)
    marker.camera=cameras[view]
s.camera=original
save()
def projected_bounds(camera,verts):
    ndc=np.array([tuple(world_to_camera_view(s,camera,Vector(tuple(v)))) for v in verts])
    assert np.isfinite(ndc).all()
    return ndc
# Validate exact camera selection and safe head framing at each delivered frame.
for f in range(1,186):
    update(f);view=active(f);camera=cameras[view]
    assert s.camera==camera,(f,s.camera.name,camera.name)
    focus=roles if view=="dual" else (view,)
    row={"frame":f,"view":view,"camera":camera.name,"head_bounds":{}}
    for r in focus:
        h,_=regions(r);ndc=projected_bounds(camera,h)
        lo,hi=ndc.min(0),ndc.max(0)
        row["head_bounds"][r]={"min":lo.tolist(),"max":hi.tolist()}
        assert lo[0]>.015 and lo[1]>.015 and hi[0]<.985 and hi[1]<.985 and lo[2]>0,(f,r,lo,hi)
    if view!="dual":
        other=next(x for x in roles if x!=view)
        h,_=regions(other);ndc=projected_bounds(camera,h)
        row["other_head_vertex_fraction_in_frame"]=float(np.mean((ndc[:,0]>=0)&(ndc[:,0]<=1)&(ndc[:,1]>=0)&(ndc[:,1]<=1)&(ndc[:,2]>0)))
    report["frames"].append(row)
    if f in checks:
        old,old_expr=baseline[f]
        assert geom_hash()==old,(f,"character geometry drift")
        assert {r:expr(r) for r in roles}==old_expr,(f,"expression drift")
        report["geometry_checks"].append({"frame":f,"exact_geometry_match":True,"exact_expression_match":True})
    if f%30==0:save()
assert len(report["frames"])==185 and len(report["geometry_checks"])==len(checks)
assert original.matrix_world==matrix and original.data.ortho_scale==scale
for f in (1,35,65,93,130,150):
    update(f)
    path=out/f"coverage-{f:03d}-{active(f)}.png"
    s.render.filepath=str(path);bpy.ops.render.render(write_still=True)
    assert path.stat().st_size>0
    report["renders"].append({"frame":f,"view":active(f)});save()
update(1);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"coverage-candidate.blend"))
# Reload candidate and verify all saved camera switches, including boundary frames.
bpy.ops.wm.open_mainfile(filepath=str(out/"coverage-candidate.blend"))
s=bpy.context.scene
for row in report["frames"]:
    update(row["frame"])
    assert s.camera and s.camera.name==row["camera"],(row["frame"],row["camera"])
report["reload_camera_checks"]=185
report["limitations"]="Camera coverage only; unchanged characters and speech. Seven exact geometry/expression snapshots and 185 head framing checks; vertex fraction is not occlusion or gaze detection. Six stills, no full edited video or audio acceptance. No new hand pose, environment or continuous collision test."
report["diagnostic_pass"]=True;save()
print("COVERAGE_RESULT",json.dumps({k:v for k,v in report.items() if k!="frames"}),flush=True)
