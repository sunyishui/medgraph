"""Reproducible minimal patches; pinned upstream is always left untouched."""
import difflib,pathlib,re
P=pathlib.Path(__file__).resolve().parents[1]
def prepare_working_copy(patch_path=None):
    path=P/"upstream/creat_graph_with_description.py";original=path.read_text(encoding="utf-8")
    changes=[
      ("        if not record or completion_delimiter in record:\n            continue","        record = record.replace(completion_delimiter, '').strip()\n        if not record:\n            continue"),
      ("input_text=content[:3000]  # 限制输入长度","input_text=content  # caller enforces the model token budget"),
      ('match = re.search(r\'\\((.*?)\\)\', record)','match = re.search(r\'\\((.*)\\)\', record, flags=re.DOTALL)'),
      ('embedding_text = f"{entity_name}: {description}" if description else entity_name','embedding_text = f"name: {entity_name}; type: {entity_type}; context: {description}"')]
    updated=original
    for old,new in changes:
        if old not in updated:raise ValueError("Pinned upstream source changed; inspect patch before proceeding: "+old)
        updated=updated.replace(old,new,1)
    dest=P/"working/creat_graph_with_description.py";dest.parent.mkdir(exist_ok=True);dest.write_text(updated,encoding="utf-8")
    patch="".join(difflib.unified_diff(original.splitlines(True),updated.splitlines(True),fromfile="upstream/creat_graph_with_description.py",tofile="working/creat_graph_with_description.py"))
    if patch_path:
        patch_path=pathlib.Path(patch_path);patch_path.parent.mkdir(parents=True,exist_ok=True);patch_path.write_text(patch,encoding="utf-8")
    return dest
