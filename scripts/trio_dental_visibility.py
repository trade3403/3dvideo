"""Visibility-led rigid dental placement diagnostic. No scene edits.
Quantify directly visible crowns, not material brightness or phoneme quality.
"""
import bpy,json,hashlib,itertools,math
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
out=Path("output");out.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
source=Path("bake/trio-independent-dental-diagnostic.blend")
bake=read("bake/report.json");visual=read("visual/report.json");t=read("story/timeline.json")
assert sha(source)==sha(bpy.data.filepath)==bake["blend_sha256"]==visual["source_blend_sha256"]
assert visual["diagnostic_pass"] and visual["image_count"]==14 and visual["bake_report_sha256"]==sha("bake/report.json")
assert bake["diagnostic_pass"] and bake["candidate_saved"] and bake["raw_oral_zero_pass"] and bake["new_asset_sampled_geometry_pass"] and bake["reload_checks"]==1439
assert not any(x[k] for x in (visual,bake) for k in ("ready_for_render","visual_acceptance","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived"))
assert sha("story/timeline.json")==bake["source_timeline_sha256"]==visual["timeline_sha256"] and sha("story/dialogue.wav")==bake["source_audio_sha256"]==visual["audio_sha256"]
assert t["story_id"]=="small_steps_trio_030" and t["frames"]==720
scene=bpy.context.scene;roles=("Alex","Emma")
new={r:bpy.data.objects[bake["roles"][r]["mesh_name"]] for r in roles}
old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
assert all(o.hide_render for o in old.values()) and all(not o.hide_render for o in new.values())
# Keep hidden backup render-invisible but evaluate its animated mesh for rays.
for o in old.values():o.hide_set(False)
bpy.context.view_layer.update()
report={"diagnostic_pass":False,"candidate_saved":False,"ready_for_render":False,"visual_acceptance":False,"new_asset_accepted":False,
 "original_rigidity_gate_pass":False,"original_zero_overlap_gate_waived":False,"source_blend_sha256":sha(source),
 "bake_report_sha256":sha("bake/report.json"),"visual_report_sha256":sha("visual/report.json"),
 "timeline_sha256":sha("story/timeline.json"),"audio_sha256":sha("story/dialogue.wav"),"roles":{},"samples":[]}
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

# All components receive the same world-space translation; topology, size,
# support separation and relative intercomponent geometry remain fixed.
offsets=(0.,.00025,.0005,.00075,.001,.0015,.002)
layouts={}
update(2)
for r in roles:
    p,tri=geo(new[r]);groups=components(new[r].data)
    assert len(groups)==34 and len(p)==2064 and len(tri)==3992
    q,ot=geo(old[r]);og=components(old[r].data)
    assert [len(g) for g in og]==[1852]+[63]*32
    labels=np.full(len(p),-1,dtype=int)
    for i,g in enumerate(groups):labels[g]=i
    assert np.all(labels[tri]==labels[tri[:,0]][:,None])
    assert all(len(g)<100 for g in groups[:32]) and all(len(g)==194 for g in groups[32:])
    ol=np.full(len(q),-1,dtype=int)
    for i,g in enumerate(og):ol[g]=i
    assert np.all(ol[ot]==ol[ot[:,0]][:,None])
    parts=[]
    for i,g in enumerate(groups):
        remap=np.full(len(p),-1,dtype=int);remap[g]=np.arange(len(g))
        parts.append((g,remap[tri[labels[tri[:,0]]==i]]))
    cam=bpy.data.objects["Layout."+r+"Solo"]
    direction=np.array(cam.matrix_world.to_3x3().col[2],dtype=float);direction[2]=0
    direction/=np.linalg.norm(direction)
    layouts[r]=(tri,ot,parts,labels[tri[:,0]]<32,ol[ot[:,0]]>0,direction)
    report["roles"][r]={"offset_direction_world":direction.tolist(),"probe_frames":[],"trials":[],"selected_offset":None,"full_trial":None}
def parts_of(r,p):
    return [(p[g],tt) for g,tt in layouts[r][2]]
def mouth(r):
    return tree(*geo(bpy.data.objects[r])),tree(*geo(bpy.data.objects[r+".story_tongue"]))
def oral(p,tri,bb,ub):
    tb=tree(p,tri);return [count(bb,tb),count(tb,ub),count(bb,ub)]
def jaw(r):
    keys=bpy.data.objects[r].data.shape_keys.evaluated_get(bpy.context.evaluated_depsgraph_get()).key_blocks
    return float(keys["!ex-jawOpen"].value)
# Include all four inspected speech frames, plus the actual evaluated jaw
# maximum in each human closeup. The new geometry was not visible at Alex 35.
cases={r:{x["frame"] for x in visual["pairs"] if x["role"]==r} for r in roles}
for i,line in enumerate(t["lines"]):
    r=line["role"]
    if r not in roles:continue
    frames=[c["frame"] for c in t["cues"] if c["line"]==i and c["camera"]=="Layout."+r+"Solo"]
    assert frames
    vals=[]
    for f in frames:update(2*f);vals.append((jaw(r),-f))
    cases[r].add(-max(vals)[1])
