"""Render a bounded shard of the verified dialogue candidate."""
import bpy, os, time, json, math
from pathlib import Path
s=bpy.context.scene
start,end=map(int,(os.environ["START"],os.environ["END"]))
shard=os.environ["SHARD"]
assert 1<=start<=end<=185
out=Path("frames").resolve();out.mkdir(exist_ok=True)
s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=16
s.cycles.use_denoising=True
s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100
s.render.fps=24;s.render.fps_base=1
s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGB"
s.render.use_file_extension=True
assert s.camera
coverage=json.loads(Path("coverage/report.json").read_text())
assert coverage["diagnostic_pass"] and coverage["reload_camera_checks"]==185 and len(coverage["frames"])==185
t=time.time();samples=[]
for f in range(start,end+1):
    s.frame_set(f);bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    expected=coverage["frames"][f-1]
    assert expected["frame"]==f and s.camera and s.camera.name==expected["camera"],(f,expected,s.camera.name)
    row={"frame":f,"camera":s.camera.name,"view":expected["view"]}
    for role in ("Alex","Emma"):
        body=bpy.data.objects[role]
        keys=body.data.shape_keys.evaluated_get(dg).key_blocks
        row[role]={n:float(keys[n].value) for n in ("!ex-jawOpen","!ex-mouthClose","Corrective_mouthClose_jaw")}
        assert all(math.isfinite(v) for v in row[role].values())
    s.render.filepath=str(out/f"frame_{f:04d}.png")
    a=time.monotonic();bpy.ops.render.render(write_still=True)
    row["render_seconds"]=time.monotonic()-a
    assert Path(s.render.filepath).stat().st_size>0
    samples.append(row)
finish=time.time()
(out/f"timing-{shard}.json").write_text(json.dumps(dict(first=start,last=end,start=t,end=finish,seconds=finish-t,frames=samples),indent=2))
