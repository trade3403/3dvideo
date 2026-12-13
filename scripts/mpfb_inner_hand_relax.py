"""Bounded relaxed inner-hand pose, using the actual MPFB rest finger chains."""
import bpy,json,math,re,hashlib
import numpy as np
from pathlib import Path
from mathutils import Vector,Quaternion
from mathutils.bvhtree import BVHTree
s=bpy.context.scene
out=Path("output").resolve();out.mkdir(exist_ok=True)
coverage=json.loads(Path("coverage/report.json").read_text())
prior=json.loads(Path("previous/report.json").read_text())
assert coverage["diagnostic_pass"] and prior["diagnostic_pass"] and len(prior["samples"])==369
assert len(coverage["frames"])==185 and prior["closeup_checks"]==113
roles={"Alex":("Alex","Alex.short01","Alex.male_casualsuit01"),
       "Emma":("Emma","Emma.long01","Emma.female_casualsuit01")}
sides={"Alex":"L","Emma":"R"}
names=tuple(n for ns in roles.values() for n in ns)
objects={n:bpy.data.objects[n] for n in names}
rigs={r:next(m.object for m in objects[r].modifiers if m.type=="ARMATURE") for r in roles}
oral={r:[bpy.data.objects[r+(".teeth_rigid" if r=="Alex" else ".teeth_contact_baked")],
         bpy.data.objects[r+".tongue_clearance_baked"]] for r in roles}
visible={r:[o for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(r)] for r in roles}
assert sum(map(len,visible.values()))==16
cross=[(a,b) for a in roles["Alex"] for b in roles["Emma"]]
own=[(ns[i],ns[0]) for ns in roles.values() for i in (1,2)]
pairs=cross+own
report={"diagnostic_pass":False,"visual_acceptance":False,"collision_acceptance":False,
        "bone_audit":{},"samples":[],"renders":[]}
def save():
    (out/"report.json").write_text(json.dumps(report,indent=2))
save()
def geometry(o):
    evaluated=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        p=np.array([tuple(evaluated.matrix_world@v.co) for v in mesh.vertices])
        t=[tuple(x.vertices) for x in mesh.loop_triangles]
        ids=np.array([x.polygon_index for x in mesh.loop_triangles],dtype=np.int64)
        polygons=tuple(tuple(x.vertices) for x in mesh.polygons)
        assert len(p) and t and np.isfinite(p).all()
        key=(len(p),hashlib.sha256(repr(polygons).encode()).hexdigest())
        b=BVHTree.FromPolygons([Vector(v) for v in p],t,all_triangles=True,epsilon=0)
        return p,ids,polygons,key,b,p.min(0),p.max(0)
    finally:
        evaluated.to_mesh_clear()
def contacts(a,b):
    if np.any(a[6]<b[5]) or np.any(b[6]<a[5]):
        return 0,set()
    hits=a[4].overlap(b[4])
    return len(hits),{(int(a[1][i]),int(b[1][j])) for i,j in hits}


def update(tick):
    f,half=divmod(tick,2)
    s.frame_set(f,subframe=.5*half);bpy.context.view_layer.update()


update(2)
selected={};axes={};digit_groups={}
for r,rig in rigs.items():
    side=sides[r]
    inventory=[{"name":b.name,"parent":b.parent.name if b.parent else None,
                "deform":bool(b.bone.use_deform),"mode":b.rotation_mode} for b in rig.pose.bones]
    report["bone_audit"][r]={"side":side,"inventory":inventory,"chains":[]};save()
    # MPFB's numbered fingers use 1=thumb, 2–5=other fingers. Do not modify the thumb.
    found={}
    for b in rig.pose.bones:
        m=re.fullmatch(r"finger([1-5])[-_]?([123])\."+side,b.name,re.I)
        if m:found[(int(m[1]),int(m[2]))]=b
    assert all((i,j) in found for i in range(1,6) for j in range(1,4)),(r,"unrecognized finger naming; see audit")
    selected[r]={};axes[r]={}
    digit_groups[r]={i:{found[i,j].name for j in (1,2,3)} for i in range(1,6)}
    for i in range(2,6):
        chain=[found[i,j] for j in (1,2,3)]
        assert chain[1].parent==chain[0] and chain[2].parent==chain[1],(r,i,"not a serial chain")
        assert all(b.bone.use_deform and not b.constraints for b in chain)
        dirs=[(b.bone.tail_local-b.bone.head_local).normalized() for b in chain]
        bends=[dirs[0].cross(dirs[1]),dirs[1].cross(dirs[2])]
        axis=max(bends,key=lambda v:v.length)
        assert axis.length>.015,(r,i,"rest bend too small to determine flex axis")
        axis=axis.normalized()
        for j,b in enumerate(chain[:2]):
            selected[r][b.name]=b
            axes[r][b.name]=(b.bone.matrix_local.to_quaternion().inverted()@axis).normalized()
        report["bone_audit"][r]["chains"].append({"digit":i,"bones":[b.name for b in chain],
            "rest_bend_axis":list(axis),"local_axes":{b.name:list(axes[r][b.name]) for b in chain[:2]}})
    save()
