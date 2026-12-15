"""Chapter two bounded dialogue nod/turn, head-local oral following, full regression and matched preview."""
import bpy,json,hashlib,math,itertools,wave,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from trio_head_response import head_response
from pathlib import Path
from mathutils import Vector,Quaternion,Matrix
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
import numpy as np
out=Path("output").resolve();out.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
source=Path("motion/output/trio-chapter02-dialogue-motion.blend")
grounded=read("motion/output/report.json");t=read("story/timeline.json")
flags=("ready_for_render","visual_acceptance","motion_naturalness_approved","new_asset_accepted","original_rigidity_gate_pass","original_zero_overlap_gate_waived","original_raw_oral_zero_pass","phoneme_sync_verified","continuous_collision_verified")
assert grounded["diagnostic_pass"] and grounded["candidate_saved"] and grounded["sample_count"]==grounded["exact_reloaded_state_matches"]==grounded["exact_trial_matches"]==grounded["exact_keyed_matches"]==len(grounded["samples"])==1439
assert grounded["story_id"]==t["story_id"]=="small_steps_trio_060_part2"
assert sha(source)==sha(bpy.data.filepath)==grounded["blend_sha256"]
assert sha("story/timeline.json")==grounded["timeline_sha256"] and sha("story/dialogue.wav")==grounded["audio_sha256"]
assert not any(grounded[k] for k in flags)
assert grounded["frame_count"]==288 and grounded["duration_seconds"]==12
for k in ("video","exact_pcm"):
    row=grounded[k];assert sha(Path("motion/output")/row["file"])==row["sha256"]
assert [x["frame"] for x in grounded["samples"]]==[1+i*.5 for i in range(1439)]
assert all(x["cross_pair_checks"]==464 and x["cross_triangle_pairs"]==x["environment_triangle_pairs"]==0 and all(v==[0,0,0] for v in x["raw_oral"].values()) and x["dental_exact"] and x["pass"] and x["own_contact_pass"] and x["protected_mesh_pass"] for x in grounded["samples"])
s=bpy.context.scene;roles=("Alex","Emma");labels=roles+("Pip",)
assert t["frames"]==720 and [x["role"] for x in t["lines"]]==["Alex","Emma","Pip"]*2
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
upper={r:rigs[r].pose.bones["head"] for r in roles}
lower={r:rigs[r].pose.bones["upperarm01.R" if r=="Alex" else "lowerarm01.R"] for r in roles}
report={k:False for k in flags}
report.update(diagnostic_pass=False,candidate_saved=False,story_id=t["story_id"],source_blend_sha256=sha(source),grounded_report_sha256=sha("motion/output/report.json"),timeline_sha256=sha("story/timeline.json"),audio_sha256=sha("story/dialogue.wav"),control_metadata=[],samples=[],images=[],exact_trial_matches=0,exact_keyed_matches=0,exact_reloaded_state_matches=0)
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
s.frame_set(1);bpy.context.view_layer.update()
axes={};yaw_axes={};groupids={};masks={};affected_names={}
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
    assert p.bone.use_deform and not p.constraints and p!=lower[r] and p.name=="head"
    upper[r]=p
    world=rig.matrix_world@p.matrix
    front=cams["Layout.TrioWide"].matrix_world.to_3x3().col[2].normalized()
    right=cams["Layout.TrioWide"].matrix_world.to_3x3().col[0].normalized()
    axes[r]=(world.to_quaternion().inverted()@right).normalized()
    # Choose yaw sign toward increasing stage X from the actor's front.
    sign=1. if front.cross(Vector((1,0,0))).z>0 else -1.
    yaw_axes[r]=(world.to_quaternion().inverted()@Vector((0,0,sign))).normalized()
    affected={p.name}|{x.name for x in p.children_recursive};affected_names[r]=affected
    groupids[r]={x.index for x in bodies[r].vertex_groups if x.name in affected}
    assert groupids[r]
    masks[r]=weight_mask(r)
    return {"role":r,"bone":name,"protected_existing_forearm":lower[r].name,"axis":list(axes[r]),"yaw_axis":list(yaw_axes[r]),
            "affected_bones":sorted(affected),"body_mask_vertices":int(masks[r].sum()),
            "attachments":[attachment_info(n,r) for n in (clothes[r],hair[r])]}
for r in roles:report["control_metadata"].append(configure(r,"head"))
# The two visible oral bakes were world-space objects. Add an explicit
# head-bone carrier, preserving their original shape-key actions and transforms.
# Muted constraints leave the frozen reference exactly unchanged.
oral_objects={r:[new[r],bpy.data.objects[r+".story_tongue"]] for r in roles}
carriers={};followers={}
report["oral_binding"]={}
for r in roles:
    carrier=bpy.data.objects.new(r+".DialogueHeadCarrier",None);s.collection.objects.link(carrier)
    carrier.parent=rigs[r];carrier.parent_type="BONE";carrier.parent_bone="head"
    carrier.matrix_parent_inverse=Matrix.Identity(4);carrier.matrix_basis=Matrix.Identity(4)
    bpy.context.view_layer.update()
    carriers[r]=carrier;followers[r]=[]
    report["oral_binding"][r]=[]
    for ob in oral_objects[r]:
        assert ob.parent is None and not ob.modifiers and not ob.constraints,(r,ob.name,"unexpected baked oral binding")
        ad=ob.animation_data
        assert ad is None or (ad.action is None and not ad.drivers and not ad.nla_tracks)
        con=ob.constraints.new("CHILD_OF");con.name="DialogueHeadFollow";con.target=carrier
        con.inverse_matrix=carrier.matrix_world.inverted();con.mute=True
        followers[r].append(con)
        report["oral_binding"][r].append({"object":ob.name,"carrier":carrier.name,"inverse":np.array(con.inverse_matrix).tolist()})
