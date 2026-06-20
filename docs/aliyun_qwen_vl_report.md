# 阿里云百炼 Qwen-VL Smoke Eval

## 配置

```text
Provider: 阿里云百炼 / DashScope
Base URL: https://dashscope.aliyuncs.com/compatible-mode/v1
Model: qwen-vl-plus
Project env: D:\agent\content-safety-agent\.venv
```

密钥保存在本地 `.env`，不提交到仓库。

## 样本

评测文件：

```text
data/samples/aliyun_balanced_eval_8.jsonl
```

覆盖 8 类风险：

```text
normal
ad_traffic
scam_inducement
false_promotion
minor_risk
privacy_leak
verbal_attack
vulgar_borderline
```

## 结果

```text
total: 8
decision_accuracy: 1.0000
high_risk_recall: 1.0000
block_precision: 1.0000
fallback_rate: 0.0000
average_latency_ms: 4256.44
```

输出文件：

```text
data/outputs/aliyun_balanced_8/agent_eval.json
data/outputs/aliyun_balanced_8/agent_predictions_eval.csv
```

## 观察

- `qwen-vl-plus` 可以通过 OpenAI-compatible 接口完成图片输入和文本风险分类。
- 8 条样本均未触发 fallback，说明当前多模态 Agent 链路已经可用。
- `case_291` 决策正确，预测为 `vulgar_borderline -> block`，但漏掉了金标里的辅助标签 `ad_traffic`。后续可以通过 prompt 增强多标签召回。
