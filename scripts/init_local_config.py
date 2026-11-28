"""Generate only local config; never commit the generated credentials."""
import json,pathlib,secrets
P=pathlib.Path(__file__).resolve().parents[1]
target=P/".local_config.json"
if target.exists():raise SystemExit("Local config already exists; no changes made.")
for folder in ["models","cache","runtime","runs"]:(P/folder).mkdir(exist_ok=True)
config={"llm_api_key":secrets.token_hex(24),"neo4j_uri":"bolt://127.0.0.1:7689",
 "neo4j_user":"neo4j","neo4j_password":"SET_YOUR_LOCAL_NEO4J_PASSWORD"}
target.write_text(json.dumps(config,indent=2),encoding="utf-8")
print("Local config created. Set your own Neo4j password before database persistence. Do not commit this file.")