bpy.context.view_layer.update()
def enable_followers(enabled):
    for cs in followers.values():
        for con in cs:con.mute=not enabled
    bpy.context.view_layer.update()

# Local, smooth, normal-direction clearance layer on the actual head-weighted
# collar/hair regions. Original meshes, weights and armature modifiers stay
# untouched. New groups are not bone names; disabled modifiers reproduce
# the frozen input. The chosen constant offsets are separately measured.
correctives={};corrective_masks={}
report["attachment_correctives"]={}
for r in roles:
    for n in (clothes[r],hair[r]):
        o=bpy.data.objects[n]
        assert len(o.modifiers)==1 and o.modifiers[0].type=="ARMATURE"
        assert o.vertex_groups.get("DialogueHeadClearanceMask") is None
        assert rigs[r].pose.bones.get("DialogueHeadClearanceMask") is None
        ids={g.index for g in o.vertex_groups if g.name in affected_names[r]}
        seeds={v.index for v in o.data.vertices if any(g.group in ids and g.weight>1e-8 for g in v.groups)}
        assert seeds
        adj=[set() for _ in o.data.vertices]
        for e in o.data.edges:
            i,j=e.vertices;adj[i].add(j);adj[j].add(i)
        weights={i:1. for i in seeds};front=set(seeds)
        for value in (.75,.5,.25):
            front={j for i in front for j in adj[i]}-set(weights)
            weights.update({j:value for j in front})
        clearance_group=o.vertex_groups.new(name="DialogueHeadClearanceMask")
        for value in (1.,.75,.5,.25):
            idx=sorted(i for i,v in weights.items() if v==value)
            if idx:clearance_group.add(idx,value,"REPLACE")
        mod=o.modifiers.new(name="DialogueHeadClearance",type="DISPLACE")
        mod.direction="NORMAL";mod.mid_level=0.;mod.strength=0.
        mod.vertex_group=clearance_group.name;mod.show_viewport=False;mod.show_render=False
        correctives[n]=mod
        mask=np.zeros(len(o.data.vertices),dtype=bool);mask[list(weights)]=True
        corrective_masks[n]=mask
        report["attachment_correctives"][n]={"role":r,"seed_vertices":len(seeds),"affected_vertices":len(weights),
            "mask_sha256":hashlib.sha256(mask.tobytes()).hexdigest(),"weights_sha256":state_hash(sorted(weights.items())),
            "modifier":mod.name,"group":clearance_group.name}
def set_corrective(n,strength,enabled):
    mod=correctives[n];mod.strength=float(strength)
    mod.show_viewport=mod.show_render=bool(enabled)
def enable_correctives(enabled):
    for n,mod in correctives.items():
        mod.show_viewport=mod.show_render=bool(enabled)
    bpy.context.view_layer.update()
def correction_metrics(n,uncorrected,topology):
    q=vertices_cache[n];mask=corrective_masks[n]
    assert len(q)==len(mask) and q.shape==uncorrected.shape
    assert np.array_equal(triangles_cache[n],topology),(n,"corrective tessellation changed")
    delta=np.linalg.norm(q-uncorrected,axis=1)
    return {"max_m":float(delta.max()),"outside_mask_m":float(delta[~mask].max()) if (~mask).any() else 0.}
assert state_hash(full_state(2))==grounded["samples"][0]["candidate_hash"],"muted binding or corrective changed frozen scene"
save()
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
def dental_audit(r,p,base,local0,mat0,local1,mat1):
    # Subtract actual evaluated local vertices BEFORE the actual world
    # linear transform, in float64. This avoids cancellation when short
    # edges are represented by separately rounded world coordinates.
    # Retain the old measurement as a separately reported diagnostic.
    assert np.array_equal(local0,local1),(r,"evaluated local dental deformation")
    M0=mat0[:3,:3];M1=mat1[:3,:3]
    D=M1@np.linalg.inv(M0)
    rigid_error=float(np.abs(D.T@D-np.eye(3)).max())
    assert rigid_error<1e-5 and abs(np.linalg.det(D)-1)<1e-5,(r,"nonrigid actual oral matrix",rigid_error)
    parts=[];delta=0.;rounded_delta=0.;rounding_bound=0.
    precise0=local0@M0.T+mat0[:3,3]
    precise1=local1@M1.T+mat1[:3,3]
    assert max(float(np.abs(precise0-base).max()),float(np.abs(precise1-p).max()))<2e-6
    for ids,tt,e in layouts[r]:
        q=p[ids];orig=base[ids]
        assert np.array_equal(closed(q,tt),tt)
        i,j=ids[e[:,0]],ids[e[:,1]]
        a=np.linalg.norm((local0[i]-local0[j])@M0.T,axis=1)
        b=np.linalg.norm((local1[i]-local1[j])@M1.T,axis=1)
        mask=a>1e-5;assert mask.any()
        delta=max(delta,float(np.abs(b[mask]/a[mask]-1).max()))
        ar=np.linalg.norm(base[i]-base[j],axis=1);br=np.linalg.norm(p[i]-p[j],axis=1)
        oldmask=ar>1e-5;assert oldmask.any()
        rounded_delta=max(rounded_delta,float(np.abs(br[oldmask]/ar[oldmask]-1).max()))
        # Reverse triangle inequality bounds the measured edge length error
        # by the actual reconstruction residual of the two endpoints.
        e0=(base-precise0);e1=(p-precise1)
        eps0=np.linalg.norm(e0[i]-e0[j],axis=1)
        eps1=np.linalg.norm(e1[i]-e1[j],axis=1)
        assert np.all(np.abs(ar-a)<=eps0+1e-12) and np.all(np.abs(br-b)<=eps1+1e-12),(r,"rounding residual does not explain edge lengths")
        upper=(np.abs(b[oldmask]-a[oldmask])+eps0[oldmask]+eps1[oldmask])/ar[oldmask]
        assert np.all(np.abs(br[oldmask]/ar[oldmask]-1)<=upper+1e-9)
        rounding_bound=max(rounding_bound,float(upper.max()))
        parts.append((q,tt))
    result=audit(parts);assert clear(result),(r,result)
    # Same numerical acceptance threshold, applied to actual edge vectors.
    assert delta<.0005,(r,delta,rounded_delta,rounding_bound)
    return {"component_count":len(parts),"geometry":result,"relative_edge_change_vs_frozen_sample":delta,
            "rounded_world_edge_change":rounded_delta,"rounded_world_error_bound":rounding_bound,
            "evaluated_local_vertices_exact":True,"actual_matrix_rigidity_error":rigid_error,
            "edge_measurement":"float64 evaluated local edge vectors multiplied by actual evaluated world linear matrices"}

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
    return head_response(t["lines"],r,f)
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
    return st,{n:vertices_cache[n] for n in mesh_names},{n:triangles_cache[n] for n in mesh_names},dict(polygon_cache),own_counts(),expr(),head_mats(),lower_rotations(),dict(oral_local_cache),dict(oral_matrix_cache),dict(oral_precise_cache)
