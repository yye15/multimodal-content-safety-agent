from __future__ import annotations

import time
from pathlib import Path
from typing import Literal, TypedDict

from .baseline_rules import RuleBasedModerator
from .decision_router import route_decision
from .multimodal_parser import MultimodalParser
from .policy_retriever import PolicyRetriever
from .reason_generator import generate_reason
from .risk_classifier import RiskClassifier
from .schemas import ClassifierOutput, ContentSafetyCase, ModerationResult, MultimodalParseResult, PolicyRule


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_POLICY_PATH = PROJECT_ROOT / "data" / "policies" / "content_safety_policy.md"


class ModerationState(TypedDict, total=False):
    case: ContentSafetyCase
    mode: str
    started_at: float
    parse_result: MultimodalParseResult
    classifier_output: ClassifierOutput
    retrieved_policy: list[PolicyRule]
    final_result: ModerationResult
    errors: list[str]


class ContentSafetyWorkflow:
    def __init__(
        self,
        data_root: str | Path | None = None,
        policy_path: str | Path | None = None,
        use_langgraph: bool = True,
    ) -> None:
        self.data_root = data_root
        self.policy_retriever = PolicyRetriever(policy_path or DEFAULT_POLICY_PATH)
        self.baseline = RuleBasedModerator(self.policy_retriever)
        self.parser = MultimodalParser(data_root=data_root)
        self.classifier = RiskClassifier(fallback=self.baseline)
        self.use_langgraph = use_langgraph
        self._compiled_graph = self._build_langgraph() if use_langgraph else None

    def run(self, case: ContentSafetyCase, mode: Literal["rule", "agent"] = "agent") -> ModerationResult:
        if mode == "rule":
            return self.baseline.review(case)

        state: ModerationState = {
            "case": case,
            "mode": mode,
            "started_at": time.perf_counter(),
            "errors": [],
        }

        if self._compiled_graph is not None:
            result_state = self._compiled_graph.invoke(state)
            return result_state["final_result"]

        return self._run_sequential(state)["final_result"]

    def _run_sequential(self, state: ModerationState) -> ModerationState:
        for node in [
            self._parse_multimodal,
            self._classify_risk,
            self._retrieve_policy,
            self._finalize_result,
        ]:
            state.update(node(state))
        return state

    def _build_langgraph(self):
        try:
            from langgraph.graph import END, START, StateGraph
        except Exception:
            return None

        graph = StateGraph(ModerationState)
        graph.add_node("parse_multimodal", self._parse_multimodal)
        graph.add_node("classify_risk", self._classify_risk)
        graph.add_node("retrieve_policy", self._retrieve_policy)
        graph.add_node("finalize_result", self._finalize_result)
        graph.add_edge(START, "parse_multimodal")
        graph.add_edge("parse_multimodal", "classify_risk")
        graph.add_edge("classify_risk", "retrieve_policy")
        graph.add_edge("retrieve_policy", "finalize_result")
        graph.add_edge("finalize_result", END)
        return graph.compile()

    def _parse_multimodal(self, state: ModerationState) -> dict:
        result = self.parser.parse(state["case"])
        errors = state.get("errors", []) + result.errors
        return {"parse_result": result, "errors": errors}

    def _classify_risk(self, state: ModerationState) -> dict:
        case = state["case"]
        parse_result = state.get("parse_result") or MultimodalParseResult()
        policy_hint = "请依据候选标签定义和内容安全策略判断风险，不要假设样本金标。"
        result = self.classifier.classify(case, parse_result=parse_result, policy_hint=policy_hint)
        errors = state.get("errors", []) + result.errors
        return {"classifier_output": result, "errors": errors}

    def _retrieve_policy(self, state: ModerationState) -> dict:
        output = state["classifier_output"]
        return {"retrieved_policy": self.policy_retriever.retrieve(output.predicted_labels)}

    def _finalize_result(self, state: ModerationState) -> dict:
        case = state["case"]
        output = state["classifier_output"]
        policies = state.get("retrieved_policy", [])
        policy_basis = [policy.policy_basis for policy in policies]
        decision = route_decision(output.predicted_labels, output.confidence)
        latency_ms = (time.perf_counter() - state["started_at"]) * 1000
        reason = generate_reason(
            output.predicted_labels,
            decision,
            output.text_evidence,
            output.visual_evidence,
            policy_basis,
        )
        result = ModerationResult(
            case_id=case.case_id,
            predicted_labels=output.predicted_labels,
            decision=decision,
            confidence=output.confidence,
            text_evidence=output.text_evidence,
            visual_evidence=output.visual_evidence,
            policy_basis=policy_basis,
            reason=reason,
            model_used=output.model_used,
            fallback_used=output.fallback_used or (state.get("parse_result") or MultimodalParseResult()).fallback_used,
            latency_ms=latency_ms,
            errors=state.get("errors", []),
        )
        return {"final_result": result}