def expression(r):
    k=objects[r].data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return {v.name:float(v.value) for v in k if v.name.startswith("!ex-")}
def hand_regions(r):
    # Assign only triangles whose three vertices all have the same dominant
    # digit group. Excludes ambiguous skin at webbing and palm junctions.
    o=objects[r];e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(e.matrix_world@v.co) for v in m.vertices])
        lookup={g.index:g.name for g in o.vertex_groups}
        labels={n:i for i,ns in digit_groups[r].items() for n in ns}
        affected={n for i in range(2,6) for n in digit_groups[r][i]}
        dominant=[];mask=[]
        for v in m.vertices:
            weights=[(float(g.weight),lookup.get(g.group,"")) for g in v.groups]
            name=max(weights,default=(0.,""))[1]
            dominant.append(labels.get(name,0))
            mask.append(any(w>1e-8 and n in affected for w,n in weights))
        dominant=np.asarray(dominant);mask=np.asarray(mask,dtype=bool)
        assert mask.sum()>20 and (~mask).sum()>100
        tri=np.array([tuple(t.vertices) for t in m.loop_triangles],dtype=np.int64)
        groups={}
        for i in range(1,6):
            ts=tri[np.all(dominant[tri]==i,axis=1)]
            # Some rigs may have a very small thumb tip segment, but each
            # digit must have a measurable surface subset.
            assert len(ts)>0,(r,i,"missing digit triangles")
            groups[i]=BVHTree.FromPolygons([Vector(v) for v in p],ts.tolist(),all_triangles=True,epsilon=0)
        counts={f"{i}-{j}":len(groups[i].overlap(groups[j])) for i in range(1,6) for j in range(i+1,6)}
        return p,mask,counts
    finally:e.to_mesh_clear()
def snapshot():
    gs={n:geometry(o) for n,o in objects.items()}
    cs={a+" vs "+b:contacts(gs[a],gs[b])[0] for a,b in pairs}
    og={r:[geometry(o) for o in oral[r]] for r in roles}
    oc={r:[contacts(gs[r],og[r][0])[0],contacts(og[r][0],og[r][1])[0],
           contacts(gs[r],og[r][1])[0]] for r in roles}
    hand={r:hand_regions(r) for r in roles}
    return gs,cs,og,oc,hand
base={};topology={}
for tick in range(2,371):
    update(tick);gs,cs,og,oc,hand=snapshot()
    expected=prior["samples"][tick-2]
    assert expected["frame"]==tick/2 and cs==expected["after"] and oc==expected["oral_after"],(tick,"baseline mismatch")
    for n,g in gs.items():
        if tick==2:topology[n]=g[3]
        assert topology[n]==g[3]
    row={"contacts":cs,"oral":oc,"hand":hand,"expr":{r:expression(r) for r in roles},
         "oral_points":{r:[g[0] for g in og[r]] for r in roles},
         "camera":s.camera.name}
    if tick%2==0:row["basis"]={r:{n:b.matrix_basis.copy() for n,b in selected[r].items()} for r in roles}
    base[tick]=row
    if tick%120==0:print("HAND_BASELINE",tick/2,flush=True)
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=24;s.cycles.use_denoising=True;s.cycles.seed=19
s.render.resolution_x=1280;s.render.resolution_y=720;s.render.resolution_percentage=100
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.render.use_file_extension=True
# Same camera and same render settings for the before/after wide frames.
def render(label,f):
    update(f*2)
    assert s.camera.name==coverage["frames"][f-1]["camera"]
    path=out/f"{label}-{f:03d}.png";s.render.filepath=str(path)
    bpy.ops.render.render(write_still=True);assert path.stat().st_size>0
    report["renders"].append({"variant":label,"frame":f});save()
