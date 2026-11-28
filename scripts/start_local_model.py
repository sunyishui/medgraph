"""Launch a verified project-local model; private key stays in .local_config.json."""
import argparse,ctypes,hashlib,json,pathlib,secrets,socket,subprocess,time,urllib.request
from datetime import datetime,timezone
P=pathlib.Path(__file__).resolve().parents[1]
MODELS={
 "3b":("qwen2.5-3b-instruct-q4_k_m.gguf",2104932768,"626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d",3200),
 "1.5b":("qwen2.5-1.5b-instruct-q4_k_m.gguf",1117320736,"6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e",2000)}
class Memory(ctypes.Structure):
 _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong),("total",ctypes.c_ulonglong),("available",ctypes.c_ulonglong),
 ("total_page",ctypes.c_ulonglong),("available_page",ctypes.c_ulonglong),("total_virtual",ctypes.c_ulonglong),("available_virtual",ctypes.c_ulonglong),("extended",ctypes.c_ulonglong)]
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--model",choices=MODELS,default="3b");args=ap.parse_args()
 name,size,sha,minimum=MODELS[args.model];model=P/"models"/name
 if not model.exists() or model.stat().st_size!=size:raise RuntimeError("Complete model file not available")
 h=hashlib.sha256()
 with model.open("rb") as f:
  for b in iter(lambda:f.read(2**20),b""):h.update(b)
 if h.hexdigest()!=sha:raise RuntimeError("Model checksum failed")
 mem=Memory();mem.length=ctypes.sizeof(mem);ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
 if mem.available/2**20<minimum:raise RuntimeError("Not enough available RAM; do not close user apps automatically")
 with socket.socket() as s:
  s.settimeout(.5)
  if s.connect_ex(("127.0.0.1",8768))==0:raise RuntimeError("Port 8768 occupied; inspect active service before changing model")
 cfg_path=P/".local_config.json";cfg=json.loads(cfg_path.read_text(encoding="utf-8"))
 cfg.setdefault("llm_api_key",secrets.token_hex(24));cfg_path.write_text(json.dumps(cfg,indent=2),encoding="utf-8")
 exe=P/"runtime/llama-b12567/llama-server.exe"
 command=[str(exe),"-m",str(model),"--host","127.0.0.1","--port","8768","-c","4096","-np","1","-t","6","--alias","qwen-local","--api-key",cfg["llm_api_key"]]
 out=(P/f"runs/llama-{args.model}-stdout.log").open("ab");err=(P/f"runs/llama-{args.model}-stderr.log").open("ab")
 process=subprocess.Popen(command,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
 metadata={"pid":process.pid,"model":name,"sha256":sha,"port":8768,"ctx_size":4096,"started_utc":datetime.now(timezone.utc).isoformat(),"api_key_location":".local_config.json"}
 (P/"runs/active_model.json").write_text(json.dumps(metadata,indent=2),encoding="utf-8")
 for _ in range(45):
  if process.poll() is not None:raise RuntimeError("Model server exited; inspect model log")
  try:
   req=urllib.request.Request("http://127.0.0.1:8768/health",headers={"Authorization":"Bearer "+cfg["llm_api_key"]})
   with urllib.request.urlopen(req,timeout=1) as r:
    if r.status==200:print("MODEL READY",name,"RAM check passed",flush=True);return
  except Exception:time.sleep(1)
 raise RuntimeError("Model startup timeout; inspect process before restarting")
if __name__=="__main__":main()

