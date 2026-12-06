"""Supplementary whole-method orchestration with injected real external dependencies.
No mock or fallback semantic decisions. Licensed bottom graphs must be supplied.
"""
import copy
from repro.graph_assembly import assemble_three_layers,scoped_id
from repro.cross_layer import reference_candidates
from repro.reference_relations import generate_relationships
from repro.tag_tree import TagTree
from repro.retrieval_pipeline import retrieve_and_answer

def run_method(*,top_documents,middle_documents,bottom_graphs,chunker,extract,embed,
               call_model,token_count,tag,summarize_tags,query_tags,answer,refine,
               question,emit,allow_unreviewed=False,embedding_model,
               threshold=.6,neighbour_mode,neighbour_limit,directed=False,
               relation_input_budget=3000,extraction_input="propositions",
               route_count=1,tag_min_similarity=None,refine_answer=True,
               stop_after=None):
    if stop_after not in {None,"extraction","relations","assembly","tag_tree","answer"}:
        raise ValueError("Unknown stage checkpoint")
    def paused(stage,**payload):
        emit("stage_checkpoint",{"stage":stage,"status":"paused","next_stage_requires_user":True})
        return {"status":"paused","stage":stage,"semantic_accuracy_verified":False,**payload}
    if extraction_input not in {"propositions","source_paragraphs"}:raise ValueError("Unknown extraction input policy")
    if not top_documents or not middle_documents or not bottom_graphs:
        raise ValueError("User documents, reference documents and licensed bottom graphs all required")
    ids=[d["id"] for d in top_documents+middle_documents]
    if len(ids)!=len(set(ids)):raise ValueError("Document IDs must be distinct across corpora")
    graphs=[];chunks={};issues=[]
    for layer,docs in [("middle",middle_documents),("top",top_documents)]:
        for doc in docs:
            chunk_result=chunker.run(doc["id"],doc["text"])
            emit("chunks",{"document_id":doc["id"],"layer":layer,"result":chunk_result})
            if not chunk_result["chunks"]:raise ValueError("No chunks generated")
            for chunk in chunk_result["chunks"]:
                source_text="\n\n".join(p["text"] for p in chunk.get("source_paragraphs",[]))
                if extraction_input=="source_paragraphs" and not source_text.strip():
                    raise ValueError("Original source paragraphs required; never silently fall back to generated propositions")
                extraction_text=source_text if extraction_input=="source_paragraphs" else chunk["text"]
                extraction=extract(extraction_text)
                emit("extraction",{"chunk_id":chunk["id"],"layer":layer,"input_policy":extraction_input,"input_text":extraction_text,"output":extraction})
                if extraction.get("review_status")!="approved" and not allow_unreviewed:
                    raise ValueError("Unreviewed extraction requires explicit debug opt-in")
                merged={}
                for e in extraction["entities"]:
                    name=e["entity_name"]
                    if name in merged:
                        issues.append({"chunk":chunk["id"],"duplicate":name,"record":e})
                        merged[name]["context"]+="; "+e["description"]
                    else:
                        merged[name]={"id":name,"name":name,"type":e["entity_type"].upper(),
                            "types":[e["entity_type"].upper()],"context":e["description"],
                            "source_id":doc["id"],"chunk_id":chunk["id"],
                            "source_text":source_text,"source_paragraphs":copy.deepcopy(chunk.get("source_paragraphs",[]))}
                if not merged:raise ValueError("Extraction returned no usable entities")
                for n in merged.values():
                    n["embedding"]=embed(f'name: {n["name"]}; type: {n["type"]}; context: {n["context"]}')
                edges=[]
                # Top relationships MUST be regenerated after reference matching.
                if layer=="middle":
                    for r in extraction.get("relationships",[]):
                        if r["src"] not in merged or r["tgt"] not in merged:
                            issues.append({"chunk":chunk["id"],"dangling_relationship":r});continue
                        edges.append({"source":r["src"],"target":r["tgt"],"description":r["description"],
                            "source_id":doc["id"],"chunk_id":chunk["id"]})
                gid=layer+":"+chunk["id"]
                graphs.append({"graph_id":gid,"layer":layer,"embedding_model":embedding_model,
                    "review_status":extraction.get("review_status","unreviewed"),
                    "nodes":list(merged.values()),"edges":edges})
                chunks[gid]={**chunk,"text":extraction_text,"proposition_text":chunk["text"]} if extraction_input=="source_paragraphs" else chunk
    for g in bottom_graphs:
        if g.get("layer")!="bottom":raise ValueError("Bottom input has incorrect layer")
        graphs.append(copy.deepcopy(g))
    if stop_after=="extraction":return paused("extraction",subgraphs=graphs,normalization_issues=issues)
    # Produce the same global identities used later during assembly.
    indexed=[]
    for g in graphs:
        for n in g["nodes"]:
            indexed.append({**n,"id":scoped_id(g["graph_id"],n["id"]),"layer":g["layer"]})
    candidates=reference_candidates(indexed,threshold=threshold)
    emit("reference_candidates",candidates)
    middle={n["id"]:n for n in indexed if n["layer"]=="middle"}
    for g in graphs:
        if g["layer"]!="top":continue
        global_to_local={scoped_id(g["graph_id"],n["id"]):n["id"] for n in g["nodes"]}
        links=[l for l in candidates["links"] if l["source"] in global_to_local and l["target"] in middle]
        reference_ids={l["target"] for l in links}
        user=[{k:v for k,v in n.items() if k!="embedding"} for n in indexed if n["id"] in global_to_local]
        refs=[{k:v for k,v in middle[i].items() if k!="embedding"} for i in sorted(reference_ids)]
        result=generate_relationships(chunks[g["graph_id"]],user,refs,links,
              call_model=call_model,token_count=token_count,max_input_tokens=relation_input_budget,allow_unverified_references=allow_unreviewed)
        emit("reference_conditioned_relations",{"graph_id":g["graph_id"],"result":result})
        if result["status"]=="failed_output_validation":raise ValueError("Reference-conditioned relation output malformed")
        if not allow_unreviewed:raise ValueError("Generated relationships require semantic review before strict mode")
        for r in result["relationships"]:
            g["edges"].append({**r,"source":global_to_local[r["source"]],"target":global_to_local[r["target"]]})
        g["review_status"]="unreviewed"
    if stop_after=="relations":return paused("relations",subgraphs=graphs,normalization_issues=issues)
    assembled=assemble_three_layers(graphs,threshold=threshold,allow_unreviewed=allow_unreviewed)
    emit("assembled_graphs",assembled)
    if stop_after=="assembly":return paused("assembly",assembled_graphs=assembled,normalization_issues=issues)
    # Tags are summaries of USER graph entities, not the entire repository catalog.
    tags={g["graph_id"]:tag(g) for g in graphs if g["layer"]=="top"}
    tree=TagTree(embed,summarize_tags,min_similarity=tag_min_similarity).build(tags)
    emit("tag_tree",tree.export())
    if stop_after=="tag_tree":return paused("tag_tree",assembled_graphs=assembled,tag_tree=tree.export(),normalization_issues=issues)
    result=retrieve_and_answer(question,tree=tree,graphs=assembled["graphs"],query_tags=query_tags,
          embed=embed,answer=answer,refine=refine,neighbour_mode=neighbour_mode,
          neighbour_limit=neighbour_limit,directed=directed,allow_unreviewed=allow_unreviewed,
          route_count=route_count,refine_answer=refine_answer)
    emit("answer",result)
    return {"status":"completed_unreviewed_method_run" if allow_unreviewed else "completed",
       "result":result,"normalization_issues":issues,"graph_counts":assembled["counts"],
       "semantic_accuracy_verified":False,"scope":"Supplementary reconstructed chain; not original-model performance"}