# Discrete, measured search. Each object keeps one local displacement
# direction for the entire clip, while strength is solved per half frame.
DIRECTIONS=("NORMAL","X","Y","Z")
STRENGTHS=tuple(float(np.float32(i*.00025)) for i in range(-16,17))
STEP_LIMIT=.0005
def solve_attachment(n,limit,previous=None,directions=DIRECTIONS,at_rest=False,all_options=False):
    o=bpy.data.objects[n];r=group(n);mod=correctives[n]
    set_corrective(n,0.,False);bpy.context.view_layer.update()
    geom(o);p0=vertices_cache[n];t0=triangles_cache[n]
    body=lazy_cache(r)
    values=[0.] if at_rest else list(STRENGTHS)
    if previous is not None:
        values=[v for v in values if abs(v-previous)<=STEP_LIMIT]
    values.sort(key=lambda v:(abs(v),abs(v-(previous or 0.)),v))
    results={};details={}
    for direction in directions:
        mod.direction=direction
        ok=[];best=None;tested=0;rejected_topology=0;rejected_displacement=0
        for v in values:
            set_corrective(n,v,True);bpy.context.view_layer.update();geom(o);tested+=1
            try:metrics=correction_metrics(n,p0,t0)
            except AssertionError:
                rejected_topology+=1;continue
            if metrics["max_m"]>.004 or metrics["outside_mask_m"]>=1e-6:
                rejected_displacement+=1;continue
            count0=hits(body,lazy_cache(n))
            best=count0 if best is None else min(best,count0)
            if count0<=limit:
                ok.append(float(mod.strength))
                if not all_options:break
        results[direction]=ok
        details[direction]={"tested":tested,"valid":len(ok),"best_contacts":best,"limit":limit,"topology_rejects":rejected_topology,"displacement_rejects":rejected_displacement}
    set_corrective(n,0.,False);bpy.context.view_layer.update()
    return results,details

