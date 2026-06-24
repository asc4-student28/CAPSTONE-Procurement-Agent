"""Risk assessment tool for procurement request pre-screening."""

from __future__ import annotations

from data.loader import load_vendors


def assess_risk(vendor_id: str) -> dict[str, object]:
    """Return a vendor risk profile used by procurement decisioning.

    Risk level rules:
    - critical: vendor has an active compliance flag
    - high: vendor contract is expired
    - medium: vendor has no contract
    - low: vendor contract is active with no compliance flag
    """
    try:
        vendors = load_vendors()
    except Exception as exc:  # pragma: no cover - defensive fallback
        return {
            "vendor_id": vendor_id,
            "vendor_name": "Unknown",
            "contract_status": "unknown",
            "compliance_flag": False,
            "risk_level": "critical",
            "risk_summary": "Vendor data unavailable; treat as critical risk.",
            "error": str(exc),
        }

    vendor = next((record for record in vendors if record.get("vendor_id") == vendor_id), None)
    if vendor is None:
        return {
            "vendor_id": vendor_id,
            "vendor_name": "Unknown",
            "contract_status": "unknown",
            "compliance_flag": False,
            "risk_level": "high",
            "risk_summary": "Vendor was not found in approved vendor data.",
            "error": f"Vendor not found: {vendor_id}",
        }

    compliance_flag = bool(vendor.get("compliance_flag", False))
    contract_status = str(vendor.get("contract_status", "none"))

    if compliance_flag:
        risk_level = "critical"
        risk_summary = "Active compliance flag requires procurement escalation."
    elif contract_status == "expired":
        risk_level = "high"
        risk_summary = "Expired contract presents high procurement risk."
    elif contract_status == "none":
        risk_level = "medium"
        risk_summary = "No active contract exists for this vendor."
    else:
        risk_level = "low"
        risk_summary = "Active contract and no compliance issues detected."

    return {
        "vendor_id": vendor_id,
        "vendor_name": str(vendor.get("name", "")),
        "contract_status": contract_status,
        "compliance_flag": compliance_flag,
        "risk_level": risk_level,
        "risk_summary": risk_summary,
    }