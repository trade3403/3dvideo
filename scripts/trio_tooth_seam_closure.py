"""Close the measured open 0.5 split seam by tracing its actual inherited boundary.
Read-only: close only boundary loops touching the split seam, retain provenance,
report consumed source boundaries and new cap contacts, no asset edits.
"""
import bpy,json,hashlib,itertools
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon

out=Path("output");out.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
prior=Path("previous/story30-clearance-candidate.blend")
src=json.loads(Path("previous/report.json").read_text())
gap=json.loads(Path("gap/report.json").read_text())
trial=json.loads(Path("trial/report.json").read_text())
split=json.loads(Path("split/report.json").read_text())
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
assert all(all(x["shells"][1][k]["remaining_cut_boundary_edges"]==63 for k in ("lower","upper")) for x in split["roles"].values())
assert sha(prior)==sha(bpy.data.filepath)==src["candidate_blend_sha256"]==gap["source_blend_sha256"]==trial["source_blend_sha256"]
assert sha(Path("gap/report.json"))==trial["gap_report_sha256"]
assert sha(Path("story/timeline.json"))==src["source_timeline_sha256"]==trial["source_timeline_sha256"]
assert sha(Path("story/dialogue.wav"))==src["source_audio_sha256"]==trial["source_audio_sha256"]
assert len(src["samples"])==len(gap["samples"])==trial["samples"]==1439
roles=("Alex","Emma");scene=bpy.context.scene
limits={"Alex":[0,389,0],"Emma":[57,387,0]}
assert src["historical_oral_peak_limits"]==limits
report={"diagnostic_pass":False,"ready_for_render":False,"candidate_saved":False,"original_zero_overlap_gate_waived":False,
        "story_id":timeline["story_id"],"source_blend_sha256":sha(prior),"gap_report_sha256":sha(Path("gap/report.json")),
        "base_trial_sha256":sha(Path("trial/report.json")),"split_report_sha256":sha(Path("split/report.json")),"source_timeline_sha256":sha(Path("story/timeline.json")),
        "source_audio_sha256":sha(Path("story/dialogue.wav")),"roles":{}}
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
def split_shell(p,t,w,threshold,lower):
    # Clip each source triangle in scalar space, interpolating shared edge
    # vertices once. Each output face retains its original triangle index.
    mapping=[];ids={};faces=[];provenance=[]
    def vertex(a,b=None):
        if b is None:b=a
        a,b=sorted((int(a),int(b)));k=(a,b)
        if k not in ids:
            alpha=0. if a==b else float((threshold-w[a])/(w[b]-w[a]))
            assert 0<=alpha<=1
            ids[k]=len(mapping);mapping.append((a,b,alpha))
        return ids[k]
    inside=lambda i: w[i]>=threshold if lower else w[i]<=threshold
    for ti,tri in enumerate(t):
        poly=[]
        for a,b in zip(tri,np.roll(tri,-1)):
            if inside(a):poly.append(vertex(a))
            if inside(a)!=inside(b):poly.append(vertex(a,b))
        if len(poly)<3:continue
        for k in range(1,len(poly)-1):
            faces.append((poly[0],poly[k],poly[k+1]));provenance.append(ti)
    assert faces
    aa=np.array([a for a,b,v in mapping],dtype=int);bb=np.array([b for a,b,v in mapping],dtype=int)
    alpha=np.array([v for a,b,v in mapping],dtype=float)
    pos=p[aa]*(1-alpha[:,None])+p[bb]*alpha[:,None]
    before=edges(faces);seam=[k for k,n in before.items() if n==1 and all(aa[i]!=bb[i] for i in k)]
    # The 63-edge cut chain ends on the original open asset boundary.
    # Follow the existing boundary to close its complete loop, rather than
    # inserting an arbitrary chord or dropping inherited source faces.
    seam=set(seam);assert len(seam)==63
    boundary={k for k,n in before.items() if n==1}
    adj=defaultdict(list)
    for a,b in boundary:adj[a].append(b);adj[b].append(a)
    remaining=set(adj);closed=0;open_components=0;cap_faces=0;max_nonplanarity=0.;cap_failures=0
    consumed_original_boundary=0;consumed_cut_boundary=0;loop_sizes=[]
    directed={(a,b) for tri in faces for a,b in zip(tri,np.roll(tri,-1)) if before[tuple(sorted((a,b)))]==1}
    while remaining:
        root=min(remaining);stack=[root];component=set()
        while stack:
            a=stack.pop()
            if a in component:continue
            component.add(a);stack.extend(adj[a])
        remaining-=component
        component_edges={k for k in boundary if k[0] in component and k[1] in component}
        if not component_edges&seam:continue
        if len(component)<3 or any(len(adj[a])!=2 for a in component):
            open_components+=1;continue
        loop=[root];last=None;cur=root
        while True:
            nxt=next(a for a in adj[cur] if a!=last)
            if nxt==root:break
            assert nxt not in loop
            loop.append(nxt);last,cur=cur,nxt
        assert set(loop)==component
        if (loop[0],loop[1]) in directed:loop.reverse()
        pp=pos[loop];center=pp.mean(0)
        _,_,vv=np.linalg.svd(pp-center,full_matrices=False)
        deviation=float(np.abs((pp-center)@vv[-1]).max())
        max_nonplanarity=max(max_nonplanarity,deviation)
        vectors=[Vector(v) for v in pp]
        try:
            # Blender returns indices into the supplied flattened polygon list.
            triangles=tessellate_polygon([vectors])
            converted=[]
            for tri in triangles:
                if isinstance(tri[0],int): idx=list(tri)
                else: idx=[min(range(len(pp)),key=lambda i:(vectors[i]-v).length_squared) for v in tri]
                converted.append(tuple(loop[i] for i in idx))
            if len(converted)!=len(loop)-2 or any(len(set(x))!=3 for x in converted):
                cap_failures+=1;continue
            ce=edges(converted)
            if any(ce[tuple(sorted((a,b)))]!=1 for a,b in zip(loop,np.roll(loop,-1))):
                cap_failures+=1;continue
            if any(before[edge]!=1 for edge,n in ce.items() if n==1):
                cap_failures+=1;continue
            # Verify orientation against original shell boundary, reverse all
            # cap triangles if tessellator chose the opposite orientation.
            capdir={(a,b) for tri in converted for a,b in zip(tri,np.roll(tri,-1)) if ce[tuple(sorted((a,b)))]==1}
            if (loop[0],loop[1]) not in capdir:converted=[(a,c,b) for a,b,c in converted]
            capdir={(a,b) for tri in converted for a,b in zip(tri,np.roll(tri,-1)) if ce[tuple(sorted((a,b)))]==1}
            if any((a,b) not in capdir or (b,a) not in directed for a,b in zip(loop,np.roll(loop,-1))):
                cap_failures+=1;continue
            faces.extend(converted);provenance.extend([-1]*len(converted));cap_faces+=len(converted);closed+=1
            consumed_cut_boundary+=len(component_edges&seam)
            consumed_original_boundary+=len(component_edges-seam);loop_sizes.append(len(loop))
        except (ValueError,RuntimeError,IndexError,TypeError):
            cap_failures+=1
    f=np.array(faces,dtype=int);prov=np.array(provenance,dtype=int);after=edges(f)
    remaining_seam=sum(after[k]==1 for k in seam)
    new_boundary_edges=sum(n==1 and k not in boundary for k,n in after.items())
    areas=np.linalg.norm(np.cross(pos[f[:,1]]-pos[f[:,0]],pos[f[:,2]]-pos[f[:,0]]),axis=1)
    stats={"vertices":len(pos),"triangles":len(f),"source_triangles":len(set(prov[prov>=0].tolist())),
           "cap_triangles":cap_faces,"closed_seam_loops":closed,"open_seam_components":open_components,
           "cap_failures":cap_failures,"remaining_cut_boundary_edges":remaining_seam,
           "consumed_original_boundary_edges":consumed_original_boundary,"consumed_cut_boundary_edges":consumed_cut_boundary,
           "new_boundary_edges":new_boundary_edges,"capped_loop_sizes":loop_sizes,
           "all_boundary_edges":sum(n==1 for n in after.values()),"nonmanifold_edges":sum(n>2 for n in after.values()),
           "degenerate_triangles":int((areas<=1e-14).sum()),"max_seam_nonplanarity":max_nonplanarity}
    return (aa,bb,alpha,f,prov,stats)