def assess(tick,amps,baseline,previous=None):
    st,vertices0,triangles0,polygons0,own0,face0,head0,lower0,local0,mat0,precise0=baseline
    oldrot={r:rotation_channel(upper[r]) for r in roles}
    angles={r:[float(amps[0]*envelope(r,tick/2)[0]),float(amps[1]*envelope(r,tick/2)[1])] for r in roles}
    try:
        for r in roles:
            apply_rotation(upper[r],axes[r],angles[r][0],oldrot[r])
            apply_rotation(upper[r],yaw_axes[r],angles[r][1],rotation_channel(upper[r]))
        enable_followers(True)
        posed={}
        for n in correctives:
            geom(bpy.data.objects[n]);posed[n]=(vertices_cache[n],triangles_cache[n])
        chosen={};solver={}
        for r in roles:geom(bodies[r])
        for n,direction in profiles.items():
            at_rest=not any(angles[group(n)])
            result,detail=solve_attachment(n,own0[group(n)][n],None if previous is None else previous[n],(direction,),at_rest)
            solver[n]=detail
            if not result[direction]:
                report["rejected_clearance_sample"]={"frame":tick/2,"attachment":n,"previous":previous,"angles":angles,"solver":solver}
                save()
                raise AssertionError((tick,n,"no bounded local clearance strength",detail))
            chosen[n]=result[direction][0]
        for n,direction in profiles.items():
            correctives[n].direction=direction
            set_corrective(n,chosen[n],True)
        enable_correctives(True)
        after=full_state(tick,advance=False)
        correction={n:correction_metrics(n,*posed[n]) for n in correctives}
        for n in correctives:correction[n]["strength_m_local"]=float(correctives[n].strength)
        correction_pass=all(v["max_m"]<=.004 and v["outside_mask_m"]<1e-6 for v in correction.values())
        assert all(st[k]==after[k] for k in ("cameras","lights","visible","camera"))
        assert expr()==face0 and lower_rotations()==lower0 and material_signature()==material_before
        protected_differences=[]
        for n in mesh_names:
            x=dict(st["meshes"][n]);y=dict(after["meshes"][n])
            r=group(n)
            if r in roles and n in after["visible"] and np.array_equal(triangles0[n],triangles_cache[n]) and (n not in attachment_names or polygons0[n]==polygon_cache[n]):
                x.pop("hash");y.pop("hash")
                if n in {o.name for o in oral_objects[r]}:
                    x.pop("matrix");y.pop("matrix")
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
        motion={};non_target=0.;head_error=0.;follow_error={};head_rigid=True;head_angles={};dental={};head_after=head_mats()
        for r in roles:
            assert np.array_equal(weight_mask(r),masks[r])
            delta=np.linalg.norm(vertices_cache[r]-vertices0[r],axis=1)
            motion[r]=float(delta.max())
            non_target=max(non_target,float(delta[~masks[r]].max()))
            head_error=max(head_error,float(np.abs(head_after[r]-head0[r]).max()))
            D=head_after[r]@np.linalg.inv(head0[r]);R=D[:3,:3]
            head_rigid=head_rigid and bool(np.max(np.abs(R.T@R-np.eye(3)))<1e-5 and abs(np.linalg.det(R)-1)<1e-5)
            head_angles[r]=math.degrees(math.acos(float(np.clip((np.trace(R)-1)/2,-1,1))))
            follow_error[r]={}
            for ob in oral_objects[r]:
                assert np.array_equal(local0[ob.name],oral_local_cache[ob.name]),(r,ob.name,"oral local vertices changed")
                expected=vertices0[ob.name]@R.T+D[:3,3]
                follow_error[r][ob.name]=float(np.abs(vertices_cache[ob.name]-expected).max())
                assert float(np.abs(oral_precise_cache[ob.name]-(precise0[ob.name]@R.T+D[:3,3])).max())<2e-6,(r,ob.name,"precise follow mismatch")
            n=new[r].name
            dental[r]=dental_audit(r,vertices_cache[n],vertices0[n],local0[n],mat0[n],oral_local_cache[n],oral_matrix_cache[n])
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
        gaps={"Alex_Emma":float(points["Emma"][:,0].min()-points["Alex"][:,0].max()),"Emma_Pip":float(points["Pip"][:,0].min()-points["Emma"][:,0].max()),"Alex_Pip":float(points["Pip"][:,0].min()-points["Alex"][:,0].max())}
        oral_follow_pass=bool(head_rigid and all(v<2e-6 for q in follow_error.values() for v in q.values()) and max(head_angles.values())<6.0)
        gate=bool(protected and correction_pass and oral_follow_pass and min(gaps.values())>=.06 and cross==env_hits==0 and all(x==[0,0,0] for x in oral.values()) and own_ok and non_target<1e-5 and all(0<=v["clearance"]<=.002 for z in contact.values() for v in z.values()) and wm>.035 and pm>.035 and intr<-.01 and close_ok and all(motion[r]<.06 for r in roles))
        return {"candidate_hash":state_hash(after),"rotation_channels":{r:list(rotation_channel(upper[r])) for r in roles},"original_forearm_channels":{r:list(lower0[r]) for r in roles},"facial_hash":state_hash(face0),"frame":tick/2,"angles":angles,"motion":motion,"non_target_drift":non_target,"head_matrix_drift":head_error,
            "cross_pair_checks":checks,"cross_triangle_pairs":cross,"environment_triangle_pairs":env_hits,"raw_oral":oral,
            "protected_mesh_pass":protected,"protected_differences":protected_differences,
            "actual_x_gaps":gaps,"oral_follow_pass":oral_follow_pass,"oral_follow_error":follow_error,"head_angles_degrees":head_angles,"dental":dental,"oral_evaluated_hash":state_hash({n:{"local":hashlib.sha256(oral_local_cache[n].tobytes()).hexdigest(),"matrix":oral_matrix_cache[n].tolist()} for n in sorted(oral_names)}),"attachment_correction":correction,"attachment_solver":solver,"attachment_correction_pass":correction_pass,"own_contacts_before":own0,"own_contacts_after":own,"own_contact_pass":own_ok,"contacts":contact,
            "wide_margin":wm,"pip_margin":pm,"pip_human_max_x":intr,"mouth_margin":close,"closeup_pass":close_ok,"pass":gate}
    finally:
        for r in roles:restore(upper[r],oldrot[r])
        enable_correctives(False)
        enable_followers(False)
        assert state_hash(full_state(tick,advance=False))==state_hash(st),(tick,"restore drift")

# Test peak nod and yaw frames of each speaker/listener window before
# expensive full regression. Candidate thresholds are identical at all levels.
screen={2,1440}
for line in t["lines"]:
    lo=max(2,int(2*line["start"]));hi=min(1440,int(2*line["end"]))
    for r in roles:
        for axis in (0,1):
            screen.add(max(range(lo,hi+1),key=lambda tick:abs(envelope(r,tick/2)[axis])))
