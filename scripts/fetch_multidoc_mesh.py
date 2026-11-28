import concurrent.futures,hashlib,json,pathlib,requests,re,time,xml.etree.ElementTree as ET
P=pathlib.Path(__file__).resolve().parents[1];O=P/"data/multidoc_mesh";O.mkdir(parents=True,exist_ok=True)
def fetch(url,path):
 if path.exists():return path.read_bytes()
 for attempt in range(2):
  try:
   r=requests.get(url,timeout=28);r.raise_for_status();path.write_bytes(r.content);return r.content
  except Exception:
   if attempt:raise
   time.sleep(1)
def paper(pmc):
 path=O/(pmc+".xml")
 if pmc=="PMC6031728" and not path.exists():
  path.write_bytes((P/"data/open_papers/PMC6031728.xml").read_bytes())
 search=json.loads((O/"papers_search.json").read_text(encoding="utf-8"))
 cached=next((x for x in search["resultList"]["result"] if x.get("pmcid")==pmc),None)
 if cached is not None:
  raw=re.sub("<[^>]+>"," ",cached["abstractText"])
  sentences=re.split(r"(?<=[.!?])\s+(?=[A-Z])",raw);chosen=[]
  for sentence in sentences:
   if chosen and len(" ".join(chosen+[sentence]).split())>125:break
   chosen.append(sentence)
   if len(" ".join(chosen).split())>=70:break
  d={"id":pmc,"title":cached["title"],"doi":cached.get("doi"),"source_url":"https://europepmc.org/article/MED/"+cached["id"],
     "text":" ".join(chosen),"full_abstract":raw,"scope":"First complete abstract sentences, about 125 words maximum",
     "source_metadata":cached,"isOpenAccess":cached.get("isOpenAccess")}
  (O/(pmc+".json")).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
  print("PAPER",pmc,d["title"],flush=True);return d
 url="https://www.ebi.ac.uk/europepmc/webservices/rest/"+pmc+"/fullTextXML"
 root=ET.fromstring(fetch(url,path))
 text=lambda n:" ".join("".join(n.itertext()).split()) if n is not None else ""
 title=text(root.find(".//article-title"))
 abst=root.find(".//article-meta/abstract")
 if abst is None:raise ValueError("No abstract: "+pmc)
 paragraphs=[text(x) for x in abst.iter("p")]
 raw=" ".join(paragraphs);sentences=re.split(r"(?<=[.!?])\s+(?=[A-Z])",raw)
 chosen=[]
 for sentence in sentences:
  if chosen and len((" ".join(chosen+[sentence])).split())>125:break
  chosen.append(sentence)
  if len(" ".join(chosen).split())>=70:break
 excerpt=" ".join(chosen)
 licenses=[text(x) for x in root.findall(".//license")]
 doi=next((text(x) for x in root.findall(".//article-id") if x.get("pub-id-type")=="doi"),"")
 d={"id":pmc,"title":title,"doi":doi,"source_url":url,"text":excerpt,"full_abstract":raw,
   "license":licenses,"scope":"First complete abstract sentences, capped at about 125 words; pilot not full paper",
   "xml_sha256":hashlib.sha256(path.read_bytes()).hexdigest()}
 (O/(pmc+".json")).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
 print("PAPER",pmc,title,"excerpt words",len(excerpt.split()),flush=True);return d
pmcs=["PMC6031728","PMC11181626","PMC11902993","PMC12008643"]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
 papers=list(ex.map(paper,pmcs))
# Independent topical documents and reference documents; no patient cases invented.
(O/"top_documents.json").write_text(json.dumps(papers[:2],ensure_ascii=False,indent=2),encoding="utf-8")
(O/"middle_documents.json").write_text(json.dumps(papers[2:],ensure_ascii=False,indent=2),encoding="utf-8")
terms=["Hypertension","Blood Pressure","Exercise","Diet, Sodium-Restricted","Sodium Chloride, Dietary","Life Style","Body Weight"]
def mesh(label):
 import urllib.parse
 result=json.loads(fetch("https://id.nlm.nih.gov/mesh/lookup/descriptor?"+urllib.parse.urlencode({"label":label,"match":"exact","limit":3}),
   O/("lookup_"+re.sub(r"[^a-z]","_",label.lower())+".json")))
 if not result:return None
 uid=result[0]["resource"].rsplit("/",1)[-1]
 desc=json.loads(fetch("https://id.nlm.nih.gov/mesh/"+uid+".json",O/(uid+".json")))
 cid=desc.get("preferredConcept","").rsplit("/",1)[-1]
 concept=json.loads(fetch("https://id.nlm.nih.gov/mesh/"+cid+".json",O/(cid+".json"))) if cid else {}
 value=lambda x:x.get("@value","") if isinstance(x,dict) else x if isinstance(x,str) else ""
 scope=value(concept.get("scopeNote",{}))
 entry={"id":uid,"name":value(desc["label"]),"scope_note":scope,"uri":desc["@id"],
    "broader":desc.get("broaderDescriptor",[]),"descriptor":desc,"concept":concept}
 print("MESH",uid,entry["name"],"scope",len(scope),flush=True);return entry
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
 terms=[x for x in ex.map(mesh,terms) if x]
# Fetch immediate parent descriptors too so hierarchy edges have actual endpoints.
parents=set()
for t in terms:
 for uri in ([t["broader"]] if isinstance(t["broader"],str) else t["broader"]):
  if uri.rsplit("/",1)[-1] not in {x["id"] for x in terms}:parents.add(uri)
def parent(uri):
 uid=uri.rsplit("/",1)[-1];desc=json.loads(fetch(uri.replace("http:","https:")+".json",O/(uid+".json")))
 cid=desc.get("preferredConcept","").rsplit("/",1)[-1]
 concept=json.loads(fetch("https://id.nlm.nih.gov/mesh/"+cid+".json",O/(cid+".json"))) if cid else {}
 val=lambda x:x.get("@value","") if isinstance(x,dict) else x if isinstance(x,str) else ""
 return {"id":uid,"name":val(desc["label"]),"scope_note":val(concept.get("scopeNote",{})),
    "uri":desc["@id"],"broader":desc.get("broaderDescriptor",[]),"descriptor":desc,"concept":concept}
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:terms+=list(ex.map(parent,sorted(parents)))
(O/"mesh_terms.json").write_text(json.dumps(terms,ensure_ascii=False,indent=2),encoding="utf-8")
print("SOURCES READY",len(papers),len(terms),flush=True)
