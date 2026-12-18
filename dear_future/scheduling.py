"""Shared, deterministic business rules (no AI here).

Dates and numbers must be exact, so they are computed in Python and handed
to the language models as "verified facts".
"""
from __future__ import annotations

from datetime import date


def _parse(value: str) -> date:
    return date.fromisoformat(value)


def _add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:                      # 29 February -> 28 February
        return d.replace(year=d.year + years, day=28)


def delivery_schedule(order: dict) -> list[dict]:
    """Return one entry per letter: number, delivery date, recipient age, mode."""
    pkg = order["package"]
    received = _parse(order["received"])
    letters = int(pkg["letters"])
    mode = pkg.get("delivery_mode", "post")
    final_mode = pkg.get("final_letter_mode", mode)
    out = []
    if pkg["schedule"] == "every_birthday":
        birth = _parse(order["recipient"]["birth_date"])
        first_age = int(pkg.get("first_delivery_age", 1))
        for i in range(letters):
            age = first_age + i
            when = _add_years(birth, age)
            out.append({"letter": i + 1, "date": when.isoformat(), "recipient_age": age,
                        "mode": final_mode if i == letters - 1 else mode})
    elif pkg["schedule"] == "single_date":
        when = _parse(pkg["delivery_date"])
        for i in range(letters):
            out.append({"letter": i + 1, "date": when.isoformat(), "recipient_age": None, "mode": mode})
    else:
        raise ValueError(f"Unknown schedule type: {pkg['schedule']}")
    for item in out:                        # years each letter spends in the vault
        stored_days = (_parse(item["date"]) - received).days
        item["storage_years"] = max(1, -(-stored_days // 365))   # round up
    return out


def span_years(order: dict) -> int:
    sched = delivery_schedule(order)
    last = _parse(sched[-1]["date"])
    return max(1, -(-(last - _parse(order["received"])).days // 365))