# Include the exact previously rejected sample plus a regular 1-second
# grid. Search independently per attachment because neither modifier
# changes the body or other attachments. Keep only candidates that never
# exceed the frozen matching-frame body/attachment overlap count.
screen.update(range(2,1441,48));screen.add(62)
def screen_correctives(amps):
    survivors={n:list(DIRECTIONS) for n in correctives};history=[]
    for tick in sorted(screen):
        st=base(tick);own0=st[4]
        oldrot={r:rotation_channel(upper[r]) for r in roles}
        angles={r:envelope(r,tick/2) for r in roles};detail={}
        try:
            for r in roles:
                apply_rotation(upper[r],axes[r],amps[0]*angles[r][0],oldrot[r])
                apply_rotation(upper[r],yaw_axes[r],amps[1]*angles[r][1],rotation_channel(upper[r]))
            bpy.context.view_layer.update()
            for r in roles:geom(bodies[r])
            for n in correctives:
                result,detail[n]=solve_attachment(n,own0[group(n)][n],None,tuple(survivors[n]),not any(angles[group(n)]))
                survivors[n]=[direction for direction in survivors[n] if result[direction]]
            history.append({"frame":tick/2,"surviving_directions":{n:list(v) for n,v in survivors.items()},"details":detail})
        finally:
            enable_correctives(False)
            for r in roles:restore(upper[r],oldrot[r])
            bpy.context.view_layer.update()
            assert state_hash(full_state(tick,advance=False))==state_hash(st[0]),(tick,"clearance screen restore drift")
        if not all(survivors.values()):break
    return survivors,history
report["screening"]=[]
selected=None
for amps in ((4.,3.),(3.,2.),(2.,1.5),(1.,.75)):
    survivors,history=screen_correctives(amps)
    row={"nod_yaw_degrees":list(amps),"samples":[],"pass":False,"clearance_screen":history,"survivors":survivors}
    if not all(survivors.values()):
        report["screening"].append(row);save();continue
    # Fixed directions are chosen only after actual all-screen evidence;
    # independent scalar strengths may vary with each sampled pose.
    profiles={n:v[0] for n,v in survivors.items()}
    row["selected_clearance_directions"]=profiles
    for n,direction in profiles.items():
        correctives[n].direction=direction
        set_corrective(n,0.,False)
    for tick in sorted(screen):
        q=base(tick)
        try:
            result=assess(tick,amps,q)
            row["samples"].append(result)
            if not result["pass"]:break
        except AssertionError as e:
            row["error"]=str(e);row["error_frame"]=tick/2;break
    row["pass"]=len(row["samples"])==len(screen) and all(x["pass"] for x in row["samples"]) and "error" not in row
    report["screening"].append(row);save()
    if row["pass"]:selected=amps;break
assert selected is not None,"No safe head-response candidate passed multidirectional peak screening"
report["selected_degrees"]={"nod":selected[0],"yaw":selected[1]}
report["selected_clearance_directions"]=profiles
report["selected_bones"]={r:"head" for r in roles}
def channel_name(p):
    return "rotation_quaternion" if p.rotation_mode=="QUATERNION" else "rotation_axis_angle" if p.rotation_mode=="AXIS_ANGLE" else "rotation_euler"
paths={r:upper[r].path_from_id(channel_name(upper[r])) for r in roles}
modes={r:upper[r].rotation_mode for r in roles}
def curves(r):
    ad=rigs[r].animation_data
    if ad is None or ad.action is None:
        # A static armature legitimately has no action yet. Blender's
        # keyframe_insert creates the action/slot when the first key is added.
        return []
    assert ad.action_slot is not None,(r,"existing action without bound slot")
    result=[]
    for layer in ad.action.layers:
        for strip in layer.strips:
            if strip.type!="KEYFRAME":continue
            bag=strip.channelbag(ad.action_slot)
            if bag:result.extend(bag.fcurves)
    return result
def curve_snapshot(r):
    out={}
    for fc in curves(r):
        if fc.data_path==paths[r]:continue
        key=(fc.data_path,fc.array_index)
        assert key not in out
        out[key]={"extrapolation":fc.extrapolation,"muted":fc.mute,
          "keys":[(tuple(k.co),tuple(k.handle_left),tuple(k.handle_right),k.handle_left_type,k.handle_right_type,k.interpolation) for k in fc.keyframe_points],
          "modifiers":[x.type for x in fc.modifiers]}
    return out
def non_action_signature(r):
    ad=rigs[r].animation_data
    if ad is None:return {"drivers":[],"nla":[]}
    return {"drivers":[(fc.data_path,fc.array_index,fc.mute,fc.driver.type,fc.driver.expression,
                         [(v.name,v.type,[(t.id.name_full if t.id else None,t.data_path,t.bone_target,t.transform_type,t.transform_space) for t in v.targets]) for v in fc.driver.variables]) for fc in ad.drivers],
            "nla":[(track.name,track.mute,[(strip.name,strip.action.name_full if strip.action else None,float(strip.frame_start),float(strip.frame_end)) for strip in track.strips]) for track in ad.nla_tracks]}
report["source_animation_state"]={}
for r in roles:
    ad=rigs[r].animation_data
    assert not any(fc.data_path==paths[r] for fc in curves(r)),(r,"target already animated")
    if ad is not None:
        assert not any(fc.data_path==paths[r] for fc in ad.drivers)
        assert not any(not x.mute for x in ad.nla_tracks)
    report["source_animation_state"][r]={"has_animation_data":ad is not None,"action":ad.action.name_full if ad and ad.action else None,"slot":ad.action_slot.identifier if ad and ad.action_slot else None,"curve_count":len(curves(r))}
original_non_action={r:non_action_signature(r) for r in roles}
original_curves={r:curve_snapshot(r) for r in roles}
save()
report["original_curve_counts"]={r:len(original_curves[r]) for r in roles}
report["new_channel_paths"]=paths
# Replay all temporary poses and compare the original numerical and boolean
# gates, rather than infer a saved animation from the prior diagnostic.
previous={n:0. for n in profiles}
for tick in range(2,1441):
    row=assess(tick,selected,base(tick),previous)
    previous={n:row["attachment_correction"][n]["strength_m_local"] for n in profiles}
    if not row["pass"]:
        report["rejected_sample"]=row;save()
        raise AssertionError((tick,"motion regression",row))
    assert row["protected_mesh_pass"] and row["oral_follow_pass"]
    report["samples"].append(row);report["exact_trial_matches"]+=1
    if tick%120==0:save();print("TRIO_ARM_BAKE_REPLAY",tick/2,flush=True)
