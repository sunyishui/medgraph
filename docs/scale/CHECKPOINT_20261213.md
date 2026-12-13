# 高血压规模实验断点（2026-12-13）

本地项目 MedGraphRAG复现，官方 upstream d8040c7。远端基线 scale-audit-20261212，已核实历史提交 baa18d5。远端分支与本地安装分开验证。

## 已验证

- 旧审计目录 external_kg_inputs/primekg_audit_20261212_140544 中的 audit.json 记录 8,100,498 行，129,312 节点，8,100,128 条去重有向边。保留反向记录。无需重建 primekg.sqlite。
- htn_1hop_v1.json 已在前次只读查询后回读验证。中心为 MONDO_grouped 1200_1134_15512_5080_100078。星形子图 454 个节点，908 条有向边。454 条出边含 308 contraindication、103 indication、2 off-label use、25 disease_disease、16 disease_protein。节点名独立词检索未发现 DASH、diet、exercise、fasting、sodium restriction。仅为命名检查，不能推断完整知识覆盖率。
- 本地 unittest 默认输出编码引起 3 个 UnicodeEncodeError，启用 PYTHONUTF8=1 后 75 项通过（0.205 s），日志 runs/scale_1213/tests_utf8.log。此结果不覆盖新脚本或远端全套测试。
- 本地 top_documents.json 和 middle_documents.json 各两份文献节选。未取得新增 PubTator 标注。NCBI 域名解析失败。当前进程未检测到 UMLS_API_KEY。

## 恢复顺序

Windows 环境断开前已启动 scale_htn.py，未取得退出状态。先检查 runs/scale_1213 下 build.log、scale.json、nodes.jsonl、edges.jsonl 和仍在运行的进程。勿覆盖正在写入的目录。脚本以只读方式打开旧库，按稳定哈希选取二跳节点，保留全部一跳邻居。边文件每行依次为从零开始的源和目标节点序号、关系、CSV 行号。每档取前 N 个节点并保留两端序号均小于 N 的边。454 节点诱导图还含邻居间边，勿与星形边数混用。核验各档计数、端点、行号及关系方向。

若未完成且进程已退出，将本分支两个脚本放入本地 scripts，在本地项目根目录使用新输出目录：

```powershell
$env:PYTHONUTF8='1'
$env:HF_HUB_OFFLINE='1'
$out='runs/scale_'+(Get-Date -Format yyyyMMdd_HHmmss)
New-Item -Type Directory -Path $out | Out-Null
python scripts/scale_htn.py ../external_kg_inputs/primekg_audit_20261212_140544/primekg.sqlite $out *> "$out/build.log"
if ($LASTEXITCODE -ne 0) { throw 'Check build.log' }
.\.venv\Scripts\python.exe scripts/scale_probe.py $out data/multidoc_mesh *> "$out/probe.log"
if ($LASTEXITCODE -ne 0) { throw 'Check probe.log' }
```

两个脚本均待完整实跑。BGE 实验固定四篇原文，增加实体名称与类型作为干扰项，记录四个已知来源的排名。问题依据原文设计，不能作为独立评测，且实体名称与文本长度不同。此实验只检测向量排序干扰，不包含图遍历、U-Retrieval 或医学问答。后续再验证 PubTator、UMLS、患者记录和真实检索。不要公开上传受限数据。
