import pathlib
p=pathlib.Path(__file__).resolve().parent/"common.py"
s=p.read_text(encoding="utf-8")
start=s.index("def call(")
s=s[:start]+s[start:].replace(''' if path.exists():
  record=json.loads(path.read_text(encoding="utf-8"))
  if record.get("completed"):return record
 start=time.monotonic()
''',''' start=time.monotonic()
''',1)
needle=''' record={"name":name,"request":request,"completed":False,"model_weights":"Qwen2.5-3B-Instruct Q4_K_M"}'''
replacement=''' if path.exists():
  record=json.loads(path.read_text(encoding="utf-8"))
  if record.get("completed"):
   if record.get("request")!=request:raise ValueError("Condition name already has a different request; use a new condition name")
   print("CACHE REPLAY",name,"(original inference time retained, not a new timing)",flush=True)
   return record
 record={"name":name,"request":request,"completed":False,"model_weights":"Qwen2.5-3B-Instruct Q4_K_M"}'''
if needle not in s:raise ValueError("Common source guard failed")
p.write_text(s.replace(needle,replacement),encoding="utf-8")