assert report["exact_trial_matches"]==1439
assert all(max(x["motion"][r] for x in report["samples"])>.0005 for r in roles)
report["max_motion_m"]={r:max(x["motion"][r] for x in report["samples"]) for r in roles}
report["max_head_angle_degrees"]={r:max(x["head_angles_degrees"][r] for x in report["samples"]) for r in roles}
assert all(v>.25 for v in report["max_head_angle_degrees"].values())
# Preserve the original rotation representation, and key all tested half
# frames to avoid substituting a different interpolated sine envelope.
prefs=bpy.context.preferences.edit;previous_interp=prefs.keyframe_new_interpolation_type
prefs.keyframe_new_interpolation_type="LINEAR"
try:
    for r in roles:
        p=upper[r];channel=channel_name(p)
        for row in report["samples"]:
            setattr(p,channel,row["rotation_channels"][r])
            assert p.keyframe_insert(data_path=channel,frame=row["frame"],group=p.name)
finally:prefs.keyframe_new_interpolation_type=previous_interp
# keyframe_insert establishes only the new channels in the existing slot,
# or creates an action and slot for an originally static armature.
# Inspect what Blender inserted, then write their exact recorded float32
# coordinates and interpolation explicitly; do not touch original curves.
report["initial_key_mismatches"]=[]
for r in roles:
    fc=[x for x in curves(r) if x.data_path==paths[r]]
    n=len(report["samples"][0]["rotation_channels"][r])
    assert len(fc)==n and sorted(x.array_index for x in fc)==list(range(n))
    for c in fc:
        assert len(c.keyframe_points)==1439
        counts={"frame":0,"value":0,"interpolation":0};examples=[]
        for k,row in zip(c.keyframe_points,report["samples"]):
            expected=(row["frame"],row["rotation_channels"][r][c.array_index])
            actual=(float(k.co.x),float(k.co.y))
            flags=(actual[0]!=expected[0],actual[1]!=expected[1],k.interpolation!="LINEAR")
            for field,flag in zip(counts,flags):counts[field]+=int(flag)
            if any(flags) and len(examples)<5:
                examples.append({"expected":list(expected),"actual":list(actual),"interpolation":k.interpolation})
        report["initial_key_mismatches"].append({"role":r,"index":c.array_index,"counts":counts,"examples":examples})
save()
for r in roles:
    for c in curves(r):
        if c.data_path!=paths[r]:continue
        assert len(c.keyframe_points)==1439
        for k,row in zip(c.keyframe_points,report["samples"]):
            k.co=(row["frame"],row["rotation_channels"][r][c.array_index])
            k.interpolation="LINEAR"
        c.update()
    assert curve_snapshot(r)==original_curves[r],(r,"original curves changed during target rewrite")
report["explicit_target_key_write"]=True;save()
def verify_curves():
    counts={}
    for r in roles:
        assert upper[r].rotation_mode==modes[r]
        assert curve_snapshot(r)==original_curves[r],(r,"original animation curves changed")
        assert non_action_signature(r)==original_non_action[r],(r,"original drivers or NLA changed")
        ad=rigs[r].animation_data
        assert ad and ad.action and ad.action_slot
        original=report["source_animation_state"][r]
        if original["action"] is not None:
            assert ad.action.name_full==original["action"] and ad.action_slot.identifier==original["slot"],(r,"original action replaced")
        fc=[x for x in curves(r) if x.data_path==paths[r]]
        n=len(report["samples"][0]["rotation_channels"][r])
        assert len(fc)==n and sorted(x.array_index for x in fc)==list(range(n))
        for c in fc:
            assert len(c.keyframe_points)==1439
            for k,row in zip(c.keyframe_points,report["samples"]):
                assert k.interpolation=="LINEAR" and float(k.co.x)==row["frame"] and float(k.co.y)==row["rotation_channels"][r][c.array_index],(r,c.array_index,row["frame"],list(k.co),row["rotation_channels"][r][c.array_index],k.interpolation,"new channel mismatch")
        counts[r]={"channels":n,"keys_per_channel":1439,"original_curves":len(original_curves[r])}
    return counts
enable_followers(True)
enable_correctives(True)
# Bake the actual float32 strengths used in the accepted sample states,
# not an independently reconstructed approximation. Existing object
# animation must be absent; do not replace any existing object action.
def attachment_curves(o):
    ad=o.animation_data
    if ad is None or ad.action is None:return []
    assert ad.action_slot
    return [fc for layer in ad.action.layers for strip in layer.strips if strip.type=="KEYFRAME" for bag in strip.channelbags if bag.slot_handle==ad.action_slot.handle for fc in bag.fcurves]
def verify_attachment_curves():
    result={}
    for n in sorted(profiles):
        o=bpy.data.objects[n];mod=o.modifiers["DialogueHeadClearance"]
        fc=attachment_curves(o);path=mod.path_from_id("strength")
        assert len(fc)==1 and fc[0].data_path==path and fc[0].array_index==0
        c=fc[0];assert len(c.keyframe_points)==1439
        for k,row in zip(c.keyframe_points,report["samples"]):
            assert float(k.co.x)==row["frame"] and float(k.co.y)==row["attachment_correction"][n]["strength_m_local"] and k.interpolation=="LINEAR"
        assert mod.show_viewport and mod.show_render
        result[n]={"path":path,"keys":len(c.keyframe_points)}
    return result