assert 35 in cases["Alex"]
def ray_grid(cam,p):
    assert cam.data.type=="ORTHO" and abs(cam.data.shift_x)<1e-12 and abs(cam.data.shift_y)<1e-12
    assert (scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage)==(960,540,100)
    b=np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
    c=np.array(cam.matrix_world.translation);w=float(cam.data.ortho_scale)
    q=(p-c)@b.T
    xy=np.column_stack((.5+q[:,0]/w,.5+q[:,1]/(w*9/16)))
    ref=world_to_camera_view(scene,cam,Vector(p[0]))
    assert abs(ref.x-xy[0,0])<1e-5 and abs(ref.y-xy[0,1])<1e-5
    assert (q[:,2]<-cam.data.clip_start).all() and (q[:,2]>-cam.data.clip_end).all()
    lo=np.maximum(0,np.floor(xy.min(0)*[960,540]).astype(int)-8);hi=np.minimum([960,540],np.ceil(xy.max(0)*[960,540]).astype(int)+8)
    assert np.all(hi>lo)
    origins=[Vector(c+b[0]*((x+.5)/960-.5)*w+b[1]*((y+.5)/540-.5)*w*9/16-b[2]*cam.data.clip_start)
             for y in range(lo[1],hi[1]) for x in range(lo[0],hi[0])]
    return origins,Vector(-b[2]),[int(x) for x in np.r_[lo,hi]]
def ray_distance(tree_,o,d):
    _,_,idx,dist=tree_.ray_cast(o,d)
    return (math.inf,None) if idx is None else (float(dist),int(idx))
def visible(tr,mask,origins,d,occlusion):
    crown=0;support=0;blocked=0;projected=0
    for o,depth in zip(origins,occlusion):
        dist,i=ray_distance(tr,o,d)
        if i is None:continue
        if mask[i]:projected+=1
        if dist+1e-7<depth:
            if mask[i]:crown+=1
            else:support+=1
        elif mask[i]:blocked+=1
    return {"visible_crown_pixels":crown,"visible_support_pixels":support,"occluded_crown_pixels":blocked,"projected_crown_pixels":projected}
for r in roles:
    tri,ot,parts,newmask,oldmask,direction=layouts[r];m=report["roles"][r]
    m["trials"]=[{"offset":x,"probe_geometry_failures":0,"probe_oral_failures":0,"visible_crown_pixels_total":0,"visible_support_pixels_total":0,"probe_visibility_regressions":0} for x in offsets]
    for f in sorted(cases[r]):
        update(2*f);assert scene.camera.name=="Layout."+r+"Solo"
        p,tt=geo(new[r]);q,oo=geo(old[r]);assert np.array_equal(tt,tri) and np.array_equal(oo,ot)
        bb,ub=mouth(r)
        origins,d,roi=ray_grid(scene.camera,np.concatenate([q,p,p+direction*max(offsets)]))
        # Include all visible non-dental scene meshes that intersect the
        # screen rays. Body and tongue are mandatory; attachments can occlude.
        occluders=[bb[2],ub[2]]
        for o in scene.objects:
            if o.type!="MESH" or o.hide_render or o in new.values() or o.name in (r,r+".story_tongue"):continue
            if o.name.startswith(r):occluders.append(tree(*geo(o))[2])
        depth=[min(ray_distance(a,o,d)[0] for a in occluders) for o in origins]
        baseline=visible(bvh(q,ot),oldmask,origins,d,depth)
        row={"frame":f,"jaw":jaw(r),"roi_bottom_up_xyxy":roi,"ray_count":len(origins),"old":baseline,"offsets":[]}
        zero=None
        for x,total in zip(offsets,m["trials"]):
            moved=p+direction*x;g=audit(parts_of(r,moved));oc=oral(moved,tri,bb,ub)
            v=visible(bvh(moved,tri),newmask,origins,d,depth)
            if zero is None:
                zero=v;assert clear(g) and oc==[0,0,0]
            total["probe_geometry_failures"]+=int(not clear(g));total["probe_oral_failures"]+=int(any(oc))
            total["visible_crown_pixels_total"]+=v["visible_crown_pixels"];total["visible_support_pixels_total"]+=v["visible_support_pixels"]
            total["probe_visibility_regressions"]+=int(v["visible_crown_pixels"]<zero["visible_crown_pixels"])
            row["offsets"].append({"offset":x,"geometry":g,"oral":oc,**v})
        m["probe_frames"].append(row);save();print("TRIO_DENTAL_VISIBILITY_PROBE",r,f,flush=True)
    base=m["trials"][0]
    # Require improvement, no per-probe visibility regression or extra exposed
    # support, and zero all tested contacts. Do not optimize brightness.
    eligible=[x for x in m["trials"][1:] if not any(x[k] for k in ("probe_geometry_failures","probe_oral_failures","probe_visibility_regressions"))
        and x["visible_crown_pixels_total"]>base["visible_crown_pixels_total"] and x["visible_support_pixels_total"]<=base["visible_support_pixels_total"]]
    if eligible:
        best=max(eligible,key=lambda x:(x["visible_crown_pixels_total"],-x["offset"]))
        m["selected_offset"]=best["offset"]
        m["full_trial"]={"samples":0,"geometry_failure_samples":0,"oral_failure_samples":0,"cross_actor_overlap_samples":0,"environment_overlap_samples":0,
          "max_edge_error":0.,"max_translation":0.}