# Fixed detail views, measured once from the baseline inner finger region.
# These cameras are diagnostic only and are never retained in the candidate.
detail={}
def setup_detail():
    update(186)
    original=s.camera
    matrix=original.matrix_world.copy()
    right=matrix.to_3x3().col[0].normalized()
    up=matrix.to_3x3().col[1].normalized()
    toward=matrix.to_3x3().col[2].normalized()
    B=np.array([tuple(right),tuple(up),tuple(toward)])
    for r in roles:
        points,mask,_=base[186]["hand"][r]
        p=points[mask]@B.T
        lo,hi=p.min(0),p.max(0)
        target=B.T@((lo+hi)/2)
        width=max(float(hi[0]-lo[0]),float(hi[1]-lo[1]))*1.8+.05
        detail[r]={"target":target,"scale":width,"matrix":matrix.copy(),"toward":toward.copy()}
        report.setdefault("detail_setup",{})[r]={"frame":93,"target":target.tolist(),"scale":width}
    save()
def render_detail(label):
    for r in roles:
        update(186)
        original=s.camera
        x,y=s.render.resolution_x,s.render.resolution_y
        spec=detail[r]
        data=bpy.data.cameras.new("TemporaryHandDetail_"+r)
        camera=bpy.data.objects.new(data.name,data);s.collection.objects.link(camera)
        camera.matrix_world=spec["matrix"].copy()
        camera.location=Vector(tuple(spec["target"]))+spec["toward"]*2
        data.type="ORTHO";data.ortho_scale=spec["scale"]
        path=out/f"{label}-detail-{r}.png"
        try:
            s.camera=camera;s.render.resolution_x=s.render.resolution_y=640
            bpy.context.view_layer.update()
            s.render.filepath=str(path);bpy.ops.render.render(write_still=True)
            assert path.stat().st_size>0
            report["renders"].append({"variant":label,"frame":93,"detail":r});save()
        finally:
            s.camera=original;s.render.resolution_x=x;s.render.resolution_y=y
            bpy.data.objects.remove(camera,do_unlink=True)
            bpy.data.cameras.remove(data)
setup_detail()
for f in (1,93,170,185):render("before",f)
render_detail("before")
for r,rig in rigs.items():
    update(2)
    assert rig.animation_data and rig.animation_data.action
    rig.animation_data.action=rig.animation_data.action.copy()
    for b in selected[r].values():b.rotation_mode="QUATERNION"
    previous={}
    for f in range(1,186):
        update(f*2)
        for n,b in selected[r].items():
            b.matrix_basis=base[f*2]["basis"][r][n]
            # Middle knuckle bends slightly more than proximal; inner hands only.
            angle=4 if re.search(r"[-_]?1\.[LR]$",n,re.I) else 6
            q=b.rotation_quaternion@Quaternion(axes[r][n],math.radians(angle))
            if n in previous and q.dot(previous[n])<0:q.negate()
            b.rotation_quaternion=q;previous[n]=q.copy()
            b.keyframe_insert(data_path="rotation_quaternion",frame=f,group=n)
maxima={"nonfinger_drift":0.,"oral_drift":0.,"expression_drift":0.}
motion={r:0. for r in roles}
digit_before={r:{} for r in roles};digit_after={r:{} for r in roles}
digit_peak_before={r:{} for r in roles};digit_peak_after={r:{} for r in roles}
before={a+" vs "+b:0 for a,b in pairs};after=before.copy()
def update_totals(total,peak,counts):
    for k,v in counts.items():
        total[k]=total.get(k,0)+v;peak[k]=max(peak.get(k,0),v)
def maximum_delta(a,b):
    assert a.shape==b.shape
    return float(np.linalg.norm(a-b,axis=1).max())
