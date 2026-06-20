from __future__ import annotations

import json
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from content_safety_agent.data_loader import get_data_root, raw_to_case, resolve_image_path
from content_safety_agent.graph import ContentSafetyWorkflow


PROJECT_ROOT = Path(__file__).resolve().parent
BALANCED_SAMPLE_PATH = PROJECT_ROOT / "data" / "samples" / "aliyun_balanced_eval_8.jsonl"
DATA_ROOT = get_data_root()


def load_demo_rows() -> list[dict]:
    path = BALANCED_SAMPLE_PATH
    if not path.exists():
        path = DATA_ROOT / "processed" / "content_safety_multimodal_300_eval.jsonl"
    rows: list[dict] = []
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows[:16]


def format_case_label(row: dict) -> str:
    labels = ",".join(row.get("risk_labels", []))
    decision = row.get("decision", "")
    text = str(row.get("text", ""))
    return f"{row.get('case_id')} | {labels} | {decision} | {text[:28]}"


def render_badge(text: str, tone: str) -> None:
    colors = {
        "allow": ("#0f766e", "#ccfbf1"),
        "review": ("#a16207", "#fef3c7"),
        "block": ("#b91c1c", "#fee2e2"),
        "neutral": ("#334155", "#e2e8f0"),
    }
    fg, bg = colors.get(tone, colors["neutral"])
    st.markdown(
        f"<span class='badge' style='color:{fg};background:{bg}'>{text}</span>",
        unsafe_allow_html=True,
    )


def render_result(result) -> None:
    decision = result.decision.value if hasattr(result.decision, "value") else str(result.decision)
    render_badge(decision.upper(), decision)
    st.metric("Confidence", f"{result.confidence:.2f}")
    st.metric("Latency", f"{result.latency_ms:.0f} ms")

    st.subheader("Risk Labels")
    label_values = [label.value if hasattr(label, "value") else str(label) for label in result.predicted_labels]
    st.write(", ".join(label_values))

    st.subheader("Evidence")
    if result.text_evidence:
        st.write("Text:", " | ".join(result.text_evidence))
    if result.visual_evidence:
        st.write("Visual:", " | ".join(result.visual_evidence))

    st.subheader("Policy Basis")
    for item in result.policy_basis:
        st.write(f"- {item}")

    st.subheader("Review Reason")
    st.info(result.reason)

    with st.expander("Raw JSON"):
        st.json(result.model_dump(mode="json"))


def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env")
    st.set_page_config(
        page_title="Content Safety Agent Demo",
        page_icon="🛡️",
        layout="wide",
    )
    st.markdown(
        """
        <style>
        .block-container { padding-top: 1.4rem; max-width: 1320px; }
        .badge {
            display: inline-block;
            padding: 0.22rem 0.55rem;
            border-radius: 6px;
            font-weight: 700;
            letter-spacing: 0;
            margin-bottom: 0.5rem;
        }
        [data-testid="stMetricValue"] { font-size: 1.25rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.title("Multimodal Content Safety Agent")

    rows = load_demo_rows()
    row_by_label = {format_case_label(row): row for row in rows}

    left, right = st.columns([0.95, 1.25], gap="large")

    with left:
        st.subheader("Sample")
        selected_label = st.selectbox("Case", list(row_by_label.keys()), label_visibility="collapsed")
        raw = row_by_label[selected_label]
        case = raw_to_case(raw, data_root=DATA_ROOT)

        mode = st.segmented_control("Mode", ["agent", "rule"], default="agent")
        st.caption("Agent mode calls Aliyun Qwen-VL. Rule mode is local and free.")

        st.markdown("**Text**")
        st.write(case.text)

        st.markdown("**Gold Label / Decision**")
        gold_labels = ", ".join(label.value for label in case.gold_labels)
        st.write(f"{gold_labels} / {case.gold_decision.value if case.gold_decision else ''}")

        image_path = resolve_image_path(case.image_path, data_root=DATA_ROOT)
        if image_path and image_path.exists():
            st.markdown("**Image**")
            st.image(str(image_path), use_container_width=True)
        else:
            st.caption("No image for this sample.")

        run = st.button("Run Review", type="primary", use_container_width=True)

    with right:
        st.subheader("Result")
        if run:
            with st.spinner("Reviewing content..."):
                workflow = ContentSafetyWorkflow(data_root=DATA_ROOT)
                result = workflow.run(case, mode=mode)
            render_result(result)
        else:
            st.caption("Choose a sample and run review to see model output.")

        st.divider()
        st.subheader("Project Snapshot")
        c1, c2, c3 = st.columns(3)
        c1.metric("Dataset", "300")
        c2.metric("Image Samples", "242")
        c3.metric("Smoke Eval", "8/8")


if __name__ == "__main__":
    main()
