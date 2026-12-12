"""Read-only environment inventory and optional disk-backed PrimeKG audit."""
import argparse
import importlib.util
import json
from pathlib import Path
import platform
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from repro.primekg import stage_csv


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--primekg', type=Path, required=True)
    ap.add_argument('--umls-dir', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--max-rows', type=int)
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    files = {}
    for name in ('MRCONSO.RRF', 'MRSTY.RRF', 'MRREL.RRF', 'MRDEF.RRF'):
        matches = list(args.umls_dir.rglob(name)) if args.umls_dir.is_dir() else []
        files[name] = dict(required=name != 'MRDEF.RRF', matches=[str(p) for p in matches],
                           sizes=[p.stat().st_size for p in matches])
    root = Path(__file__).resolve().parents[1]
    report = dict(python=sys.version, platform=platform.platform(),
                  repository_commit=subprocess.check_output(['git','rev-parse','HEAD'], cwd=root, text=True).strip(),
                  primekg=dict(path=str(args.primekg), present=args.primekg.is_file()), umls=files,
                  dependencies={n:importlib.util.find_spec(n) is not None for n in
                                ('numpy','neo4j','fastembed','openai','torch','transformers')},
                  model_inference_executed=False, neo4j_connected=False)
    if args.primekg.is_file():
        report['primekg']['audit'] = stage_csv(args.primekg, args.output/'primekg', max_rows=args.max_rows)
    report['status'] = 'inputs_present_not_fully_validated' if (
        args.primekg.is_file() and all(len(v['matches']) == 1 for v in files.values() if v['required'])
    ) else 'blocked_missing_or_ambiguous_inputs'
    (args.output/'environment.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['status']=='inputs_present_not_fully_validated' else 2

if __name__ == '__main__':
    sys.exit(main())