# Validate full-body/oral counts and independent digit subset overlap.
for tick in range(2,371):
    update(tick);gs,cs,og,oc,hand=snapshot();old=base[tick]
    assert all(gs[n][3]==topology[n] for n in names)
    assert s.camera.name==old["camera"]
    for r in roles:
        p,mask,counts=hand[r];p0,mask0,counts0=old["hand"][r]
        assert np.array_equal(mask,mask0)
        maxima["nonfinger_drift"]=max(maxima["nonfinger_drift"],maximum_delta(p[~mask],p0[~mask]))
        motion[r]=max(motion[r],maximum_delta(p[mask],p0[mask]))
        vals=expression(r);assert vals.keys()==old["expr"][r].keys()
        maxima["expression_drift"]=max(maxima["expression_drift"],*(abs(v-old["expr"][r][k]) for k,v in vals.items()))
        maxima["oral_drift"]=max(maxima["oral_drift"],*(maximum_delta(g[0],v) for g,v in zip(og[r],old["oral_points"][r])))
        update_totals(digit_before[r],digit_peak_before[r],counts0)
        update_totals(digit_after[r],digit_peak_after[r],counts)
    for k,v in cs.items():before[k]+=old["contacts"][k];after[k]+=v
    row={"frame":tick/2,"before":old["contacts"],"after":cs,"oral_before":old["oral"],"oral_after":oc,
         "digit_before":{r:old["hand"][r][2] for r in roles},"digit_after":{r:hand[r][2] for r in roles}}
    report["samples"].append(row)
    if tick%60==0:save()
report["maxima"]=maxima;report["finger_motion"]=motion
report["before_totals"]=before;report["after_totals"]=after
report["digit_totals_before"]=digit_before;report["digit_totals_after"]=digit_after
report["digit_peaks_before"]=digit_peak_before;report["digit_peaks_after"]=digit_peak_after
save()
print("HAND_RESULT",json.dumps({k:v for k,v in report.items() if k not in ("samples","bone_audit")}),flush=True)
assert len(report["samples"])==369 and all(after[a+" vs "+b]==0 for a,b in cross)
assert all(x["oral_before"]==x["oral_after"] for x in report["samples"])
assert max(maxima.values())<1e-5,maxima
assert all(after[a+" vs "+b]<=before[a+" vs "+b] for a,b in own),(before,after)
assert all(.0005<v<.04 for v in motion.values()),motion
for r in roles:
    assert all(digit_after[r][k]<=v for k,v in digit_before[r].items()),(r,digit_before[r],digit_after[r])
    assert all(digit_peak_after[r][k]<=v for k,v in digit_peak_before[r].items()),r
# Recheck conservative other-character triangle AABB for actual close-up cameras.
for row in coverage["frames"]:
    f=row["frame"];r=row["view"]
    if r=="dual":continue
    update(f*2);cam=s.camera;assert cam.name==row["camera"]
    B=np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
    cx,cy,_=B@np.array(cam.matrix_world.translation);w=float(cam.data.ortho_scale);hh=w*9/16/2
    other=next(x for x in roles if x!=r)
    for o in visible[other]:
        e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh()
        try:
            m.calc_loop_triangles()
            p=np.array([tuple(e.matrix_world@v.co) for v in m.vertices])@B.T
            t=np.array([tuple(t.vertices) for t in m.loop_triangles])
            lo=p[t].min(1);hi=p[t].max(1)
            hits=(lo[:,0]<=cx+w/2)&(hi[:,0]>=cx-w/2)&(lo[:,1]<=cy+hh)&(hi[:,1]>=cy-hh)
            assert not hits.any(),(f,o.name,"possible close-up intrusion")
        finally:e.to_mesh_clear()
report["closeup_checks"]=113
for f in (1,93,170,185):render("relaxed",f)
render_detail("relaxed")
update(2);bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"inner-hand-candidate.blend"))
report["limitations"]="Inner hands only, bounded 4/6 degree rest-bend-axis test; digit names and flex direction are rig hypotheses. Dominant-weight digit triangle subsets exclude ambiguous webbing/palm and cannot certify self-collision freedom. No thumb, previously adjusted outer hand, body motion or facial edits. Fixed diagnostic hand detail cameras removed before save. Still review pending."
report["diagnostic_pass"]=True;save()
