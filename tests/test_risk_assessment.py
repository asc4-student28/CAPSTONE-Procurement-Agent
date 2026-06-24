"""Tests for risk assessment tool behavior."""

from __future__ import annotations

from tools.risk_assessment import assess_risk


def test_assess_risk_returns_valid_risk_level_for_known_vendor() -> None:
    result = assess_risk("V-002")
    assert result["risk_level"] in {"low", "medium", "high", "critical"}
    assert result["vendor_id"] == "V-002"


def test_assess_risk_unknown_vendor_returns_error_signal() -> None:
    result = assess_risk("V-999")
    assert result["risk_level"] in {"high", "critical"}
    assert "error" in result


def test_assess_risk_compliance_flag_is_critical() -> None:
    result = assess_risk("V-006")
    assert result["risk_level"] == "critical"