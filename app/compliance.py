import random
import string
from datetime import datetime, timezone
from typing import List

SANCTIONED_ENTITIES = {
    "AL-SHAHRA TRADING CO",
    "AL-SHAHRA TRADING COMPANY",
    "VANDELAY GLOBAL INC",
    "VANDELAY GLOBAL",
    "NORD-OST LOGISTICS",
    "NORD OST LOGISTICS",
}

HIGH_RISK_PORTS = [
    "LATAKIA", "LATAKIA PORT", "PORT OF LATAKIA",
    "TRIPOLI", "PORT OF TRIPOLI", "DAMASCUS",
]


def _random_txn_id() -> str:
    return "TXN-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=9))


def _is_sanctioned(name: str) -> bool:
    n = name.upper().strip()
    for entity in SANCTIONED_ENTITIES:
        if entity in n or (n in entity and len(n) > 4):
            return True
    return False


def _is_high_risk_port(port: str) -> bool:
    p = port.upper()
    return any(hr in p for hr in HIGH_RISK_PORTS)


def check_rule_compliance(tx) -> dict:
    flags: List[str] = []
    risk_score = 0

    amount = float(tx.financials.amount) if tx.financials else 0
    currency = (tx.financials.currency or "").upper() if tx.financials else ""

    if _is_sanctioned(tx.importer.name):
        flags.append(f'CRITICAL: Importer is listed on secondary sanction watchlist: "{tx.importer.name}"')
        risk_score += 65

    if _is_sanctioned(tx.exporter.name):
        flags.append(f'CRITICAL: Exporter matches global sanctioned entity file: "{tx.exporter.name}"')
        risk_score += 65

    if _is_high_risk_port(tx.portOfLoading):
        flags.append(f'WARNING: Loading operations designated at high-risk / sanctioned port: "{tx.portOfLoading}"')
        risk_score += 30

    if _is_high_risk_port(tx.portOfDischarge):
        flags.append(f'WARNING: Discharge operations routed to security-flagged port: "{tx.portOfDischarge}"')
        risk_score += 30

    if currency == "USD" and amount >= 1_000_000:
        flags.append(f"INFO: Transaction exceeds elevated AML review limit ($1,000,000 threshold). Current: ${amount:,.0f}")
        risk_score += 10
    elif amount >= 5_000_000:
        flags.append(f"INFO: High-value credit check triggered (threshold: USD 5,000,000). Amount: {currency} {amount:,.0f}")
        risk_score += 15

    if risk_score >= 60:
        status = "REJECTED"
    elif risk_score > 0:
        status = "REVIEW_REQUIRED"
    else:
        status = "PASSED"

    return {
        "transactionId": tx.transactionId or _random_txn_id(),
        "status": status,
        "riskScore": min(risk_score, 100),
        "flags": flags,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
