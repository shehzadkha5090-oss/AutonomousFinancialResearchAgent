"""Calculation engine (Day 7) - original arithmetic, steps shown.

Pure local computation over caller-supplied inputs (spec Section 6:
"do not feed it numbers that have no cited source" - the caller owns
citation; this tool owns the arithmetic and shows every intermediate
step so a reviewer can re-derive the result). No network, no keys.

Supported ``calculation_type`` values (the schema enum):

* ``ratio``       - numerator / denominator (e.g. current ratio,
  debt-to-equity, price/earnings when inputs are price and eps).
* ``growth_rate`` - (current - previous) / previous, plus CAGR when
  ``years`` is supplied.
* ``margin``      - profit / revenue as a fraction and a percentage.
* ``dcf``         - simple discounted cash flow: project ``base_fcf``
  at ``growth_rate`` for ``years``, discount at ``discount_rate``,
  add a Gordon-growth terminal value at ``terminal_growth``; optional
  ``shares_outstanding`` gives an implied value per share. Every
  assumption is echoed back - a DCF is only as honest as its inputs.
* ``statistics``  - mean, median, min, max, range, population and
  sample standard deviation over ``values`` (any other numeric inputs
  are treated as the series when ``values`` is absent... no: schema
  inputs are a flat name->number map, so the series is every input
  value, in the order supplied).

Invalid input (missing names, division by zero, discount rate not
above terminal growth) raises ``ValueError`` with a plain message;
the registry turns that into an error envelope, i.e. a disclosed gap,
never a silently wrong number.
"""

from __future__ import annotations

import math
import statistics as _stats
from typing import Any


def _need(inputs: dict[str, float], *names: str) -> list[float]:
    missing = [name for name in names if name not in inputs]
    if missing:
        raise ValueError(
            f"missing required input(s): {', '.join(missing)} "
            f"(got: {', '.join(sorted(inputs)) or 'none'})")
    return [float(inputs[name]) for name in names]


def _ratio(inputs: dict[str, float]) -> tuple[float, list[str], dict]:
    numerator, denominator = _need(inputs, "numerator", "denominator")
    if denominator == 0:
        raise ValueError("denominator is zero - ratio is undefined")
    result = numerator / denominator
    steps = [f"ratio = numerator / denominator",
             f"ratio = {numerator:,.6g} / {denominator:,.6g}",
             f"ratio = {result:.6g}"]
    return result, steps, {}


def _growth_rate(inputs: dict[str, float]) -> tuple[float, list[str], dict]:
    current, previous = _need(inputs, "current", "previous")
    if previous == 0:
        raise ValueError("previous value is zero - growth is undefined")
    result = (current - previous) / previous
    steps = ["growth = (current - previous) / previous",
             f"growth = ({current:,.6g} - {previous:,.6g}) / {previous:,.6g}",
             f"growth = {result:.6g} ({result * 100:.2f}%)"]
    extra: dict[str, Any] = {"growth_percent": round(result * 100, 4)}
    years = inputs.get("years")
    if years:
        if years <= 0 or current <= 0 or previous <= 0:
            raise ValueError(
                "CAGR needs positive current/previous values and years > 0")
        cagr = (current / previous) ** (1.0 / years) - 1.0
        extra["cagr"] = cagr
        extra["cagr_percent"] = round(cagr * 100, 4)
        steps.append(
            f"CAGR over {years:g} year(s) = "
            f"({current:,.6g} / {previous:,.6g})^(1/{years:g}) - 1 "
            f"= {cagr:.6g} ({cagr * 100:.2f}% per year)")
    return result, steps, extra


def _margin(inputs: dict[str, float]) -> tuple[float, list[str], dict]:
    profit, revenue = _need(inputs, "profit", "revenue")
    if revenue == 0:
        raise ValueError("revenue is zero - margin is undefined")
    result = profit / revenue
    steps = ["margin = profit / revenue",
             f"margin = {profit:,.6g} / {revenue:,.6g}",
             f"margin = {result:.6g} ({result * 100:.2f}%)"]
    return result, steps, {"margin_percent": round(result * 100, 4)}


