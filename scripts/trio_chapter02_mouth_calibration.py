"""Acoustic-anchor calibration on the actual frozen mouth/teeth/tongue rig.
Temporary candidate transfers only; never publish a new bound scene here."""
import bpy,json,hashlib,math,itertools,sys
from pathlib import Path
from mathutils import Vector,Quaternion,Matrix
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
import numpy as np
out=Path("output").resolve();out.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
source=Path("body/output/trio-chapter02-body-preview.blend")
grounded=read("body/output/report.json")
alignment=read("alignment/output/alignment-report.json")
t=read("body/output/motion-schedule.json")
events=read("alignment/output/phoneme-events.json")
assert sha(source)==sha(bpy.data.filepath)==grounded["blend_sha256"]
assert grounded["diagnostic_pass"] and grounded["preview_only"] and grounded["exact_reloaded_state_matches"]==1439
assert alignment["diagnostic_pass"] and alignment["forced_alignment_generated"] and alignment["source_verified"]
assert not alignment["phoneme_sync_verified"] and not alignment["original_full_audio_restored"]
assert sha("alignment/output/phoneme-events.json")==alignment["phoneme_events_sha256"]
assert sha("alignment/output/dialogue.wav")==alignment["source_audio_sha256"]
assert sha("body/output/motion-schedule.json")==alignment["source_schedule_sha256"]
assert len(events["phone_events"])==113 and len(events["bilabial_closures"])==9
s=bpy.context.scene;roles=("Alex","Emma");labels=roles+("Pip",)
assert [x["frame"] for x in grounded["samples"]]==[1+i*.5 for i in range(1439)]
old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
new={r:bpy.data.objects[r+".independent_dental_diagnostic"] for r in roles}
assert all(o.hide_render for o in old.values()) and all(not o.hide_render for o in new.values())
bounds_cache={};vertices_cache={};triangles_cache={};polygon_cache={}
# Capture actual evaluated local coordinates and actual evaluated affine
# matrices, not an idealized head transform or source mesh coordinates.
oral_names={r+suffix for r in roles for suffix in (".independent_dental_diagnostic",".story_tongue")}
oral_local_cache={};oral_matrix_cache={};oral_precise_cache={}
attachment_names={"Alex.male_casualsuit01","Emma.female_casualsuit01","Alex.short01","Emma.long01"}
def geom(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        f=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
        if o.name in oral_names:
            local=np.array([tuple(v.co) for v in m.vertices],dtype=np.float64)
            mat=np.array(ev.matrix_world,dtype=np.float64)
            precise=local@mat[:3,:3].T+mat[:3,3]
            assert float(np.abs(precise-p).max())<2e-6,(o.name,"world reconstruction mismatch")
            oral_local_cache[o.name]=local;oral_matrix_cache[o.name]=mat;oral_precise_cache[o.name]=precise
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

MOUTH=("!ex-jawOpen","!ex-mouthClose","!ex-mouthPucker","!ex-mouthFunnel","!ex-mouthSmileLeft","!ex-mouthSmileRight")
CORRECTIVE="Corrective_mouthClose_jaw"
WEIGHT=np.array([4.,3.,2.,1.5,1.,1.])
report={"diagnostic_pass":False,"candidate_saved":False,"scene_retargeted":False,
        "phoneme_sync_verified":False,"lip_contact_verified":False,"listening_verified":False,
        "visual_acceptance":False,"ready_for_render":False,"original_full_audio_restored":False,
        "source_blend_sha256":sha(source),"source_alignment_report_sha256":sha("alignment/output/alignment-report.json"),
        "source_audio_sha256":alignment["source_audio_sha256"],"samples_scanned":0,"anchors":[],"images":[]}
def save():(out/"calibration-report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
oral_objects={r:(new[r],bpy.data.objects[r+".story_tongue"]) for r in roles}
def keys(o):return o.data.shape_keys
def evaluated(o):
    return keys(o).evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
def face_values(r):return {k.name:float(k.value) for k in evaluated(bodies[r])}
def mouth(r):return np.array([float(evaluated(bodies[r])[n].value) for n in MOUTH])
def sparse(o):return {k.name:float(k.value) for k in evaluated(o) if k.name!="Basis" and abs(float(k.value))>1e-12}
def set_sparse(o,row):
    for k in keys(o).key_blocks:
        if k.name!="Basis" and (k.name in row or abs(float(k.value))>1e-12):k.value=row.get(k.name,0.)
def rig_pose():
    return {o.name:{"world":np.array(o.matrix_world).tolist(),"bones":{p.name:np.array(p.matrix).tolist() for p in o.pose.bones}} for o in s.objects if o.type=="ARMATURE"}
def own_counts():
    return {r:{n:hits(lazy(vertices_cache[r],triangles_cache[r]),lazy(vertices_cache[n],triangles_cache[n])) for n in (clothes[r],hair[r])} for r in roles}
def attachment_counts():
    return {n:{"body":hits(lazy(vertices_cache[r],triangles_cache[r]),lazy(vertices_cache[n],triangles_cache[n])),
               "eye":hits(lazy(vertices_cache[r+".high-poly"],triangles_cache[r+".high-poly"]),lazy(vertices_cache[n],triangles_cache[n]))}
            for r in roles for n in (r+".eyelashes01",r+".eyebrow001") if n in mesh_names}
def restore(tick):
    f,h=divmod(tick,2);s.frame_set(f,subframe=.5*h);bpy.context.view_layer.update()
def coords(block):
    data=np.empty(len(block.data)*3,dtype=np.float32);block.data.foreach_get("co",data)
    return data.reshape(-1,3).astype(np.float64)
def body_mask(r):
    k=keys(bodies[r]).key_blocks; basis=coords(k["Basis"])
    names=list(MOUTH)+([CORRECTIVE] if k.get(CORRECTIVE) else [])
    assert all(k.get(n) for n in MOUTH)
    return np.any(np.stack([np.linalg.norm(coords(k[n])-coords(k[n].relative_key),axis=1)>1e-8 for n in names]),axis=0)
# The body has topology-changing evaluated modifiers. Propagate a
# temporary binary source-support group through the actual modifier stack
# instead of indexing the evaluated mesh with base shape-key indices.
# This group is never a rig weight, is not saved, and is removed after use.
source_masks={r:body_mask(r) for r in roles}
tag="__trio_mouth_support_probe_54"
def original_weight_hash(o,excluded=None):
    groups=[(g.index,g.name,g.lock_weight) for g in o.vertex_groups if g.name!=excluded]
    ids={i for i,_,_ in groups}
    rows=[[(g.group,float(g.weight)) for g in v.groups if g.group in ids] for v in o.data.vertices]
    return state_hash([groups,rows])
def evaluated_support(r):
    o=bodies[r];g=o.vertex_groups[tag]
    dg=bpy.context.evaluated_depsgraph_get()
    ev=o.evaluated_get(dg);m=ev.to_mesh(preserve_all_data_layers=True,depsgraph=dg)
    try:
        assert len(m.vertices)==len(vertices_cache[r]),(r,"evaluated support length",len(m.vertices),len(vertices_cache[r]))
        assert ev.vertex_groups.get(tag) is not None and ev.vertex_groups[tag].index==g.index
        weights=np.array([next((float(x.weight) for x in v.groups if x.group==g.index),0.) for v in m.vertices])
        assert np.isfinite(weights).all() and (weights>=0).all() and (weights<=1.000001).all()
        # Compare the actual evaluated vertex and triangle ordering, not
        # just counts: preserve_all_data_layers may not reorder vertices.
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        f=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
        assert np.array_equal(p,vertices_cache[r]) and np.array_equal(f,triangles_cache[r]),(r,"support evaluation reordered geometry")
        return weights>0,hashlib.sha256(weights.tobytes()).hexdigest()
    finally:ev.to_mesh_clear()
st=full_state(2);assert state_hash(st)==grounded["samples"][0]["candidate_hash"]
weights_before={r:original_weight_hash(bodies[r]) for r in roles}
report["binding"]={}
for r in roles:
    o=bodies[r]
    assert keys(o).use_relative and all(keys(q) and keys(q).use_relative for q in oral_objects[r])
    assert len(source_masks[r])==len(o.data.vertices) and source_masks[r].any()
    assert tag not in o.vertex_groups
    assert all(tag not in p.name for rig in rigs.values() for p in rig.pose.bones)
    # Do not permit a pre-existing modifier or shape key to reference the
    # temporary group, even though the name is intentionally unique.
    for m in o.modifiers:
        for prop in m.bl_rna.properties:
            if prop.type=="STRING" and "vertex_group" in prop.identifier:
                assert getattr(m,prop.identifier)!=tag
    assert all(k.vertex_group!=tag for k in keys(o).key_blocks)
    g=o.vertex_groups.new(name=tag)
    assert g.name==tag and g.index==len(o.vertex_groups)-1
    g.add(np.flatnonzero(source_masks[r]).tolist(),1.,"REPLACE")
    assert original_weight_hash(o,tag)==weights_before[r]
    report["binding"][r]={"mouth_keys":list(MOUTH),"corrective_present":bool(keys(o).key_blocks.get(CORRECTIVE)),
                          "source_vertex_count":len(source_masks[r]),"source_mouth_mask_vertices":int(source_masks[r].sum()),
                          "source_mouth_mask_sha256":hashlib.sha256(source_masks[r].tobytes()).hexdigest(),
                          "original_weight_sha256":weights_before[r],
                          "modifier_stack":[{"name":m.name,"type":m.type,"show_viewport":bool(m.show_viewport),"show_render":bool(m.show_render)} for m in o.modifiers],
                          "oral_objects":[q.name for q in oral_objects[r]]}
save()
assert state_hash(full_state(2))==state_hash(st),"support group changed frozen geometry"
masks={};support_hashes={}
for r in roles:
    masks[r],support_hashes[r]=evaluated_support(r)
    assert masks[r].any() and (~masks[r]).any(),(r,"evaluated mask empty or covers entire body")
    report["binding"][r].update(evaluated_vertex_count=len(masks[r]),
         mouth_mask_vertices=int(masks[r].sum()),mouth_mask_sha256=hashlib.sha256(masks[r].tobytes()).hexdigest(),
         evaluated_support_weight_sha256=support_hashes[r],support_mapping="temporary binary vertex group propagated through evaluated modifiers")
save()
# The donor library consists only of source frames whose full geometry has
# already passed stage 52; independently reproduce every source hash.
library={r:[] for r in roles}
for tick in range(2,1441):
    st=full_state(tick);assert state_hash(st)==grounded["samples"][tick-2]["candidate_hash"],(tick,"source hash")
    for r in roles:
        mask,h=evaluated_support(r)
        assert np.array_equal(mask,masks[r]) and h==support_hashes[r],(r,tick,"support mapping drift")
        v=mouth(r);assert np.isfinite(v).all()
        library[r].append({"tick":tick,"mouth":v.tolist(),"corrective":face_values(r).get(CORRECTIVE),
                            "oral":[sparse(o) for o in oral_objects[r]],
                            "oral_local_hash":[hashlib.sha256(oral_local_cache[o.name].tobytes()).hexdigest() for o in oral_objects[r]],
                            "oral_local":[oral_local_cache[o.name].astype(np.float32) for o in oral_objects[r]]})
    report["samples_scanned"]+=1
    if tick%120==0:save();print("TRIO_MOUTH_LIBRARY",tick/2,flush=True)
ranges={}
for r in roles:
    a=np.array([p["mouth"] for p in library[r]])
    lo=a.min(0);hi=a.max(0);span=hi-lo
    assert span[0]>.01 and span[1]>.01,(r,"jaw/close lack useful range")
    ranges[r]=(lo,hi,np.where(span>1e-8,span,1.))
    report["binding"][r]["observed_ranges"]={n:[float(x),float(y)] for n,x,y in zip(MOUTH,lo,hi)}
    report["binding"][r]["unsupported_semantic_controls"]=["labiodental","tongue_teeth"]
save()
def semantic_target(e):
    v=e["targets"];j,c,p,h=(v[k] for k in ("jaw_open","lip_close","lip_round","lip_spread"))
    # This is a bounded numerical mapping to observed source controls,
    # not an anatomically calibrated lip-contact measurement.
    return np.array([j,c,p,.5*p,h,h])
def error(r,values,target):
    lo,hi,span=ranges[r]
    return float(np.linalg.norm(((np.array(values)-lo)/span-target)*WEIGHT))
def assess(r,tick,donor,target):
    st=full_state(tick);assert state_hash(st)==grounded["samples"][tick-2]["candidate_hash"]
    original_face={a:face_values(a) for a in roles};original_pose=rig_pose()
    verts={n:vertices_cache[n] for n in mesh_names};tris={n:triangles_cache[n] for n in mesh_names}
    own0=own_counts();attachments0=attachment_counts()
    original=mouth(r);old_error=error(r,original,target)
    original_oral=[sparse(o) for o in oral_objects[r]]
    allowed={r,*[o.name for o in oral_objects[r]]}
    try:
        for n,v in zip(MOUTH,donor["mouth"]):keys(bodies[r]).key_blocks[n].value=v
        for o,row in zip(oral_objects[r],donor["oral"]):set_sparse(o,row)
        after=full_state(tick,advance=False)
        current=mouth(r)
        assert np.max(np.abs(current-np.array(donor["mouth"])))<1e-6,"mouth action/driver overrides candidate"
        if donor["corrective"] is not None:
            assert abs(face_values(r)[CORRECTIVE]-donor["corrective"])<1e-6,"corrective does not follow donor"
        assert rig_pose()==original_pose and material_signature()==material_before
        for a in roles:
            x=face_values(a);y=original_face[a]
            assert {k:v for k,v in x.items() if a!=r or k not in (*MOUTH,CORRECTIVE)}=={k:v for k,v in y.items() if a!=r or k not in (*MOUTH,CORRECTIVE)}
        assert all(st[k]==after[k] for k in ("cameras","lights","visible","camera"))
        for n in mesh_names:
            x=dict(st["meshes"][n]);y=dict(after["meshes"][n])
            if n in allowed:
                assert np.array_equal(tris[n],triangles_cache[n]),(n,"triangle topology changed")
                x.pop("hash");y.pop("hash")
            assert x==y,(n,"protected mesh changed")
        mask,h=evaluated_support(r)
        assert np.array_equal(mask,masks[r]) and h==support_hashes[r],(r,tick,"candidate support mapping drift")
        delta=np.linalg.norm(vertices_cache[r]-verts[r],axis=1)
        outside=float(delta[~masks[r]].max()) if (~masks[r]).any() else 0.
        assert outside<1e-6 and float(delta.max())<.025
        oral_error={}
        for j,o in enumerate(oral_objects[r]):
            q=oral_local_cache[o.name]
            assert q.shape==donor["oral_local"][j].shape
            e=float(np.linalg.norm(q-donor["oral_local"][j],axis=1).max())
            oral_error[o.name]=e
            assert e<1e-6,(o.name,"oral donor geometry mismatch")
            assert np.array_equal(oral_matrix_cache[o.name],np.array(st["meshes"][o.name]["matrix"]))
        groups={a:{n:lazy(vertices_cache[n],triangles_cache[n]) for n in after["visible"] if group(n)==a} for a in labels}
        assert [len(groups[a]) for a in labels]==[8,8,25]
        cross=checks=0
        for a,b in itertools.combinations(groups,2):
            for x,y in itertools.product(groups[a].values(),groups[b].values()):checks+=1;cross+=hits(x,y)
        env=sum(hits(g,lazy(vertices_cache[n],triangles_cache[n])) for q in groups.values() for g in q.values() for n in ("Trio.StudioFloor","Trio.StudioBackdrop"))
        oral={a:[hits(groups[a][a],groups[a][new[a].name]),hits(groups[a][new[a].name],groups[a][a+".story_tongue"]),hits(groups[a][a],groups[a][a+".story_tongue"])] for a in roles}
        own=own_counts();face1=attachment_counts()
        points={a:np.concatenate([g[0] for g in groups[a].values()]) for a in labels}
        tree,top=floor_bvh();contact={a:contacts(p,tree,top) for a,p in points.items()}
        gaps={"Alex_Emma":float(points["Emma"][:,0].min()-points["Alex"][:,0].max()),"Emma_Pip":float(points["Pip"][:,0].min()-points["Emma"][:,0].max()),"Alex_Pip":float(points["Pip"][:,0].min()-points["Alex"][:,0].max())}
        hp=np.concatenate([points[a] for a in roles]);rp=points["Pip"]
        wm=xy_margin(ndc(np.concatenate([hp,rp]),cams["Layout.TrioWide"]));pm=xy_margin(ndc(rp,cams["Layout.PipSolo"]));intr=float(ndc(hp,cams["Layout.PipSolo"])[:,0].max())
        close_ok=True
        if s.camera.name in ("Layout.AlexSolo","Layout.EmmaSolo"):
            a="Alex" if s.camera.name=="Layout.AlexSolo" else "Emma"
            close=xy_margin(ndc(np.concatenate([groups[a][new[a].name][0],groups[a][a+".story_tongue"][0],vertices_cache[a+".high-poly"]]),s.camera))
            q=ndc(rp,s.camera);close_ok=bool(close>.035 and (q[:,0].min()>1 or q[:,0].max()<0 or q[:,1].min()>1 or q[:,1].max()<0))
        gate=bool(checks==464 and cross==env==0 and all(v==[0,0,0] for v in oral.values()) and all(own[a][n]<=own0[a][n] for a in roles for n in own[a]) and face1==attachments0 and min(gaps.values())>=.06 and all(0<=v["clearance"]<=.002 for q in contact.values() for v in q.values()) and wm>.035 and pm>.035 and intr<-.01 and close_ok)
        new_error=error(r,current,target)
        return {"donor_tick":donor["tick"],"source_error":old_error,"candidate_error":new_error,
                "mouth_values":current.tolist(),"oral_donor_error_m":oral_error,"max_body_motion_m":float(delta.max()),
                "outside_mask_m":outside,"cross_pair_checks":checks,"cross_triangle_pairs":cross,"environment_triangle_pairs":env,
                "raw_oral":oral,"own_contacts_before":own0,"own_contacts_after":own,"attachment_contacts_exact":face1==attachments0,
                "actual_x_gaps":gaps,"contacts":contact,"wide_margin":wm,"pip_margin":pm,"pip_human_max_x":intr,"closeup_pass":close_ok,
                "geometry_pass":gate,"improved":new_error+1e-5<old_error and float(delta.max())>5e-5}
    finally:
        # Reset explicitly before evaluating original animation again.
        for n in MOUTH:keys(bodies[r]).key_blocks[n].value=original_face[r][n]
        for o,row in zip(oral_objects[r],original_oral):set_sparse(o,row)
        restore(tick)
        assert state_hash(full_state(tick,advance=False))==state_hash(st),(tick,"frozen state not restored")
# One longest example of each supported class per actor plus every human
# bilabial event. The probe timestamps remain attached to exact PCM samples.
human=[e for e in events["phone_events"] if e["role"] in roles]
anchors=[]
for r in roles:
    for kind in sorted({e["viseme"] for e in human if e["role"]==r}):
        rows=[e for e in human if e["role"]==r and e["viseme"]==kind]
        if kind=="closed":anchors.extend(rows)
        else:anchors.append(max(rows,key=lambda e:e["end_sample"]-e["start_sample"]))
anchors.sort(key=lambda e:e["start_sample"])
for e in anchors:
    r=e["role"];peak=(e["start_sample"]+e["end_sample"])//2
    tick=round(peak/500)+2
    row={"role":r,"line":e["line"],"phone":e["phone"],"viseme":e["viseme"],"peak_sample":peak,
         "scene_tick":tick,"anchor_offset_samples":(tick-2)*500-peak,"trials":[],"selected":None}
    assert abs(row["anchor_offset_samples"])<=250
    if e["viseme"] in ("labiodental","tongue_teeth"):
        row["status"]="unsupported_direct_control";report["anchors"].append(row);save();continue
    target=semantic_target(e)
    row["semantic_target"]=target.tolist()
    baseline=library[r][tick-2]
    row["baseline_error"]=error(r,baseline["mouth"],target)
    # Search distinct actual source combinations. Keep the original
    # same-time pose as a comparator, never count it as an improvement.
    ordered=sorted(library[r],key=lambda p:(error(r,p["mouth"],target),abs(p["tick"]-tick)))
    seen=set()
    for donor in ordered:
        signature=tuple(round(v,5) for v in donor["mouth"])
        if signature in seen or donor["tick"]==tick:continue
        seen.add(signature)
        if len(row["trials"])>=12:break
        try:
            trial=assess(r,tick,donor,target);row["trials"].append(trial)
            if trial["geometry_pass"] and trial["improved"]:
                row["selected"]=trial;break
        except AssertionError as ex:
            row["trials"].append({"donor_tick":donor["tick"],"error":str(ex),"geometry_pass":False,"improved":False})
    row["status"]="safe_improved_control_proxy" if row["selected"] else "unresolved"
    report["anchors"].append(row);save()
    print("TRIO_MOUTH_ANCHOR",r,e["phone"],tick/2,row["status"],flush=True)
report["anchor_count"]=len(report["anchors"])
report["safe_improved_count"]={r:sum(x["role"]==r and x["selected"] is not None for x in report["anchors"]) for r in roles}
report["unresolved_count"]=sum(x["status"]!="safe_improved_control_proxy" for x in report["anchors"])
report["human_closure_anchor_count"]=sum(x["viseme"]=="closed" for x in report["anchors"])
report["human_closure_proxy_improved_count"]=sum(x["viseme"]=="closed" and x["selected"] is not None for x in report["anchors"])
assert report["samples_scanned"]==1439 and report["human_closure_anchor_count"]==5
# Remove the temporary group and independently verify the original
# weights plus original full scene hashes at every tested acoustic anchor.
for r in roles:
    o=bodies[r];o.vertex_groups.remove(o.vertex_groups[tag])
    assert tag not in o.vertex_groups and original_weight_hash(o)==weights_before[r]
for tick in sorted({2,1440}|{x["scene_tick"] for x in report["anchors"]}):
    assert state_hash(full_state(tick))==grounded["samples"][tick-2]["candidate_hash"],(tick,"post-cleanup source drift")
report["temporary_support_groups_removed"]=True
report["source_weight_hashes_restored"]=True
report["post_cleanup_scene_checks"]=len({2,1440}|{x["scene_tick"] for x in report["anchors"]})
assert sha(source)==report["source_blend_sha256"]
save()
# A partial calibration may pass only as a diagnostic if BOTH actors
# demonstrate a nonzero measured geometry-safe improvement. Never call
# unresolved closures or unsupported controls synchronized.
assert all(v>0 for v in report["safe_improved_count"].values()),"No safe improved actual mouth response for one or both actors"
report.update(diagnostic_pass=True,calibration_partial=True,
              limitations="Temporary donor-based control calibration at selected acoustic anchors; not physical lip closure, not a persistent animation or complete phoneme retarget. Unsupported labiodental/tongue controls and unresolved anchors stay explicit. Full 1439 candidate regression and actual video/listening remain pending.")
save()
