"""Procurement Intelligence Agent wiring and deterministic recommendation flow."""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Literal

from dotenv import load_dotenv
from pydantic_ai import Agent

from models import ProcurementRecommendation, PurchaseRequest
from tools.budget import check_budget
from tools.policy_compliance import check_policy_compliance
from tools.risk_assessment import assess_risk
from tools.vendor_duplication import check_vendor_duplication

load_dotenv()

if not os.getenv("OPENAI_API_KEY"):
    raise RuntimeError(
        "OPENAI_API_KEY is required. Set it in your environment or .env before using agent.py."
    )

Decision = Literal["approve", "deny", "escalate"]
Signal = Literal["pass", "deny", "escalate", "error"]

_SYSTEM_PROMPT = """
You are the FedEx Procurement Intelligence Agent.

For every recommendation:
1) Call all four checks exactly once: budget, vendor duplication, policy compliance, and risk.
2) Apply deterministic priority: escalate > deny > approve.
3) Use tool results as source of truth and do not invent policy findings.
4) If any tool reports an error or raises an exception, treat that as escalate.
5) Return decision as exactly one of approve/deny/escalate and provide a non-empty rationale.
6) Rationale must cite concrete evidence from checks, including policy IDs and budget details.
""".strip()


agent: Agent[None, ProcurementRecommendation] = Agent(
    model="openai-chat:gpt-4o-mini",
    output_type=ProcurementRecommendation,
    system_prompt=_SYSTEM_PROMPT,
    tools=[check_budget, check_vendor_duplication, check_policy_compliance, assess_risk],
)


def _call_budget(request: PurchaseRequest) -> dict[str, object]:
    """Execute budget check with request field mapping."""
    return check_budget(
        cost_center_id=request.cost_center_id,
        requested_amount=request.total_amount,
    )


def _call_vendor_duplication(request: PurchaseRequest) -> dict[str, object]:
    """Execute vendor duplication check with request field mapping."""
    return check_vendor_duplication(
        vendor_id=request.vendor_id,
        category=request.category,
        amount=request.total_amount,
    )


def _call_policy(request: PurchaseRequest) -> dict[str, object]:
    """Execute policy compliance check using full request model."""
    return check_policy_compliance(request)


def _call_risk(request: PurchaseRequest) -> dict[str, object]:
    """Execute risk assessment with vendor identifier mapping."""
    return assess_risk(vendor_id=request.vendor_id)


def _safe_call(
    tool_name: str,
    call_fn: Callable[[PurchaseRequest], dict[str, object]],
    request: PurchaseRequest,
) -> dict[str, object]:
    """Execute a tool call and convert exceptions into explicit error payloads."""
    try:
        payload = call_fn(request)
        if isinstance(payload, dict) and payload.get("error"):
            return {"tool": tool_name, "signal": "error", "payload": payload}
        return {"tool": tool_name, "signal": "pass", "payload": payload}
    except Exception as exc:  # pragma: no cover - defensive fallback
        return {
            "tool": tool_name,
            "signal": "error",
            "payload": {"error": f"{type(exc).__name__}: {exc}"},
        }


def _signal_budget(payload: dict[str, object]) -> Signal:
    if payload.get("error"):
        return "error"
    if str(payload.get("outcome", "pass")) == "deny":
        return "deny"
    return "pass"


def _signal_vendor(payload: dict[str, object]) -> Signal:
    if payload.get("error"):
        return "error"
    forced_decision = payload.get("forced_decision")
    if forced_decision == "escalate":
        return "escalate"
    if forced_decision == "deny":
        return "deny"
    return "pass"


def _signal_policy(payload: dict[str, object]) -> Signal:
    if payload.get("error"):
        return "error"
    outcome = str(payload.get("outcome", "pass"))
    if outcome == "escalate":
        return "escalate"
    if outcome == "deny":
        return "deny"
    return "pass"


def _signal_risk(payload: dict[str, object]) -> Signal:
    if payload.get("error"):
        return "error"
    risk_level = str(payload.get("risk_level", "")).lower()
    if risk_level == "critical":
        return "escalate"
    if risk_level == "high":
        return "deny"
    return "pass"


def _resolve_decision(signals: list[Signal]) -> Decision:
    if "error" in signals or "escalate" in signals:
        return "escalate"
    if "deny" in signals:
        return "deny"
    return "approve"


def _reason_budget(payload: dict[str, object], signal: Signal) -> str:
    if signal == "error":
        return f"Budget check failed: {payload.get('error', 'unknown error')}."
    return f"Budget check: {payload.get('detail', 'no detail available')}."


def _reason_vendor(payload: dict[str, object], signal: Signal) -> str:
    if signal == "error":
        return f"Vendor duplication check failed: {payload.get('error', 'unknown error')}."
    return f"Vendor duplication check: {payload.get('rationale', 'no detail available')}."


def _reason_policy(payload: dict[str, object], signal: Signal) -> str:
    if signal == "error":
        return f"Policy compliance check failed: {payload.get('error', 'unknown error')}."
    violations = payload.get("violations", [])
    if isinstance(violations, list) and violations:
        policy_ids = [
            str(item.get("policy_id"))
            for item in violations
            if isinstance(item, dict) and item.get("policy_id")
        ]
        if policy_ids:
            return f"Policy compliance check flagged: {', '.join(policy_ids)}."
        return "Policy compliance check flagged policy violations."
    return "Policy compliance check passed with no violations."


def _reason_risk(payload: dict[str, object], signal: Signal) -> str:
    if signal == "error":
        return f"Risk assessment failed: {payload.get('error', 'unknown error')}."
    return f"Risk assessment: {payload.get('risk_summary', 'no risk summary available')}."


def evaluate_purchase_request(request: PurchaseRequest) -> ProcurementRecommendation:
    """Run four tools and return a deterministic recommendation.

    This function implements deterministic post-processing aligned to the specification.
    """
    budget_result = _safe_call("check_budget", _call_budget, request)
    vendor_result = _safe_call("check_vendor_duplication", _call_vendor_duplication, request)
    policy_result = _safe_call("check_policy_compliance", _call_policy, request)
    risk_result = _safe_call("assess_risk", _call_risk, request)

    budget_signal = (
        "error" if budget_result["signal"] == "error" else _signal_budget(budget_result["payload"])
    )
    vendor_signal = (
        "error" if vendor_result["signal"] == "error" else _signal_vendor(vendor_result["payload"])
    )
    policy_signal = (
        "error" if policy_result["signal"] == "error" else _signal_policy(policy_result["payload"])
    )
    risk_signal = (
        "error" if risk_result["signal"] == "error" else _signal_risk(risk_result["payload"])
    )

    decision = _resolve_decision([budget_signal, vendor_signal, policy_signal, risk_signal])

    rationale_parts = [
        _reason_budget(budget_result["payload"], budget_signal),
        _reason_vendor(vendor_result["payload"], vendor_signal),
        _reason_policy(policy_result["payload"], policy_signal),
        _reason_risk(risk_result["payload"], risk_signal),
    ]
    rationale = " ".join(part.strip() for part in rationale_parts if part and part.strip())

    if not rationale.strip():
        rationale = "All checks completed but no detail was returned; manual review is recommended."

    return ProcurementRecommendation(decision=decision, rationale=rationale)
