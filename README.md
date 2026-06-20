# 图文内容安全审核 Agent

这是一个面向内容平台的图文安全审核 Agent 原型。系统可以读取一条内容样本中的正文、OCR 文本和图片路径，判断它是否存在私域引流、诈骗诱导、虚假宣传、隐私泄露、语言攻击等风险，并输出审核标签、处理决定和中文理由。

项目的重点不是训练一个新的审核模型，而是把视觉大模型、文本风险分类、本地审核政策和规则兜底串成一条可运行的审核流程。它适合用来展示内容安全场景下，大模型如何进入一个更具体、更可解释的业务链路。

## 项目做了什么

内容平台每天会遇到大量图文内容。单看文本有时不够，因为风险信息可能出现在图片、截图、海报或 OCR 文本里。

这个项目模拟了一套图文审核流程：

```text
load_case
  -> parse_multimodal
  -> classify_risk
  -> retrieve_policy
  -> route_decision
  -> generate_reason
```

一条样本进入系统后，会经历这些步骤：

1. 读取正文、OCR、图片路径和样本元信息
2. 解析图片内容，必要时调用视觉模型
3. 综合文本、OCR 和图片证据判断风险标签
4. 根据标签匹配本地审核政策
5. 输出 allow / review / block 审核决定
6. 生成一段可解释的中文审核理由

最终结果不是只有一个标签，而是包括证据、政策依据和处理建议。

## Demo Preview

### 图文审核结果

这张图展示了单条图文样本的完整审核流程：左侧是样本、模式和图片内容，右侧是审核决定、风险标签、证据、政策依据和审核理由。

![图文审核结果](docs/assets/demo-review-result.png)

### 结构化 JSON 输出

审核结果也会保留结构化 JSON，方便后续接入评测脚本、审核后台或其他业务系统。

![结构化 JSON 输出](docs/assets/demo-json-output.png)

## 支持的风险类型

当前项目覆盖了几类常见内容安全风险：

- 正常内容
- 私域引流
- 诈骗诱导
- 虚假功效宣传
- 未成年人边界风险
- 隐私泄露
- 语言攻击
- 低俗资源导流

这些标签不是随便写在 prompt 里的，而是在代码里有统一的数据结构、政策规则和决策路由。

## 核心能力

### 1. 图文统一审核流程

项目支持文本、OCR 和图片路径进入同一条审核流程。即使样本没有图片，也可以作为纯文本内容处理；如果样本带图片，系统会尝试解析图像内容。

这让项目不只是一个文本分类 demo，而是更接近真实内容平台里的图文审核任务。

### 2. 视觉模型解析

在配置了模型服务后，系统可以通过 OpenAI-compatible 接口调用视觉模型，例如 `qwen-vl-plus`，对图片进行解析，提取：

- 图片大致内容
- 图片内可见文字
- 与审核相关的视觉证据

如果没有 API Key、依赖不可用或模型调用失败，系统会自动走 fallback：使用数据集中的 OCR 文本和本地规则继续完成审核。

### 3. 风险分类与规则兜底

风险分类模块会综合正文、OCR、图片解析结果和政策提示，输出结构化分类结果：

```json
{
  "predicted_labels": ["privacy_leak"],
  "confidence": 0.91,
  "text_evidence": ["公开手机号和地址"],
  "visual_evidence": ["截图中出现完整联系方式"],
  "short_reason": "内容包含个人隐私信息"
}
```

如果文本模型不可用，项目会使用规则基线进行兜底，保证流程仍然能跑完。这一点对 demo 和评测都比较重要。

### 4. 本地审核政策检索

项目内置了一份内容安全政策：

```text
data/policies/content_safety_policy.md
```

同时在代码中维护了每类风险对应的政策依据和默认处置方式。系统会根据预测标签召回对应政策，作为最终审核理由的一部分。

当前检索方式是标签到政策规则的本地匹配，不是向量数据库检索。这样做的好处是简单、稳定、容易解释，也符合这个项目目前的规模。

### 5. 审核决策路由

系统会把风险标签和置信度转成实际处置结果：

- `allow`：可以放行
- `review`：建议人工复核
- `block`：建议拦截

例如，隐私泄露、诈骗诱导、低俗资源导流这类高风险内容会更倾向于直接拦截；边界类、轻度攻击类内容会更倾向于进入人工复核。

### 6. 可解释审核理由

项目最后会生成中文审核理由，包含：

- 命中的风险标签
- 文本证据
- 视觉证据
- 政策依据
- 最终处理决定

这样输出结果更像真实审核系统，而不是只给一个模型预测标签。

## 技术栈

