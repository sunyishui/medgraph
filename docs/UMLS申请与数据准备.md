# UMLS 准备步骤

## 当前决定
保留真实 UMLS，不用 MeSH 或人工词典代替。授权和数据未准备好前，不声称完成三层复现。

## 你现在只需要做的事
1. 打开 https://uts.nlm.nih.gov/uts/signup-login 。
2. 按页面提供的身份登录方式注册或登录。若没有可用身份，官方 FAQ 提供 Login.gov 注册路径。
3. 阅读 UMLS Metathesaurus License；同意后如实填写个人、学校及研究用途信息并提交。许可由你本人接受，不共享账号或密码。
4. 研究用途可描述为：Academic research on small-scale reproduction of Medical Graph RAG, including terminology normalization, concept definitions, and graph-based retrieval. No clinical deployment.
5. 等待审核邮件。官方不同页面给出约3至5个工作日，实际以邮件为准；不要把这个时间当作承诺。
6. 收到批准后告诉我“UMLS 已批准”。不要在聊天中发送密码或 API key。

## 批准后再做的事
先决定小规模子集的范围与版本，再下载。官方当前提供预计算 Full 和 Level 0 子集；后者来源只限 Level 0，但仍需要 UMLS 许可，且会缩小来源覆盖。
下载入口：https://www.nlm.nih.gov/research/umls/licensedcontent/umlsknowledgesources.html
不要只下载 MRCONSO：单独概念名称文件不足以构建所需底层。

小规模本地导入需要同一版本的：
- MRCONSO.RRF：CUI、英文名称/同义词、来源词表。
- MRDEF.RRF：定义及定义来源。
- MRSTY.RRF：语义类型。
- MRREL.RRF：原始概念/原子关系及来源信息。
同时保存该版本的 README、MRSAB/MRDOC 等说明，便于解释来源和关系字段。

建议数据目录：D:\ChatGPT\Projects\医疗\MedGraphRAG复现\data\umls
不要求你自己拆包或写导入程序；取得许可后，我会根据实际包结构带你处理。不要公开上传许可数据。

## 核验入口
.venv\Scripts\python.exe scripts\check_umls_inputs.py --data-dir data\umls --output runs\umls_preflight.json
脚本只检查文件是否齐全和首批记录的字段形状，不证明完整文件无错误，也不证明许可已获批准。

## 官方依据
- 申请说明：https://www.nlm.nih.gov/databases/umls.html
- FAQ：https://www.nlm.nih.gov/research/umls/faq_main.html
- 文件说明：https://www.nlm.nih.gov/research/umls/new_users/online_learning/Meta_006.html

