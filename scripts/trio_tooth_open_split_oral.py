"""Decision experiment: does the measured open 0.5 support split even fit the oral cavity?
Retain the open seam as a failed geometry gate. No mesh edits or render permission.
Compare raw and source-triangle-mapped contacts, never substitute mapped counts for raw gates.
"""
import bpy,json,hashlib,itertools
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


out=Path("output");out.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
prior=Path("previous/story30-clearance-candidate.blend")
src=json.loads(Path("previous/report.json").read_text())
gap=json.loads(Path("gap/report.json").read_text())
trial=json.loads(Path("trial/report.json").read_text())
split=json.loads(Path("split/report.json").read_text())
seam_report=json.loads(Path("seam/report.json").read_text())
zipper_report=json.loads(Path("zipper/report.json").read_text())
timeline=json.loads(Path("story/timeline.json").read_text())
assert src["story_id"]==gap["story_id"]==trial["story_id"]==timeline["story_id"]=="small_steps_trio_030"
assert src["diagnostic_pass"] and src["oral_gate_pass"] and src["cross_gate_pass"]
assert gap["diagnostic_pass"] and not gap["inter_island_zero_surface_overlap"]
assert trial["diagnostic_pass"] and not trial["candidate_saved"] and not trial["original_zero_overlap_gate_waived"]
assert all(not x["geometry_qualified_indices"] for x in trial["roles"].values())
assert split["diagnostic_pass"] and not split["candidate_saved"] and not split["original_zero_overlap_gate_waived"]
assert split["story_id"]==src["story_id"] and split["source_blend_sha256"]==src["candidate_blend_sha256"]
assert split["gap_report_sha256"]==sha(Path("gap/report.json")) and split["base_trial_sha256"]==sha(Path("trial/report.json"))
assert split["samples"]==1439 and all(not x["geometry_qualified_indices"] for x in split["roles"].values())
assert seam_report["diagnostic_pass"] and not seam_report["candidate_saved"] and not seam_report["original_zero_overlap_gate_waived"]
assert seam_report["story_id"]==src["story_id"] and seam_report["source_blend_sha256"]==src["candidate_blend_sha256"]
assert seam_report["split_report_sha256"]==sha(Path("split/report.json")) and seam_report["samples"]==1439
assert all(not x["geometry_qualified_indices"] for x in seam_report["roles"].values())
assert all(x["shells"][0]["lower"]["remaining_cut_boundary_edges"]==63 and x["shells"][0]["upper"]["nonmanifold_edges"]==8 for x in seam_report["roles"].values())
assert all(all(x["shells"][1][k]["remaining_cut_boundary_edges"]==63 for k in ("lower","upper")) for x in split["roles"].values())
assert sha(prior)==sha(bpy.data.filepath)==src["candidate_blend_sha256"]==gap["source_blend_sha256"]==trial["source_blend_sha256"]
assert sha(Path("gap/report.json"))==trial["gap_report_sha256"]
assert sha(Path("story/timeline.json"))==src["source_timeline_sha256"]==trial["source_timeline_sha256"]
assert sha(Path("story/dialogue.wav"))==src["source_audio_sha256"]==trial["source_audio_sha256"]
assert len(src["samples"])==len(gap["samples"])==trial["samples"]==1439
assert zipper_report["diagnostic_pass"] and not zipper_report["candidate_saved"] and not zipper_report["original_zero_overlap_gate_waived"]
assert zipper_report["source_blend_sha256"]==src["candidate_blend_sha256"] and zipper_report["seam_report_sha256"]==sha(Path("seam/report.json"))
assert zipper_report["samples"]==1439 and all(not x["geometry_qualified_indices"] for x in zipper_report["roles"].values())
assert all(all(sh["remaining_cut_boundary_edges"]==63 and sh["cap_triangles"]==0 for sh in (x["shells"][0]["lower"],x["shells"][0]["upper"])) for x in zipper_report["roles"].values())
roles=("Alex","Emma");scene=bpy.context.scene
limits={"Alex":[0,389,0],"Emma":[57,387,0]}
assert src["historical_oral_peak_limits"]==limits
report={"diagnostic_pass":False,"ready_for_render":False,"candidate_saved":False,"original_zero_overlap_gate_waived":False,
        "story_id":timeline["story_id"],"source_blend_sha256":sha(prior),"gap_report_sha256":sha(Path("gap/report.json")),
        "base_trial_sha256":sha(Path("trial/report.json")),"split_report_sha256":sha(Path("split/report.json")),"seam_report_sha256":sha(Path("seam/report.json")),"source_timeline_sha256":sha(Path("story/timeline.json")),
        "source_audio_sha256":sha(Path("story/dialogue.wav")),"roles":{},"zipper_report_sha256":sha(Path("zipper/report.json")),"samples":[],"seam_gate_pass":False,"geometry_gate_pass":False}
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
def update(tick):
    f,h=divmod(tick,2);scene.frame_set(f,subframe=.5*h);bpy.context.view_layer.update()
