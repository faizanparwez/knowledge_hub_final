from decimal import Decimal, ROUND_HALF_UP

from knowledgehub.claims.repository import get_rate_card
from knowledgehub.claims.schemas import RepairEstimateRequest


def calculate_repair_estimate(
    damage_type: str,
    vehicle_type: str,
    severity: str,
) -> dict:

    request = RepairEstimateRequest(
        damage_type=damage_type,
        vehicle_type=vehicle_type,
        severity=severity,
    )

    rate_card = get_rate_card()

    damage = rate_card["damage_types"].get(request.damage_type)

    if damage is None:
        return {
            "ok": False,
            "error_code": "RATE_NOT_FOUND",
        }

    def money(value):
        return Decimal(str(value))

    parts = damage["parts"]

    line_items = [
        {
            "item": name,
            "amount": float(money(price)),
        }
        for name, price in parts.items()
    ]

    parts_total = sum(
        (money(price) for price in parts.values()),
        Decimal("0"),
    )

    labour_hours = money(damage["labour_hours"])

    labour_rate = money(
        rate_card["labour_rate_per_hour"][request.vehicle_type]
    )

    labour_total = labour_hours * labour_rate

    severity_multiplier = money(
        rate_card["severity_multiplier"][request.severity]
    )

    subtotal = (
        parts_total + labour_total
    ) * severity_multiplier

    tax_rate = money(rate_card["tax_rate"])

    tax = subtotal * tax_rate

    total = subtotal + tax

    def round_money(value):
        return float(
            value.quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP,
            )
        )

    if request.damage_type == "theft":
        estimate_basis = "total_loss_valuation_required"
        basis_note = (
            "Standard repair rate card does not apply to vehicle theft; "
            "total-loss / IDV valuation and investigation review are required."
        )
    elif request.damage_type == "fire_damage":
        estimate_basis = "inspection_allowance_only"
        basis_note = (
            "Amount covers initial inspection allowance only, "
            "not full fire repair or total-loss valuation."
        )
    else:
        estimate_basis = "rate_card_repair_estimate"
        basis_note = "Severity multiplier applies to parts and labour."

    return {
        "ok": True,
        "damage_type": request.damage_type,
        "vehicle_type": request.vehicle_type,
        "severity": request.severity,
        "currency": rate_card["currency"],
        "estimate_basis": estimate_basis,
        "line_items": line_items,
        "parts_total": round_money(parts_total),
        "labour_hours": float(labour_hours),
        "labour_rate": round_money(labour_rate),
        "labour_total": round_money(labour_total),
        "severity_multiplier": float(severity_multiplier),
        "subtotal": round_money(subtotal),
        "tax_rate": float(tax_rate),
        "tax": round_money(tax),
        "total": round_money(total),
        "assumptions": [
            rate_card["calculation_note"],
            "Estimate calculated using the synthetic rate card.",
            basis_note,
        ],
        "assessment": "indicative",
    }