def shell_at(p,sh,dz):
    a,b,v,f,prov,stats=sh
    q=p[a]*(1-v[:,None])+p[b]*v[:,None];q[:,2]+=dz
    return q,f,prov
def source_contacts(a,b,prova,provb):
    raw=overlap(a,b);unique=set();caps=0
    for i,j in raw:
        u,v=int(prova[i]),int(provb[j])
        if u<0 or v<0:caps+=1
        else:unique.add((u,v))
    return unique,caps,len(raw)
obs={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
layouts={};caches={r:{} for r in roles}
update(2)
for r,o in obs.items():
    p,t=geo(o);groups=components(o.data)
    assert [len(g) for g in groups]==[1852]+[63]*32
    labels=np.full(len(p),-1,dtype=int)
    for i,g in enumerate(groups):labels[g]=i
    assert np.all(labels[t]==labels[t[:,0]][:,None])
    local=[]
    for i,g in enumerate(groups):
        remap=np.full(len(p),-1,dtype=int);remap[g]=np.arange(len(g))
        tt=remap[t[labels[t[:,0]]==i]]
        assert len(tt)==(3536 if i==0 else 112)
        local.append((g,tt))
    assert all(np.linalg.norm(p[g].mean(0)-gap["roles"][r]["islands"][i]["centroid_first"])<1e-6 for i,g in enumerate(groups))
    base,bt=local[0];bp=p[base]
    lt=tree(p,t[(labels[t[:,0]]>=1)&(labels[t[:,0]]<=16)]);ut=tree(p,t[labels[t[:,0]]>=17])
    dl=np.array([lt[2].find_nearest(Vector(v))[3] for v in bp]);du=np.array([ut[2].find_nearest(Vector(v))[3] for v in bp])
    assert np.isfinite(dl).all() and np.isfinite(du).all() and np.all(dl+du>1e-9)
    w=du/(dl+du)
    assert hashlib.sha256(w.tobytes()).hexdigest()==trial["roles"][r]["base_weight_sha256"]
    sep=trial["roles"][r]["separation"]
    variants=[]
    for threshold in (.5,):
        assert np.min(np.abs(w-threshold))>1e-12
        low=split_shell(bp,bt,w,threshold,True);up=split_shell(bp,bt,w,threshold,False)
        assert set(low[4][low[4]>=0])|set(up[4][up[4]>=0])==set(range(len(bt)))
        variants.append((low,up))
    oldedges=edges(bt)
    report["roles"][r]={"source_base_boundary_edges":sum(n==1 for n in oldedges.values()),
        "source_base_nonmanifold_edges":sum(n>2 for n in oldedges.values()),"separation":sep,
        "shells":[{"threshold":h,"lower":v[0][-1],"upper":v[1][-1]} for h,v in zip((.5,),variants)],
        "trials":[{"threshold":h,"center":c,"samples":0,"cross_row_triangle_pairs":0,"shell_shell_triangle_pairs":0,
          "new_cap_contact_pairs":0,"cap_nonadjacent_self_overlap_pairs":0,"base_pair_increase_samples":0,"crown_pair_increase_samples":0,
          "max_crown_edge_error":0.,"max_shell_edge_error":0.} for h in (.5,) for c in (0.,1.)]}
    e=np.array([tuple(x.vertices) for x in o.data.edges],dtype=int)
    ref=np.linalg.norm(p[e[:,0]]-p[e[:,1]],axis=1);valid=(ref>1e-5)&(labels[e[:,0]]!=0)
    assert valid.any()
    shell_refs=[]
    for low,up in variants:
        arr=[]
        for sh in (low,up):
            q,f,_=shell_at(bp,sh,0.)
            ee=np.array(list(edges(f)),dtype=int);ll=np.linalg.norm(q[ee[:,0]]-q[ee[:,1]],axis=1)
            arr.append((ee,ll,ll>1e-5))
        shell_refs.append(arr)
    layouts[r]=(t,local,variants,e,ref,valid,shell_refs,sep)
save()
def inspect(r,p,t,expected):
    topo,local,variants,e,ref,valid,shell_refs,sep=layouts[r]
    assert np.array_equal(t,topo)
    key=hashlib.sha256(p.tobytes()).hexdigest()
    if key in caches[r]:
        cached=caches[r][key];assert cached[0]==expected;return cached[1]
    original=[tree(p[g],tt) for g,tt in local]
    actual={}
    for i,j in itertools.combinations(range(33),2):
        n=len(overlap(original[i],original[j]))
        if n:actual[f"{i:02d}:{j:02d}"]=n
    assert actual==expected
    bp=p[local[0][0]]
    results=[]
    for vi,(lo,hi) in enumerate(variants):
        for center in (0.,1.):
            shifts=(sep*(center-1),sep*center)
            shells=[shell_at(bp,sh,dz) for sh,dz in zip((lo,hi),shifts)]
            st=[tree(q,f) for q,f,prov in shells]
            crown=[tree(p[g]+np.array([0.,0.,shifts[int(i>16)]]),tt) for i,(g,tt) in enumerate(local) if i]
            stat={"cross_row_triangle_pairs":0,"shell_shell_triangle_pairs":len(overlap(*st)),
                  "new_cap_contact_pairs":0,"cap_nonadjacent_self_overlap_pairs":0,"base_pair_increase_samples":0,"crown_pair_increase_samples":0}
            for tr,(_,f,prov) in zip(st,shells):
                for a,b in tr[2].overlap(tr[2]):
                    if a>=b or (prov[a]>=0 and prov[b]>=0):continue
                    if not set(f[a]).intersection(f[b]):stat["cap_nonadjacent_self_overlap_pairs"]+=1
            for i,j in itertools.combinations(range(1,33),2):
                n=len(overlap(crown[i-1],crown[j-1]))
                stat["crown_pair_increase_samples"]+=int(n>expected.get(f"{i:02d}:{j:02d}",0))
                if (i<=16)!=(j<=16):stat["cross_row_triangle_pairs"]+=n
            for i in range(1,33):
                hits=set();cap=0
                for tree_,(_,f,prov) in zip(st,shells):
                    contact,n,_=source_contacts(tree_,crown[i-1],prov,np.arange(len(local[i][1])))
                    hits|=contact;cap+=n
                stat["new_cap_contact_pairs"]+=cap
                stat["base_pair_increase_samples"]+=int(len(hits)+cap>expected.get(f"00:{i:02d}",0))
            q=p.copy()
            for i,(g,tt) in enumerate(local):
                if i:q[g,2]+=shifts[int(i>16)]
            length=np.linalg.norm(q[e[:,0]]-q[e[:,1]],axis=1)
            stat["max_crown_edge_error"]=float(np.abs(length[valid]/ref[valid]-1).max())
            errs=[]
            for (q,f,prov),(ee,ll,vv) in zip(shells,shell_refs[vi]):
                length=np.linalg.norm(q[ee[:,0]]-q[ee[:,1]],axis=1)
                errs.append(float(np.abs(length[vv]/ll[vv]-1).max()))
            stat["max_shell_edge_error"]=max(errs)
            results.append(stat)
    caches[r][key]=(actual,results)
    return results
for tick in range(2,1441):
    update(tick);row=gap["samples"][tick-2];old=src["samples"][tick-2]
    assert row["frame"]==old["frame"]==tick/2 and scene.camera.name==row["camera"]==old["camera"]
    for r in roles:
        p,t=geo(obs[r]);res=inspect(r,p,t,row["roles"][r]["overlaps"])
        for total,x in zip(report["roles"][r]["trials"],res):
            total["samples"]+=1
            for k,v in x.items():
                if k.startswith("max_"):total[k]=max(total[k],v)
                else:total[k]+=v
    if tick%240==0:save();print("TRIO_SEAM_CLOSURE_PROGRESS",tick/2,flush=True)
for r in roles:
    m=report["roles"][r];m["unique_evaluated_geometries"]=len(caches[r])
    assert all(x["samples"]==1439 for x in m["trials"])
    good=[]
    for i,x in enumerate(m["trials"]):
        sh=m["shells"][0]
        topo_ok=all(not any(sh[k][n] for n in ("open_seam_components","cap_failures","remaining_cut_boundary_edges","new_boundary_edges","nonmanifold_edges","degenerate_triangles")) for k in ("lower","upper"))
        if topo_ok and not any(x[k] for k in ("cross_row_triangle_pairs","shell_shell_triangle_pairs","new_cap_contact_pairs","cap_nonadjacent_self_overlap_pairs","base_pair_increase_samples","crown_pair_increase_samples")) and max(x["max_crown_edge_error"],x["max_shell_edge_error"])<.005:
            good.append(i)
    m["geometry_qualified_indices"]=good
assert sha(prior)==report["source_blend_sha256"]
report.update({"diagnostic_pass":True,"samples":1439,"oral_regression_performed":False,
 "limitations":"Measured 0.5 split only. Close existing boundary loops touching cut seam, explicitly count original boundary edges consumed; no arbitrary chord or removal of source faces. New cap contacts and nonadjacent cap self-overlap sampled, not full self-intersection or containment proof. Original holes not touching seam may remain. New shell edge reference is first rebuilt pose. No full oral regression or saved candidate; geometry-qualified options require evaluated scene and oral verification. No signed depth, continuous collision, anatomy, or original zero-overlap waiver."})
save()
print("TRIO_SEAM_CLOSURE_RESULT",json.dumps(report),flush=True)