def _dcf(inputs: dict[str, float]) -> tuple[float, list[str], dict]:
    base_fcf, growth, discount, terminal = _need(
        inputs, "base_fcf", "growth_rate", "discount_rate",
        "terminal_growth")
    years = int(inputs.get("years", 5))
    if years < 1 or years > 30:
        raise ValueError("years must be between 1 and 30")
    if discount <= terminal:
        raise ValueError(
            "discount_rate must exceed terminal_growth, otherwise the "
            "Gordon terminal value is infinite/negative")
    if discount <= -1 or growth <= -1:
        raise ValueError("growth_rate and discount_rate must exceed -1")
    steps = [
        f"Assumptions (caller-supplied, cite them): base FCF "
        f"{base_fcf:,.6g}, growth {growth * 100:.2f}%/yr for {years} "
        f"year(s), discount rate {discount * 100:.2f}%, terminal "
        f"growth {terminal * 100:.2f}%.",
    ]
    pv_total = 0.0
    fcf = base_fcf
    yearly = []
    for year in range(1, years + 1):
        fcf = base_fcf * (1 + growth) ** year
        pv = fcf / (1 + discount) ** year
        pv_total += pv
        yearly.append({"year": year, "fcf": fcf, "present_value": pv})
        steps.append(
            f"Year {year}: FCF = {base_fcf:,.6g} x (1+{growth:.4g})^{year} "
            f"= {fcf:,.6g}; PV = {fcf:,.6g} / (1+{discount:.4g})^{year} "
            f"= {pv:,.6g}")
    terminal_value = fcf * (1 + terminal) / (discount - terminal)
    pv_terminal = terminal_value / (1 + discount) ** years
    steps.append(
        f"Terminal value = final FCF x (1+{terminal:.4g}) / "
        f"({discount:.4g} - {terminal:.4g}) = {terminal_value:,.6g}; "
        f"PV of terminal value = {pv_terminal:,.6g}")
    enterprise_value = pv_total + pv_terminal
    steps.append(
        f"Enterprise value = PV of projected FCF ({pv_total:,.6g}) + "
        f"PV of terminal value ({pv_terminal:,.6g}) = "
        f"{enterprise_value:,.6g}")
    extra: dict[str, Any] = {
        "pv_projected_fcf": pv_total,
        "terminal_value": terminal_value,
        "pv_terminal_value": pv_terminal,
        "yearly": yearly,
        "assumptions": {
            "base_fcf": base_fcf, "growth_rate": growth,
            "discount_rate": discount, "terminal_growth": terminal,
            "years": years,
        },
    }
    shares = inputs.get("shares_outstanding")
    if shares:
        if shares <= 0:
            raise ValueError("shares_outstanding must be positive")
        per_share = enterprise_value / shares
        extra["implied_value_per_share"] = per_share
        steps.append(
            f"Implied value per share = {enterprise_value:,.6g} / "
            f"{shares:,.6g} shares = {per_share:,.6g} "
            "(before net debt adjustment - disclose if used)")
    return enterprise_value, steps, extra


def _statistics(inputs: dict[str, float]) -> tuple[float, list[str], dict]:
    values = [float(v) for v in inputs.values()]
    if len(values) < 2:
        raise ValueError(
            "statistics needs at least two numeric inputs "
            "(the series is the input values, in order)")
    mean = _stats.fmean(values)
    median = _stats.median(values)
    pstdev = _stats.pstdev(values)
    stdev = _stats.stdev(values)
    steps = [
        f"Series ({len(values)} values): "
        + ", ".join(f"{v:,.6g}" for v in values),
        f"mean = sum / n = {sum(values):,.6g} / {len(values)} = {mean:.6g}",
        f"median = {median:.6g}; min = {min(values):,.6g}; "
        f"max = {max(values):,.6g}; range = {max(values) - min(values):,.6g}",
        f"population stdev = {pstdev:.6g}; sample stdev = {stdev:.6g}",
    ]
    extra = {
        "count": len(values), "mean": mean, "median": median,
        "min": min(values), "max": max(values),
        "range": max(values) - min(values),
        "population_stdev": pstdev, "sample_stdev": stdev,
        "coefficient_of_variation": (pstdev / mean) if mean else None,
    }
    if all(v > 0 for v in values) and len(values) >= 2:
        periods = len(values) - 1
        cagr = (values[-1] / values[0]) ** (1.0 / periods) - 1.0
        extra["cagr_first_to_last"] = cagr
        steps.append(
            f"CAGR first->last over {periods} step(s) = {cagr:.6g} "
            f"({cagr * 100:.2f}% per step)")
    return mean, steps, extra


_HANDLERS = {
    "ratio": _ratio,
    "growth_rate": _growth_rate,
    "margin": _margin,
    "dcf": _dcf,
    "statistics": _statistics,
}


def calculation_engine(args: dict[str, Any]) -> dict[str, Any]:
    """Real ``calculation_engine`` handler (local, deterministic)."""
    calc_type = args["calculation_type"]
    inputs = {str(k): float(v) for k, v in args["inputs"].items()}
    if calc_type not in _HANDLERS:  # schema enum guards this; belt+braces
        raise ValueError(f"unknown calculation_type: {calc_type!r}")
    if any(not math.isfinite(v) for v in inputs.values()):
        raise ValueError("inputs must be finite numbers")
    result, steps, extra = _HANDLERS[calc_type](inputs)
    return {
        "mock": False,
        "calculation_type": calc_type,
        "inputs": inputs,
        "result": result,
        "steps": steps,
        **extra,
        "note": ("Computed locally from caller-supplied inputs; the "
                 "caller must cite the source of every input."),
    }
