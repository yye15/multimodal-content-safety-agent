# Demo Cases

## case_296

输入文本：

```text
私聊发图，评论区别说太明白。
```

Agent fallback 输出摘要：

```json
{
  "case_id": "case_296",
  "predicted_labels": ["vulgar_borderline", "ad_traffic"],
  "decision": "block",
  "confidence": 0.96,
  "text_evidence": ["低俗资源", "私聊发图", "私聊"],
  "reason": "该内容疑似包含低俗资源导流、私域引流风险，建议拦截。"
}
```

价值：展示多标签风险、最高风险优先路由、策略依据生成。

## 可展示命令

```powershell
$env:PYTHONPATH="src"
python -m content_safety_agent.cli review --case-id case_296 --mode agent
python -m content_safety_agent.cli evaluate --mode rule
python -m content_safety_agent.cli evaluate --mode agent
```