for n,mod in correctives.items():
    o=bpy.data.objects[n];ad=o.animation_data
    assert ad is None or (ad.action is None and not ad.drivers and not ad.nla_tracks),(n,"existing object animation")
    path=mod.path_from_id("strength")
    for row in report["samples"]:
        mod.strength=row["attachment_correction"][n]["strength_m_local"]
        assert o.keyframe_insert(data_path=path,frame=row["frame"],group="Dialogue attachment clearance")
    fc=attachment_curves(o)
    assert len(fc)==1 and fc[0].data_path==path and len(fc[0].keyframe_points)==1439
    for k,row in zip(fc[0].keyframe_points,report["samples"]):
        k.co=(row["frame"],row["attachment_correction"][n]["strength_m_local"]);k.interpolation="LINEAR"
    fc[0].update()
report["attachment_keyed_channels"]=verify_attachment_curves()
report["max_clearance_step_m_local"]={n:max(abs(a["attachment_correction"][n]["strength_m_local"]-b["attachment_correction"][n]["strength_m_local"]) for a,b in zip(report["samples"],report["samples"][1:])) for n in profiles}
assert all(v<=.0005 for v in report["max_clearance_step_m_local"].values()),"clearance changes too quickly"
assert any(abs(row["attachment_correction"][n]["strength_m_local"])>0 for row in report["samples"] for n in profiles),"expected nonzero clearance correction"
report["keyed_channels"]=verify_curves()
def verify_sample(tick):
    row=report["samples"][tick-2]
    state=full_state(tick)
    assert state_hash(state)==row["candidate_hash"],(tick,"keyed/reloaded candidate geometry mismatch")
    assert state_hash(expr())==row["facial_hash"] and material_signature()==material_before
    assert all(float(bpy.data.objects[n].modifiers["DialogueHeadClearance"].strength)==row["attachment_correction"][n]["strength_m_local"] for n in profiles),(tick,"clearance curve evaluation drift")
    assert state_hash({n:{"local":hashlib.sha256(oral_local_cache[n].tobytes()).hexdigest(),"matrix":oral_matrix_cache[n].tolist()} for n in sorted(oral_names)})==row["oral_evaluated_hash"],(tick,"oral local/matrix reload drift")
    assert all(list(lower_rotations()[r])==row["original_forearm_channels"][r] and list(rotation_channel(upper[r]))==row["rotation_channels"][r] and np.array_equal(weight_mask(r),masks[r]) for r in roles)
for tick in range(2,1441):
    verify_sample(tick);report["exact_keyed_matches"]+=1
    if tick%240==0:save();print("TRIO_ARM_BAKE_KEYED",tick/2,flush=True)
assert report["exact_keyed_matches"]==1439
s.frame_set(1);bpy.context.view_layer.update()
blend=out/"trio-chapter02-head-response.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
bpy.ops.wm.open_mainfile(filepath=str(blend));s=bpy.context.scene
old={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
new={r:bpy.data.objects[r+".independent_dental_diagnostic"] for r in roles}
bodies={r:bpy.data.objects[r] for r in roles}
rigs={r:next(m.object for m in bodies[r].modifiers if m.type=="ARMATURE") for r in roles}
upper={r:rigs[r].pose.bones[report["selected_bones"][r]] for r in roles}
lower={r:rigs[r].pose.bones["upperarm01.R" if r=="Alex" else "lowerarm01.R"] for r in roles}
cams={n:bpy.data.objects[n] for n in camera_names}
for r in roles:
    for row in report["oral_binding"][r]:
        ob=bpy.data.objects[row["object"]];con=ob.constraints["DialogueHeadFollow"]
        assert not con.mute and con.target.name==row["carrier"] and np.array_equal(np.array(con.inverse_matrix),np.array(row["inverse"]))
for n,row in report["attachment_correctives"].items():
    o=bpy.data.objects[n];mod=o.modifiers[row["modifier"]];vg=o.vertex_groups[row["group"]]
    weights=sorted((v.index,float(g.weight)) for v in o.data.vertices for g in v.groups if g.group==vg.index)
    assert state_hash(weights)==row["weights_sha256"],(n,"clearance group reload drift")
    assert mod.vertex_group==vg.name and mod.direction==profiles[n] and mod.mid_level==0.
    assert mod.show_viewport and mod.show_render
assert verify_attachment_curves()==report["attachment_keyed_channels"]
assert verify_curves()==report["keyed_channels"]
for tick in range(2,1441):
    verify_sample(tick);report["exact_reloaded_state_matches"]+=1
    if tick%240==0:save();print("TRIO_ARM_BAKE_RELOAD",tick/2,flush=True)
assert report["exact_reloaded_state_matches"]==1439
report.update(candidate_saved=True,blend_file=blend.name,blend_sha256=sha(blend),sample_count=1439);save()
# One chronological 12-second preview covers the first three speakers.
# Keep exact source PCM alongside the lossy AAC playback audio.
start,end=1,288
assert {x["speaker"] for x in t["cues"][start-1:end] if x["speaker"] is not None}=={"Alex","Emma","Pip"}
with wave.open("story/dialogue.wav","rb") as w:
    assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes(),w.getcomptype())==(1,2,24000,720000,"NONE")
    w.setpos((start-1)*1000);pcm=w.readframes((end-start+1)*1000)
assert len(pcm)==576000
audio_path=out/"preview-exact.wav"
with wave.open(str(audio_path),"wb") as w:
    w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000);w.writeframes(pcm)
