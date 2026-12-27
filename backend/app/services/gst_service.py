"""Pure GST calculation engine supporting inclusive/exclusive pricing and CGST/SGST/IGST split."""

from decimal import Decimal, ROUND_HALF_UP
import re
from typing import Dict, List, Optional
import uuid

from app.core.database import utcnow

_TWO = Decimal("0.01")
_HUNDRED = Decimal("100.00")
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$")


def q2(value: Decimal) -> Decimal:
    return Decimal(value).quantize(_TWO, rounding=ROUND_HALF_UP)


def normalize_state(state: Optional[str]) -> str:
    return re.sub(r"[^a-z]", "", (state or "").lower())


def is_valid_gstin(gstin: str) -> bool:
    cleaned = (gstin or "").strip().upper()
    if not cleaned:
        return True
    return bool(GSTIN_RE.match(cleaned))


def generate_invoice_number(prefix: str = "KO-INV") -> str:
    clean_prefix = re.sub(r"[^A-Z0-9-]", "", (prefix or "KO-INV").upper())[:16] or "KO-INV"
    year = utcnow().strftime("%Y")
    suffix = uuid.uuid4().hex[:6].upper()
    return f"{clean_prefix}-{year}-{suffix}"


def compute_line_gst(
    *,
    line_amount: Decimal,
    gst_percent: Decimal,
    price_mode: str,
    is_intra_state: bool,
) -> Dict[str, Decimal]:
    """Compute taxable value, GST, CGST, SGST, IGST, and final payable amount for one line."""
    amt = q2(max(Decimal("0.00"), line_amount))
    rate = q2(max(Decimal("0.00"), gst_percent))
    if rate <= Decimal("0.00") or amt <= Decimal("0.00"):
        return {
            "taxable_value_inr": amt,
            "gst_amount_inr": Decimal("0.00"),
            "cgst_inr": Decimal("0.00"),
            "sgst_inr": Decimal("0.00"),
            "igst_inr": Decimal("0.00"),
            "final_line_total_inr": amt,
        }

    if price_mode == "exclusive":
        taxable = amt
        gst_amt = q2(taxable * rate / _HUNDRED)
        final_total = q2(taxable + gst_amt)
    else:
        # Inclusive pricing: extract GST component from displayed selling price
        divisor = Decimal("1.00") + (rate / _HUNDRED)
        taxable = q2(amt / divisor)
        gst_amt = q2(amt - taxable)
        final_total = amt

    if is_intra_state:
        cgst = q2(gst_amt / Decimal("2.00"))
        sgst = q2(gst_amt - cgst)
        igst = Decimal("0.00")
    else:
        cgst = Decimal("0.00")
        sgst = Decimal("0.00")
        igst = gst_amt

    return {
        "taxable_value_inr": taxable,
        "gst_amount_inr": gst_amt,
        "cgst_inr": cgst,
        "sgst_inr": sgst,
        "igst_inr": igst,
        "final_line_total_inr": final_total,
    }


def compute_order_gst_breakdown(
    *,
    lines: List[Dict[str, object]],
    discount_inr: Decimal,
    gst_enabled: bool,
    price_mode: str,
    business_state: str,
    customer_state: str,
) -> Dict[str, object]:
    """Allocate coupon discount proportionally and compute immutable order + line GST snapshots."""
    subtotal = q2(sum((Decimal(str(ln["line_total_inr"])) for ln in lines), Decimal("0.00")))
    discount = q2(min(subtotal, max(Decimal("0.00"), discount_inr)))
    is_intra = normalize_state(business_state) == normalize_state(customer_state) or not (
        customer_state or ""
    ).strip()

    if not gst_enabled or not lines:
        return {
            "is_intra_state": is_intra,
            "taxable_value_inr": q2(subtotal - discount),
            "cgst_inr": Decimal("0.00"),
            "sgst_inr": Decimal("0.00"),
            "igst_inr": Decimal("0.00"),
            "total_gst_inr": Decimal("0.00"),
            "gst_added_to_total_inr": Decimal("0.00"),
            "lines": [
                {
                    "hsn_code_snapshot": ln.get("hsn_code") or None,
                    "gst_percent_snapshot": Decimal("0.00"),
                    "taxable_value_inr": q2(Decimal(str(ln["line_total_inr"]))),
                    "gst_amount_inr": Decimal("0.00"),
                    "cgst_inr": Decimal("0.00"),
                    "sgst_inr": Decimal("0.00"),
                    "igst_inr": Decimal("0.00"),
                }
                for ln in lines
            ],
        }

    remaining_discount = discount
    taxable_sum = Decimal("0.00")
    cgst_sum = Decimal("0.00")
    sgst_sum = Decimal("0.00")
    igst_sum = Decimal("0.00")
    gst_sum = Decimal("0.00")
    line_snaps: List[Dict[str, object]] = []

    for idx, ln in enumerate(lines):
        raw_line = q2(Decimal(str(ln["line_total_inr"])))
        rate = q2(Decimal(str(ln["gst_percent"])))
        if subtotal > Decimal("0.00") and discount > Decimal("0.00"):
            if idx == len(lines) - 1:
                alloc_disc = remaining_discount
            else:
                alloc_disc = q2(discount * raw_line / subtotal)
                remaining_discount = q2(remaining_discount - alloc_disc)
        else:
            alloc_disc = Decimal("0.00")
        net_line = q2(max(Decimal("0.00"), raw_line - alloc_disc))
        calc = compute_line_gst(
            line_amount=net_line,
            gst_percent=rate,
            price_mode=price_mode,
            is_intra_state=is_intra,
        )
        taxable_sum = q2(taxable_sum + calc["taxable_value_inr"])
        gst_sum = q2(gst_sum + calc["gst_amount_inr"])
        cgst_sum = q2(cgst_sum + calc["cgst_inr"])
        sgst_sum = q2(sgst_sum + calc["sgst_inr"])
        igst_sum = q2(igst_sum + calc["igst_inr"])
        line_snaps.append(
            {
                "hsn_code_snapshot": ln.get("hsn_code") or None,
                "gst_percent_snapshot": rate,
                "taxable_value_inr": calc["taxable_value_inr"],
                "gst_amount_inr": calc["gst_amount_inr"],
                "cgst_inr": calc["cgst_inr"],
                "sgst_inr": calc["sgst_inr"],
                "igst_inr": calc["igst_inr"],
            }
        )

    added_to_total = gst_sum if price_mode == "exclusive" else Decimal("0.00")
    return {
        "is_intra_state": is_intra,
        "taxable_value_inr": taxable_sum,
        "cgst_inr": cgst_sum,
        "sgst_inr": sgst_sum,
        "igst_inr": igst_sum,
        "total_gst_inr": gst_sum,
        "gst_added_to_total_inr": added_to_total,
        "lines": line_snaps,
    }
