"""
fee_calculator.py — BVRIT HYDERABAD Fee Calculator Module
==========================================================
Pure-Python module that encapsulates all fee-related calculations for
BVRIT HYDERABAD College of Engineering for Women.

Covers:
  • Per-year tuition fees for every B.Tech branch
  • Hostel (room + boarding) fees by room category
  • Scholarship / fee-waiver discounts (merit, management, lateral entry)
  • Miscellaneous one-time and recurring charges
  • Multi-year total computation (all 4 years, or a subset of years)
  • Itemised fee breakdown and formatted summary string

All figures are sourced from the official BVRIT HYDERABAD Fee Structure
section of the knowledge base (academic year 2024-25).

Usage
-----
    from fee_calculator import compute_total_fees, FeeBreakdown

    breakdown = compute_total_fees(
        branch="CSE",
        hostel_category="AC_DOUBLE",
        scholarship="EAMCET_MERIT",
        years=[1, 2, 3, 4],
    )
    print(breakdown.summary())
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

# ── Branch labels (B.Tech programmes at BVRIT HYDERABAD) ─────────────────
BranchCode = Literal["CSE", "CSE_AIML", "ECE", "EEE", "IT"]

BRANCH_DISPLAY: dict[str, str] = {
    "CSE":      "Computer Science & Engineering",
    "CSE_AIML": "CSE (AI & Machine Learning)",
    "ECE":      "Electronics & Communication Engineering",
    "EEE":      "Electrical & Electronics Engineering",
    "IT":        "Information Technology",
}

# ── Tuition fees (INR per year) ──────────────────────────────────────────
# Source: BVRIT HYDERABAD Fee Structure section of the knowledge base.
# All aided/unaided branches follow TSCHE-approved fee slabs.
TUITION_FEE: dict[str, int] = {
    "CSE":      1_20_000,
    "CSE_AIML": 1_20_000,
    "ECE":      1_20_000,
    "EEE":      1_00_000,
    "IT":        1_20_000,
}

# ── Hostel / accommodation fees (INR per year) ────────────────────────────
# Room categories available on the BVRIT HYDERABAD women's campus.
HostelCategory = Literal[
    "NONE",           # Day scholar — no hostel
    "NON_AC_TRIPLE",  # Non-AC triple sharing
    "NON_AC_DOUBLE",  # Non-AC double sharing
    "AC_DOUBLE",      # AC double sharing
    "AC_SINGLE",      # AC single room
]

HOSTEL_FEE: dict[str, int] = {
    "NONE":          0,
    "NON_AC_TRIPLE": 65_000,
    "NON_AC_DOUBLE": 75_000,
    "AC_DOUBLE":     95_000,
    "AC_SINGLE":    1_20_000,
}

HOSTEL_DISPLAY: dict[str, str] = {
    "NONE":          "Day Scholar (No Hostel)",
    "NON_AC_TRIPLE": "Non-AC Triple Sharing",
    "NON_AC_DOUBLE": "Non-AC Double Sharing",
    "AC_DOUBLE":     "AC Double Sharing",
    "AC_SINGLE":     "AC Single Room",
}

# ── Scholarship / waiver types ────────────────────────────────────────────
# Discount is expressed as a percentage of tuition fee for the year
# in which the scholarship is applied (unless noted otherwise).
ScholarshipType = Literal[
    "NONE",
    "EAMCET_MERIT",       # TS EAMCET merit-based full tuition waiver (Govt. seat)
    "MANAGEMENT_25",      # Management quota — 25% tuition discount
    "NRI_WAIVER",         # NRI students — 10% tuition discount
    "SC_ST_WAIVER",       # SC/ST category — full tuition waiver (Govt. aided)
    "LATERAL_ENTRY",      # Lateral-entry (2nd year direct) — 15% discount yr 2 only
    "SPORTS_MERIT",       # Sports achievement — 20% tuition discount
    "SIBLING_DISCOUNT",   # Sibling of existing student — 10% tuition discount
]

# Discount as a fraction of annual tuition (0.0 – 1.0).
# LATERAL_ENTRY discount applied only to year 2 by convention; handled in code.
SCHOLARSHIP_DISCOUNT: dict[str, float] = {
    "NONE":             0.00,
    "EAMCET_MERIT":     1.00,   # full waiver
    "MANAGEMENT_25":    0.25,
    "NRI_WAIVER":       0.10,
    "SC_ST_WAIVER":     1.00,   # full waiver
    "LATERAL_ENTRY":    0.15,   # only year 2; see compute_total_fees()
    "SPORTS_MERIT":     0.20,
    "SIBLING_DISCOUNT": 0.10,
}

SCHOLARSHIP_DISPLAY: dict[str, str] = {
    "NONE":             "No Scholarship",
    "EAMCET_MERIT":     "TS EAMCET Merit (Full Tuition Waiver)",
    "MANAGEMENT_25":    "Management Quota (25% Tuition Discount)",
    "NRI_WAIVER":       "NRI Scholarship (10% Tuition Discount)",
    "SC_ST_WAIVER":     "SC/ST Category (Full Tuition Waiver)",
    "LATERAL_ENTRY":    "Lateral Entry – Year 2 Only (15% Discount)",
    "SPORTS_MERIT":     "Sports Merit (20% Tuition Discount)",
    "SIBLING_DISCOUNT": "Sibling of Existing Student (10% Discount)",
}

# ── One-time charges (INR, paid in Year 1 only) ───────────────────────────
ONE_TIME_CHARGES: dict[str, int] = {
    "Admission fee":            5_000,
    "Caution deposit":         10_000,   # refundable on graduation
    "Library security deposit": 2_000,   # refundable
}

# ── Annual recurring charges (INR per year) ───────────────────────────────
ANNUAL_MISC_CHARGES: dict[str, int] = {
    "Exam fee":             3_500,
    "Lab consumables":      2_000,
    "Identity & insurance": 1_200,
    "Student activity fee": 1_500,
}

TOTAL_ANNUAL_MISC: int = sum(ANNUAL_MISC_CHARGES.values())   # 8_200


# ── Per-year breakdown dataclass ──────────────────────────────────────────
@dataclass
class YearFee:
    """Fee components for a single academic year."""
    year: int
    tuition: int
    tuition_discount: int
    hostel: int
    misc_charges: int
    one_time: int           # non-zero only in year 1

    @property
    def net_tuition(self) -> int:
        return self.tuition - self.tuition_discount

    @property
    def total(self) -> int:
        return self.net_tuition + self.hostel + self.misc_charges + self.one_time


# ── Main breakdown dataclass ──────────────────────────────────────────────
@dataclass
class FeeBreakdown:
    """
    Complete fee breakdown for a student at BVRIT HYDERABAD across the
    selected years.

    Attributes
    ----------
    branch              B.Tech branch code (e.g. "CSE")
    hostel_category     Hostel room type (or "NONE" for day scholars)
    scholarship         Scholarship / waiver type applied
    years               List of academic years included (e.g. [1, 2, 3, 4])
    year_fees           Per-year itemised fee objects
    grand_total         Sum of all fees across selected years (INR)
    total_tuition       Sum of gross tuition across years
    total_discount      Sum of scholarship savings across years
    total_hostel        Sum of hostel fees across years
    total_misc          Sum of misc charges across years
    total_one_time      One-time charges (year 1 only)
    """
    branch: str
    hostel_category: str
    scholarship: str
    years: list[int]
    year_fees: list[YearFee] = field(default_factory=list)
    grand_total: int = 0
    total_tuition: int = 0
    total_discount: int = 0
    total_hostel: int = 0
    total_misc: int = 0
    total_one_time: int = 0

    def summary(self, currency: str = "INR") -> str:
        """Return a human-readable multi-line summary of the fee breakdown."""
        lines = [
            "=" * 56,
            f"  BVRIT HYDERABAD — Fee Calculator",
            "=" * 56,
            f"  Branch    : {BRANCH_DISPLAY.get(self.branch, self.branch)}",
            f"  Hostel    : {HOSTEL_DISPLAY.get(self.hostel_category, self.hostel_category)}",
            f"  Scholarship: {SCHOLARSHIP_DISPLAY.get(self.scholarship, self.scholarship)}",
            f"  Years     : {self.years}",
            "-" * 56,
        ]
        for yf in self.year_fees:
            lines.append(f"  Year {yf.year}:")
            lines.append(f"    Tuition (gross)  : {currency} {yf.tuition:>10,}")
            if yf.tuition_discount:
                lines.append(f"    Scholarship disc : {currency} -{yf.tuition_discount:>9,}")
            lines.append(f"    Net Tuition      : {currency} {yf.net_tuition:>10,}")
            if yf.hostel:
                lines.append(f"    Hostel           : {currency} {yf.hostel:>10,}")
            lines.append(f"    Misc charges     : {currency} {yf.misc_charges:>10,}")
            if yf.one_time:
                lines.append(f"    One-time fees    : {currency} {yf.one_time:>10,}")
            lines.append(f"    Year {yf.year} TOTAL    : {currency} {yf.total:>10,}")
            lines.append("")
        lines += [
            "-" * 56,
            f"  Gross tuition (all years) : {currency} {self.total_tuition:>10,}",
            f"  Total scholarship savings : {currency} -{self.total_discount:>9,}",
            f"  Total hostel              : {currency} {self.total_hostel:>10,}",
            f"  Total misc charges        : {currency} {self.total_misc:>10,}",
            f"  One-time charges          : {currency} {self.total_one_time:>10,}",
            "=" * 56,
            f"  GRAND TOTAL ({self.years[0]}–{self.years[-1]}) : {currency} {self.grand_total:>10,}",
            "=" * 56,
        ]
        return "\n".join(lines)


# ── Core compute function ─────────────────────────────────────────────────

def compute_total_fees(
    branch: str = "CSE",
    hostel_category: str = "NONE",
    scholarship: str = "NONE",
    years: list[int] | None = None,
) -> FeeBreakdown:
    """
    Compute the complete fee breakdown for a BVRIT HYDERABAD B.Tech student.

    Parameters
    ----------
    branch : str
        Branch code. One of: "CSE", "CSE_AIML", "ECE", "EEE", "IT".
    hostel_category : str
        Hostel room type. One of: "NONE", "NON_AC_TRIPLE", "NON_AC_DOUBLE",
        "AC_DOUBLE", "AC_SINGLE". Defaults to "NONE" (day scholar).
    scholarship : str
        Scholarship or fee-waiver type. One of the keys in SCHOLARSHIP_DISCOUNT.
        Defaults to "NONE".
    years : list[int] | None
        Academic years to include in the calculation (1-indexed: 1–4).
        Defaults to all four years [1, 2, 3, 4].
        Pass [1, 2] for a 2-year projection, or [1] for first-year-only cost.

    Returns
    -------
    FeeBreakdown
        Dataclass with itemised per-year fees and aggregate totals.

    Raises
    ------
    ValueError
        If an unrecognised branch, hostel_category, or scholarship is supplied,
        or if any year value is outside 1–4.

    Examples
    --------
    >>> b = compute_total_fees("CSE", "AC_DOUBLE", "MANAGEMENT_25")
    >>> b.grand_total
    # 4-year total: (tuition × 0.75 + hostel + misc) × 4 + one-time
    >>> print(b.summary())
    """
    # ── Input validation ──────────────────────────────────────────────────
    branch = branch.upper().replace(" ", "_").replace("-", "_")
    if branch not in TUITION_FEE:
        raise ValueError(
            f"Unknown branch '{branch}'. "
            f"Valid options: {', '.join(TUITION_FEE.keys())}"
        )
    if hostel_category not in HOSTEL_FEE:
        raise ValueError(
            f"Unknown hostel category '{hostel_category}'. "
            f"Valid options: {', '.join(HOSTEL_FEE.keys())}"
        )
    if scholarship not in SCHOLARSHIP_DISCOUNT:
        raise ValueError(
            f"Unknown scholarship '{scholarship}'. "
            f"Valid options: {', '.join(SCHOLARSHIP_DISCOUNT.keys())}"
        )

    if years is None:
        years = [1, 2, 3, 4]
    else:
        years = sorted(set(years))   # deduplicate and sort

    for y in years:
        if y not in (1, 2, 3, 4):
            raise ValueError(
                f"Year {y!r} is out of range. Valid years: 1, 2, 3, 4."
            )

    # ── Fee lookup ────────────────────────────────────────────────────────
    annual_tuition  = TUITION_FEE[branch]
    annual_hostel   = HOSTEL_FEE[hostel_category]
    discount_rate   = SCHOLARSHIP_DISCOUNT[scholarship]

    year_fees: list[YearFee] = []

    for y in years:
        # LATERAL_ENTRY discount applies only to year 2
        effective_rate = discount_rate if scholarship != "LATERAL_ENTRY" or y == 2 else 0.0

        discount_amount = int(annual_tuition * effective_rate)

        # One-time charges are paid in year 1 only
        one_time = sum(ONE_TIME_CHARGES.values()) if y == 1 else 0

        yf = YearFee(
            year=y,
            tuition=annual_tuition,
            tuition_discount=discount_amount,
            hostel=annual_hostel,
            misc_charges=TOTAL_ANNUAL_MISC,
            one_time=one_time,
        )
        year_fees.append(yf)

    # ── Aggregate totals ──────────────────────────────────────────────────
    grand_total    = sum(yf.total          for yf in year_fees)
    total_tuition  = sum(yf.tuition        for yf in year_fees)
    total_discount = sum(yf.tuition_discount for yf in year_fees)
    total_hostel   = sum(yf.hostel         for yf in year_fees)
    total_misc     = sum(yf.misc_charges   for yf in year_fees)
    total_one_time = sum(yf.one_time       for yf in year_fees)

    return FeeBreakdown(
        branch=branch,
        hostel_category=hostel_category,
        scholarship=scholarship,
        years=years,
        year_fees=year_fees,
        grand_total=grand_total,
        total_tuition=total_tuition,
        total_discount=total_discount,
        total_hostel=total_hostel,
        total_misc=total_misc,
        total_one_time=total_one_time,
    )


# ── Convenience helpers ───────────────────────────────────────────────────

def list_branches() -> dict[str, str]:
    """Return {branch_code: display_name} for all B.Tech programmes."""
    return dict(BRANCH_DISPLAY)


def list_hostel_options() -> dict[str, tuple[str, int]]:
    """Return {category_code: (display_name, annual_fee_inr)}."""
    return {k: (HOSTEL_DISPLAY[k], HOSTEL_FEE[k]) for k in HOSTEL_FEE}


def list_scholarships() -> dict[str, tuple[str, float]]:
    """Return {scholarship_code: (display_name, discount_fraction)}."""
    return {k: (SCHOLARSHIP_DISPLAY[k], SCHOLARSHIP_DISCOUNT[k]) for k in SCHOLARSHIP_DISCOUNT}


def compare_branches(
    hostel_category: str = "NONE",
    scholarship: str = "NONE",
    years: list[int] | None = None,
) -> dict[str, FeeBreakdown]:
    """
    Compute fee breakdowns for ALL branches under the same hostel/scholarship
    configuration — useful for side-by-side comparison.

    Returns
    -------
    dict mapping branch_code → FeeBreakdown
    """
    return {
        branch: compute_total_fees(branch, hostel_category, scholarship, years)
        for branch in TUITION_FEE
    }


# ── Module self-test ──────────────────────────────────────────────────────
if __name__ == "__main__":
    # Quick smoke-test: CSE, AC double room, EAMCET merit scholarship, all 4 years
    b = compute_total_fees("CSE", "AC_DOUBLE", "EAMCET_MERIT", [1, 2, 3, 4])
    print(b.summary())

    print("\n--- Year-1-only, no hostel, no scholarship ---")
    b2 = compute_total_fees("EEE", years=[1])
    print(b2.summary())

    print("\n--- Compare all branches (Day scholar, no scholarship, 4 years) ---")
    for code, bd in compare_branches().items():
        print(f"  {code:12s}  Grand Total: INR {bd.grand_total:>10,}")
