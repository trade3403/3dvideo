import inspect
import json
from pathlib import Path
import torch
from soma import SOMALayer

layer = SOMALayer(identity_model_type="soma", device="cpu", mode="torch", lod="mid")
names = list(layer._public_joint_names)
mapping = layer.target_to_public_joint_indices.detach().cpu().reshape(-1).tolist()
result = layer(torch.zeros((1,77,3)), torch.zeros((1,layer.num_shape_components)))
count = int(result.transforms.shape[-3])
assert all(0 <= i < count for i in mapping)
out = Path("hierarchy-probe")
out.mkdir(exist_ok=True)
candidates = []
for module_name, module in layer.named_modules():
    for key in sorted(set(vars(module)) | set(getattr(module,"_buffers",{}))):
        if not any(s in key.lower() for s in ("parent","joint_names","hierarchy","kinematic")):
            continue
        value = getattr(module,key,None)
        if isinstance(value,torch.Tensor):
            value = value.detach().cpu().tolist()
        if isinstance(value,(list,tuple,dict,str,int)):
            candidates.append(dict(module=module_name,key=key,value=value))
source = inspect.getsource(type(layer))
(out/"layer-source.py.txt").write_text(source)
report = dict(public_names=names,transform_count=count,mapping=mapping,candidates=candidates,visual_acceptance=False,hierarchy_implemented=False)
(out/"hierarchy-probe.json").write_text(json.dumps(report,indent=2,default=str))
print(json.dumps(dict(names=len(names),transforms=count,candidate_count=len(candidates))))
assert len(candidates)>0, "No hierarchy metadata discovered"
