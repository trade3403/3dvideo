"""Read-only final 30s preview preflight; no full render or scene mutation."""
import bpy,json,hashlib,re,wave
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
s=bpy.context.scene
out=Path("preflight");out.mkdir(exist_ok=True)
source=json.loads(Path("previous/report.json").read_text())
timeline=json.loads(Path("story/timeline.json").read_text())
assert all(source[k] for k in ("diagnostic_pass","oral_gate_pass","cross_gate_pass","own_contact_gate_pass"))
assert len(source["samples"])==1439 and len(source["reload_checks"])==16
assert timeline["frames"]==720 and timeline["fps"]==24 and len(timeline["shots"])==13
assert len(timeline["lines"])==6 and timeline["sample_rate"]==24000
with wave.open("story/dialogue.wav","rb") as wav:
    assert (wav.getnchannels(),wav.getsampwidth(),wav.getframerate(),wav.getnframes())==(1,2,24000,720000)
assert (s.frame_start,s.frame_end,s.render.fps)==(1,720,24) and s.render.fps_base==1
assert (s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage)==(960,540,100)
assert s.render.pixel_aspect_x==s.render.pixel_aspect_y
assert s.render.engine=="CYCLES" and s.cycles.device=="CPU" and s.cycles.samples==16
roles=("Alex","Emma")
names={"Alex":("Alex","Alex.short01","Alex.male_casualsuit01"),
       "Emma":("Emma","Emma.long01","Emma.female_casualsuit01")}
cross=[(a,b) for a in names["Alex"] for b in names["Emma"]]
own=[(ns[i],ns[0]) for ns in names.values() for i in (1,2)]
pairs=cross+own
teeth={r:bpy.data.objects[r+".story_teeth_rigid"] for r in roles}
tongue={r:bpy.data.objects[r+".story_tongue"] for r in roles}
visible={r:[o for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(r)] for r in roles}
assert sum(map(len,visible.values()))==16
assert all(teeth[r] in visible[r] and tongue[r] in visible[r] for r in roles)
limits={"Alex":[0,389,0],"Emma":[57,387,0]}
report={"diagnostic_pass":False,"ready_for_preview_render":False,"visual_acceptance":False,
        "phoneme_sync_verified":False,"samples":[],"digit_checks":0,"camera_checks":0,
        "closeup_checks":0,"wall_checks":0,"min_depth_gap":None,"edge_error":{r:0. for r in roles}}
def save():
    (out/"report.json").write_text(json.dumps(report,indent=2))
save()
def geometry(o,groupids=None):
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
        # Read weights from the same evaluated mesh as the world-space vertices.
        # Modifiers can change vertex count and ordering relative to o.data.
        mask=None
        if groupids is not None:
            mask=np.array([any(g.group in groupids and g.weight>1e-8 for g in v.groups)
                           for v in mesh.vertices],dtype=bool)
            assert len(mask)==len(p) and mask.sum()>20 and (~mask).sum()>100,(o.name,len(p),int(mask.sum()))
        return p,ids,polygons,key,b,p.min(0),p.max(0),t,mask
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
def surface(o,with_groups=False):
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh()
    try:
        p=np.array([tuple(e.matrix_world@v.co) for v in m.vertices])
        assert len(p) and np.isfinite(p).all()
        m.calc_loop_triangles()
        tri=np.array([tuple(t.vertices) for t in m.loop_triangles],dtype=np.int64)
        if with_groups:
            lookup={g.index:g.name for g in o.vertex_groups}
            dominant=[max(((float(g.weight),lookup.get(g.group,"")) for g in v.groups),default=(0.,""))[1] for v in m.vertices]
            return p,tri,dominant
        return p,tri
    finally:e.to_mesh_clear()
def digits(p,tri,dominant,side):
    labels=[]
    for name in dominant:
        m=re.fullmatch(r"finger([1-5])[-_]?([123])\."+side,name,re.I)
        labels.append(int(m[1]) if m else 0)
    labels=np.array(labels)
    verts=[Vector(v) for v in p]
    trees={}
    for i in range(1,6):
        ts=tri[np.all(labels[tri]==i,axis=1)]
        assert len(ts)>0,(side,i)
        trees[i]=BVHTree.FromPolygons(verts,ts.tolist(),all_triangles=True,epsilon=0)
    return {f"{i}-{j}":len(trees[i].overlap(trees[j])) for i in range(1,6) for j in range(i+1,6)}
shots={}
for shot in timeline["shots"]:
    for f in range(shot["start"],shot["end"]+1):
        assert f not in shots
        shots[f]=shot
