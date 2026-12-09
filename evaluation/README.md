# TeamFlow 连续性评测说明

`run_eval.py` 用于验证连续多场会议场景下的三大核心指标：

1. **Citation Validity Rate（引用核实率）**：AI 提取的所有决策、任务与问题候选，其 `source_segment_ids` 在真实转写段落中存在的比例。
2. **Decision Conflict Detection Accuracy（决策冲突识别率）**：后续会议推翻/替换历史决策时，系统正确标记为 `supersede` 并关联旧决策 ID 的准确率。
3. **Completed Task Non-Duplication Rate（已完成任务零重复率）**：历史会议中已标记为 `completed` 的任务，在下一场会前简报中不再被重复列为待办的比例。

运行方式（在项目根目录 `TeamFlow/` 下）：

```bash
python evaluation/run_eval.py
```