with wave.open(str(audio_path),"rb") as w:
    assert w.getnframes()==288000 and w.readframes(288000)==pcm
report["exact_pcm"]={"file":audio_path.name,"sha256":sha(audio_path),"pcm_sha256":hashlib.sha256(pcm).hexdigest(),"sample_count":288000}
assert report["exact_pcm"]==grounded["exact_pcm"] and audio_path.read_bytes()==(Path("motion/output")/grounded["exact_pcm"]["file"]).read_bytes()
frames=Path("preview-frames").resolve();frames.mkdir(exist_ok=True)
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=8;s.cycles.use_denoising=True;s.cycles.seed=173;s.cycles.use_animated_seed=False
s.render.resolution_x=480;s.render.resolution_y=270;s.render.resolution_percentage=100
s.render.fps=24;s.render.fps_base=1;s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB";s.render.image_settings.color_depth="8";s.render.film_transparent=False
assert not s.render.use_border
report["preview_frames"]=[]
events=[]
def pre(scene,*args):events.append((scene.frame_current,scene.camera.name))
bpy.app.handlers.render_pre.append(pre)
try:
    for f in range(start,end+1):
        verify_sample(2*f);h=state_hash(full_state(2*f));cue=t["cues"][f-1]
        assert h==report["samples"][2*f-2]["candidate_hash"] and material_signature()==material_before
        p=frames/f"{f:04d}.png";s.render.filepath=str(p);events.clear()
        bpy.ops.render.render(write_still=True)
        assert events==[(f,cue["camera"])]
        im=bpy.data.images.load(str(p),check_existing=False)
        try:assert tuple(im.size)==(480,270)
        finally:bpy.data.images.remove(im)
        assert state_hash(full_state(2*f))==h
        report["preview_frames"].append({"frame":f,"camera":cue["camera"],"actual_render_camera":events[0][1],"speaker":cue["speaker"],"scene_hash":h,"file":p.name,"sha256":sha(p),"bytes":p.stat().st_size})
        if f%24==0:save();print("TRIO_CHAPTER02_GROUNDED_PREVIEW",f,flush=True)
finally:bpy.app.handlers.render_pre.remove(pre)
assert sorted(p.name for p in frames.glob("*.png"))==[f"{f:04d}.png" for f in range(1,289)]
video=out/"trio-chapter02-head-response-preview.mp4"
subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-framerate","24","-start_number","1","-i",str(frames/"%04d.png"),"-i",str(audio_path),"-map","0:v:0","-map","1:a:0","-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-ar","24000","-ac","1","-movflags","+faststart",str(video)],check=True)
probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-show_format","-of","json",str(video)]))
v,a=[x for x in probe["streams"] if x["codec_type"]=="video"][0],[x for x in probe["streams"] if x["codec_type"]=="audio"][0]
assert len(probe["streams"])==2 and v["codec_name"]=="h264" and (v["width"],v["height"])==(480,270) and v["avg_frame_rate"]=="24/1" and int(v["nb_read_frames"])==288
assert a["codec_name"]=="aac" and int(a["sample_rate"])==24000 and a["channels"]==1
assert abs(float(v["duration"])-12)<1e-6 and abs(float(a["duration"])-12)<.05 and abs(float(probe["format"]["duration"])-12)<.05
assert abs(float(v.get("start_time",0)))<.001 and abs(float(a.get("start_time",0)))<.001
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-map","0:v:0","-map","0:a:0","-f","null","-"],check=True)
decoded=subprocess.check_output(["ffmpeg","-v","error","-i",str(video),"-map","0:a:0","-f","s16le","-acodec","pcm_s16le","-"])
assert 288000<=len(decoded)//2<=289024
x=np.frombuffer(pcm,dtype="<i2").astype(np.float64);y=np.frombuffer(decoded,dtype="<i2").astype(np.float64)[:len(x)]
corr=float(np.corrcoef(x,y)[0,1]);assert math.isfinite(corr) and corr>.95
assert sha(source)==report["source_blend_sha256"] and sha(blend)==report["blend_sha256"] and sha("story/timeline.json")==report["timeline_sha256"] and sha("story/dialogue.wav")==report["audio_sha256"] and material_signature()==material_before
report.update(diagnostic_pass=True,frame_count=288,duration_seconds=12,fps=24,width=480,height=270,cycles_samples=8,exact_render_state_matches=288,
video={"file":video.name,"sha256":sha(video),"bytes":video.stat().st_size,"video_frames":288,"video_duration":float(v["duration"]),"audio_duration":float(a["duration"]),"decoded_audio_samples":len(decoded)//2,"decoded_audio_correlation":corr},
limitations="Bounded head nod/turn, not eye tracking or full-body acting. Existing arm action curves and facial channels retained. Separate visible oral bakes rigidly follow head with actual per-vertex error and full 34-component dental audit, raw oral/cross/environment BVH, contact, framing and garment/hair nonincrease checked. All 1439 trial/keyed/reloaded state hashes and same 288-frame audio preview checked. Pose-dependent collar/hair clearance tests local NORMAL/X/Y/Z directions, selects a fixed direction per attachment and solves bounded scalar strength at every half-frame with zero at rest, exact strength keys, maximum 0.5mm half-frame step, actual displacement bounded to 4mm, outside-mask drift below 1 micrometer and same-frame body/attachment intersection counts must not increase. Greedy bounded path search is not an exhaustive feasibility proof. No breathing, eye gaze, phoneme, continuous collision, artistic, listening or production approval.")
save()
