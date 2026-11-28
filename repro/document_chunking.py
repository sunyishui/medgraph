"""Paper-based supplementary chunk control; no invented semantic decisions.
Callbacks must perform real proposition transfer, summary/title generation and
semantic validation in a live run. Unit-test callbacks are format fixtures only.
The five-paragraph trailing window is an explicit interpretation of buffer=5.
"""
import re,uuid
from dataclasses import dataclass,asdict
@dataclass
class SourceParagraph:
    index:int
    start:int
    end:int
    text:str
def paragraphs(text):
    return [SourceParagraph(i,m.start(),m.end(),m.group(0))
      for i,m in enumerate(re.finditer(r"\S[\s\S]*?(?=\n\s*\n|\Z)",text)) if m.group(0).strip()]
class PaperChunker:
    def __init__(self,propositionize,summarize,belongs,token_count,*,buffer_size=5,max_chunk_tokens=512,max_window_tokens=3000):
        if buffer_size<1 or max_chunk_tokens<1 or max_window_tokens<1:raise ValueError("Positive budgets required")
        self.propositionize=propositionize;self.summarize=summarize;self.belongs=belongs;self.token_count=token_count
        self.buffer_size=buffer_size;self.max_chunk_tokens=max_chunk_tokens;self.max_window_tokens=max_window_tokens
    def run(self,document_id,text):
        if not document_id:raise ValueError("Document source identifier required")
        ps=paragraphs(text);chunks=[];current=[];sources=[];metadata=None;events=[]
        def finish():
            nonlocal current,sources,metadata
            if not current:return
            joined="\n".join(current)
            if self.token_count(joined)>self.max_chunk_tokens:raise ValueError("Chunk token bound violated")
            cid=str(uuid.uuid5(uuid.NAMESPACE_URL,document_id+"#chunk="+str(len(chunks))))
            chunks.append({"id":cid,"document_id":document_id,"propositions":list(current),"text":joined,
               "source_paragraphs":[asdict(x) for x in sources],"metadata":metadata,"tokens":self.token_count(joined)})
            current=[];sources=[];metadata=None
        for i,p in enumerate(ps):
            window=ps[max(0,i-self.buffer_size+1):i+1]
            if self.token_count("\n".join(x.text for x in window))>self.max_window_tokens:
                raise ValueError("Five-paragraph validation window exceeds configured context budget; no silent truncation")
            props=self.propositionize(p.text)
            if not isinstance(props,list) or not props or any(not isinstance(x,str) or not x.strip() for x in props):
                raise ValueError("Proposition transfer returned empty/malformed output for nonempty source paragraph")
            if current:
                same_topic=self.belongs(props,metadata,[x.text for x in window])
                if type(same_topic) is not bool:raise ValueError("Semantic validator must return a boolean")
                events.append({"paragraph":p.index,"window":[x.index for x in window],"same_topic":same_topic})
                if not same_topic:finish()
            for prop in props:
                if self.token_count(prop)>self.max_chunk_tokens:
                    raise ValueError("One proposition exceeds token budget; reprocess explicitly rather than cut its evidence")
                candidate="\n".join(current+[prop])
                if current and self.token_count(candidate)>self.max_chunk_tokens:finish()
                current.append(prop)
                if p not in sources:sources.append(p)
                metadata=self.summarize(list(current))
                if not isinstance(metadata,dict) or not metadata.get("title") or not metadata.get("summary"):
                    raise ValueError("Summary callback must return nonempty title and summary")
        finish()
        return {"document_id":document_id,"chunks":chunks,"semantic_events":events,
          "interpretations":{"paragraph_window":"up to five trailing source paragraphs","topic_transition":"finalize current chunk, following Appendix A","hard_budget":"never silently truncate a proposition"},
          "semantic_quality":"not established by control-flow execution"}
