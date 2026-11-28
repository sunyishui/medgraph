import pathlib,requests,concurrent.futures as cf,zipfile,hashlib
R=pathlib.Path(r"D:\ChatGPT\Projects\医疗\MedGraphRAG复现\runtime")
u="https://dist.neo4j.org/neo4j-community-5.26.0-windows.zip"
size=158843213;folder=R/"neo4j-ranges";folder.mkdir(exist_ok=True)
ranges=[(a,min(a+8*2**20-1,size-1)) for a in range(0,size,8*2**20)]
def fetch(pair):
 a,b=pair;p=folder/f"{a}-{b}.part"
 if p.exists() and p.stat().st_size==b-a+1:return
 for attempt in range(3):
  try:
   with requests.get(u,headers={"Range":f"bytes={a}-{b}"},stream=True,timeout=(20,60)) as r:
    r.raise_for_status()
    if r.status_code!=206 or not r.headers.get("Content-Range","").startswith(f"bytes {a}-{b}/"):raise ValueError("Range mismatch")
    with p.open("wb") as f:
     for bts in r.iter_content(2**18):f.write(bts)
   if p.stat().st_size!=b-a+1:raise ValueError("Incomplete range")
   print("neo4j range done",a,flush=True);return
  except Exception:
   if attempt==2:raise
with cf.ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(fetch,ranges))
target=R/"neo4j5.26.zip"
with target.with_suffix(".assembling").open("wb") as f:
 for a,b in ranges:
  with (folder/f"{a}-{b}.part").open("rb") as g:
   for x in iter(lambda:g.read(2**20),b""):f.write(x)
with zipfile.ZipFile(target.with_suffix(".assembling")) as z:
 if z.testzip():raise ValueError("Archive CRC mismatch")
 z.extractall(R/"neo4j")
target.with_suffix(".assembling").replace(target)
print("NEO4J ARCHIVE VERIFIED",flush=True)

