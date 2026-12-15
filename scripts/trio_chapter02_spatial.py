"""Independent three-actor integration diagnostic, not production acceptance.
Append frozen Pip to the original (unsplit) human oral candidate.
Preserve every sampled human vertex and the source dialogue timeline.
"""
import bpy,json,hashlib,itertools,math
import numpy as np
from pathlib import Path
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
out=Path("output").resolve();out.mkdir(exist_ok=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(Path(p).read_text())
human=Path("human/story30-clearance-candidate.blend")
robotfile=Path("pip/trio-pip-motion-fixture.blend")
src=read("human/report.json");pip=read("pip/report.json");audio=read("story/report.json")
t=read("story/timeline.json")
assert sha(human)==sha(bpy.data.filepath)==src["candidate_blend_sha256"]
assert sha(robotfile)==pip["blend_sha256"]
assert src["diagnostic_pass"] and src["oral_gate_pass"] and src["cross_gate_pass"] and not src["ready_for_render"]
assert src["human_only_diagnostic"] and not src["robot_integrated"] and not src["director_timeline_rewritten"]
assert src["protected_scene_checks"]==src["exact_reloaded_state_matches"]==len(src["reload_checks"])==1439
assert not src["raw_oral_zero_pass"] and not src["original_rigidity_gate_pass"] and not src["original_zero_overlap_gate_waived"]
assert src["oral_peaks"]=={"Alex":[0,386,0],"Emma":[57,386,0]}
assert src["oral_totals"]=={"Alex":[0,308020,0],"Emma":[12941,317811,0]}
assert audio["diagnostic_pass"] and audio["exact_pcm_verified"] and pip["pcm_rms_verified"] and pip["source_audio_report_sha256"]==sha("story/report.json")
assert pip["diagnostic_pass"] and pip["nonattachment_gate_pass"] and pip["static_fixture_gate_pass"] and pip["reload_checks"]==1439
assert pip["state_counts"]=={"neutral":622,"open":66,"smile":32} and pip["wrong_speaker_open_frames"]==0
assert not pip["human_dialogue_integrated"] and not pip["ready_for_render"]
assert sha("story/timeline.json")==src["source_timeline_sha256"]==pip["timeline_sha256"]==audio["timeline_sha256"]
assert sha("story/dialogue.wav")==src["source_audio_sha256"]==pip["audio_sha256"]==audio["audio_sha256"]
assert t["story_id"]==src["story_id"]==pip["story_id"]==audio["story_id"]=="small_steps_trio_060_part2"
assert (t["frames"],t["fps"],len(t["shots"]),len(t["cues"]))==(720,24,13,720)
assert len(src["samples"])==len(pip["samples"])==1439
s=bpy.context.scene
assert (s.frame_start,s.frame_end,s.render.fps,s.render.fps_base)==(1,720,24,1)
roles=("Alex","Emma")
names={r:sorted(o.name for o in s.objects if o.type=="MESH" and not o.hide_render and o.name.startswith(r)) for r in roles}
assert sum(map(len,names.values()))==16
for r in roles:assert {r,r+".story_teeth_rigid",r+".story_tongue"}<=set(names[r])
oldwide=bpy.data.objects["Camera.001"]
assert oldwide.data.type=="ORTHO"
report={"diagnostic_pass":False,"ready_for_render":False,"visual_acceptance":False,
 "human_inter_island_gate_pass":False,"oral_gate_waived":False,"split_asset_used":False,
 "human_dialogue_integrated":False,"continuous_collision_verified":False,"full_collision_verified":False,
 "source_human_blend_sha256":sha(human),"source_pip_blend_sha256":sha(robotfile),
 "story_id":t["story_id"],"source_human_report_sha256":sha("human/report.json"),"source_pip_report_sha256":sha("pip/report.json"),"source_audio_report_sha256":sha("story/report.json"),
 "historical_oral_gate_pass":True,"raw_oral_zero_pass":False,"original_rigidity_gate_pass":False,"original_zero_overlap_gate_waived":False,"new_asset_accepted":False,"motion_naturalness_approved":False,"phoneme_sync_verified":False,"inter_island_gate_measured":False,
 "timeline_sha256":sha("story/timeline.json"),"audio_sha256":sha("story/dialogue.wav"),
 "human_mesh_names":names,"samples":[]}
def save():(out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
save()
def at(tick):
    f,h=divmod(tick,2);s.frame_set(f,subframe=.5*h);bpy.context.view_layer.update()
def geometry(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64)
        tri=np.array([tuple(x.vertices) for x in m.loop_triangles],dtype=np.int64)
        assert len(p) and len(tri) and np.isfinite(p).all()
        return [p,tri,p.min(0),p.max(0),None]
    finally:ev.to_mesh_clear()
def digest(g):
    return hashlib.sha256(g[0].tobytes()+g[1].tobytes()).hexdigest()
def bvh(g):
    if g[4] is None:g[4]=BVHTree.FromPolygons([Vector(v) for v in g[0]],g[1].tolist(),all_triangles=True,epsilon=0.)
    return g[4]
def hits(a,b):
    if np.any(a[3]<b[2]) or np.any(b[3]<a[2]):return 0
    return len(bvh(a).overlap(bvh(b)))
def local_hash(o):
    return hashlib.sha256(repr(([tuple(v.co) for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons])).encode()).hexdigest()
def matrix(o):return np.array(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world)
def active_mouth(parts):return [o.name for o in parts if o.name.startswith("Robot.Mouth.") and not o.hide_render]
at(2)
right=oldwide.matrix_world.to_3x3().col[0];right.z=0;right.normalize()
up=Vector((0,0,1));toward=right.cross(up).normalized()
assert toward.dot(oldwide.matrix_world.to_3x3().col[2])>.9
basis=np.array([tuple(v) for v in (right,up,toward)])
def project(p):return p@basis.T
def world(q):return Vector(basis.T@np.asarray(q))
# Original scene baseline, including every visible human attachment.
human_hashes={};human_bounds={};hlo=np.full(3,np.inf);hhi=-hlo
close_original={r:bpy.data.objects["Dialogue_CU_"+r] for r in roles}
close_matrices={r:matrix(o) for r,o in close_original.items()}
for tick in range(2,1441):
    at(tick);row=src["samples"][tick-2]
    assert s.camera.name==row["camera"] and row["frame"]==tick/2
    assert all(np.array_equal(matrix(o),close_matrices[r]) for r,o in close_original.items())
    hashes={};bounds={}
    for r in roles:
        pp=[]
        for n in names[r]:
            g=geometry(bpy.data.objects[n]);hashes[n]=digest(g);pp.append(project(g[0]))
        for kind,suffix in (("teeth",".story_teeth_rigid"),("tongue",".story_tongue")):
            assert hashlib.sha256(geometry(bpy.data.objects[r+suffix])[0].tobytes()).hexdigest()==row["oral_mesh_hashes"][r][kind],(tick,r,kind,"human source oral hash")
        q=np.concatenate(pp);bounds[r]=(q.min(0),q.max(0));hlo=np.minimum(hlo,q.min(0));hhi=np.maximum(hhi,q.max(0))
    human_hashes[tick]=hashes;human_bounds[tick]=bounds
    if tick%240==0:print("TRIO_INTEGRATION_HUMAN_BASELINE",tick/2,flush=True)
H=float(hhi[1]-hlo[1]);assert H>0
at(2)
# Append the accepted robot hierarchy and its existing placement object.
with bpy.data.libraries.load(str(robotfile.resolve()),link=False) as (ss,dd):
    selected=[n for n in ss.objects if n.startswith("Robot.") and n!="Robot.StudioCamera"]
    selected.append("Layout.PipPlacement")
    assert "Robot.Root" in selected and "Layout.PipPlacement" in ss.objects
    assert not any(n in bpy.data.objects for n in selected)
    dd.objects=selected
collection=bpy.data.collections.new("Trio.PipImported");s.collection.children.link(collection)
for o in dd.objects:
    assert o is not None;collection.objects.link(o)
parts=sorted([o for o in dd.objects if o.type=="MESH"],key=lambda x:x.name)
assert len(parts)==27 and all(o.name.startswith("Robot.") for o in parts)
carrier=bpy.data.objects["Layout.PipPlacement"];root=bpy.data.objects["Robot.Root"]
assert root.parent==carrier and carrier.parent is None and not carrier.animation_data and not carrier.constraints
limit=bpy.data.objects["Robot.Elbow.L"].constraints["Pip.LeftElbow.SampledClearanceLimit"]
assert limit.type=="LIMIT_ROTATION" and limit.owner_space=="LOCAL" and limit.use_limit_y and abs(limit.max_y-math.radians(55))<1e-6
robot_hashes={o.name:local_hash(o) for o in parts}
allow={tuple(x["pair"]) for x in pip["attachment_allowlist"]}
assert all(a in robot_hashes and b in robot_hashes for a,b in allow)
rbase={};rlo=np.full(3,np.inf);rhi=-rlo
for tick in range(2,1441):
    at(tick);row=pip["samples"][tick-2];state=t["cues"][tick//2-1]["robot_state"]
    assert row["frame"]==tick/2 and row["state"]==state and row["speaker"]==t["cues"][tick//2-1]["speaker"] and not row["unexpected"] and row["fixture_environment_overlaps"]==0
    assert active_mouth(parts)==["Robot.Mouth."+state]
    rbase[tick]={o.name:matrix(o) for o in parts}
    # All bbox corners conservatively cover the accepted rigid meshes.
    pp=np.array([tuple(o.matrix_world@Vector(v)) for o in parts if not o.hide_render for v in o.bound_box])
    q=project(pp);rlo=np.minimum(rlo,q.min(0));rhi=np.maximum(rhi,q.max(0))
scale=.70*H/float(rhi[1]-rlo[1]);assert scale>0
# Scale the old accepted placement uniformly, then move Pip to the right.
rlo*=scale;rhi*=scale
solo_width=max((rhi[0]-rlo[0])/.82,(rhi[1]-rlo[1])*16/9/.82)
cx=max(hhi[0]+.12*H+solo_width/2,hhi[0]+.15*H+(rhi[0]-rlo[0])/2)
shift=np.array([cx-(rlo[0]+rhi[0])/2,hlo[1]-rlo[1]+.002*H,(hlo[2]+hhi[2]-rlo[2]-rhi[2])/2])
transform=Matrix.Translation(world(shift))@Matrix.Scale(scale,4)
at(2);carrier.matrix_world=transform@carrier.matrix_world.copy()
bpy.context.view_layer.update();rlo+=shift;rhi+=shift
P=np.array(transform);all_lo=np.minimum(hlo,rlo);all_hi=np.maximum(hhi,rhi)
report["placement"]={"relative_scale":scale,"translation_in_camera_basis":shift.tolist(),"human_height":H,
 "human_bounds":[hlo.tolist(),hhi.tolist()],"conservative_robot_bounds":[rlo.tolist(),rhi.tolist()]}
# Independent studio: only hide old nonactor meshes/lights, do not edit their geometry or actions.
keep=set(sum(names.values(),[]))|set(robot_hashes)
for o in list(s.objects):
    if o.type in ("MESH","LIGHT","CURVE","SURFACE","FONT","META","VOLUME") and o.name not in keep:o.hide_render=True
s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=16
def camera(name,low,high):
    mid=(low+high)/2
    width=max((high[0]-low[0])/.82,(high[1]-low[1])*16/9/.82)
    d=bpy.data.cameras.new(name);d.type="ORTHO";d.ortho_scale=float(width);d.clip_start=.001*H;d.clip_end=50*H
    o=bpy.data.objects.new(name,d);s.collection.objects.link(o)
    o.location=world((mid[0],mid[1],all_hi[2]+5*H))
    o.rotation_euler=Matrix((tuple(right),tuple(up),tuple(toward))).transposed().to_euler()
    return o
wide=camera("Layout.TrioWide",all_lo,all_hi);solo=camera("Layout.PipSolo",rlo,rhi)
cams={wide.name:wide,solo.name:solo}
for r,o in close_original.items():
    c=o.copy();c.data=o.data.copy();c.name="Layout."+r+"Solo";s.collection.objects.link(c);c.matrix_world=o.matrix_world.copy()
    assert np.array_equal(matrix(c),close_matrices[r])
    cams[c.name]=c
assert set(cams)=={x["camera"] for x in t["shots"]}
for marker in list(s.timeline_markers):s.timeline_markers.remove(marker)
for x in t["shots"]:
    m=s.timeline_markers.new("TrioShot_"+str(x["start"]),frame=x["start"]);m.camera=cams[x["camera"]]
    assert all(t["cues"][f-1]["camera"]==x["camera"] for f in range(x["start"],x["end"]+1))
s.camera=wide
def material(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF");bs.inputs["Base Color"].default_value=(*color,1);bs.inputs["Roughness"].default_value=.8
    return m
center=(all_lo+all_hi)/2
floor_top=float(hlo[1]-.002*H)
bpy.ops.mesh.primitive_cube_add(size=1)
floor=bpy.context.object;floor.name="Trio.StudioFloor";floor.dimensions=(40*H,40*H,.04*H)
floor.location=world((center[0],floor_top-.02*H,center[2]));floor.data.materials.append(material("Trio.Floor",(.16,.21,.27)))
bpy.ops.mesh.primitive_cube_add(size=1)
wall=bpy.context.object;wall.name="Trio.StudioBackdrop";wall.rotation_euler=wide.rotation_euler
wall.dimensions=(40*H,40*H,.04*H);wall.location=world((center[0],center[1],all_lo[2]-2*H))
wall.data.materials.append(material("Trio.Wall",(.23,.31,.39)))
s.world=bpy.data.worlds.new("Trio.StudioWorld");s.world.use_nodes=True
s.world.node_tree.nodes["Background"].inputs[0].default_value=(.3,.35,.45,1);s.world.node_tree.nodes["Background"].inputs[1].default_value=.35
for name,q,power in (("Key",(-2,2,3),250),("Fill",(2,1,2),150),("Rim",(0,2,-1),200)):
    d=bpy.data.lights.new("Trio."+name,"AREA");d.energy=power*H**2;d.shape="DISK";d.size=2*H
    o=bpy.data.objects.new(d.name,d);s.collection.objects.link(o)
    o.location=world(center+np.array(q)*H);o.rotation_euler=(world(center)-o.location).to_track_quat("-Z","Y").to_euler()
bpy.context.view_layer.update()
def ndc(p,cam):
    # Existing human closeups may use a tilted view; use its full camera basis.
    if cam.data.type=="ORTHO":
        B=np.array([tuple(cam.matrix_world.to_3x3().col[i].normalized()) for i in range(3)])
        q=(p-np.array(cam.matrix_world.translation))@B.T
        # All diagnostic cameras use landscape 16:9 and zero lens shifts.
        if abs(cam.data.shift_x)<1e-12 and abs(cam.data.shift_y)<1e-12:
            w=float(cam.data.ortho_scale);xy=np.column_stack((.5+q[:,0]/w,.5+q[:,1]/(w*9/16)))
            ref=world_to_camera_view(s,cam,Vector(p[0]))
            if abs(ref.x-xy[0,0])<1e-5 and abs(ref.y-xy[0,1])<1e-5:
                assert (-q[:,2]>cam.data.clip_start).all() and (-q[:,2]<cam.data.clip_end).all()
                return xy
    pp=np.array([tuple(world_to_camera_view(s,cam,Vector(v))) for v in p])
    assert (pp[:,2]>cam.data.clip_start).all() and (pp[:,2]<cam.data.clip_end).all()
    return pp[:,:2]
def margin(p):return float(min(p.min(),1-p.max()))
def actor_objs():
    return {r:[bpy.data.objects[n] for n in names[r]] for r in roles}
def validate(tick,parts):
    at(tick);row=src["samples"][tick-2];cue=t["cues"][tick//2-1]
    assert s.camera.name==cue["camera"],(tick,s.camera.name,cue["camera"])
    actors=actor_objs();hg={r:{o.name:geometry(o) for o in obs} for r,obs in actors.items()}
    assert {n:digest(g) for r in roles for n,g in hg[r].items()}==human_hashes[tick],(tick,"human geometry drift")
    oc={}
    for r in roles:
        b=hg[r][r];d=hg[r][r+".story_teeth_rigid"];u=hg[r][r+".story_tongue"]
        oc[r]=[hits(b,d),hits(d,u),hits(b,u)]
        assert oc[r]==row["oral_after"][r],(tick,r,oc[r],row["oral_after"][r])
        assert hashlib.sha256(d[0].tobytes()).hexdigest()==row["oral_mesh_hashes"][r]["teeth"] and hashlib.sha256(u[0].tobytes()).hexdigest()==row["oral_mesh_hashes"][r]["tongue"]
    drift=max(float(np.abs(matrix(o)-P@rbase[tick][o.name]).max()) for o in parts)
    assert drift<max(1e-6,1e-5*H),(tick,drift)
    actual=[o for o in parts if not o.hide_render]
    assert len(actual)==25 and active_mouth(parts)==["Robot.Mouth."+cue["robot_state"]]
    assert {o.name for o in s.objects if o.type=="MESH" and not o.hide_render}==set(sum(names.values(),[]))|{o.name for o in actual}|{"Trio.StudioFloor","Trio.StudioBackdrop"}
    rg={o.name:geometry(o) for o in actual}
    groups={**hg,"Pip":rg}
    checks=0;cross=0
    for a,b in itertools.combinations(groups,2):
        for x,y in itertools.product(groups[a].values(),groups[b].values()):
            checks+=1;cross+=hits(x,y)
    nonattached=0;attached=0;unexpected=0
    for a,b in itertools.combinations(sorted(rg),2):
        if (a,b) in allow:attached+=1
        else:nonattached+=1;unexpected+=hits(rg[a],rg[b])
    env={n:geometry(bpy.data.objects[n]) for n in ("Trio.StudioFloor","Trio.StudioBackdrop")}
    env_hits=sum(hits(g,e) for x in groups.values() for g in x.values() for e in env.values())
    hp=np.concatenate([g[0] for x in hg.values() for g in x.values()])
    rp=np.concatenate([g[0] for g in rg.values()])
    wm=margin(ndc(np.concatenate([hp,rp]),bpy.data.objects["Layout.TrioWide"]))
    solo_cam=bpy.data.objects["Layout.PipSolo"]
    sm=margin(ndc(rp,solo_cam));intrusion=float(ndc(hp,solo_cam)[:,0].max())
    human_cam=None
    if cue["camera"] in ("Layout.AlexSolo","Layout.EmmaSolo"):
        r="Alex" if cue["camera"]=="Layout.AlexSolo" else "Emma"
        mouth=np.concatenate([hg[r][r+suffix][0] for suffix in (".story_teeth_rigid",".story_tongue")])
        mouth_margin=margin(ndc(mouth,s.camera))
        rq=ndc(rp,s.camera)
        pip_outside=bool(rq[:,0].min()>1 or rq[:,0].max()<0 or rq[:,1].min()>1 or rq[:,1].max()<0)
        human_cam={"role":r,"mouth_margin":mouth_margin,"pip_outside":pip_outside}
    ground=min(float(g[2][2])-floor_top for x in groups.values() for g in x.values())
    return {"frame":tick/2,"camera":s.camera.name,"state":cue["robot_state"],"oral":oc,
        "cross_pair_checks":checks,"cross_triangle_pairs":cross,"robot_nonattachment_checks":nonattached,
        "robot_attachment_checks":attached,"robot_nonattachment_triangle_pairs":unexpected,
        "environment_pair_checks":2*sum(map(len,groups.values())),"environment_triangle_pairs":env_hits,
        "matrix_drift":drift,"wide_margin":wm,"pip_margin":sm,"pip_human_max_x":intrusion,
        "min_floor_gap":ground,"human_closeup":human_cam}
for tick in range(2,1441):
    report["samples"].append(validate(tick,parts))
    if tick%120==0:save();print("TRIO_INTEGRATION_PROGRESS",tick/2,flush=True)
rows=report["samples"];assert len(rows)==1439
assert all(x["cross_pair_checks"]==len(names["Alex"])*len(names["Emma"])+16*25 and x["robot_nonattachment_checks"]+x["robot_attachment_checks"]==300 for x in rows)
report["sample_count"]=len(rows)
report["cross_actor_gate_pass"]=all(x["cross_triangle_pairs"]==0 for x in rows)
report["robot_nonattachment_gate_pass"]=all(x["robot_nonattachment_triangle_pairs"]==0 for x in rows)
report["environment_gate_pass"]=all(x["environment_triangle_pairs"]==0 and x["min_floor_gap"]>=-1e-6*H for x in rows)
report["camera_gate_pass"]=all(x["wide_margin"]>.035 and x["pip_margin"]>.035 and x["pip_human_max_x"]<-.01 and
    (x["human_closeup"] is None or (x["human_closeup"]["mouth_margin"]>.035 and x["human_closeup"]["pip_outside"])) for x in rows)
report["cross_pair_checks"]=sum(x["cross_pair_checks"] for x in rows)
report["max_matrix_drift"]=max(x["matrix_drift"] for x in rows)
report["min_wide_margin"]=min(x["wide_margin"] for x in rows)
report["min_pip_margin"]=min(x["pip_margin"] for x in rows)
report["min_floor_gap"]=min(x["min_floor_gap"] for x in rows)
report["min_human_mouth_margin"]=min(x["human_closeup"]["mouth_margin"] for x in rows if x["human_closeup"] is not None)
report["human_closeup_pip_intrusion_samples"]=sum(x["human_closeup"] is not None and not x["human_closeup"]["pip_outside"] for x in rows)
report["source_human_oral_hash_checks"]=1439
report["historical_oral_gate_pass"]=all(all(a<=b for a,b in zip(x["oral"][r],src["historical_oral_peak_limits"][r])) for x in rows for r in roles)
report["raw_oral_zero_pass"]=all(not any(x["oral"][r]) for x in rows for r in roles)
assert report["historical_oral_gate_pass"] and not report["raw_oral_zero_pass"]
report["diagnostic_pass"]=True
report["limitations"]="Chapter two unsplit human candidate preserves historical oral counts, but raw oral intersections remain nonzero and the inter-island gate has not been measured for chapter two.  Independent right-side Pip placement, fixed studio and old human closeups, frozen human bodies with animated faces. Sampled BVH surface overlaps only, no containment or continuous collision. Floor gap is not foot support acceptance. No audio mux, visual/phoneme/listening acceptance or rendering permission."
save()
assert all(local_hash(o)==robot_hashes[o.name] for o in parts)
# Save only a spatial diagnostic if all independent integration gates pass.
# Even then the human oral geometry gate and render readiness remain false.
if all(report[k] for k in ("cross_actor_gate_pass","robot_nonattachment_gate_pass","environment_gate_pass","camera_gate_pass")):
    at(2);bpy.ops.file.pack_all()
    blend=out/"trio-spatial-diagnostic.blend";bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    bpy.ops.wm.open_mainfile(filepath=str(blend));s=bpy.context.scene
    parts=[bpy.data.objects[n] for n in sorted(robot_hashes)]
    assert all(local_hash(o)==robot_hashes[o.name] for o in parts)
    reload=[]
    for tick in range(2,1441):
        assert validate(tick,parts)==rows[tick-2],(tick,"reload drift")
        reload.append(tick/2)
        if tick%240==0:print("TRIO_CHAPTER02_SPATIAL_RELOAD",tick/2,flush=True)
    assert len(reload)==1439
    report.update({"candidate_saved":True,"human_dialogue_integrated":True,"reload_checks":reload,"blend_sha256":sha(blend)})
else:report.update({"candidate_saved":False,"reload_checks":[]})
assert sha(human)==report["source_human_blend_sha256"] and sha(robotfile)==report["source_pip_blend_sha256"]
assert sha("story/timeline.json")==report["timeline_sha256"] and sha("story/dialogue.wav")==report["audio_sha256"]
save()
print("TRIO_SPATIAL_RESULT",json.dumps({k:v for k,v in report.items() if k!="samples"}),flush=True)
