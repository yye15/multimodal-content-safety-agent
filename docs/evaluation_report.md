# 评测报告

评测集：

```text
processed/content_safety_multimodal_300_eval.jsonl
```

评测规模：60 条。

## 指标

- `decision_accuracy`：最终 `allow/review/block` 是否正确。
- `high_risk_recall`：非 normal 样本是否被识别为需要处置。
- `block_precision`：预测为 block 的样本中，金标 block 的比例。
- `per_label_precision/recall/f1`：每类风险标签的分类表现。
- `fallback_rate`：是否走了模型 fallback。

## 当前结果

| Mode | Total | Decision Accuracy | High-risk Recall | Block Precision | Fallback Rate | Avg Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| rule | 60 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 0.03 ms |
| agent-qwen-vl-plus | 8 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 4256.44 ms |

## 解释

`rule` 模式完全使用规则基线。

`agent-qwen-vl-plus` 使用阿里云百炼 OpenAI-compatible 接口，模型为 `qwen-vl-plus`。8 条均衡样本均未触发 fallback，说明图片解析和风险分类均通过真实模型链路完成。

保存文件：

```text
data/outputs/aliyun_balanced_8/agent_eval.json
data/outputs/aliyun_balanced_8/agent_predictions_eval.csv
data/samples/aliyun_balanced_eval_8.jsonl
```

主要观察：`case_291` 的最终 `block` 决策正确，但该样本金标为 `vulgar_borderline|ad_traffic`，模型只预测了 `vulgar_borderline`，说明多标签召回仍有优化空间。

## 风险

当前 eval 集是合成改写数据，规则基线已针对这些风险模式调优，因此分数不能直接等价为线上泛化能力。后续应继续加入更多人工脱敏样本和跨主题样本，观察规则基线与 LLM Agent 的差异。
