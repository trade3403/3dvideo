import json, inspect
from pathlib import Path
import torch
from soma import SOMALayer
layer=SOMALayer(identity_model_type="soma",device="cpu",mode="torch",lod="mid")
p=layer.procedural_transforms
def seq(x):
    return x.detach().cpu().tolist() if isinstance(x,torch.Tensor) else list(x)
names=seq(p.target_joint_names)
parents=seq(p.target_joint_parent_ids)
twists=seq(p.twist_joint_names)
tp=seq(p.twist_parent_target_ids)
public=list(layer._public_joint_names)
assert len(names)==len(parents)==110 and len(set(names))==110
assert len(twists)==len(tp)==32 and len(set(twists))==32
assert set(names)==set(public)|set(twists) and not set(public)&set(twists)
assert parents==seq(layer.joint_parent_ids)
for name,parent in zip(twists,tp):
    assert 0<=parent<len(names)
    assert parents[names.index(name)]==parent
for i in range(1,len(names)):
    seen={i}
    j=parents[i]
    while j!=0:
        assert 0<=j<len(names) and j not in seen
        seen.add(j)
        j=parents[j]
out=Path("twist-audit");out.mkdir(exist_ok=True)
(out/"procedural-source.txt").write_text(inspect.getsource(type(p)))
(out/"layer-source.txt").write_text(inspect.getsource(type(layer)))
(out/"twist-audit.json").write_text(json.dumps(dict(target_names=names,target_parents=parents,twist_names=twists,twist_parents=tp,public_names=public,public_mapping=seq(layer.target_to_public_joint_indices),forward_signature=str(inspect.signature(p.forward)),visual_acceptance=False,twist_rig_implemented=False),indent=2))
