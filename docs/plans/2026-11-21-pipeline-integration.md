# 后续流程衔接实施计划
目标：暂停模型抽取期间，补齐可独立验证的跨层候选连接和 U-Retrieval 调度；不伪造成功图谱。
保持 upstream/working 原样；新增 repro/cross_layer.py、repro/retrieval_pipeline.py。
1. 跨层连接复用作者同标签、cosine>0.6规则，明确 top→middle→bottom，记录端点、分数和方法来源；不将相似度当支持证明。
2. 检索调度串接现有标签树、实体排序、邻域扩展、初答和同路径回升；抽取未经审核则在调用任何模型前拒绝。
3. tests/test_pipeline.py 使用显式测试样例验证层方向、图ID隔离、来源保留、回升顺序与失败阻断；不将样例结果称为复现。
4. scripts/check_saved_pipeline_input.py 对已有真实失败输出执行阻断检查并保存结果。
5. 运行新增与现有测试，记录结果。真实三层数据、医学语义和论文指标仍待验证。