assert sorted(shots)==list(range(1,721))
update(2)
basis=np.array([tuple(s.camera.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
room=bpy.data.collections["Original Dialogue Interior"]
depth=max(float((surface(o)[0]@basis[2]).max()) for o in room.objects)
wall=surface(bpy.data.objects["Interior Back Wall"])[0]
edges={r:np.array([tuple(e.vertices) for e in teeth[r].data.edges],dtype=np.int64) for r in roles}
ref={r:geometry(teeth[r])[0] for r in roles}
lengths={r:np.linalg.norm(ref[r][edges[r][:,0]]-ref[r][edges[r][:,1]],axis=1) for r in roles}
valid={r:lengths[r]>1e-5 for r in roles}
assert all(v.any() for v in valid.values())
topology={}
for tick in range(2,1441):
    update(tick)
    expected=source["samples"][tick-2];f=tick//2;shot=shots[f];cam=s.camera
    assert expected["frame"]==tick/2 and cam.name==expected["camera"]==shot["camera"],(tick,"camera")
    gs={n:geometry(bpy.data.objects[n]) for ns in names.values() for n in ns}
    cs={a+" vs "+b:contacts(gs[a],gs[b])[0] for a,b in pairs}
    assert cs==expected["contacts"] and all(cs[a+" vs "+b]==0 for a,b in cross),(tick,"body contacts")
    oc={}
    for r in roles:
        t=geometry(teeth[r]);u=geometry(tongue[r])
        gs[teeth[r].name]=t;gs[tongue[r].name]=u
        oc[r]=[contacts(gs[r],t)[0],contacts(t,u)[0],contacts(gs[r],u)[0]]
        assert oc[r]==expected["oral_after"][r] and all(a<=b for a,b in zip(oc[r],limits[r])),(tick,r,"oral")
        e=edges[r];v=valid[r];l=np.linalg.norm(t[0][e[:,0]]-t[0][e[:,1]],axis=1)
        err=float(np.abs(l[v]/lengths[r][v]-1).max())
        report["edge_error"][r]=max(report["edge_error"][r],err)
        assert err<.005,(tick,r,"tooth rigidity",err)
        p,tri,dom=surface(bpy.data.objects[r],True)
        for side in ("L","R"):
            counts=digits(p,tri,dom,side)
            assert not any(counts.values()),(tick,r,side,"digit contacts",counts)
            report["digit_checks"]+=1
    for n,g in gs.items():
        if tick==2:topology[n]=g[3]
        assert g[3]==topology[n],(tick,n,"topology")
    gap=float("inf")
    view=shot["view"]
    B=np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
    cx,cy,_=B@np.array(cam.matrix_world.translation)
    w=float(cam.data.ortho_scale);hh=w*9/16/2
    assert cam.data.type=="ORTHO" and w>0
    for r in roles:
        for o in visible[r]:
            p,tri=surface(o)
            gap=min(gap,float((p@basis[2]).min())-depth)
            if tick%2==0 and view!="dual" and view!=r:
                z=(p@B.T)[tri];lo=z.min(1);hi=z.max(1)
                assert not ((lo[:,0]<=cx+w/2)&(hi[:,0]>=cx-w/2)&(lo[:,1]<=cy+hh)&(hi[:,1]>=cy-hh)).any(),(tick,o.name,"closeup intrusion")
        if tick%2==0 and view in ("dual",r):
            p=gs[r][0];top=p[:,2].max();h=top-p[:,2].min()
            hair=gs[names[r][1]][0]
            p=np.concatenate([p[p[:,2]>=top-.16*h],hair[hair[:,2]>=top-.16*h]])
            ndc=np.array([tuple(world_to_camera_view(s,cam,Vector(v))) for v in p])
            lo,hi=ndc.min(0),ndc.max(0)
            assert lo[0]>.015 and lo[1]>.015 and hi[0]<.985 and hi[1]<.985 and lo[2]>0,(tick,r,"head framing")
    assert gap>1.3,(tick,"room depth",gap)
    report["min_depth_gap"]=gap if report["min_depth_gap"] is None else min(gap,report["min_depth_gap"])
    if tick%2==0:
        ndc=np.array([tuple(world_to_camera_view(s,cam,Vector(v))) for v in wall])
        lo,hi=ndc.min(0),ndc.max(0)
        assert lo[0]<0 and lo[1]<0 and hi[0]>1 and hi[1]>1 and lo[2]>0 and hi[2]<cam.data.clip_end,(tick,"wall coverage")
        report["wall_checks"]+=1;report["camera_checks"]+=1
        if view!="dual":report["closeup_checks"]+=1
    report["samples"].append({"frame":tick/2,"camera":cam.name,"contacts":cs,"oral":oc,"room_gap":gap})
    if tick%120==0:
        save();print("STORY30_PREFLIGHT",tick/2,flush=True)
assert len(report["samples"])==1439 and report["digit_checks"]==5756
expected_close={"begin_again_030":424,"begin_again_060_part2":372}[timeline["story_id"]]
assert expected_close==sum(x["end"]-x["start"]+1 for x in timeline["shots"] if x["view"]!="dual")
assert report["camera_checks"]==report["wall_checks"]==720 and report["closeup_checks"]==expected_close
report["oral_peaks"]={r:np.max([x["oral"][r] for x in report["samples"]],axis=0).tolist() for r in roles}
report["limitations"]="Read-only sampled preview gate, first-frame relative tooth edge check and dominant-weight digit triangle subsets; not continuous collision, signed penetration, full self-collision, audio listening, phoneme accuracy or artistic acceptance."
report["diagnostic_pass"]=True
report["ready_for_preview_render"]=True
save()
print("STORY30_PREFLIGHT_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
