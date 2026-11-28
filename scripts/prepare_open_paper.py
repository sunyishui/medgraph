import hashlib,json,pathlib,requests,xml.etree.ElementTree as ET
P=pathlib.Path(__file__).resolve().parents[1];D=P/"data/open_papers";D.mkdir(parents=True,exist_ok=True)
pmcid="PMC6031728";url=f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
r=requests.get(url,timeout=60);r.raise_for_status()
root=ET.fromstring(r.content)
def text(node):return " ".join(" ".join(node.itertext()).split()) if node is not None else ""
ids={x.attrib.get("pub-id-type"):text(x) for x in root.findall(".//article-id")}
license_text=[text(x) for x in root.findall(".//license")]
if not license_text:raise ValueError("No license information found")
title=text(root.find(".//article-title"))
abstract=root.find(".//abstract")
paragraphs=[text(x) for x in abstract.findall(".//p")]
if not paragraphs:paragraphs=[text(abstract)]
doc={"id":pmcid,"layer":"middle","doi":ids.get("doi"),"title":title,"source_url":url,"license_text":license_text,
"scope":"One real open-access paper; abstract only for first pilot, not the full MedC-K corpus",
"text":"\n\n".join(paragraphs),"paragraphs":paragraphs,"raw_sha256":hashlib.sha256(r.content).hexdigest()}
(D/f"{pmcid}.xml").write_bytes(r.content)
(D/f"{pmcid}.json").write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:doc[k] for k in ["id","doi","title","license_text","scope"]},ensure_ascii=False),flush=True)
print("paragraphs",len(paragraphs),"chars",len(doc["text"]),flush=True)

