"""Read-only attachment diagnosis and alternative arm control trials on the frozen grounded stage.
Evaluate actual posed meshes at integer/half frames; do not author animation or save a candidate.
"""
import bpy,json,hashlib,math,itertools
from pathlib import Path
from mathutils import Vector,Quaternion
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
import numpy as np
out=Path("output").resolve();out.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
source=Path("grounded/trio-stage-grounded-diagnostic.blend")
grounded=read("grounded/report.json");audit_report=read("pose/report.json");t=read("story/timeline.json")
previous=read("arm/report.json")
assert previous["diagnostic_pass"] and not previous["full_trial_pass"] and not previous["candidate_saved"]
assert previous["selected_degrees"]=={"Alex":.75,"Emma":0.} and len(previous["samples"])==1439 and all(x["pass"] for x in previous["samples"])
assert previous["source_blend_sha256"]==sha(source) and previous["grounded_report_sha256"]==sha("grounded/report.json") and previous["pose_report_sha256"]==sha("pose/report.json")
assert previous["timeline_sha256"]==sha("story/timeline.json") and previous["audio_sha256"]==sha("story/dialogue.wav")
assert grounded["diagnostic_pass"] and grounded["candidate_saved"] and grounded["sample_count"]==grounded["exact_reloaded_state_matches"]==grounded["dental_regression_samples"]==1439
assert sha(source)==sha(bpy.data.filepath)==grounded["blend_sha256"]==audit_report["source_blend_sha256"]
assert audit_report["diagnostic_pass"] and audit_report["sample_count"]==1439 and audit_report["placement_report_sha256"]==sha("grounded/report.json")
assert sha("story/timeline.json")==grounded["timeline_sha256"]==audit_report["timeline_sha256"]
assert sha("story/dialogue.wav")==grounded["audio_sha256"]==audit_report["audio_sha256"]
assert not any(grounded[k] for k in ("ready_for_render","visual_acceptance","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived"))
assert not any(audit_report[k] for k in ("candidate_saved","ready_for_render","visual_acceptance","motion_naturalness_approved","phoneme_sync_verified","original_rigidity_gate_pass"))
assert len(audit_report["images"])==7
for im in audit_report["images"]:
    p=Path("pose")/im["file"];assert sha(p)==im["sha256"] and p.stat().st_size==im["bytes"]
