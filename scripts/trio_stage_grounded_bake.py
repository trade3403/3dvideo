"""Persist the accepted stage diagnostic only after full sampled dental regression; exact reload required."""
import bpy,json,hashlib,math,itertools
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path
import numpy as np
out=Path("output").resolve();out.mkdir(exist_ok=True)
bounds_cache={}; vertices_cache={}; triangles_cache={}
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
source=Path("ivory/trio-ivory-dental-diagnostic.blend")
ivory=read("ivory/report.json")
bake=read("bake/report.json")
t=read("story/timeline.json")
preview=read("preview/report.json")
assert preview["diagnostic_pass"] and preview["frame_count"]==preview["exact_scene_state_matches"]==144 and preview["duration_seconds"]==6
assert preview["source_blend_sha256"]==ivory["blend_sha256"] and preview["ivory_report_sha256"]==sha("ivory/report.json")
assert sha("preview/"+preview["video"]["file"])==preview["video"]["sha256"] and sha("preview/"+preview["exact_pcm"]["file"])==preview["exact_pcm"]["sha256"]
assert not any(preview[k] for k in ("ready_for_render","visual_acceptance","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived"))
assert sha(source)==sha(bpy.data.filepath)==ivory["blend_sha256"]
assert ivory["diagnostic_pass"] and ivory["candidate_saved"] and ivory["selected_material"]=="ivory"
assert ivory["sample_count"]==ivory["reload_checks"]==ivory["exact_geometry_state_matches"]==ivory["exact_reloaded_state_matches"]==1439
assert ivory["inherited_sampled_geometry_pass"] and ivory["inherited_raw_oral_zero_pass"]
assert not any(ivory[k] for k in ("ready_for_render","visual_acceptance","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived"))
assert sha("bake/report.json")==ivory["bake_report_sha256"]
assert bake["diagnostic_pass"] and bake["raw_oral_zero_pass"] and bake["new_asset_sampled_geometry_pass"] and bake["sample_count"]==1439
assert sha("story/timeline.json")==ivory["timeline_sha256"]==bake["source_timeline_sha256"]
assert sha("story/dialogue.wav")==ivory["audio_sha256"]==bake["source_audio_sha256"]
assert t["story_id"]=="small_steps_trio_030" and t["fps"]==24 and t["frames"]==720 and t["sample_rate"]==24000
s=bpy.context.scene;roles=("Alex","Emma")
old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
new={r:bpy.data.objects[bake["roles"][r]["mesh_name"]] for r in roles}
assert all(o.hide_render for o in old.values()) and all(not o.hide_render for o in new.values())
def geom(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        f=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
        bounds_cache[o.name]=(p.min(0),p.max(0))
        vertices_cache[o.name]=p;triangles_cache[o.name]=f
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
def full_state(tick):
    f,h=divmod(tick,2);s.frame_set(f,subframe=.5*h);bpy.context.view_layer.update()
    expected=bake["samples"][tick-2]
    assert expected["frame"]==tick/2 and s.camera.name==expected["camera"]==t["cues"][f-1]["camera"]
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

def material_signature():
    result={}
    for r in roles:
        o=new[r];assert [m.name for m in o.data.materials]==["Diagnostic.ivory","Diagnostic.support"]
        row=[]
        for m,expected in zip(o.data.materials,ivory["candidate_materials"][r]["materials"]):
            n=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
            for name,ref in expected["principled"][0].items():
                v=n.inputs[name];assert v.is_linked==ref["linked"]
                assert np.allclose(np.array(v.default_value),np.array(ref["default"]),rtol=0,atol=1e-6)
            row.append(m.name)
        crown=sum(p.material_index==0 for p in o.data.polygons);support=sum(p.material_index==1 for p in o.data.polygons)
        assert crown==ivory["candidate_materials"][r]["crown_faces"]==3224 and support==ivory["candidate_materials"][r]["support_faces"]==768
        result[r]={"slots":row,"face_material_hash":hashlib.sha256(np.array([p.material_index for p in o.data.polygons],dtype=np.int32).tobytes()).hexdigest()}
    return result
material_before=material_signature()


camera_report=read("camera_review/report.json")
assert camera_report["diagnostic_pass"] and camera_report["sample_count"]==camera_report["protected_state_matches"]==camera_report["source_reopen_exact_state_matches"]==1439
assert camera_report["selected_camera_count"]==2 and camera_report["image_count"]==8
assert camera_report["source_blend_sha256"]==sha(source) and camera_report["ivory_report_sha256"]==sha("ivory/report.json")
assert camera_report["preview_report_sha256"]==sha("preview/report.json")
assert camera_report["timeline_sha256"]==sha("story/timeline.json") and camera_report["audio_sha256"]==sha("story/dialogue.wav")
assert all(x["selected_angle"]==4 for x in camera_report["cameras"].values())
assert all(x["original_frozen_state_match"] for x in camera_report["images"])
for row in camera_report["images"]:
    for k in ("original","pitched"):
        im=row[k];p=Path("camera_review")/im["file"]
        assert p.stat().st_size==im["bytes"] and sha(p)==im["sha256"]
assert not any(camera_report[k] for k in ("candidate_saved","ready_for_render","visual_acceptance","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived"))

from bpy_extras.object_utils import world_to_camera_view
stage=read("stage_contact/report.json")
assert stage["diagnostic_pass"] and stage["sample_count"]==stage["exact_frozen_state_matches"]==len(stage["samples"])==1439
assert stage["source_blend_sha256"]==sha(source) and stage["camera_report_sha256"]==sha("camera_review/report.json")
assert stage["timeline_sha256"]==sha("story/timeline.json") and stage["audio_sha256"]==sha("story/dialogue.wav")
assert not any(stage[k] for k in ("candidate_saved","ready_for_render","visual_acceptance","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived"))
report={"diagnostic_pass":False,"candidate_saved":False,"ready_for_render":False,"visual_acceptance":False,"new_asset_accepted":False,
 "original_rigidity_gate_pass":False,"original_zero_overlap_gate_waived":False,"source_blend_sha256":sha(source),
 "stage_report_sha256":sha("stage_contact/report.json"),"camera_report_sha256":sha("camera_review/report.json"),
 "timeline_sha256":sha("story/timeline.json"),"audio_sha256":sha("story/dialogue.wav"),"samples":[],"images":[]}
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
labels=("Alex","Emma","Pip")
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
def gap(a,b):
    return b["min"][0]-a["max"][0]

s.frame_set(1);bpy.context.view_layer.update()
cams={n:bpy.data.objects[n] for n in camera_names}
def config(o):return {"matrix":np.array(o.matrix_world).tolist(),"ortho_scale":float(o.data.ortho_scale)}
original={n:config(o) for n,o in cams.items()}
targets=("Layout.TrioWide","Layout.PipSolo")
pitched={n:next(x["camera"] for x in camera_report["cameras"][n]["trials"] if x["angle_delta_degrees"]==4) for n in targets}
def corners(box):return np.array(list(itertools.product(*zip(box["min"],box["max"]))))
def project(p,c):
    M=np.array(c["matrix"]);q=(p-M[:3,3])@M[:3,:3];w=c["ortho_scale"]
    return np.column_stack((.5+q[:,0]/w,.5+q[:,1]/(w*9/16),-q[:,2]))
def margin(q):return float(min(q[:,:2].min(),1-q[:,:2].max()))
def shifted(c,d):
    M=np.array(c["matrix"]);M[:3,3]+=d
    return {"matrix":M.tolist(),"ortho_scale":c["ortho_scale"]}
def fit_wide(p,c):
    M=np.array(c["matrix"]);B=M[:3,:3];q=p@B;lo=q.min(0);hi=q.max(0)
    w=max((hi[0]-lo[0])/.82,(hi[1]-lo[1])*16/9/.82)
    mid=(hi+lo)/2;mid[2]=max(hi[2]+.5,M[:3,3]@B[:,2])
    M[:3,3]=B@mid
    return {"matrix":M.tolist(),"ortho_scale":float(w)}
def clip(q,n):return bool((q[:,2]>cams[n].data.clip_start).all() and (q[:,2]<cams[n].data.clip_end).all())
def env_tree(n):
    o=bpy.data.objects[n].evaluated_get(bpy.context.evaluated_depsgraph_get());m=o.to_mesh()
    try:
        m.calc_loop_triangles()
        return BVHTree.FromPolygons([o.matrix_world@v.co for v in m.vertices],[tuple(f.vertices) for f in m.loop_triangles],all_triangles=True,epsilon=0)
    finally:o.to_mesh_clear()
env={n:env_tree(n) for n in ("Trio.StudioFloor","Trio.StudioBackdrop")}
def floor_rays(n,c):
    M=np.array(c["matrix"]);w=c["ortho_scale"];cam=cams[n]
    counts={"floor_top":0,"floor_other":0,"backdrop":0,"miss":0}
    for y,x in itertools.product((.01,.03,.05,.07,.09),np.linspace(.025,.975,39)):
        o=Vector(M[:3,3]+M[:3,0]*(x-.5)*w+M[:3,1]*(y-.5)*w*9/16-M[:3,2]*cam.data.clip_start)
        d=Vector(-M[:3,2]);hits=[]
        for name,tree in env.items():
            _,normal,idx,dist=tree.ray_cast(o,d,cam.data.clip_end-cam.data.clip_start)
            if idx is not None:hits.append((dist,name,normal))
        if not hits:counts["miss"]+=1
        else:
            _,name,normal=min(hits,key=lambda x:x[0])
            counts["backdrop" if name.endswith("Backdrop") else "floor_top" if normal.z>.9 else "floor_other"]+=1
    assert sum(counts.values())==195
    return counts

# Keep a 1 mm positive gap to avoid coplanar floor contacts in the BVH.
dz={r:.001+float(stage["summary"][r]["virtual_z_offset"]) for r in labels}
assert all(stage["summary"][r]["virtual_constant_ground_screen"] for r in labels)
boxes_all={r:np.concatenate([corners(x["actors"][r]["bounds"]) for x in stage["samples"]]) for r in labels}
report["trials"]=[]
selected=None
for trial in reversed(stage["spacing_trials"]):
    dx=float(trial["virtual_pip_dx"])
    if not trial["emma_pip_x_gap_screen"] or trial["min_alex_pip_x_gap"]<.06:continue
    d={r:np.array([dx if r=="Pip" else 0.,0.,dz[r]]) for r in labels}
    h=np.concatenate([boxes_all[r]+d[r] for r in roles]);p=boxes_all["Pip"]+d["Pip"]
    c={targets[0]:fit_wide(np.concatenate([h,p]),pitched[targets[0]]),targets[1]:shifted(pitched[targets[1]],d["Pip"])}
    wq=project(np.concatenate([h,p]),c[targets[0]]);pq=project(p,c[targets[1]])
    intr=float(project(h,c[targets[1]])[:,0].max())
    rays={n:floor_rays(n,c[n]) for n in targets}
    ok=margin(wq)>.035 and margin(pq)>.035 and intr<-.01 and clip(wq,targets[0]) and clip(pq,targets[1]) and all(x["floor_top"]>=185 for x in rays.values())
    report["trials"].append({"dx":dx,"wide_margin":margin(wq),"pip_margin":margin(pq),"pip_human_max_x":intr,"floor_rays":rays,"pass":bool(ok)})
    if ok and selected is None:selected=(d,c,dx)
save()
assert selected is not None,"no candidate passed conservative composition and floor rays"
d,c,dx=selected
c["Layout.AlexSolo"]=shifted(original["Layout.AlexSolo"],d["Alex"])
c["Layout.EmmaSolo"]=shifted(original["Layout.EmmaSolo"],d["Emma"])
report["selected_dx"]=dx;report["offsets"]={r:v.tolist() for r,v in d.items()};report["cameras"]=c
roots={r:[o for o in s.objects if group(o.name)==r and o.parent is None] for r in roles}
roots["Pip"]=[bpy.data.objects["Layout.PipPlacement"]]
assert all(roots.values()) and all(o.parent is None and not o.constraints for oo in roots.values() for o in oo)
assert bpy.data.objects["Robot.Root"].parent==roots["Pip"][0]
orig_delta={o.name:o.delta_location.copy() for oo in roots.values() for o in oo}
report["translated_roots"]={r:[o.name for o in oo] for r,oo in roots.items()}
def actors(enabled):
    for r,oo in roots.items():
        for o in oo:o.delta_location=orig_delta[o.name]+Vector(d[r] if enabled else (0,0,0))
    bpy.context.view_layer.update()
def set_camera(n,v):
    o=cams[n];o.matrix_world=Matrix(v["matrix"]);o.data.ortho_scale=v["ortho_scale"]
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
prior=read("placement/report.json")
assert prior["diagnostic_pass"] and prior["sample_count"]==prior["exact_baseline_matches"]==len(prior["samples"])==1439
assert prior["source_blend_sha256"]==sha(source) and prior["stage_report_sha256"]==sha("stage_contact/report.json") and prior["camera_report_sha256"]==sha("camera_review/report.json")
assert prior["timeline_sha256"]==report["timeline_sha256"] and prior["audio_sha256"]==report["audio_sha256"]
assert not any(prior[k] for k in ("candidate_saved","ready_for_render","visual_acceptance","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived"))
assert prior["selected_dx"]==dx and prior["offsets"]==report["offsets"] and prior["cameras"]==c
assert prior["translated_roots"]==report["translated_roots"]
assert len(prior["images"])==7
for im in prior["images"]:
    p=Path("placement")/im["file"];assert p.stat().st_size==im["bytes"] and sha(p)==im["sha256"]
report["placement_report_sha256"]=sha("placement/report.json")
def components(mesh):
    adj=[[] for _ in mesh.vertices]
    for e in mesh.edges:
        a,b=e.vertices;adj[a].append(b);adj[b].append(a)
    seen=set();groups=[]
    for i in range(len(adj)):
        if i in seen:continue
        seen.add(i);stack=[i];g=[]
        while stack:
            a=stack.pop();g.append(a)
            for b in adj[a]:
                if b not in seen:seen.add(b);stack.append(b)
        groups.append(np.array(sorted(g),dtype=np.int64))
    return groups
def bvh(p,t):return BVHTree.FromPolygons([Vector(v) for v in p],t.tolist(),all_triangles=True,epsilon=0)
def dental_tree(p,t):
    return (p.min(0),p.max(0),bvh(p,t))
def count(a,b):
    if np.any(a[1]<b[0]) or np.any(b[1]<a[0]):return 0
    return len(a[2].overlap(b[2]))
def edge_counts(t):
    from collections import Counter
    return Counter(tuple(sorted((int(a),int(b)))) for tri in t for a,b in zip(tri,np.roll(tri,-1)))
def closed(p,t):
    ed=edge_counts(t);assert ed and all(n==2 for n in ed.values())
    directed={(int(a),int(b)) for tri in t for a,b in zip(tri,np.roll(tri,-1))}
    assert len(directed)==3*len(t) and all((b,a) in directed for a,b in directed)
    assert np.all(np.linalg.norm(np.cross(p[t[:,1]]-p[t[:,0]],p[t[:,2]]-p[t[:,0]]),axis=1)>1e-14)
    v=p-p.mean(0);volume=float(np.einsum("ij,ij->i",v[t[:,0]],np.cross(v[t[:,1]],v[t[:,2]])).sum()/6)
    assert abs(volume)>1e-15
    return t if volume>0 else t[:,[0,2,1]]
def inside(q,p,t):
    # Oriented solid angle winding on a closed triangulated surface.
    a,b,c=(p[t[:,i]]-q for i in range(3))
    la,lb,lc=(np.linalg.norm(v,axis=1) for v in (a,b,c))
    num=np.einsum("ij,ij->i",a,np.cross(b,c))
    den=la*lb*lc+np.einsum("ij,ij->i",a,b)*lc+np.einsum("ij,ij->i",b,c)*la+np.einsum("ij,ij->i",c,a)*lb
    val=abs(float(np.arctan2(num,den).sum()/(2*math.pi)))
    return val>.5, .1<val<.9
def audit(parts):
    tr=[dental_tree(p,t) for p,t in parts];selfhits=0;overlap_pairs=0;triangle_pairs=0;contained=0;ambiguous=0
    for (p,t),a in zip(parts,tr):
        for i,j in a[2].overlap(a[2]):
            if i<j and not set(t[i]).intersection(t[j]):selfhits+=1
    for i,j in itertools.combinations(range(len(parts)),2):
        a,b=tr[i],tr[j]
        if np.any(a[1]<b[0]) or np.any(b[1]<a[0]):continue
        n=count(a,b);triangle_pairs+=n;overlap_pairs+=int(n>0)
        if not n:
            for x,y in ((i,j),(j,i)):
                p,t=parts[x];q,u=parts[y]
                if np.all(p[0]>=tr[y][0]) and np.all(p[0]<=tr[y][1]):
                    hit,uncertain=inside(p[0],q,u);contained+=int(hit);ambiguous+=int(uncertain)
    return {"surface_overlap_pairs":overlap_pairs,"surface_triangle_pairs":triangle_pairs,"nonadjacent_self_overlap_pairs":selfhits,
            "contained_directions":contained,"ambiguous_winding_checks":ambiguous}
def clear(a):
    return not any(a[k] for k in ("surface_overlap_pairs","surface_triangle_pairs","nonadjacent_self_overlap_pairs","contained_directions","ambiguous_winding_checks"))

# Topology derived directly from the actual persisted 34 connected components.
# Frozen sample reference edge lengths are compared per sample; the prior
# bake's original reference error remains an independent, non-waived gate.
layouts={}
s.frame_set(1);bpy.context.view_layer.update()
for r in roles:
    ob=new[r];geom(ob);p=vertices_cache[ob.name];t0=triangles_cache[ob.name]
    parts=components(ob.data);assert len(parts)==34 and len(p)==2064 and len(t0)==3992
    rows=[]
    for ids in parts:
        remap=np.full(len(p),-1,dtype=int);remap[ids]=np.arange(len(ids))
        mask=np.isin(t0[:,0],ids);tt=remap[t0[mask]];assert (tt>=0).all()
        assert np.array_equal(closed(p[ids],tt),tt)
        edges=np.array(sorted(edge_counts(tt)),dtype=int)
        rows.append((ids,tt,edges))
    assert sum(len(tt) for ids,tt,e in rows)==len(t0)
    layouts[r]=rows
def dental_audit(r,p,base):
    parts=[];delta=0.
    for ids,tt,e in layouts[r]:
        q=p[ids];orig=base[ids]
        assert np.array_equal(closed(q,tt),tt)
        a=np.linalg.norm(orig[e[:,0]]-orig[e[:,1]],axis=1);b=np.linalg.norm(q[e[:,0]]-q[e[:,1]],axis=1)
        mask=a>1e-5;assert mask.any()
        delta=max(delta,float(np.abs(b[mask]/a[mask]-1).max()))
        parts.append((q,tt))
    result=audit(parts);assert clear(result),(r,result)
    assert delta<.0005,(r,delta)
    return {"component_count":len(parts),"geometry":result,"relative_edge_change_vs_frozen_sample":delta}
candidate_hashes=[]
base_mesh_hashes=[]
for tick in range(2,1441):
    st=full_state(tick);assert state_hash(st)==ivory["samples"][tick-2]["scene_hash"],(tick,"baseline drift")
    base_mesh_hashes.append(state_hash({k:st[k] for k in ("meshes","lights","visible","camera")}))
    if tick%240==0:print("TRIO_STAGE_SOURCE",tick/2,flush=True)
for n,v in c.items():set_camera(n,v)
bpy.context.view_layer.update()
for tick in range(2,1441):
    actors(False);st=full_state(tick)
    assert state_hash({k:st[k] for k in ("meshes","lights","visible","camera")})==base_mesh_hashes[tick-2],(tick,"unmoved state drift")
    before={n:(vertices_cache[n],triangles_cache[n]) for n in mesh_names}
    actors(True);after=full_state(tick)
    assert all(st[k]==after[k] for k in ("lights","visible","camera","cameras"))
    maxerr=0.
    for n in mesh_names:
        a,t0=before[n];p=vertices_cache[n];t1=triangles_cache[n];r=group(n)
        assert np.array_equal(t0,t1)
        oldrow=dict(st["meshes"][n]);newrow=dict(after["meshes"][n])
        if r is None:assert oldrow==newrow
        else:
            err=float(np.abs(p-a-d[r]).max());maxerr=max(maxerr,err);assert err<2e-6,(tick,n,err)
            for k in ("hash","matrix"):oldrow.pop(k);newrow.pop(k)
            assert oldrow==newrow
    # Check actual camera transforms after every frame evaluation.
    for n,v in c.items():
        actual=config(cams[n]);assert np.allclose(actual["matrix"],v["matrix"],rtol=0,atol=1e-5) and abs(actual["ortho_scale"]-v["ortho_scale"])<1e-5
    groups={r:{n:lazy(vertices_cache[n],triangles_cache[n]) for n in after["visible"] if group(n)==r} for r in labels}
    assert [len(groups[r]) for r in labels]==[8,8,25]
    cross=0;checks=0
    for a,b in itertools.combinations(groups,2):
        for x,y in itertools.product(groups[a].values(),groups[b].values()):checks+=1;cross+=hits(x,y)
    assert checks==464 and cross==0,(tick,cross)
    environment=[lazy(vertices_cache[n],triangles_cache[n]) for n in ("Trio.StudioFloor","Trio.StudioBackdrop")]
    env_hits=sum(hits(g,e) for x in groups.values() for g in x.values() for e in environment)
    assert env_hits==0,(tick,env_hits)
    floor_tree,top=floor_bvh()
    points={r:np.concatenate([g[0] for g in groups[r].values()]) for r in labels}
    contact={r:contacts(p,floor_tree,top) for r,p in points.items()}
    assert all(0<=v["clearance"]<=.002 for x in contact.values() for v in x.values()),(tick,contact)
    dental={}
    for r in roles:
        n=new[r].name
        dental[r]=dental_audit(r,vertices_cache[n],before[n][0])
    candidate_hashes.append(state_hash(after))
    oral={}
    for r in roles:
        g=groups[r];a,b,u=g[r],g[new[r].name],g[r+".story_tongue"]
        oral[r]=[hits(a,b),hits(b,u),hits(a,u)];assert oral[r]==[0,0,0],(tick,r,oral[r])
    hp=np.concatenate([points[r] for r in roles]);rp=points["Pip"]
    wm=xy_margin(ndc(np.concatenate([hp,rp]),cams[targets[0]]));pm=xy_margin(ndc(rp,cams[targets[1]]))
    intr=float(ndc(hp,cams[targets[1]])[:,0].max());assert wm>.035 and pm>.035 and intr<-.01
    close=None
    if s.camera.name in ("Layout.AlexSolo","Layout.EmmaSolo"):
        r="Alex" if s.camera.name=="Layout.AlexSolo" else "Emma"
        close=xy_margin(ndc(np.concatenate([groups[r][new[r].name][0],groups[r][r+".story_tongue"][0]]),s.camera))
        q=ndc(rp,s.camera);assert close>.035 and (q[:,0].min()>1 or q[:,0].max()<0 or q[:,1].min()>1 or q[:,1].max()<0)
    report["samples"].append({"frame":tick/2,"max_translation_error":maxerr,"contacts":contact,"cross_pair_checks":checks,"cross_triangle_pairs":cross,
        "environment_triangle_pairs":env_hits,"raw_oral":oral,"dental":dental,"candidate_hash":candidate_hashes[-1],"wide_margin":wm,"pip_margin":pm,"pip_human_max_x":intr,"mouth_margin":close})
    if tick%240==0:save();print("TRIO_STAGE_CANDIDATE",tick/2,flush=True)
assert material_signature()==material_before and len(report["samples"])==1439

# Save only after full actual regression. Reload and verify exact sampled
# geometry, cameras, lights, visibility, materials and timeline state.
s.frame_set(1);bpy.context.view_layer.update()
candidate=out/"trio-stage-grounded-diagnostic.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(candidate))
report["blend_sha256"]=sha(candidate)
report["blend_file"]=candidate.name
bpy.ops.wm.open_mainfile(filepath=str(candidate))
s=bpy.context.scene
old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
new={r:bpy.data.objects[bake["roles"][r]["mesh_name"]] for r in roles}
cams={n:bpy.data.objects[n] for n in camera_names}
assert material_signature()==material_before
for tick in range(2,1441):
    st=full_state(tick);assert state_hash(st)==candidate_hashes[tick-2],(tick,"candidate reload drift")
    if tick%240==0:print("TRIO_STAGE_RELOAD",tick/2,flush=True)
assert material_signature()==material_before
assert sha(candidate)==report["blend_sha256"] and sha(source)==report["source_blend_sha256"]
assert sha("story/timeline.json")==report["timeline_sha256"] and sha("story/dialogue.wav")==report["audio_sha256"]
report.update({"diagnostic_pass":True,"candidate_saved":True,"sample_count":1439,"exact_baseline_matches":1439,
 "exact_reloaded_state_matches":1439,"dental_regression_samples":1439,
 "limitations":"Saved diagnostic stage candidate, exact sampled reload and actual 34-component closed topology, surface, nonadjacent self-intersection and winding containment audits. Edge ratios compared to same frozen evaluated sample, not a reconstruction of original asset reference; old rigidity gate remains false. Sampled cross/environment and raw oral zero intersections; no continuous collision proof, no final visual, audio or production approval. No new renders; prior stage stills fixed as evidence."})
save()
