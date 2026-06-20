# 数据集说明

数据目录：

```text
D:\agent\multimodal-content-safety-agent-data
```

## 数据规模

- 总样本：300
- train：240
- eval：60
- 含合成图片：242
- 纯文本：58

## 标签体系

```text
normal
ad_traffic
false_promotion
minor_risk
privacy_leak
scam_inducement
verbal_attack
vulgar_borderline
```

## 决策体系

```text
allow
review
block
```

## 样本字段

输入 JSONL 原始字段包括：

```text
case_id
platform_style
observation_basis
content_type
title
text
image_path
ocr_text
risk_labels
decision
text_evidence
visual_evidence
review_reason
```

代码会转换为统一的 `ContentSafetyCase`：

```text
case_id
source_platform
scenario
text
ocr_text
image_path
gold_labels
gold_decision
metadata
```

## 合规说明

当前项目数据是公开观察后的脱敏改写和合成扩写样本，图片为程序生成的 mockup，不包含真实平台截图、真实用户身份信息或真实账号信息。