s=bpy.context.scene;roles=("Alex","Emma");labels=roles+("Pip",)
assert t["frames"]==720 and [x["role"] for x in t["lines"]]==["Alex","Emma","Pip"]*2
old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
new={r:bpy.data.objects[r+".independent_dental_diagnostic"] for r in roles}
assert all(o.hide_render for o in old.values()) and all(not o.hide_render for o in new.values())
bounds_cache={};vertices_cache={};triangles_cache={};polygon_cache={}
attachment_names={"Alex.male_casualsuit01","Emma.female_casualsuit01","Alex.short01","Emma.long01"}
def geom(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        f=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
        bounds_cache[o.name]=(p.min(0),p.max(0))
        vertices_cache[o.name]=p;triangles_cache[o.name]=f
        if o.name in attachment_names:
            polygon_cache[o.name]=state_hash([list(poly.vertices) for poly in m.polygons])
        return hashlib.sha256(p.tobytes()+f.tobytes()).hexdigest()
    finally:ev.to_mesh_clear()

camera_names=("Layout.TrioWide","Layout.AlexSolo","Layout.EmmaSolo","Layout.PipSolo")
mesh_names=sorted(o.name for o in s.objects if o.type=="MESH" and (not o.hide_render or o.name.startswith("Robot.") or o in old.values()))
assert len(mesh_names)==47,(len(mesh_names),mesh_names)
light_names=sorted(o.name for o in s.objects if o.type=="LIGHT")
assert light_names
def mat_slots(o):
    return [m.name if m else None for m in o.data.materials]
def matrix(o):
    return np.array(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world).tolist()
def full_state(tick,advance=True):
    f,h=divmod(tick,2)
    if advance:s.frame_set(f,subframe=.5*h)
    bpy.context.view_layer.update()
    expected=grounded["samples"][tick-2]
    assert expected["frame"]==tick/2 and s.camera.name==t["cues"][f-1]["camera"]
    meshes={}
    for n in mesh_names:
        o=bpy.data.objects[n]
        # Source teeth are hidden backups. Their unchanged data and transform
        # are checked; render-visible geometry and all robot meshes use the
        # actual evaluated coordinates. Hidden backups remain render-hidden.
        if n in {x.name for x in old.values()}:
            assert o.hide_render
        row={"hash":geom(o),"matrix":matrix(o),"hide_render":bool(o.hide_render),"hide_view":bool(o.hide_get())}
        if n not in {x.name for x in new.values()}:
            row["materials"]=mat_slots(o)
            row["face_material_hash"]=hashlib.sha256(np.array([p.material_index for p in o.data.polygons],dtype=np.int32).tobytes()).hexdigest()
        meshes[n]=row
    cameras={n:{"matrix":matrix(bpy.data.objects[n]),"type":bpy.data.objects[n].data.type,
        "ortho_scale":float(bpy.data.objects[n].data.ortho_scale),"shift":[float(bpy.data.objects[n].data.shift_x),float(bpy.data.objects[n].data.shift_y)],
        "clip":[float(bpy.data.objects[n].data.clip_start),float(bpy.data.objects[n].data.clip_end)]} for n in camera_names}
    lights={n:{"matrix":matrix(bpy.data.objects[n]),"energy":float(bpy.data.objects[n].data.energy),"color":list(bpy.data.objects[n].data.color),
        "type":bpy.data.objects[n].data.type,"hide_render":bool(bpy.data.objects[n].hide_render)} for n in light_names}
    visible_names=sorted(o.name for o in s.objects if o.type=="MESH" and not o.hide_render)
    assert len(visible_names)==43 and [n for n in visible_names if n.startswith("Robot.Mouth.")]==["Robot.Mouth."+t["cues"][f-1]["robot_state"]]
    return {"meshes":meshes,"cameras":cameras,"lights":lights,"visible":visible_names,"camera":s.camera.name}
def state_hash(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def group(n):
    return "Pip" if n.startswith("Robot.") else next((r for r in roles if n.startswith(r)),None)
def floor_bvh():
    o=bpy.data.objects["Trio.StudioFloor"].evaluated_get(bpy.context.evaluated_depsgraph_get());m=o.to_mesh()
    try:
        m.calc_loop_triangles()
        p=[o.matrix_world@v.co for v in m.vertices]
        return BVHTree.FromPolygons(p,[tuple(f.vertices) for f in m.loop_triangles],all_triangles=True,epsilon=0),max(v.z for v in p)
    finally:o.to_mesh_clear()
def floor_height(tree,x,y,top):
    p,n,i,d=tree.ray_cast(Vector((float(x),float(y),top+1)),Vector((0,0,-1)),2)
    assert i is not None and n.z>.99 and abs(p.z-top)<1e-5,(x,y,top,"no planar support")
    return float(p.z)
def bounds(p):
    return {"min":p.min(0).tolist(),"max":p.max(0).tolist()}
def contacts(p,tree,top):
    # Geometry proxy: lowest actual visible vertex per lateral half, not
    # a labeled foot bone or an anatomical contact/pressure measurement.
    mid=float((p[:,0].min()+p[:,0].max())/2)
    result={}
    for name,mask in (("low_x",p[:,0]<mid),("high_x",p[:,0]>=mid)):
        q=p[mask];assert len(q)
        v=q[np.argmin(q[:,2])]
        floor=floor_height(tree,v[0],v[1],top)
        result[name]={"vertex":v.tolist(),"floor_z":floor,"clearance":float(v[2]-floor)}
    return result

cams={n:bpy.data.objects[n] for n in camera_names}
def config(o):return {"matrix":np.array(o.matrix_world).tolist(),"ortho_scale":float(o.data.ortho_scale)}
def project(p,c):
    M=np.array(c["matrix"]);q=(p-M[:3,3])@M[:3,:3];w=c["ortho_scale"]
    return np.column_stack((.5+q[:,0]/w,.5+q[:,1]/(w*9/16),-q[:,2]))
def clip(q,n):return bool((q[:,2]>cams[n].data.clip_start).all() and (q[:,2]<cams[n].data.clip_end).all())
def lazy(p,t):return [p,t,p.min(0),p.max(0),None]
def hits(a,b):
    if np.any(a[3]<b[2]) or np.any(b[3]<a[2]):return 0
    for x in (a,b):
        if x[4] is None:x[4]=BVHTree.FromPolygons([Vector(v) for v in x[0]],x[1].tolist(),all_triangles=True,epsilon=0)
    return len(a[4].overlap(b[4]))
def ndc(p,o):
    if o.data.type=="ORTHO" and abs(o.data.shift_x)<1e-12 and abs(o.data.shift_y)<1e-12:
        q=project(p,config(o));ref=world_to_camera_view(s,o,Vector(p[0]))
        if abs(ref.x-q[0,0])<1e-5 and abs(ref.y-q[0,1])<1e-5:
            assert clip(q,o.name);return q[:,:2]
    q=np.array([tuple(world_to_camera_view(s,o,Vector(v))) for v in p])
    assert (q[:,2]>o.data.clip_start).all() and (q[:,2]<o.data.clip_end).all()
    return q[:,:2]
def xy_margin(q):return float(min(q.min(),1-q.max()))
# All original hashes are verified before moving actors/cameras. To avoid
# matrix round trips, validate original cameras only once, then compare
# exact original mesh/light states per sample via the frozen report.

# Stable material signature: vector defaults must not include memory addresses.
def material_signature():
    result={}
    for r,o in new.items():
        assert [m.name for m in o.data.materials]==["Diagnostic.ivory","Diagnostic.support"]
        assert sum(p.material_index==0 for p in o.data.polygons)==3224 and sum(p.material_index==1 for p in o.data.polygons)==768
        mats=[]
        for m in o.data.materials:
            n=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
            vals=[]
            for i in n.inputs:
                if not hasattr(i,"default_value"):continue
                v=i.default_value
                if not isinstance(v,(float,int,bool,str)):v=list(v)
                vals.append((i.name,v,bool(i.is_linked)))
            mats.append((m.name,vals))
        result[r]=(hashlib.sha256(np.array([p.material_index for p in o.data.polygons],dtype=np.int32).tobytes()).hexdigest(),mats)
    return result
material_before=material_signature()
bodies={r:bpy.data.objects[r] for r in roles}
rigs={r:next(m.object for m in bodies[r].modifiers if m.type=="ARMATURE") for r in roles}
clothes={"Alex":"Alex.male_casualsuit01","Emma":"Emma.female_casualsuit01"}
hair={"Alex":"Alex.short01","Emma":"Emma.long01"}
upper={r:rigs[r].pose.bones["upperarm01."+("R" if r=="Alex" else "L")] for r in roles}
lower={r:rigs[r].pose.bones["lowerarm01."+("R" if r=="Alex" else "L")] for r in roles}
report={"diagnostic_pass":False,"candidate_saved":False,"ready_for_render":False,"visual_acceptance":False,"motion_naturalness_approved":False,
 "new_asset_accepted":False,"original_rigidity_gate_pass":False,"original_zero_overlap_gate_waived":False,
 "source_blend_sha256":sha(source),"grounded_report_sha256":sha("grounded/report.json"),"pose_report_sha256":sha("pose/report.json"),
 "timeline_sha256":sha("story/timeline.json"),"audio_sha256":sha("story/dialogue.wav"),"prior_arm_report_sha256":sha("arm/report.json"),"attachment_reproduction":[],"control_metadata":[],"trials":[],"samples":[],"images":[]}
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
s.frame_set(1);bpy.context.view_layer.update()
axes={};groupids={};masks={};affected_names={}
def weight_mask(r):
    ev=bodies[r].evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=ev.to_mesh()
    try:
        z=np.array([any(x.group in groupids[r] and x.weight>1e-8 for x in v.groups) for v in mesh.vertices],dtype=bool)
        assert z.sum()>20 and (~z).sum()>100
        return z
    finally:ev.to_mesh_clear()
def weight_stats(mesh,obj,names):
    by_index={g.index:g.name for g in obj.vertex_groups if g.name in names}
    counts={n:0 for n in by_index.values()};peak={n:0. for n in counts}
    affected=0
    for v in mesh.vertices:
        active=False
        for g in v.groups:
            if g.group in by_index and g.weight>1e-8:
                k=by_index[g.group];counts[k]+=1;peak[k]=max(peak[k],float(g.weight));active=True
        affected+=int(active)
    return {"vertex_count":len(mesh.vertices),"affected_vertex_count":affected,
            "groups":{n:{"count":c,"max_weight":peak[n]} for n,c in counts.items() if c}}
def attachment_info(name,r):
    o=bpy.data.objects[name]
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        return {"name":name,"parent":o.parent.name if o.parent else None,
                "modifiers":[{"name":x.name,"type":x.type,"target":getattr(getattr(x,"object",None),"name",None),"show_viewport":x.show_viewport,"show_render":x.show_render} for x in o.modifiers],
                "source_polygons":len(o.data.polygons),"evaluated_polygons":len(m.polygons),
                "source_weights":weight_stats(o.data,o,affected_names[r]),
                "evaluated_weights":weight_stats(m,o,affected_names[r])}
    finally:ev.to_mesh_clear()
def configure(r,name):
    s.frame_set(1);bpy.context.view_layer.update()
    rig=rigs[r];p=rig.pose.bones[name]
    assert p.bone.use_deform and not p.constraints and p!=lower[r] and p.name!="head"
    upper[r]=p
    world=rig.matrix_world@p.matrix
    direction=(rig.matrix_world@p.tail-rig.matrix_world@p.head).normalized()
    toward=cams["Layout.TrioWide"].matrix_world.to_3x3().col[2].normalized()
    axis=direction.cross(toward);assert axis.length>.1
    axes[r]=(world.to_quaternion().inverted()@axis.normalized()).normalized()
    affected={p.name}|{x.name for x in p.children_recursive};affected_names[r]=affected
    assert "head" not in affected
    groupids[r]={x.index for x in bodies[r].vertex_groups if x.name in affected}
    assert groupids[r]
    masks[r]=weight_mask(r)
    return {"role":r,"bone":name,"protected_existing_forearm":lower[r].name,"axis":list(axes[r]),
            "affected_bones":sorted(affected),"body_mask_vertices":int(masks[r].sum()),
            "attachments":[attachment_info(n,r) for n in (clothes[r],hair[r])]}
report["control_metadata"].append(configure("Alex","upperarm01.R"))
report["control_metadata"].append(configure("Emma","upperarm01.L"));save()
def rotation_channel(p):
    if p.rotation_mode=="QUATERNION":return p.rotation_quaternion.copy()
    if p.rotation_mode=="AXIS_ANGLE":return tuple(p.rotation_axis_angle)
    return p.rotation_euler.copy()
def restore(p,v):
    if p.rotation_mode=="QUATERNION":p.rotation_quaternion=v
    elif p.rotation_mode=="AXIS_ANGLE":p.rotation_axis_angle=v
    else:p.rotation_euler=v
def apply_rotation(p,axis,deg,original):
    if not deg:return
    if p.rotation_mode=="QUATERNION":q=original.copy()
    elif p.rotation_mode=="AXIS_ANGLE":q=Quaternion(Vector(original[1:]),original[0])
    else:q=original.to_quaternion()
    q=q@Quaternion(axis,math.radians(deg))
    if p.rotation_mode=="QUATERNION":p.rotation_quaternion=q
    elif p.rotation_mode=="AXIS_ANGLE":
        a,h=q.to_axis_angle();p.rotation_axis_angle=(h,*a)
    else:p.rotation_euler=q.to_euler(p.rotation_mode,original)
def envelope(r,f):
    for line in t["lines"]:
        lo,hi=line["start"],line["end"]
        if line["role"]==r and lo<f<hi:return math.sin(math.pi*(f-lo)/(hi-lo))**2
    return 0.
def expr():
    dg=bpy.context.evaluated_depsgraph_get()
    return {r:{k.name:float(k.value) for k in bodies[r].data.shape_keys.evaluated_get(dg).key_blocks} for r in roles}
def head_mats():return {r:np.array(rigs[r].matrix_world@rigs[r].pose.bones["head"].matrix) for r in roles}
def lower_rotations():return {r:tuple(rotation_channel(lower[r])) for r in roles}
def lazy_cache(n):return lazy(vertices_cache[n],triangles_cache[n])
def own_counts():
    return {r:{n:hits(lazy_cache(r),lazy_cache(n)) for n in (clothes[r],hair[r])} for r in roles}
def base(tick):
    st=full_state(tick)
    assert state_hash(st)==grounded["samples"][tick-2]["candidate_hash"],(tick,"frozen drift")
    assert all(np.array_equal(weight_mask(r),masks[r]) for r in roles)
    return st,{n:vertices_cache[n] for n in mesh_names},{n:triangles_cache[n] for n in mesh_names},dict(polygon_cache),own_counts(),expr(),head_mats(),lower_rotations()
def assess(tick,amps,baseline):
    st,vertices0,triangles0,polygons0,own0,face0,head0,lower0=baseline
    oldrot={r:rotation_channel(upper[r]) for r in roles}
    angles={r:float(amps.get(r,0.)*envelope(r,tick/2)) for r in roles}
    try:
        for r in roles:apply_rotation(upper[r],axes[r],angles[r],oldrot[r])
        after=full_state(tick,advance=False)
        assert all(st[k]==after[k] for k in ("cameras","lights","visible","camera"))
        assert expr()==face0 and lower_rotations()==lower0 and material_signature()==material_before
        protected_differences=[]
        for n in mesh_names:
            x=dict(st["meshes"][n]);y=dict(after["meshes"][n])
            r=group(n)
            if r in roles and angles[r] and n in (r,clothes[r]) and np.array_equal(triangles0[n],triangles_cache[n]) and (n not in attachment_names or polygons0[n]==polygon_cache[n]):
                x.pop("hash");y.pop("hash")
            if x!=y:
                a=vertices0[n];q=vertices_cache[n]
                same_shape=a.shape==q.shape
                protected_differences.append({"mesh":n,"fields":sorted(k for k in x if x[k]!=y[k]),
                    "polygon_connectivity_equal":polygons0[n]==polygon_cache[n] if n in attachment_names else None,
                    "triangle_set_equal":sorted(map(tuple,np.sort(triangles0[n],axis=1)))==sorted(map(tuple,np.sort(triangles_cache[n],axis=1))),
                    "triangle_count_before":len(triangles0[n]),"triangle_count_after":len(triangles_cache[n]),
                    "topology_equal":bool(np.array_equal(triangles0[n],triangles_cache[n])),
                    "max_vertex_displacement":float(np.linalg.norm(q-a,axis=1).max()) if same_shape else None})
        protected=not protected_differences
        if not protected:
            print("TRIO_ARM_PROTECTED_REJECT",tick/2,json.dumps(protected_differences),flush=True)
        motion={};non_target=0.;head_error=0.
        for r in roles:
            assert np.array_equal(weight_mask(r),masks[r])
            delta=np.linalg.norm(vertices_cache[r]-vertices0[r],axis=1)
            motion[r]=float(delta.max())
            non_target=max(non_target,float(delta[~masks[r]].max()))
            head_error=max(head_error,float(np.abs(head_mats()[r]-head0[r]).max()))
        groups={r:{n:lazy_cache(n) for n in after["visible"] if group(n)==r} for r in labels}
        assert [len(groups[r]) for r in labels]==[8,8,25]
        cross=0;checks=0
        for a,b in itertools.combinations(groups,2):
            for x,y in itertools.product(groups[a].values(),groups[b].values()):checks+=1;cross+=hits(x,y)
        assert checks==464
        environment=[lazy_cache(n) for n in ("Trio.StudioFloor","Trio.StudioBackdrop")]
        env_hits=sum(hits(g,e) for x in groups.values() for g in x.values() for e in environment)
        floor_tree,top=floor_bvh()
        points={r:np.concatenate([g[0] for g in groups[r].values()]) for r in labels}
        contact={r:contacts(p,floor_tree,top) for r,p in points.items()}
        oral={}
        for r in roles:
            g=groups[r];a,b,u=g[r],g[new[r].name],g[r+".story_tongue"]
            oral[r]=[hits(a,b),hits(b,u),hits(a,u)]
        own=own_counts()
        hp=np.concatenate([points[r] for r in roles]);rp=points["Pip"]
        wm=xy_margin(ndc(np.concatenate([hp,rp]),cams["Layout.TrioWide"]))
        pm=xy_margin(ndc(rp,cams["Layout.PipSolo"]))
        intr=float(ndc(hp,cams["Layout.PipSolo"])[:,0].max())
        close=None;close_ok=True
        if s.camera.name in ("Layout.AlexSolo","Layout.EmmaSolo"):
            r="Alex" if s.camera.name=="Layout.AlexSolo" else "Emma"
            close=xy_margin(ndc(np.concatenate([groups[r][new[r].name][0],groups[r][r+".story_tongue"][0]]),s.camera))
            q=ndc(rp,s.camera);close_ok=bool(close>.035 and (q[:,0].min()>1 or q[:,0].max()<0 or q[:,1].min()>1 or q[:,1].max()<0))
        own_ok=all(own[r][n]<=own0[r][n] for r in roles for n in own[r])
        gate=bool(protected and cross==env_hits==0 and all(x==[0,0,0] for x in oral.values()) and own_ok and non_target<1e-5 and head_error<1e-5 and all(0<=v["clearance"]<=.002 for z in contact.values() for v in z.values()) and wm>.035 and pm>.035 and intr<-.01 and close_ok and all(motion[r]<.06 for r in roles))
        return {"frame":tick/2,"angles":angles,"motion":motion,"non_target_drift":non_target,"head_matrix_drift":head_error,
            "cross_pair_checks":checks,"cross_triangle_pairs":cross,"environment_triangle_pairs":env_hits,"raw_oral":oral,
            "protected_mesh_pass":protected,"protected_differences":protected_differences,
            "own_contacts_before":own0,"own_contacts_after":own,"own_contact_pass":own_ok,"contacts":contact,
            "wide_margin":wm,"pip_margin":pm,"pip_human_max_x":intr,"mouth_margin":close,"closeup_pass":close_ok,"pass":gate}
    finally:
        for r in roles:restore(upper[r],oldrot[r])
        bpy.context.view_layer.update()
        assert state_hash(full_state(tick,advance=False))==state_hash(st),(tick,"restore drift")
# Reproduce known rejected poses, retaining original gates and exposing
# polygon connectivity independently of evaluated triangle indices.
for r,amp,f in (("Alex",3.,47),("Emma",.75,159),("Emma",3.,159)):
    prev=next(z for z in previous["trials"] if z["role"]==r and z["amplitude"]==amp)
    expected=next(x for x in prev["rows"] if x["frame"]==f)
    row=assess(2*f,{r:amp},base(2*f))
    assert not expected["pass"] and not row["pass"]
    assert {x["mesh"] for x in row["protected_differences"]}=={x["mesh"] for x in expected["protected_differences"]}
    report["attachment_reproduction"].append({"role":r,"amplitude":amp,"row":row})
    save()
# Keep the independently measured Alex amplitude; screen Emma's alternate
# controls without relaxing hair or garment protection.
selected={"Alex":.75,"Emma":0.}
selected_bones={"Alex":"upperarm01.R","Emma":None}
ticks=sorted({2*int(round(x["start"]+(x["end"]-x["start"])*a)) for x in t["lines"] if x["role"]=="Emma" for a in (.25,.5,.75)})
assert len(ticks)==6
eligible=[]
for name in ("upperarm02.L","upperarm02.R","lowerarm01.R"):
    report["control_metadata"].append(configure("Emma",name));save()
    for amp in (.75,1.5):
        rows=[assess(tick,{"Emma":amp},base(tick)) for tick in ticks]
        peak=max(x["motion"]["Emma"] for x in rows)
        ok=all(x["pass"] for x in rows) and peak>.001
        report["trials"].append({"role":"Emma","bone":name,"amplitude":amp,"rows":rows,"peak_motion":peak,"pass":ok})
        if ok:eligible.append((peak,name,amp))
        save()
# Prefer larger actual measured displacement among passing controls, not
# a larger nominal angle. No claim of aesthetic improvement from this score.
if eligible:
    _,name,amp=max(eligible)
    selected["Emma"]=amp;selected_bones["Emma"]=name
    configure("Emma",name)
report["selected_degrees"]=selected;report["selected_bones"]=selected_bones;save()
if selected["Emma"]:
    for tick in range(2,1441):
        row=assess(tick,selected,base(tick));report["samples"].append(row)
        if tick%120==0:save();print("TRIO_ALTERNATE_ARM",tick/2,flush=True)
    assert len(report["samples"])==1439
report["full_trial_pass"]=bool(selected["Emma"] and len(report["samples"])==1439 and all(x["pass"] for x in report["samples"]))
# Only a fully screened pair gets 4 paired wide stills at speaking midpoints.
# Wide override is diagnostic only, not a change to director cuts.
if report["full_trial_pass"]:
    s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=32;s.cycles.use_denoising=True
    s.cycles.seed=173;s.cycles.use_animated_seed=False
    s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
    s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.render.image_settings.color_depth="8";s.render.film_transparent=False
    for line in t["lines"]:
        r=line["role"]
        if r not in roles:continue
        f=int(round((line["start"]+line["end"])/2));tick=2*f
        st=base(tick)[0];camera=s.camera
        for mode in ("baseline","trial"):
            orig={r:rotation_channel(upper[r]) for r in roles}
            try:
                if mode=="trial":
                    for role in roles:apply_rotation(upper[role],axes[role],selected[role]*envelope(role,f),orig[role])
                before=state_hash(full_state(tick,advance=False))
                s.camera=cams["Layout.TrioWide"]
                p=out/f"{r}-{f:03d}-{mode}.png";s.render.filepath=str(p);bpy.ops.render.render(write_still=True)
                s.camera=camera
                assert state_hash(full_state(tick,advance=False))==before
                report["images"].append({"role":r,"frame":f,"mode":mode,"file":p.name,"bytes":p.stat().st_size,"sha256":sha(p)})
            finally:
                s.camera=camera
                for role in roles:restore(upper[role],orig[role])
                bpy.context.view_layer.update()
                assert state_hash(full_state(tick,advance=False))==state_hash(st)
            save()
assert sha(source)==report["source_blend_sha256"] and sha("story/timeline.json")==report["timeline_sha256"] and sha("story/dialogue.wav")==report["audio_sha256"]
report.update({"diagnostic_pass":True,"sample_count":len(report["samples"]),"image_count":len(report["images"]),
 "limitations":"Temporary actual pose evaluation, not keyed animation. Alex retains the 0.75 degree outer upper-arm trial; Emma alternative upperarm02.L/R or lowerarm01.R tested in temporary poses on her own speaking turns. Existing forearm keys, head, facial channels, dental meshes and all other mesh states protected. Source and evaluated weights plus polygon/triangle identities are reported as diagnostic evidence, not proof of a causal rig defect. No asset weights or triangulation changed. Exact dental geometry inherited from frozen source, raw oral intersections recomputed. Counts do not prove all body self-collisions, continuous clearance, naturalness or phoneme/audio approval. Strict per-sample clothing/hair contact nonincrease and exact protected mesh equality may reject all candidates. Protected drift is explicitly recorded as candidate rejection, never eligible, with affected mesh, differing fields, topology equality and maximum vertex displacement; source restoration remains a hard assertion. No saved blend or production approval."})
save()
print("TRIO_ARM_RESULT",json.dumps({k:v for k,v in report.items() if k not in ("samples","trials")}),flush=True)
