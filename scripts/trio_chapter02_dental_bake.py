"""Materialize the selected independent dental array prototype in a copy of the trio.
Preserve source teeth hidden as backup; baked relative shapes, no production approval.
Verify all integer/half-frame poses before and after reload.
"""
import bpy,bmesh,json,hashlib,itertools,math
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
out=Path("output");out.mkdir(exist_ok=True)
def digest(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
prior=Path("previous/trio-spatial-diagnostic.blend")
spatial=json.loads(Path("previous/report.json").read_text())
src=json.loads(Path("human/report.json").read_text())
gap=json.loads(Path("gap/report.json").read_text())
timeline=json.loads(Path("story/timeline.json").read_text())
audio=json.loads(Path("story/report.json").read_text())
assert src["story_id"]==gap["story_id"]==spatial["story_id"]==timeline["story_id"]==audio["story_id"]=="small_steps_trio_060_part2"
assert spatial["diagnostic_pass"] and spatial["candidate_saved"] and spatial["human_dialogue_integrated"]
assert all(spatial[k] for k in ("cross_actor_gate_pass","robot_nonattachment_gate_pass","environment_gate_pass","camera_gate_pass","historical_oral_gate_pass"))
assert src["diagnostic_pass"] and src["oral_gate_pass"] and src["cross_gate_pass"] and src["exact_reloaded_state_matches"]==1439
assert gap["diagnostic_pass"] and gap["historical_oral_gate_pass"] and gap["inter_island_gate_measured"] and not gap["inter_island_zero_surface_overlap"]
assert gap["oral_hash_checks"]==1439 and all(v["overlap_samples"]==1439 for v in gap["roles"].values())
assert gap["raw_oral_totals"]==src["oral_totals"]=={"Alex":[0,308020,0],"Emma":[12941,317811,0]}
assert all(not d[k] for d in (src,gap,spatial) for k in ("ready_for_render","raw_oral_zero_pass","original_rigidity_gate_pass","original_zero_overlap_gate_waived","new_asset_accepted","motion_naturalness_approved"))
assert digest(prior)==digest(bpy.data.filepath)==spatial["blend_sha256"]==gap["source_blend_sha256"]
assert digest("previous/report.json")==gap["source_spatial_report_sha256"]
assert digest("human/report.json")==spatial["source_human_report_sha256"]==gap["source_human_report_sha256"]
assert digest("human/story30-clearance-candidate.blend")==src["candidate_blend_sha256"]==spatial["source_human_blend_sha256"]
assert digest("story/report.json")==spatial["source_audio_report_sha256"]==gap["source_audio_report_sha256"]
assert digest("story/timeline.json")==src["source_timeline_sha256"]==gap["source_timeline_sha256"]==spatial["timeline_sha256"]==audio["timeline_sha256"]
assert digest("story/dialogue.wav")==src["source_audio_sha256"]==gap["source_audio_sha256"]==spatial["audio_sha256"]==audio["audio_sha256"]
assert len(src["samples"])==len(gap["samples"])==len(spatial["samples"])==len(spatial["reload_checks"])==1439
roles=("Alex","Emma");scene=bpy.context.scene
limits={"Alex":[0,389,0],"Emma":[57,387,0]}
assert src["historical_oral_peak_limits"]==gap["historical_oral_peak_limits"]==limits
report={"diagnostic_pass":False,"ready_for_render":False,"robot_integrated":True,
        "story_id":timeline["story_id"],"source_blend_sha256":digest(prior),
        "gap_report_sha256":digest("gap/report.json"),"roles":{},
        "source_timeline_sha256":digest("story/timeline.json"),
        "source_audio_sha256":digest("story/dialogue.wav"),
        "source_spatial_report_sha256":digest("previous/report.json"),
        "source_human_report_sha256":digest("human/report.json"),
        "source_audio_report_sha256":digest("story/report.json"),
        "original_zero_overlap_gate_waived":False,"candidate_saved":False,"samples":[],
        "source_scene_robot_integrated":True,"original_rigidity_gate_pass":False,
        "new_asset_accepted":False,"visual_acceptance":False,"motion_naturalness_approved":False,
        "phoneme_sync_verified":False,"continuous_collision_verified":False,
        "original_raw_oral_zero_pass":False,"new_raw_oral_zero_pass":False}
asset=json.loads(Path("asset/report.json").read_text())
assert asset["diagnostic_pass"] and asset["full_trial_pass"] and asset["new_raw_oral_zero_pass"]
assert asset["sample_count"]==asset["original_oral_hash_checks"]==len(asset["samples"])==1439
assert asset["story_id"]==timeline["story_id"] and asset["source_blend_sha256"]==digest(prior)
assert asset["gap_report_sha256"]==digest("gap/report.json")
assert asset["source_spatial_report_sha256"]==digest("previous/report.json")
assert asset["source_human_report_sha256"]==digest("human/report.json")
assert asset["source_audio_report_sha256"]==digest("story/report.json")
assert asset["source_timeline_sha256"]==digest("story/timeline.json") and asset["source_audio_sha256"]==digest("story/dialogue.wav")
assert not any(asset[k] for k in ("candidate_saved","new_asset_accepted","ready_for_render","original_rigidity_gate_pass","original_zero_overlap_gate_waived","original_raw_oral_zero_pass"))
assert all(x["selected_first_pose_index"]==0 and x["full_trial"]["sampled_feasible"] and x["full_trial"]["raw_oral_peak"]==[0,0,0] and x["full_trial"]["nonzero_raw_oral_samples"]==0 for x in asset["roles"].values())
assert all(x["first_pose_trials"][0]["crown_scale"]==.8 and x["first_pose_trials"][0]["support_radius_factor"]==.10 for x in asset["roles"].values())
report.update({"asset_report_sha256":digest("asset/report.json"),"array_materialized":False,"raw_oral_zero_pass":False,"new_asset_sampled_geometry_pass":False,"original_oral_hash_checks":0,"explicit_linear_shape_keys":{},"reload_checks":0})
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
def update(t):
    f,h=divmod(t,2);scene.frame_set(f,subframe=.5*h);bpy.context.view_layer.update()
def geo(ob):
    ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        tri=np.array([tuple(t.vertices) for t in m.loop_triangles],dtype=np.int64)
        assert len(p) and len(tri) and np.isfinite(p).all()
        return p,tri
    finally:ev.to_mesh_clear()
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
def tree(p,t):
    return (p.min(0),p.max(0),bvh(p,t))
def count(a,b):
    if np.any(a[1]<b[0]) or np.any(b[1]<a[0]):return 0
    return len(a[2].overlap(b[2]))
def kind(i,j):
    return "base_to_row" if i==0 else "within_row" if (i<=16)==(j<=16) else "between_rows"
pairs=list(itertools.combinations(range(33),2))
# Only two already measured larger crown scales, with two thin swept-support
# radii. New topology and old shape changes are explicitly unapproved.
configs=[(.8,.10)]
objects={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
layouts={};selected={};cache={r:{} for r in roles}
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
def hull(p):
    bm=bmesh.new()
    try:
        layer=bm.verts.layers.int.new("source_index")
        for i,v in enumerate(p):
            b=bm.verts.new(tuple(v));b[layer]=i
        bmesh.ops.convex_hull(bm,input=list(bm.verts),use_existing_faces=False)
        bmesh.ops.triangulate(bm,faces=list(bm.faces))
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        tri=np.array([[v[layer] for v in f.verts] for f in bm.faces],dtype=int)
        assert len(tri)>3 and tri.shape[1]==3
        ids=np.unique(tri);remap=np.full(len(p),-1,dtype=int);remap[ids]=np.arange(len(ids))
        tt=closed(p[ids],remap[tri])
        # A new crown is a convex hull, not preservation of source concavity.
        return ids,tt
    finally:bm.free()
def arch_path(centers):
    d=np.linalg.norm(centers[:,None,:2]-centers[None,:,:2],axis=2)
    def length(path):return sum(float(d[a,b]) for a,b in zip(path,path[1:]))
    paths=[]
    for start in range(len(centers)):
        path=[start];remaining=set(range(len(centers)))-{start}
        while remaining:
            nxt=min(remaining,key=lambda j:(d[path[-1],j],j));path.append(nxt);remaining.remove(nxt)
        for _ in range(100):
            best=length(path);choice=None
            for i in range(len(path)-1):
                for j in range(i+1,len(path)):
                    q=path[:i]+list(reversed(path[i:j+1]))+path[j+1:]
                    v=length(q)
                    if v<best-1e-12:best=v;choice=q
            if choice is None:break
            path=choice
        paths.append(path)
    return min(paths,key=lambda p:(length(p),p))
def support(crowns,row,factor):
    centers=np.array([p.mean(0) for p,t in crowns])
    # The source crown centroid is retained separately; hull centroids can
    # differ slightly because interior source vertices are removed.
    path=arch_path(centers);p=centers[path].copy()
    radius=float(np.median([min(np.ptp(q[:,0]),np.ptp(q[:,1])) for q,t in crowns])*factor)
    assert radius>1e-5
    sign=-1 if row==0 else 1
    for i,j in enumerate(path):
        q=crowns[j][0]
        p[i,2]=(q[:,2].min() if row==0 else q[:,2].max())+sign*1.5*radius
    rings=12;pts=[]
    for i,c in enumerate(p):
        tangent=p[min(i+1,len(p)-1),:2]-p[max(0,i-1),:2]
        norm=np.linalg.norm(tangent);assert norm>1e-8
        h=np.array([-tangent[1]/norm,tangent[0]/norm,0.])
        for j in range(rings):
            theta=2*math.pi*j/rings
            pts.append(c+radius*(math.cos(theta)*h+np.array([0.,0.,math.sin(theta)])))
    faces=[]
    for i in range(len(p)-1):
        for j in range(rings):
            a=i*rings+j;b=i*rings+(j+1)%rings;c=(i+1)*rings+(j+1)%rings;d=(i+1)*rings+j
            faces.extend(((a,b,c),(a,c,d)))
    pts.extend((p[0],p[-1]));start=len(pts)-2;end=len(pts)-1
    for j in range(rings):
        k=(j+1)%rings;a=(len(p)-1)*rings+j;b=(len(p)-1)*rings+k
        faces.extend(((start,k,j),(end,a,b)))
    q=np.array(pts);t=closed(q,np.array(faces,dtype=int))
    return q,t,{"path":path,"radius":radius,"max_center_step":float(np.linalg.norm(np.diff(p,axis=0),axis=1).max())}
def rigid_fit(a,b):
    ac=a.mean(0);bc=b.mean(0);u,_,v=np.linalg.svd((a-ac).T@(b-bc));R=u@v
    if np.linalg.det(R)<0:u[:,-1]*=-1;R=u@v
    assert abs(np.linalg.det(R)-1)<1e-8
    return R,bc-ac@R,float(np.linalg.norm(a@R+bc-ac@R-b,axis=1).max())
def inside(q,p,t):
    # Oriented solid angle winding on a closed triangulated surface.
    a,b,c=(p[t[:,i]]-q for i in range(3))
    la,lb,lc=(np.linalg.norm(v,axis=1) for v in (a,b,c))
    num=np.einsum("ij,ij->i",a,np.cross(b,c))
    den=la*lb*lc+np.einsum("ij,ij->i",a,b)*lc+np.einsum("ij,ij->i",b,c)*la+np.einsum("ij,ij->i",c,a)*lb
    val=abs(float(np.arctan2(num,den).sum()/(2*math.pi)))
    return val>.5, .1<val<.9
def audit(parts):
    tr=[tree(p,t) for p,t in parts];selfhits=0;overlap_pairs=0;triangle_pairs=0;contained=0;ambiguous=0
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
def flatten(parts):
    p=[];t=[];off=0
    for q,f in parts:p.append(q);t.append(f+off);off+=len(q)
    return np.concatenate(p),np.concatenate(t)
def make_crowns(p,local,scale):
    return [(p[g].mean(0)+(p[g[ids]]-p[g].mean(0))*scale,tt) for g,ids,tt in local]
def oral_counts(parts,b,u):
    p,t=flatten(parts);tb=tree(p,t)
    return [count(b,tb),count(tb,u),count(b,u)]
def lengths(parts):
    return [np.linalg.norm(p[e[:,0]]-p[e[:,1]],axis=1) for p,t in parts for e in [np.array(sorted(edge_counts(t)),dtype=int)]]
update(2)
for r,o in objects.items():
    p,t=geo(o);groups=components(o.data)
    assert [len(g) for g in groups]==[1852]+[63]*32
    labels=np.full(len(p),-1,dtype=int)
    for i,g in enumerate(groups):labels[g]=i
    assert np.all(labels[t]==labels[t[:,0]][:,None])
    assert all(np.linalg.norm(p[g].mean(0)-gap["roles"][r]["islands"][i]["centroid_first"])<1e-6 for i,g in enumerate(groups))
    oldtrees=[tree(p,t[labels[t[:,0]]==i]) for i in range(33)]
    expected=gap["samples"][0]["roles"][r]["overlaps"]
    assert {f"{i:02d}:{j:02d}":n for i,j in pairs if (n:=count(oldtrees[i],oldtrees[j]))}==expected
    local=[]
    for g in groups[1:]:
        ids,tt=hull(p[g]);local.append((g,ids,tt))
    centers=np.array([p[g].mean(0) for g in groups[1:]])
    bb=tree(*geo(bpy.data.objects[r]));ub=tree(*geo(bpy.data.objects[r+".story_tongue"]))
    old=oral_counts([(p,t)],bb,ub)
    assert old==src["samples"][0]["oral_after"][r]==spatial["samples"][0]["oral"][r]
    variants=[]
    report["roles"][r]={"first_pose_trials":[],"full_trial":None}
    for scale,factor in configs:
        crowns=make_crowns(p,local,scale)
        supports=[support(crowns[i*16:(i+1)*16],i,factor) for i in range(2)]
        parts=crowns+[(q,f) for q,f,info in supports]
        # Store new reference lengths, plus explicit old-to-new shape change.
        a=audit(parts);oc=oral_counts(parts,bb,ub)
        pp,tt=flatten(parts)
        row={"crown_scale":scale,"support_radius_factor":factor,"parts":len(parts),"vertices":len(pp),"triangles":len(tt),
             "old_vertices":len(p),"old_triangles":len(t),"closed_oriented_parts":len(parts),
             "support_geometry":[x[2] for x in supports],"geometry":a,"raw_oral":oc,"baseline_oral":old,
             "raw_oral_nonincrease":all(x<=y for x,y in zip(oc,old)),
             "new_bounds":[pp.min(0).tolist(),pp.max(0).tolist()],"old_bounds":[p.min(0).tolist(),p.max(0).tolist()],
             "old_crown_scale_error":1-scale,
             "max_crown_displacement":max(float(np.linalg.norm((p[g]-p[g].mean(0))*(1-scale),axis=1).max()) for g in groups[1:])}
        report["roles"][r]["first_pose_trials"].append(row)
        variants.append((scale,supports,lengths(parts)))
    # At most one candidate per actor; geometry and original raw oral
    # counts must pass at first pose. Larger crown retained preferentially.
    eligible=[i for i,x in enumerate(report["roles"][r]["first_pose_trials"]) if clear(x["geometry"]) and x["raw_oral_nonincrease"] and all(a<=b for a,b in zip(x["raw_oral"],limits[r]))]
    selected[r]=eligible[0] if eligible else None
    report["roles"][r]["selected_first_pose_index"]=selected[r]
    layouts[r]=(t,groups,local,centers,variants)
    if eligible:report["roles"][r]["full_trial"]={"samples":0,"geometry_failure_samples":0,"oral_increase_samples":0,"oral_limit_violations":0,
         "max_new_reference_edge_error":0.,"max_row_fit_residual":0.,"max_crown_displacement":0.,"raw_oral_peak":[0,0,0],"raw_oral_total":[0,0,0],
         "surface_triangle_pairs":0,"nonadjacent_self_overlap_pairs":0,"contained_directions":0,"ambiguous_winding_checks":0}
save()
def evaluate(r,p,t):
    topo,groups,local,ref,variants=layouts[r];assert np.array_equal(t,topo)
    scale,supports,refs=variants[selected[r]]
    centers=np.array([p[g].mean(0) for g in groups[1:]])
    crowns=make_crowns(p,local,scale);parts=list(crowns);residual=0.
    for i,(q,f,info) in enumerate(supports):
        R,tr,e=rigid_fit(ref[i*16:(i+1)*16],centers[i*16:(i+1)*16]);parts.append((q@R+tr,f));residual=max(residual,e)
    key=hashlib.sha256(p.tobytes()).hexdigest()
    if key not in cache[r]:
        a=audit(parts);error=0.
        for ll,rr in zip(lengths(parts),refs):
            v=rr>1e-5
            assert v.any()
            error=max(error,float(np.abs(ll[v]/rr[v]-1).max()))
        cache[r][key]=(a,error,residual)
    a,error,residual=cache[r][key]
    return parts,a,error,residual,max(float(np.linalg.norm((p[g]-p[g].mean(0))*(1-scale),axis=1).max()) for g in groups[1:])

from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix
assert all(selected[r]==0 for r in roles)
assert all(report["roles"][r]["first_pose_trials"][0]["vertices"]==asset["roles"][r]["first_pose_trials"][0]["vertices"]==2064 and report["roles"][r]["first_pose_trials"][0]["triangles"]==3992 for r in roles)
# Store exact expected world-space float32 targets and topology; source scene
# remains unmodified throughout this pass.
oldnames={r:objects[r].name for r in roles}
human_names={r:sorted(o.name for o in scene.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(r) and o.name!=oldnames[r]) for r in roles}
robot_names=sorted(o.name for o in scene.objects if o.type=="MESH" and o.name.startswith("Robot."))
env_names=("Trio.StudioFloor","Trio.StudioBackdrop")
cam_names=("Layout.TrioWide","Layout.PipSolo","Layout.AlexSolo","Layout.EmmaSolo")
assert all(len(human_names[r])==7 for r in roles) and len(robot_names)==27
protected_names=sorted(sum(human_names.values(),[])+robot_names+list(env_names))
def geom_digest(p,t):
    return hashlib.sha256(p.tobytes()+t.tobytes()).hexdigest()
def matrix_signature(n):
    ob=bpy.data.objects[n]
    return np.array(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world).tobytes()
def snapshot():
    return {n:(geom_digest(*geo(bpy.data.objects[n])),matrix_signature(n),bool(bpy.data.objects[n].hide_render)) for n in protected_names}
def cameras():
    return {n:(matrix_signature(n),float(bpy.data.objects[n].data.ortho_scale),float(bpy.data.objects[n].data.clip_start),float(bpy.data.objects[n].data.clip_end)) for n in cam_names}
poses={r:[] for r in roles};pose_ids={r:[] for r in roles};pose_lookup={r:{} for r in roles}
mesh_topology={};part_sizes={};part_topo={};protected={};camera_states={}
for tick in range(2,1441):
    update(tick);ar=asset["samples"][tick-2];gs=spatial["samples"][tick-2]
    assert ar["frame"]==gs["frame"]==tick/2 and scene.camera.name==ar["camera"]==gs["camera"]
    protected[tick]=snapshot();camera_states[tick]=cameras()
    for r in roles:
        p,t=geo(objects[r]);parts,a,error,residual,disp=evaluate(r,p,t)
        bp,bt=geo(bpy.data.objects[r]);up,ut=geo(bpy.data.objects[r+".story_tongue"])
        h=src["samples"][tick-2];gr=gap["samples"][tick-2]
        assert hashlib.sha256(p.tobytes()).hexdigest()==h["oral_mesh_hashes"][r]["teeth"] and hashlib.sha256(up.tobytes()).hexdigest()==h["oral_mesh_hashes"][r]["tongue"]
        bb=tree(bp,bt);ub=tree(up,ut)
        assert oral_counts([(p,t)],bb,ub)==h["oral_after"][r]==gs["oral"][r]==gr["roles"][r]["oral"]==ar["roles"][r]["baseline_oral"]
        oral=oral_counts(parts,bb,ub);expected=ar["roles"][r]
        assert a==expected["geometry"] and clear(a) and oral==expected["raw_oral"]==[0,0,0]
        assert abs(error-expected["new_reference_edge_error"])<1e-8 and abs(residual-expected["row_fit_residual"])<1e-8
        q,tt=flatten(parts);q=q.astype(np.float32)
        if tick==2:
            mesh_topology[r]=tt;part_sizes[r]=[len(p) for p,t in parts];part_topo[r]=[t for p,t in parts]
        assert np.array_equal(tt,mesh_topology[r])
        key=hashlib.sha256(q.tobytes()).hexdigest()
        if key not in pose_lookup[r]:
            pose_lookup[r][key]=len(poses[r]);poses[r].append(q)
        i=pose_lookup[r][key];assert np.array_equal(q,poses[r][i]);pose_ids[r].append(i)
    report["original_oral_hash_checks"]+=1
    if tick%240==0:print("TRIO_DENTAL_BAKE_BASELINE",tick/2,flush=True)
# Shape keys are relative to the first target, with sparse one-hot runs.
# At every sampled half-frame exactly one target (or Basis) is active.
# Between samples only the two adjacent shapes blend; no claim of
# continuous collision clearance.
newnames={r:r+".independent_dental_diagnostic" for r in roles}
update(2)
col=bpy.data.collections.new("Trio.IndependentDentalDiagnostic");scene.collection.children.link(col)
for r in roles:
    old=objects[r];mesh=bpy.data.meshes.new(newnames[r])
    mesh.from_pydata(poses[r][0].tolist(),[],mesh_topology[r].tolist());mesh.update()
    ob=bpy.data.objects.new(newnames[r],mesh);col.objects.link(ob)
    ob.matrix_world=Matrix.Identity(4)
    for slot in old.material_slots:
        if slot.material:mesh.materials.append(slot.material)
    assert len(mesh.materials)>0
    # Preserve the old tooth material as a neutral diagnostic placeholder.
    # No new gum appearance or anatomical attachment is implied.
    for poly in mesh.polygons:poly.material_index=0
    ob.shape_key_add(name="Basis",from_mix=False)
    for i,q in enumerate(poses[r][1:],1):
        k=ob.shape_key_add(name=f"Pose_{i:04d}",from_mix=False);k.data.foreach_set("co",q.ravel())
        ids=pose_ids[r];v=[int(x==i) for x in ids]
        key_indices={0,len(v)-1}
        for j in range(1,len(v)):
            if v[j]!=v[j-1]:key_indices.update((j-1,j))
        prefs=bpy.context.preferences.edit;previous=prefs.keyframe_new_interpolation_type
        prefs.keyframe_new_interpolation_type="LINEAR"
        try:
            for j in sorted(key_indices):
                k.value=v[j];k.keyframe_insert(data_path="value",frame=(j+2)/2)
        finally:prefs.keyframe_new_interpolation_type=previous
        k.value=0
    assert ob.data.shape_keys.use_relative and len(ob.data.shape_keys.key_blocks)==len(poses[r])
    ad=ob.data.shape_keys.animation_data;assert ad and ad.action and ad.action_slot
    curves=[fc for layer in ad.action.layers for strip in layer.strips if strip.type=="KEYFRAME" for bag in strip.channelbags if bag.slot_handle==ad.action_slot.handle for fc in bag.fcurves]
    assert len(curves)==len(poses[r])-1
    total=0;nonlinear=0
    for fc in curves:
        assert fc.data_path.startswith('key_blocks["Pose_') and fc.data_path.endswith('"].value')
        for k in fc.keyframe_points:
            total+=1;nonlinear+=int(k.interpolation!="LINEAR");k.interpolation="LINEAR"
        fc.update()
        assert all(k.interpolation=="LINEAR" for k in fc.keyframe_points)
    report["explicit_linear_shape_keys"][r]={"curves":len(curves),"keys":total,"original_non_linear_keys":nonlinear}
    old.hide_render=True;old.hide_set(True)
    report["roles"][r].pop("full_trial",None)
    report["roles"][r]["source_array_full_trial"]=asset["roles"][r]["full_trial"]
    report["roles"][r].update({"mesh_name":ob.name,"unique_float32_poses":len(poses[r]),"pose_keys":len(poses[r])-1,"parts":34,"vertices":len(mesh.vertices),"triangles":len(mesh.polygons)})
update(2)
def split_parts(p,r):
    result=[];start=0
    for n,t in zip(part_sizes[r],part_topo[r]):
        result.append((p[start:start+n],t));start+=n
    assert start==len(p);return result
def lazy(p,t):return [p,t,p.min(0),p.max(0),None]
def lazyhit(a,b):
    if np.any(a[3]<b[2]) or np.any(b[3]<a[2]):return 0
    for x in (a,b):
        if x[4] is None:x[4]=bvh(x[0],x[1])
    return len(a[4].overlap(b[4]))
def ndc(p,cam):
    if cam.data.type=="ORTHO" and abs(cam.data.shift_x)<1e-12 and abs(cam.data.shift_y)<1e-12:
        B=np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
        q=(p-np.array(cam.matrix_world.translation))@B.T;w=float(cam.data.ortho_scale)
        xy=np.column_stack((.5+q[:,0]/w,.5+q[:,1]/(w*9/16)))
        ref=world_to_camera_view(scene,cam,Vector(p[0]))
        if abs(ref.x-xy[0,0])<1e-5 and abs(ref.y-xy[0,1])<1e-5:
            assert (-q[:,2]>cam.data.clip_start).all() and (-q[:,2]<cam.data.clip_end).all();return xy
    q=np.array([tuple(world_to_camera_view(scene,cam,Vector(v))) for v in p])
    assert (q[:,2]>cam.data.clip_start).all() and (q[:,2]<cam.data.clip_end).all()
    return q[:,:2]
def margin(q):return float(min(q.min(),1-q.max()))
def outside(q):return bool(q[:,0].min()>1 or q[:,0].max()<0 or q[:,1].min()>1 or q[:,1].max()<0)
actual_cache={r:{} for r in roles}
def validate(tick):
    update(tick);gs=spatial["samples"][tick-2];ar=asset["samples"][tick-2]
    assert scene.camera.name==gs["camera"]==ar["camera"]==timeline["cues"][tick//2-1]["camera"]
    # Compare every unaffected mesh, transform and visibility exactly.
    geos={n:geo(bpy.data.objects[n]) for n in protected_names}
    state={n:(geom_digest(*geos[n]),matrix_signature(n),bool(bpy.data.objects[n].hide_render)) for n in protected_names}
    assert state==protected[tick] and cameras()==camera_states[tick],(tick,"protected drift")
    assert all(bpy.data.objects[n].hide_render for n in oldnames.values())
    active=[n for n in robot_names if not bpy.data.objects[n].hide_render]
    assert len(active)==25
    assert [n for n in active if n.startswith("Robot.Mouth.")]==["Robot.Mouth."+timeline["cues"][tick//2-1]["robot_state"]]
    expected_visible=set(sum(human_names.values(),[])+list(newnames.values())+active+list(env_names))
    assert expected_visible=={o.name for o in scene.objects if o.type=="MESH" and not o.hide_render}
    groups={r:{n:lazy(*geos[n]) for n in human_names[r]} for r in roles}
    groups["Pip"]={n:lazy(*geos[n]) for n in active}
    res={}
    for r in roles:
        ob=bpy.data.objects[newnames[r]];p,t=geo(ob)
        assert np.array_equal(t,mesh_topology[r]) and len(components(ob.data))==34
        target=poses[r][pose_ids[r][tick-2]]
        err=float(np.abs(p-target).max());assert err<1e-6,(tick,r,err)
        parts=split_parts(p,r);key=hashlib.sha256(p.tobytes()).hexdigest()
        if key not in actual_cache[r]:
            a=audit(parts);refs=layouts[r][4][0][2]
            edge=max(float(np.abs(ll[rr>1e-5]/rr[rr>1e-5]-1).max()) for ll,rr in zip(lengths(parts),refs))
            actual_cache[r][key]=(a,edge)
        a,edge=actual_cache[r][key];assert clear(a) and edge<.005,(tick,r,a,edge)
        oc=oral_counts(parts,tree(*geos[r]),tree(*geos[r+".story_tongue"]))
        assert oc==ar["roles"][r]["raw_oral"]==[0,0,0],(tick,r,oc)
        groups[r][newnames[r]]=lazy(p,t)
        res[r]={"array_max_error":err,"new_reference_edge_error":edge,"geometry":a,"oral":oc}
    cross=0;checks=0
    for a,b in itertools.combinations(groups,2):
        for x,y in itertools.product(groups[a].values(),groups[b].values()):
            checks+=1;cross+=lazyhit(x,y)
    assert checks==464 and cross==0,(tick,cross)
    env=[lazy(*geos[n]) for n in env_names]
    env_hits=sum(lazyhit(g,e) for x in groups.values() for g in x.values() for e in env)
    floor_gap=min(float(g[2][2])-float(env[0][3][2]) for x in groups.values() for g in x.values())
    assert env_hits==0 and floor_gap>=-1e-6
    hp=np.concatenate([g[0] for r in roles for g in groups[r].values()])
    rp=np.concatenate([g[0] for g in groups["Pip"].values()])
    wide=bpy.data.objects["Layout.TrioWide"];solo=bpy.data.objects["Layout.PipSolo"]
    wm=margin(ndc(np.concatenate([hp,rp]),wide));sm=margin(ndc(rp,solo));intrusion=float(ndc(hp,solo)[:,0].max())
    assert wm>.035 and sm>.035 and intrusion<-.01
    close=None
    if scene.camera.name in ("Layout.AlexSolo","Layout.EmmaSolo"):
        r="Alex" if scene.camera.name=="Layout.AlexSolo" else "Emma"
        mouth=np.concatenate([groups[r][newnames[r]][0],groups[r][r+".story_tongue"][0]])
        close=margin(ndc(mouth,scene.camera));assert close>.035 and outside(ndc(rp,scene.camera))
    return {"frame":tick/2,"camera":scene.camera.name,"roles":res,"cross_pair_checks":checks,"cross_triangle_pairs":cross,
        "environment_triangle_pairs":env_hits,"floor_gap":floor_gap,"wide_margin":wm,"pip_margin":sm,"pip_human_max_x":intrusion,"mouth_margin":close}
for tick in range(2,1441):
    report["samples"].append(validate(tick))
    if tick%240==0:save();print("TRIO_DENTAL_BAKE_VALIDATE",tick/2,flush=True)
assert len(report["samples"])==1439
update(2)
blend=out/"trio-independent-dental-diagnostic.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
bpy.ops.wm.open_mainfile(filepath=str(blend));scene=bpy.context.scene
actual_cache={r:{} for r in roles}
reload_count=0
for tick in range(2,1441):
    row=validate(tick)
    assert row==report["samples"][tick-2],(tick,"reload drift")
    reload_count+=1
    if tick%240==0:print("TRIO_DENTAL_BAKE_RELOAD",tick/2,flush=True)
assert reload_count==report["original_oral_hash_checks"]==1439
assert digest("previous/report.json")==report["source_spatial_report_sha256"] and digest("human/report.json")==report["source_human_report_sha256"] and digest("gap/report.json")==report["gap_report_sha256"] and digest("asset/report.json")==report["asset_report_sha256"] and digest("story/report.json")==report["source_audio_report_sha256"]
assert digest(prior)==report["source_blend_sha256"] and digest("story/timeline.json")==report["source_timeline_sha256"] and digest("story/dialogue.wav")==report["source_audio_sha256"]
report.update({"diagnostic_pass":True,"sample_count":1439,"reload_checks":reload_count,"candidate_saved":True,"array_materialized":True,
 "blend_sha256":digest(blend),"cross_pair_checks":sum(x["cross_pair_checks"] for x in report["samples"]),
 "max_array_error":max(x["roles"][r]["array_max_error"] for x in report["samples"] for r in roles),
 "new_asset_sampled_geometry_pass":True,"raw_oral_zero_pass":True,"new_raw_oral_zero_pass":True,
 "limitations":"Chapter two diagnostic replacement with explicitly linear baked relative shape keys, old dental geometry hidden and retained. Original rigidity gate remains false, no new asset acceptance or production render permission. No anatomical attachment, visual or listening acceptance, shared-vertex self-intersection or continuous collision proof. Original material placeholder. All 1439 samples re-evaluated after save/reload; new topology is not the old rigidity reference."})
save()
print("TRIO_DENTAL_BAKE_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
