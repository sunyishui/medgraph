"""Conservative indexed linking, kept separate from paper similarity baseline.
Only adjacent layers; IDs require an explicit namespace. Lexical equality is
candidate evidence, never automatic synonymy or clinical support.
"""
from collections import defaultdict
import re
import unicodedata


def normalized_name(value):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', value).casefold()).strip()


def indexed_candidates(nodes, *, max_candidates=100):
    if max_candidates < 1:
        raise ValueError('Positive candidate budget required')
    ids = set()
    exact, lexical = defaultdict(set), defaultdict(set)
    catalog = {}
    for node in nodes:
        if not node.get('id') or node['id'] in ids:
            raise ValueError('Unique nonempty node IDs required')
        if node.get('layer') not in {'top','middle','bottom'} or not node.get('types') or not node.get('source_id'):
            raise ValueError('Layer, types and provenance required')
        if not isinstance(node['types'], list) or not all(isinstance(t,str) and t for t in node['types']):
            raise ValueError('types must be a nonempty string list')
        ids.add(node['id']); catalog[node['id']] = node
        for identifier in node.get('identifiers', []):
            namespace, code = identifier.get('namespace'), identifier.get('code')
            if not isinstance(namespace,str) or not namespace or not isinstance(code,str) or not code:
                raise ValueError('Explicit string identifier namespace/code required')
            exact[node['layer'], namespace, code].add(node['id'])
        for name in [node.get('name', '')] + node.get('synonyms', []):
            norm = normalized_name(name)
            if norm:
                for entity_type in node['types']:
                    lexical[node['layer'], entity_type, norm].add(node['id'])
    links, overflow = [], []
    for node in nodes:
        lower = {'top':'middle', 'middle':'bottom'}.get(node['layer'])
        if lower is None:
            continue
        matches = defaultdict(set)
        for identifier in node.get('identifiers', []):
            for target in exact.get((lower, identifier['namespace'], identifier['code']), ()):
                matches[target].add('standard_identifier')
        for name in [node.get('name', '')]+node.get('synonyms', []):
            for entity_type in node['types']:
                for target in lexical.get((lower, entity_type, normalized_name(name)), ()):
                    matches[target].add('typed_normalized_name')
        compatible = [(target, reasons) for target, reasons in matches.items()
                      if set(node['types']) & set(catalog[target]['types'])]
        compatible.sort(key=lambda x: ('standard_identifier' not in x[1], x[0]))
        if len(compatible) > max_candidates:
            overflow.append({'source':node['id'], 'candidate_count':len(compatible),
                             'retained':max_candidates})
        for target, reasons in compatible[:max_candidates]:
            links.append(dict(source=node['id'], target=target, type='CONCEPT_CANDIDATE',
                              reasons=sorted(reasons), status='requires_validation',
                              source_id=node['source_id'], reference_source_id=catalog[target]['source_id']))
    return dict(links=links, overflow=overflow, status='candidates_only',
                policy='exact names/explicit identifiers, overlapping mapped types; no embedding fallback',
                method_change='Engineering alternative to paper similarity rule; not original baseline')
