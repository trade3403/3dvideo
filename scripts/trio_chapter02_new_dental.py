"""Independent closed dental asset feasibility. No scene or source mesh edits.
New convex crown shells and two closed swept supports replace the old base
only in test arrays. Old rigidity reference and production gate remain false.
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
configs=list(itertools.product((.8,.7),(.10,.18)))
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
    eligible=[i for i,x in enumerate(report["roles"][r]["first_pose_trials"]) if clear(x["geometry"]) and x["raw_oral_nonincrease"] and all(a<=b for a,b in zip(x["raw_oral"],limits[r])) and not any(x["raw_oral"])]
    selected[r]=eligible[0] if eligible else None
    report["roles"][r]["selected_first_pose_index"]=selected[r]
    layouts[r]=(t,groups,local,centers,variants)
    if eligible:report["roles"][r]["full_trial"]={"samples":0,"geometry_failure_samples":0,"oral_increase_samples":0,"oral_limit_violations":0,
         "max_new_reference_edge_error":0.,"max_row_fit_residual":0.,"max_crown_displacement":0.,"raw_oral_peak":[0,0,0],"raw_oral_total":[0,0,0],
         "surface_triangle_pairs":0,"nonadjacent_self_overlap_pairs":0,"contained_directions":0,"ambiguous_winding_checks":0,"nonzero_raw_oral_samples":0}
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
# Always verify the original tooth topology/contacts at all 1439 poses;
# evaluate the selected new design(s) only when the first-pose gates pass.
base_cache={r:{} for r in roles}
for tick in range(2,1441):
    update(tick);gr=gap["samples"][tick-2];gs=spatial["samples"][tick-2];sr=src["samples"][tick-2];cue=timeline["cues"][tick//2-1]
    assert gr["frame"]==gs["frame"]==sr["frame"]==tick/2 and scene.camera.name==gs["camera"]==gr["camera"]==cue["camera"]
    assert gs["state"]==cue["robot_state"] and [o.name for o in scene.objects if o.type=="MESH" and o.name.startswith("Robot.Mouth.") and not o.hide_render]==["Robot.Mouth."+cue["robot_state"]]
    row={"frame":tick/2,"camera":scene.camera.name,"roles":{}}
    for r,o in objects.items():
        p,t=geo(o);topo,groups,_,_,_=layouts[r]
        assert np.array_equal(t,topo)
        key=hashlib.sha256(p.tobytes()).hexdigest()
        if key not in base_cache[r]:
            labels=np.full(len(p),-1,dtype=int)
            for i,g in enumerate(groups):labels[g]=i
            tr=[tree(p,t[labels[t[:,0]]==i]) for i in range(33)]
            base_cache[r][key]={f"{i:02d}:{j:02d}":n for i,j in pairs if (n:=count(tr[i],tr[j]))}
        assert base_cache[r][key]==gr["roles"][r]["overlaps"]
        body,bt=geo(bpy.data.objects[r]);tongue,ut=geo(bpy.data.objects[r+".story_tongue"])
        assert hashlib.sha256(p.tobytes()).hexdigest()==sr["oral_mesh_hashes"][r]["teeth"]
        assert hashlib.sha256(tongue.tobytes()).hexdigest()==sr["oral_mesh_hashes"][r]["tongue"]
        bb=tree(body,bt);ub=tree(tongue,ut)
        old=oral_counts([(p,t)],bb,ub);assert old==sr["oral_after"][r]==gs["oral"][r]==gr["roles"][r]["oral"]
        if selected[r] is None:
            row["roles"][r]={"baseline_oral":old,"new_asset_tested":False};continue
        parts,a,error,residual,disp=evaluate(r,p,t)
        oc=oral_counts(parts,bb,ub);total=report["roles"][r]["full_trial"]
        total["nonzero_raw_oral_samples"]+=int(any(oc))
        total["samples"]+=1;total["geometry_failure_samples"]+=int(not clear(a) or error>=.005)
        total["oral_increase_samples"]+=int(any(x>y for x,y in zip(oc,old)))
        total["oral_limit_violations"]+=int(any(x>y for x,y in zip(oc,limits[r])))
        total["max_new_reference_edge_error"]=max(total["max_new_reference_edge_error"],error)
        total["max_row_fit_residual"]=max(total["max_row_fit_residual"],residual)
        total["max_crown_displacement"]=max(total["max_crown_displacement"],disp)
        total["raw_oral_peak"]=[max(x,y) for x,y in zip(total["raw_oral_peak"],oc)]
        total["raw_oral_total"]=[x+y for x,y in zip(total["raw_oral_total"],oc)]
        for k in ("surface_triangle_pairs","nonadjacent_self_overlap_pairs","contained_directions","ambiguous_winding_checks"):total[k]+=a[k]
        row["roles"][r]={"geometry":a,"new_reference_edge_error":error,"row_fit_residual":residual,"raw_oral":oc,"baseline_oral":old}
    report["samples"].append(row)
    if tick%240==0:save();print("TRIO_NEW_DENTAL_ASSET_PROGRESS",tick/2,flush=True)
for r in roles:
    m=report["roles"][r];m["baseline_unique_geometries"]=len(base_cache[r]);m["new_asset_unique_geometries"]=len(cache[r])
    x=m["full_trial"]
    if x is not None:
        assert x["samples"]==1439
        x["sampled_feasible"]=not any(x[k] for k in ("geometry_failure_samples","oral_increase_samples","oral_limit_violations","nonzero_raw_oral_samples"))
assert len(report["samples"])==1439 and digest(bpy.data.filepath)==digest(prior)==report["source_blend_sha256"]
assert digest("previous/report.json")==report["source_spatial_report_sha256"] and digest("gap/report.json")==report["gap_report_sha256"] and digest("human/report.json")==report["source_human_report_sha256"] and digest("story/report.json")==report["source_audio_report_sha256"]
report["original_oral_hash_checks"]=1439
report["new_raw_oral_zero_pass"]=all(report["roles"][r]["full_trial"] is not None and report["roles"][r]["full_trial"]["nonzero_raw_oral_samples"]==0 for r in roles)
report["full_trial_pass"]=all(report["roles"][r]["full_trial"] is not None and report["roles"][r]["full_trial"]["sampled_feasible"] for r in roles)
assert digest("story/timeline.json")==report["source_timeline_sha256"] and digest("story/dialogue.wav")==report["source_audio_sha256"]
report.update({"diagnostic_pass":True,"sample_count":1439,
 "limitations":"New independent convex crown shells at measured 0.8/0.7 scales and closed swept supports with a small gap from nominal crown roots; no anatomical attachment or appearance claim. Four first-pose designs per actor, at most one strict-zero first-pose design selected for all 1439 poses. The second chapter is independently tested; first chapter feasibility does not transfer automatically. Rigid least-squares row fit for support motion, report residual. Nonadjacent BVH self-overlap, interpart overlap and winding containment checks only; shared-vertex intersections and continuous collision not certified. New topology raw oral counts retained but not directly equivalent to old geometry; new reference edge check is not old rigidity acceptance. No asset saved, no actual rig integration, no render or original gate waiver."})
save()
print("TRIO_NEW_DENTAL_ASSET_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