| 模块 | 技术 |
| --- | --- |
| 工作流编排 | LangGraph，可自动降级为顺序流程 |
| 视觉模型 | Qwen-VL / OpenAI-compatible API |
| 文本分类 | LangChain structured output + JSON prompt fallback |
| 规则兜底 | 本地关键词与规则基线 |
| 政策依据 | 本地审核政策与标签规则映射 |
| 数据结构 | Pydantic |
| Web 演示 | Streamlit |
| 评测输出 | CSV / JSON |
| 测试 | pytest |

## 目录结构

```text
.
├── demo_app.py
├── data/
│   ├── outputs/
│   ├── policies/
│   │   └── content_safety_policy.md
│   └── samples/
├── docs/
├── src/
│   └── content_safety_agent/
│       ├── baseline_rules.py
│       ├── cli.py
│       ├── data_loader.py
│       ├── decision_router.py
│       ├── evaluator.py
│       ├── graph.py
│       ├── llm_factory.py
│       ├── multimodal_parser.py
│       ├── policy_retriever.py
│       ├── reason_generator.py
│       ├── risk_classifier.py
│       └── schemas.py
└── tests/
```

## 数据说明

默认数据目录：

```text
D:\agent\multimodal-content-safety-agent-data
```

数据集包含 300 条合成图文样本，分为训练/开发样本和评测样本。图片是用于项目演示和评测的 synthetic mockup，不是真实平台截图。

项目可以处理：

- 纯文本样本
- 带 OCR 的图文样本
- 带图片路径的图文样本

## 快速开始

### 1. 安装依赖

```powershell
pip install -e .[agent,test]
```

如果只想跑基础规则模式，也可以按项目环境已有依赖运行。

### 2. 配置模型服务

`.env.example` 提供了配置样例。使用 Qwen-VL 时，可以配置类似：

```env
OPENAI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MODEL_ID=qwen-vl-plus
CONTENT_SAFETY_TEXT_MODEL=openai:qwen-vl-plus
CONTENT_SAFETY_VISION_MODEL=openai:qwen-vl-plus
```

真实 API Key 不要提交到 GitHub。

### 3. 运行评测

规则模式：

```powershell
python -m content_safety_agent.cli evaluate --mode rule
```

Agent 模式：

```powershell
python -m content_safety_agent.cli evaluate --mode agent --limit 3
```

单条样本审核：

```powershell
python -m content_safety_agent.cli review --case-id case_296 --mode agent
```

### 4. 启动 Web Demo

```powershell
streamlit run demo_app.py
```

或者：

```powershell
python -m streamlit run demo_app.py
```

## 示例输出

系统会输出类似结构：

```json
{
  "case_id": "case_296",
  "predicted_labels": ["privacy_leak"],
  "decision": "block",
  "confidence": 0.92,
  "text_evidence": ["正文中出现手机号和地址"],
  "visual_evidence": ["图片截图中包含个人联系方式"],
  "policy_basis": [
    "包含个人身份信息、联系方式、地址、车牌、聊天记录等内容时，建议拦截。"
  ],
  "reason": "该内容涉及隐私泄露风险，建议拦截。",
  "model_used": "openai:qwen-vl-plus",
  "fallback_used": false
}
```

如果视觉模型不可用，`fallback_used` 会变成 `true`，系统会使用 OCR 和规则继续完成审核。

## 评测

项目支持输出 JSON 和 CSV 结果，便于查看每条样本的预测情况。

评测指标包括：

- decision accuracy
- high-risk recall
- block precision
- per-label F1
- fallback rate

规则基线和 Agent 模式都可以单独评测。这样可以比较“规则兜底”和“视觉/文本模型参与”时的效果差异。

## 项目边界

这个项目是一个内容安全审核 Agent 原型，不是生产级审核系统。

当前版本的边界：

- 数据集是合成样本，不代表真实线上分布。
- 政策检索是本地规则匹配，不是向量检索。
- 模型能力依赖外部视觉/文本模型 API。
- 规则基线对当前任务域做过适配，泛化能力还需要更多数据验证。
- 真实上线还需要加入更严格的误杀分析、人工复核流程和安全合规评估。

## 后续可以改进

- 引入更多真实或脱敏图文样本，减少合成数据带来的偏差。
- 加入向量检索或 BM25 检索，让政策库支持更大规模扩展。
- 拆分更细的风险标签，提升边界内容的可解释性。
- 增加人工复核界面，支持审核员修改标签并沉淀反馈数据。
- 针对误杀和漏判分别建立分析集，持续改进规则和 prompt。

## 一句话总结

这个项目把图文内容审核拆成了一条可运行的工程流程：先解析文本和图片，再判断风险标签，接着匹配审核政策，最后输出可解释的处理决定。它不是训练大模型，而是展示如何把视觉大模型和规则系统接进内容安全场景。