save()
# Full sampled gate for any selected rigid adjustment, preserving the new
# reference edges and checking cross-character and environment contacts.
def lazy(p,t):return [p,t,p.min(0),p.max(0),None]
def lazyhit(a,b):
    if np.any(a[3]<b[2]) or np.any(b[3]<a[2]):return 0
    for x in (a,b):
        if x[4] is None:x[4]=bvh(x[0],x[1])
    return len(a[4].overlap(b[4]))
def ref_edges(r,p):
    return [np.linalg.norm(p[g][e[:,0]]-p[g][e[:,1]],axis=1) for g,tt in layouts[r][2] for e in [np.unique(np.sort(np.concatenate([tt[:,[0,1]],tt[:,[1,2]],tt[:,[2,0]]]),axis=1),axis=0)]]
update(2);refs={r:ref_edges(r,geo(new[r])[0]) for r in roles};cache={r:{} for r in roles}
active=any(report["roles"][r]["selected_offset"] is not None for r in roles)
for tick in range(2,1441):
    update(tick);src=bake["samples"][tick-2]
    assert src["frame"]==tick/2 and scene.camera.name==src["camera"]
    row={"frame":tick/2,"camera":scene.camera.name,"roles":{}}
    if active:
        gs={};ps={}
        for r in roles:
            p,tt=geo(new[r]);assert np.array_equal(tt,layouts[r][0])
            shift=report["roles"][r]["selected_offset"] or 0.
            ps[r]=(p+layouts[r][-1]*shift,tt)
        gs={o.name:lazy(*geo(o)) for o in scene.objects if o.type=="MESH" and not o.hide_render and o not in new.values()}
        for r in roles:gs[new[r].name]=lazy(*ps[r])
        for r in roles:
            m=report["roles"][r];x=m["full_trial"]
            if x is None:row["roles"][r]=None;continue
            p,tt=ps[r];bb,ub=mouth(r);oc=oral(p,tt,bb,ub)
            key=hashlib.sha256(p.tobytes()).hexdigest()
            if key not in cache[r]:
                g=audit(parts_of(r,p))
                err=max(float(np.abs(ll[rr>1e-5]/rr[rr>1e-5]-1).max()) for ll,rr in zip(ref_edges(r,p),refs[r]))
                cache[r][key]=(g,err)
            g,err=cache[r][key];other="Emma" if r=="Alex" else "Alex"
            cross=sum(lazyhit(gs[new[r].name],v) for n,v in gs.items() if n.startswith((other,"Robot.")))
            env=sum(lazyhit(gs[new[r].name],gs[n]) for n in ("Trio.StudioFloor","Trio.StudioBackdrop"))
            x["samples"]+=1;x["geometry_failure_samples"]+=int(not clear(g) or err>=.005);x["oral_failure_samples"]+=int(any(oc))
            x["cross_actor_overlap_samples"]+=int(cross>0);x["environment_overlap_samples"]+=int(env>0)
            x["max_edge_error"]=max(x["max_edge_error"],err);x["max_translation"]=m["selected_offset"]
            row["roles"][r]={"geometry":g,"oral":oc,"edge_error":err,"cross_triangle_pairs":cross,"environment_triangle_pairs":env}
    else:row["roles"]={r:None for r in roles}
    report["samples"].append(row)
    if tick%240==0:save();print("TRIO_DENTAL_VISIBILITY_REGRESSION",tick/2,flush=True)
for r in roles:
    x=report["roles"][r]["full_trial"]
    if x is not None:
        assert x["samples"]==1439
        x["sampled_feasible"]=not any(x[k] for k in ("geometry_failure_samples","oral_failure_samples","cross_actor_overlap_samples","environment_overlap_samples"))
assert len(report["samples"])==1439 and sha(source)==report["source_blend_sha256"]
assert sha("story/timeline.json")==report["timeline_sha256"] and sha("story/dialogue.wav")==report["audio_sha256"]
report.update({"diagnostic_pass":True,"sample_count":1439,"limitations":"Camera pixel-center first-hit proxy, no antialiasing, shading, lip translucency or visual acceptance. Occluders are subject visible meshes only, not all scene geometry. Seven fixed whole-dental translations toward camera, maximum .002 world units. Actual jaw maxima and previous still frames only for visibility. If no improved first-stage offset, no new geometry regression; otherwise at most one offset per role all 1439 poses, sampled surface/containment and oral/cross/environment gates. No scene edits or saved asset, no full camera revalidation, no original rigidity waiver, no continuous collision or rendering permission."})
save()
print("TRIO_DENTAL_VISIBILITY_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
