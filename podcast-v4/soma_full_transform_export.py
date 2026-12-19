import json
from pathlib import Path
import torch
from soma import SOMALayer
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
skin=layer.batched_skinning
original=skin.linear_blend_skinning
captured=[]
def capture(world,*args,**kwargs):
    captured.append(world.detach().clone())
    return original(world,*args,**kwargs)
skin.linear_blend_skinning=capture
names=list(layer.procedural_transforms.target_joint_names)
parents=layer.procedural_transforms.target_joint_parent_ids.cpu().tolist()
public=list(layer._public_joint_names)
indices=[names.index(n) for n in public]
weights=layer.skinning_weights.detach().cpu()
assert weights.shape[-1]==len(names)==110
identity=torch.zeros((1,layer.num_shape_components))
frames=[]
for i in range(21):
    pose=torch.zeros((1,77,3))
    pose[0,public.index("LeftForeArm")-1,0]=-.4+.8*i/20
    captured.clear()
    with torch.no_grad():
        result=layer(pose,identity)
    assert captured
    world=captured[-1].cpu()
    bind=layer._cached_bind_transforms_world.detach().cpu()
    rest=layer._cached_rest_shape.detach().cpu()
    assert world.shape==(1,110,4,4)
    assert torch.allclose(world[:,indices],result.transforms.cpu(),atol=1e-5,rtol=0)
    delta=world@torch.linalg.inv(bind)
    rest=rest.reshape(-1,3)
    hom=torch.cat([rest,torch.ones_like(rest[:,:1])],dim=-1)
    expected=torch.einsum("vj,jab,vb->va",weights,delta[0],hom)[:,:3]
    error=torch.linalg.vector_norm(expected-result.vertices[0].cpu(),dim=-1)
    metrics=dict(rms=float(error.square().mean().sqrt()),p99=float(torch.quantile(error,.99)),maximum=float(error.max()))
    frames.append(dict(frame=i+1,world=world[0].tolist(),bind=bind[0].tolist(),rest=rest.tolist(),vertices=result.vertices[0].cpu().tolist(),metrics=metrics))
out=Path("full-transform-export");out.mkdir(exist_ok=True)
(out/"full-transforms.json").write_text(json.dumps(dict(names=names,parents=parents,weights=weights.tolist(),faces=layer.faces.cpu().tolist(),frames=frames,visual_acceptance=False),separators=(",",":")))
assert all(f["metrics"]["rms"]<=.001 and f["metrics"]["p99"]<=.005 and f["metrics"]["maximum"]<=.02 for f in frames)
