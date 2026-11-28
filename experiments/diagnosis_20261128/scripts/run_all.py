"""Reproduce/resume audit in this separate folder. No baseline writes."""
import argparse,pathlib,subprocess,sys
P=pathlib.Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument("--live",action="store_true");args=ap.parse_args()
steps=["offline_trace.py","offline_controls.py"]
if args.live:steps+=["start_existing_model.py","run_extraction_experiments.py","run_retrieval_source_experiments.py","run_extra_extraction_experiments.py","run_source_refinement_experiment.py"]
steps+=["replay_and_audit_new_outputs.py","verify_experiments.py","build_reports.py"]
for step in steps:
 print("RUN",step,flush=True);subprocess.run([sys.executable,"-B",str(P/"scripts"/step)],cwd=P,check=True)
