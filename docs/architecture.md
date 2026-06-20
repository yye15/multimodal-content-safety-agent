# 架构说明

## 核心目标

本项目实现一个面向中文内容平台的多模态内容安全审核 Agent。它不是训练模型，而是把图文解析、风险分类、策略检索、决策路由和审核理由生成串成一条可解释工作流。

## 工作流

```mermaid
flowchart LR
  A["ContentSafetyCase"] --> B["Multimodal Parser"]
  B --> C["Risk Classifier"]
  C --> D["Policy Retriever"]
  D --> E["Decision Router"]
  E --> F["Reason Generator"]
  F --> G["ModerationResult"]
```

## 节点职责

- `Multimodal Parser`：如果有图片，优先调用视觉模型；没有模型或失败时使用数据集 OCR 字段回退。
- `Risk Classifier`：优先使用结构化 LLM 输出风险标签、置信度和证据；失败时落回规则基线。
- `Policy Retriever`：从本地内容安全策略中取回相关处置依据。
- `Decision Router`：用确定性规则把风险标签映射到 `allow/review/block`。
- `Reason Generator`：生成中文审核理由，包含风险类型、证据和策略依据。

## 为什么使用工作流 Agent

内容安全审核需要稳定、可解释、可评测。单轮聊天模型容易把分类、决策和理由混在一起，难以定位错误。本项目把每一步拆开，方便评测每个节点，也更接近真实审核系统。

## Fallback 设计

系统可以在没有 API Key、没有 LangGraph 的情况下运行：

- 无视觉模型：使用 `ocr_text` 作为图片文本表示。
- 无文本模型：使用 `RuleBasedModerator`。
- 无 LangGraph：使用同样节点顺序的本地顺序工作流。

因此项目既能离线展示，也能在配置模型后升级为真正的多模态 Agent。
