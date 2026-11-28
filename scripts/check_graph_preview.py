import json,pathlib,re,subprocess
P=pathlib.Path(__file__).resolve().parents[1];O=P/"runs/multidoc_mesh"
html=(O/"三层知识图谱.html").read_text(encoding="utf-8")
js=re.search(r"<script>([\s\S]*?)</script>",html).group(1)
(O/"graph_ui_check.js").write_text(js,encoding="utf-8")
subprocess.run([r"D:\node.js\node.exe","--check",str(O/"graph_ui_check.js")],check=True)
cfg=json.loads((P/".local_config.json").read_text(encoding="utf-8"))
assert cfg["llm_api_key"] not in html
profile=P/"cache/edge_graph_preview";profile.mkdir(parents=True,exist_ok=True)
args=[r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe","--headless=new","--disable-gpu",
 "--no-first-run","--no-default-browser-check","--user-data-dir="+str(profile),
 "--window-size=1600,1500","--virtual-time-budget=2500","--screenshot="+str(O/"三层知识图谱_预览.png"),
 (O/"三层知识图谱.html").as_uri()]
subprocess.run(args,timeout=45,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
print("JS syntax verified; no model key in HTML; screenshot exists:",(O/"三层知识图谱_预览.png").exists())
