import ctypes,hashlib,json,pathlib,requests,socket,subprocess,time
from common import L,ORIGINAL,save
cfg=json.loads((ORIGINAL/".local_config.json").read_text(encoding="utf-8"))
s=requests.Session();s.trust_env=False
try:
 r=s.get("http://127.0.0.1:8768/health",headers={"Authorization":"Bearer "+cfg["llm_api_key"]},timeout=2)
 if r.status_code==200:print("Existing model service ready");raise SystemExit(0)
except requests.RequestException:pass
with socket.socket() as sock:
 if sock.connect_ex(("127.0.0.1",8768))==0:raise RuntimeError("Unknown service occupies port; not modifying it")
model=ORIGINAL/"models/qwen2.5-3b-instruct-q4_k_m.gguf"
h=hashlib.sha256()
with model.open("rb") as f:
 for data in iter(lambda:f.read(2**20),b""):h.update(data)
if h.hexdigest()!="626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d":raise ValueError("Model SHA mismatch")
exe=ORIGINAL/"runtime/llama-b12567/llama-server.exe"
args=[str(exe),"-m",str(model),"--host","127.0.0.1","--port","8768","-c","4096","-np","1","-t","6","--alias","qwen-local","--api-key",cfg["llm_api_key"]]
log=(L/"runtime_logs/llama.log").open("ab")
p=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
save("runtime_logs/model_service.json",{"pid":p.pid,"model":model.name,"sha256":h.hexdigest(),"context":4096,"threads":6,"baseline_outputs_modified":False})
for i in range(50):
 if p.poll() is not None:raise RuntimeError("Local model exited")
 try:
  r=s.get("http://127.0.0.1:8768/health",headers={"Authorization":"Bearer "+cfg["llm_api_key"]},timeout=1)
  if r.status_code==200:print("Isolated experiment logs; existing 3B weights ready",flush=True);raise SystemExit(0)
 except requests.RequestException:pass
 time.sleep(1)
raise RuntimeError("Service startup timeout")
