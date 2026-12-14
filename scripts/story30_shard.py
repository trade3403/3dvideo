"""Render one of eight non-overlapping 90-frame shards of the frozen story."""
import bpy,os,time,json,math,hashlib,struct
from pathlib import Path
s=bpy.context.scene
start,end=map(int,(os.environ["START"],os.environ["END"]))
shard=os.environ["SHARD"]
i=int(shard.removeprefix("shard"))
assert 0<=i<8 and (start,end)==(90*i+1,90*(i+1))
out=Path("frames").resolve();out.mkdir(exist_ok=True)
pre=json.loads(Path("gate/report.json").read_text())
data=json.loads(Path("story/timeline.json").read_text())
assert pre["diagnostic_pass"] and pre["ready_for_preview_render"] and len(pre["samples"])==1439
expected_close={"begin_again_030":424,"begin_again_060_part2":372}[data["story_id"]]
assert expected_close==sum(x["end"]-x["start"]+1 for x in data["shots"] if x["view"]!="dual")
assert pre["digit_checks"]==5756 and pre["camera_checks"]==pre["wall_checks"]==720 and pre["closeup_checks"]==expected_close
if data["story_id"]=="begin_again_060_part2":
    seam=json.loads(Path("gate/chapter-seam-report.json").read_text())
    assert seam["diagnostic_pass"] and (seam["first_global_frame"],seam["second_global_frame"])==(720,721)
    assert seam["first_blend_sha256"]=="449eafa22aecac12378e6a006e413ff9e1f66e1a45fd51d93255a03c4aaaf333"
    assert seam["second_blend_sha256"]=="addd6388fe0df60a40d2b9d46931f6a120eae22308460a8b2c6de134a0de73b1"
    assert hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest()==seam["second_blend_sha256"]
assert data["frames"]==720 and data["fps"]==24 and len(data["shots"])==13
shots={}
for shot in data["shots"]:
    for f in range(shot["start"],shot["end"]+1):
        assert f not in shots
        shots[f]=shot
assert sorted(shots)==list(range(1,721))
assert (s.frame_start,s.frame_end,s.render.fps,s.render.fps_base)==(1,720,24,1)
assert (s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage)==(960,540,100)
assert s.render.engine=="CYCLES" and s.cycles.device=="CPU" and s.cycles.samples==16
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB"
s.render.use_file_extension=True
observed=[]
def render_pre(scene,*args):
    observed.append((scene.frame_current,scene.camera.name))
bpy.app.handlers.render_pre.append(render_pre)
t=time.time();samples=[]
try:
    for f in range(start,end+1):
        s.frame_set(f);bpy.context.view_layer.update()
        dg=bpy.context.evaluated_depsgraph_get()
        expected=shots[f];gate=pre["samples"][2*(f-1)]
        assert gate["frame"]==f and s.camera.name==gate["camera"]==expected["camera"],(f,"camera")
        row={"frame":f,"camera":s.camera.name,"view":expected["view"]}
        for role in ("Alex","Emma"):
            keys=bpy.data.objects[role].data.shape_keys.evaluated_get(dg).key_blocks
            row[role]={n:float(keys[n].value) for n in ("!ex-jawOpen","!ex-mouthClose","Corrective_mouthClose_jaw")}
            assert all(math.isfinite(v) for v in row[role].values())
        path=out/f"frame_{f:04d}.png";s.render.filepath=str(path)
        observed.clear();a=time.monotonic()
        bpy.ops.render.render(write_still=True)
        row["render_seconds"]=time.monotonic()-a
        assert observed and all(x==(f,expected["camera"]) for x in observed),(f,observed)
        row["render_pre_checks"]=len(observed)
        raw=path.read_bytes()
        assert raw[:8]==b"\x89PNG\r\n\x1a\n" and raw[12:16]==b"IHDR"
        assert struct.unpack(">II",raw[16:24])==(960,540)
        row["sha256"]=hashlib.sha256(raw).hexdigest()
        samples.append(row)
        print("STORY30_FRAME",f,row["render_seconds"],flush=True)
finally:
    bpy.app.handlers.render_pre.remove(render_pre)
finish=time.time()
(out/f"timing-{shard}.json").write_text(json.dumps(dict(first=start,last=end,start=t,end=finish,seconds=finish-t,frames=samples),indent=2))