def geo(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        t=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
        assert len(p) and len(t) and np.isfinite(p).all()
        return p,t
    finally:ev.to_mesh_clear()
def components(m):
    adj=[[] for _ in m.vertices]
    for e in m.edges:
        a,b=e.vertices;adj[a].append(b);adj[b].append(a)
    seen=set();groups=[]
    for i in range(len(adj)):
        if i in seen:continue
        seen.add(i);stack=[i];g=[]
        while stack:
            a=stack.pop();g.append(a)
            for b in adj[a]:
                if b not in seen:seen.add(b);stack.append(b)
        groups.append(np.array(sorted(g),dtype=int))
    return groups
def tree(p,t):
    return p.min(0),p.max(0),BVHTree.FromPolygons([Vector(v) for v in p],t.tolist(),all_triangles=True,epsilon=0.)
def overlap(a,b):
    if np.any(a[1]<b[0]) or np.any(b[1]<a[0]):return []
    return a[2].overlap(b[2])
def edges(t):
    return Counter(tuple(sorted((int(a),int(b)))) for tri in t for a,b in zip(tri,np.roll(tri,-1)))
def split_open(p,t,w,lower):
    mapping=[];ids={};faces=[];provenance=[]
    def vertex(a,b=None):
        if b is None:b=a
        a,b=sorted((int(a),int(b)));k=(a,b)
        if k not in ids:
            alpha=0. if a==b else float((.5-w[a])/(w[b]-w[a]))
            assert 0<=alpha<=1
            ids[k]=len(mapping);mapping.append((a,b,alpha))
        return ids[k]
    def inside(i):return w[i]>=.5 if lower else w[i]<=.5
    for ti,tri in enumerate(t):
        poly=[]
        for a,b in zip(tri,np.roll(tri,-1)):
            if inside(a):poly.append(vertex(a))
            if inside(a)!=inside(b):poly.append(vertex(a,b))
        for k in range(1,len(poly)-1):
            faces.append((poly[0],poly[k],poly[k+1]));provenance.append(ti)
    aa=np.array([a for a,b,v in mapping],dtype=int);bb=np.array([b for a,b,v in mapping],dtype=int)
    alpha=np.array([v for a,b,v in mapping],dtype=float)
    f=np.array(faces,dtype=int);prov=np.array(provenance,dtype=int)
    pos=p[aa]*(1-alpha[:,None])+p[bb]*alpha[:,None]
    ed=edges(f);seam=sum(n==1 and all(aa[i]!=bb[i] for i in k) for k,n in ed.items())
    assert seam==63 and not any(n>2 for n in ed.values())
    assert (np.linalg.norm(np.cross(pos[f[:,1]]-pos[f[:,0]],pos[f[:,2]]-pos[f[:,0]]),axis=1)>1e-14).all()
    return aa,bb,alpha,f,prov
objects={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
names={"Alex":["Alex","Alex.short01","Alex.male_casualsuit01","Alex.story_tongue"],
       "Emma":["Emma","Emma.long01","Emma.female_casualsuit01","Emma.story_tongue"]}
layouts={}
update(2)
for r,o in objects.items():
    p,t=geo(o);groups=components(o.data)
    assert [len(g) for g in groups]==[1852]+[63]*32
    labels=np.full(len(p),-1,dtype=int)
    for i,g in enumerate(groups):labels[g]=i
    assert np.all(labels[t]==labels[t[:,0]][:,None])
    base=groups[0];base_tri_idx=np.flatnonzero(labels[t[:,0]]==0);bt=t[base_tri_idx]
    remap=np.full(len(p),-1,dtype=int);remap[base]=np.arange(len(base));bt=remap[bt]
    lower=labels[t[:,0]]>=1;lower&=labels[t[:,0]]<=16
    upper=labels[t[:,0]]>=17
    lt=tree(p,t[lower]);ut=tree(p,t[upper])
    dl=np.array([lt[2].find_nearest(Vector(v))[3] for v in p[base]])
    du=np.array([ut[2].find_nearest(Vector(v))[3] for v in p[base]])
    assert np.isfinite(dl).all() and np.isfinite(du).all() and np.all(dl+du>1e-9)
    w=du/(dl+du)
    assert hashlib.sha256(w.tobytes()).hexdigest()==trial["roles"][r]["base_weight_sha256"]
    lo=split_open(p[base],bt,w,True);hi=split_open(p[base],bt,w,False)
    assert set(lo[4])|set(hi[4])==set(range(len(bt)))
    for sh,k in zip((lo,hi),("lower","upper")):
        expected=zipper_report["roles"][r]["shells"][0][k]
        assert len(sh[0])==expected["vertices"] and len(sh[3])==expected["triangles"] and len(set(sh[4]))==expected["source_triangles"]
    # Keep all crown triangles and split source-triangle identities.
    parts=[];posmap=[]
    for mask in (lower,upper):
        idx=np.flatnonzero(mask);v=np.unique(t[idx]);rm=np.full(len(p),-1,dtype=int);rm[v]=np.arange(len(v))
        parts.append((v,rm[t[idx]],idx))
    layouts[r]=(t,base,base_tri_idx,(lo,hi),parts,trial["roles"][r]["separation"])
    report["roles"][r]={"open_cut_edges_per_shell":63,"trials":[
        {"center":c,"samples":0,"raw_peak":[0,0,0],"mapped_peak":[0,0,0],"raw_total":[0,0,0],"mapped_total":[0,0,0],
         "raw_historical_limit_violations":0,"raw_per_frame_increase_samples":0,"mapped_historical_limit_violations":0,
         "mapped_per_frame_increase_samples":0,"new_source_contact_pairs":[0,0],"removed_source_contact_pairs":[0,0]} for c in (0,1)]}
save()
def candidate(r,p,t,center):
    topo,base,bti,shells,parts,sep=layouts[r]
    assert np.array_equal(t,topo)
    points=[];tri=[];prov=[];off=0
    for i,(sh,part) in enumerate(zip(shells,parts)):
        dz=np.array([0.,0.,sep*(center-1+i)])
        a,b,alpha,f,si=sh
        q=p[base[a]]*(1-alpha[:,None])+p[base[b]]*alpha[:,None]+dz
        points.append(q);tri.append(f+off);prov.append(bti[si]);off+=len(q)
        v,tt,idx=part;q=p[v]+dz
        points.append(q);tri.append(tt+off);prov.append(idx);off+=len(q)
    pp=np.concatenate(points);tt=np.concatenate(tri);pr=np.concatenate(prov)
    assert len(set(pr))==len(t) and set(pr)==set(range(len(t)))
    return tree(pp,tt),pr
def mapped(hits,provenance):
    return {(int(a),int(provenance[b])) for a,b in hits}
def summary(old,base_pairs,actual,prov,body,tongue):
    # Orient both overlap lists with the unchanged mesh first, tooth second.
    h=[overlap(body,actual),overlap(tongue,actual)]
    pairs=[mapped(x,prov) for x in h]
    raw=[len(x) for x in h]+[old[2]]
    mp=[len(x) for x in pairs]+[old[2]]
    return {"raw":raw,"mapped":mp,"new_source_pairs":[len(a-b) for a,b in zip(pairs,base_pairs)],
            "removed_source_pairs":[len(b-a) for a,b in zip(pairs,base_pairs)]}
def add(total,result,old,r):
    total["samples"]+=1
    for mode in ("raw","mapped"):
        vals=result[mode]
        total[mode+"_peak"]=[max(a,b) for a,b in zip(total[mode+"_peak"],vals)]
        total[mode+"_total"]=[a+b for a,b in zip(total[mode+"_total"],vals)]
        total[mode+"_historical_limit_violations"]+=int(any(a>b for a,b in zip(vals,limits[r])))
        total[mode+"_per_frame_increase_samples"]+=int(any(a>b for a,b in zip(vals,old)))
    for k in ("new_source_pairs","removed_source_pairs"):
        key=k.replace("_pairs","_contact_pairs")
        total[key]=[a+b for a,b in zip(total[key],result[k])]
report["cross_actor_combinations"]=[{"alex_center":a,"emma_center":b,"samples":0,"pair_checks":0,"overlap_samples":0,"triangle_pairs":0} for a,b in itertools.product((0,1),repeat=2)]
report["baseline_cross_actor"]={"samples":0,"pair_checks":0,"overlap_samples":0,"triangle_pairs":0}
for tick in range(2,1441):
    update(tick);oldrow=src["samples"][tick-2];gr=gap["samples"][tick-2]
    assert oldrow["frame"]==gr["frame"]==tick/2 and scene.camera.name==oldrow["camera"]==gr["camera"]
    row={"frame":tick/2,"camera":scene.camera.name,"roles":{},"cross_actor":[]}
    geos={};orig={};candidates={}
    for r in roles:
        geos[r]={n:tree(*geo(bpy.data.objects[n])) for n in names[r]}
        p,t=geo(objects[r]);orig[r]=tree(p,t)
        b,u=geos[r][r],geos[r][r+".story_tongue"]
        h=[overlap(b,orig[r]),overlap(u,orig[r])]
        old=[len(x) for x in h]+[len(overlap(b,u))]
        assert old==oldrow["oral_after"][r],(tick,r,old,oldrow["oral_after"][r])
        base_pairs=[{(int(a),int(b)) for a,b in x} for x in h]
        candidates[r]={};rr=[]
        for center,total in zip((0,1),report["roles"][r]["trials"]):
            actual,prov=candidate(r,p,t,center);candidates[r][center]=actual
            result=summary(old,base_pairs,actual,prov,b,u)
            add(total,result,old,r)
            rr.append({"center":center,**result})
        row["roles"][r]={"baseline":old,"trials":rr}
    def cross(a,b):
        return sum(len(overlap(x,y)) for x,y in itertools.product(list(geos["Alex"].values())+[a],list(geos["Emma"].values())+[b]))
    # Original nine body/hair/clothes pairs plus all remaining cross-person tooth/tongue combinations.
    for an in names["Alex"][:3]:
        for en in names["Emma"][:3]:
            assert len(overlap(geos["Alex"][an],geos["Emma"][en]))==oldrow["contacts"][an+" vs "+en]==0
    n=cross(orig["Alex"],orig["Emma"]);m=report["baseline_cross_actor"]
    m["samples"]+=1;m["pair_checks"]+=25;m["overlap_samples"]+=int(n>0);m["triangle_pairs"]+=n
    row["baseline_cross_actor_triangle_pairs"]=n
    for m in report["cross_actor_combinations"]:
        n=cross(candidates["Alex"][m["alex_center"]],candidates["Emma"][m["emma_center"]])
        m["samples"]+=1;m["pair_checks"]+=25;m["overlap_samples"]+=int(n>0);m["triangle_pairs"]+=n
        row["cross_actor"].append(n)
    report["samples"].append(row)
    if tick%240==0:save();print("TRIO_OPEN_SPLIT_ORAL_PROGRESS",tick/2,flush=True)
for r in roles:
    for m in report["roles"][r]["trials"]:
        assert m["samples"]==1439
        m["strict_raw_oral_pass"]=m["raw_historical_limit_violations"]==m["raw_per_frame_increase_samples"]==0
        m["mapped_diagnostic_pass"]=m["mapped_historical_limit_violations"]==m["mapped_per_frame_increase_samples"]==0
assert len(report["samples"])==1439 and all(m["samples"]==1439 and m["pair_checks"]==1439*25 for m in report["cross_actor_combinations"])
assert sha(prior)==report["source_blend_sha256"] and sha(Path("story/timeline.json"))==report["source_timeline_sha256"] and sha(Path("story/dialogue.wav"))==report["source_audio_sha256"]
report.update({"diagnostic_pass":True,"sample_count":1439,"oral_regression_performed":True,
"limitations":"Open 0.5 split only; all 63 cut edges per shell remain. Raw triangle overlap counts are still the strict original oral gate; provenance-mapped unique source pairs only diagnose tessellation count changes. New and removed pairs separately counted. Four cross-person placement combinations across five meshes per actor. No cap, no geometry acceptance, no saved candidate, no render permission, no anatomical or continuous collision claim."})
save()
print("TRIO_OPEN_SPLIT_ORAL_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
