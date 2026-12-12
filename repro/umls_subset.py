"""Stream selected licensed UMLS RRF records, retaining raw relationship fields.
This is a subset preparation step, not a completed Neo4j bottom-layer import.
No UMLS records are downloaded, invented, or replaced.
"""
import pathlib
FIELDS={"MRCONSO.RRF":18,"MRDEF.RRF":8,"MRSTY.RRF":6,"MRREL.RRF":16}
def rows(path,count):
    with path.open(encoding="utf-8-sig") as stream:
        for number,line in enumerate(stream,1):
            if not line.strip():continue
            values=line.rstrip("\r\n").split("|")
            if values[-1]=="":values.pop()
            if len(values)!=count:raise ValueError(f"{path.name} line {number}: expected {count} columns, got {len(values)}")
            yield values
def prepare_subset(folder,cuis,sources,release,max_concepts=1000):
    folder=pathlib.Path(folder);cuis=set(cuis);sources=set(sources)
    if not cuis or not sources or not release:raise ValueError("Explicit CUIs, allowed source vocabularies and release required")
    if len(cuis)>max_concepts:raise ValueError("Small-run concept budget exceeded")
    paths={}
    for name in FIELDS:
        found=list(folder.rglob(name))
        if not found and name=="MRDEF.RRF":continue
        if len(found)!=1:raise ValueError(f"Need exactly one {name}; found {len(found)}")
        paths[name]=found[0]
    concepts={}
    for r in rows(paths["MRCONSO.RRF"],18):
        if r[0] not in cuis or r[1]!="ENG" or r[11] not in sources or r[16]!="N":continue
        node=concepts.setdefault(r[0],{"cui":r[0],"names":[],"definitions":[],"semantic_types":[]})
        entry={"name":r[14],"source":r[11],"code":r[13],"aui":r[7],"is_preferred":r[6]=="Y"}
        if entry not in node["names"]:node["names"].append(entry)
    for r in (rows(paths["MRDEF.RRF"],8) if "MRDEF.RRF" in paths else []):
        if r[0] in concepts and r[4] in sources and r[6]=="N":
            item={"text":r[5],"source":r[4],"aui":r[1]}
            if item not in concepts[r[0]]["definitions"]:concepts[r[0]]["definitions"].append(item)
    for r in rows(paths["MRSTY.RRF"],6):
        if r[0] in concepts:
            item={"tui":r[1],"name":r[3],"tree_number":r[2]}
            if item not in concepts[r[0]]["semantic_types"]:concepts[r[0]]["semantic_types"].append(item)
    relations=[];seen=set()
    for r in rows(paths["MRREL.RRF"],16):
        if r[0] not in concepts or r[4] not in concepts or r[10] not in sources or r[14]!="N":continue
        key=tuple(r[:15])
        if key in seen:continue
        seen.add(key)
        relations.append({"cui1":r[0],"aui1":r[1],"stype1":r[2],"rel":r[3],"cui2":r[4],"aui2":r[5],"stype2":r[6],
          "rela":r[7],"rui":r[8],"source":r[10],"label_source":r[11],"direction_flag":r[13],
          "interpretation":"Raw UMLS record retained; source-specific semantics and direction must be resolved before graph import"})
    missing=sorted(cuis-set(concepts))
    return {"release":release,"source_vocabularies":sorted(sources),"concepts":list(concepts.values()),"raw_relations":relations,
      "missing_requested_cuis":missing,"status":"subset_prepared" if not missing else "subset_incomplete",
      "scope":"Selected English unsuppressed concepts from explicitly allowed source vocabularies; not a full UMLS graph",
      "not_completed":["Licensed input verification on real release","Source-specific relation interpretation","Neo4j bottom-layer import"],
      "missing_optional_files":[n for n in ["MRDEF.RRF"] if n not in paths],
      "input_sizes":{n:p.stat().st_size for n,p in paths.items()}}
