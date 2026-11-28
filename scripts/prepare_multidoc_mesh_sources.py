import json,pathlib,requests,time
P=pathlib.Path(__file__).resolve().parents[1];O=P/"data/multidoc_mesh";O.mkdir(parents=True,exist_ok=True)
S=requests.Session()
def get(url):
 for k in range(3):
  try:
   r=S.get(url,timeout=35);r.raise_for_status();return r
  except Exception:
   if k==2:raise
   time.sleep(1)
for name,url in [
 ("mesh_hypertension.json","https://id.nlm.nih.gov/mesh/D006973.json"),
 ("mesh_lookup.json","https://id.nlm.nih.gov/mesh/lookup/descriptor?label=Blood%20Pressure&match=exact&limit=5"),
 ("papers_search.json","https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=TITLE_ABS%3A%28DASH%20diet%20blood%20pressure%29%20AND%20OPEN_ACCESS%3Ay%20AND%20FIRST_PDATE%3A%5B2010-01-01%20TO%202025-12-31%5D&format=json&resultType=core&pageSize=10")]:
 path=O/name
 if not path.exists():path.write_bytes(get(url).content)
 data=json.loads(path.read_text(encoding="utf-8"))
 print(name,json.dumps(data,ensure_ascii=False)[:6000] if "mesh" in name else [(x.get("pmcid"),x.get("title"),len(x.get("abstractText",""))) for x in data.get("resultList",{}).get("result",[])],flush=True)
