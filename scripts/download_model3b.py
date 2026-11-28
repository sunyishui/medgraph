import concurrent.futures as cf,hashlib,json,pathlib,requests,time
P=pathlib.Path(__file__).resolve().parents[1]
model=P/"models/qwen2.5-3b-instruct-q4_k_m.gguf"
url="https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf"
size=2104932768
expected="626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d"
def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(2**20),b""):h.update(b)
    return h.hexdigest()
if model.exists() and digest(model)==expected:
    print("Model already verified",flush=True);raise SystemExit(0)
prefix=model.with_suffix(".gguf.part")
start=prefix.stat().st_size if prefix.exists() else 0
if start>size:raise ValueError("Invalid prefix size")
parts=P/"cache/model3b_ranges";parts.mkdir(exist_ok=True)
ranges=[(a,min(a+16*2**20-1,size-1)) for a in range(start,size,16*2**20)]
def fetch(pair):
    a,b=pair;p=parts/f"{a}-{b}.part"
    if p.exists() and p.stat().st_size==b-a+1:return p
    for attempt in range(3):
        try:
            with requests.get(url,headers={"Range":f"bytes={a}-{b}"},stream=True,timeout=(20,60)) as r:
                r.raise_for_status()
                if r.status_code!=206 or not r.headers.get("Content-Range","").startswith(f"bytes {a}-{b}/"):raise ValueError("Server range mismatch")
                with p.open("wb") as f:
                    for chunk in r.iter_content(2**18):f.write(chunk)
            if p.stat().st_size!=b-a+1:raise ValueError("Incomplete range")
            print("range done",a,b,flush=True);return p
        except Exception as e:
            if attempt==2:raise
            print("retry",a,type(e).__name__,flush=True)
    raise RuntimeError("Unreachable")
with cf.ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(fetch,ranges))
assembled=model.with_suffix(".gguf.assembling")
with assembled.open("wb") as out:
    if prefix.exists():
        with prefix.open("rb") as f:
            for chunk in iter(lambda:f.read(2**20),b""):out.write(chunk)
    for a,b in ranges:
        with (parts/f"{a}-{b}.part").open("rb") as f:
            for chunk in iter(lambda:f.read(2**20),b""):out.write(chunk)
if assembled.stat().st_size!=size or digest(assembled)!=expected:raise ValueError("Model checksum mismatch")
assembled.replace(model)
(P/"runs/model3b_download.json").write_text(json.dumps({"model":model.name,"sha256":expected,"size":size,"verified":True,"source":url},indent=2),encoding="utf-8")
print("MODEL VERIFIED",str(model),flush=True)

