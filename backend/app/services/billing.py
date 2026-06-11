from datetime import datetime
from math import ceil

from ..database import get_connection

DEFAULT_FREE_MINUTES = 15
DEFAULT_HOURLY_RATE = 8
DEFAULT_DAILY_CAP = 80


def parse_datetime(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)


def get_billing_rules():
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM billing_rules WHERE id = 1").fetchone()
        if row:
            return {
                "free_minutes": row["free_minutes"],
                "hourly_rate": row["hourly_rate"],
                "daily_cap": row["daily_cap"],
            }
    return {
        "free_minutes": DEFAULT_FREE_MINUTES,
        "hourly_rate": DEFAULT_HOURLY_RATE,
        "daily_cap": DEFAULT_DAILY_CAP,
    }


def calculate_fee(entry_time, exit_time, rules=None):
    if rules is None:
        rules = get_billing_rules()

    free_minutes = rules.get("free_minutes", DEFAULT_FREE_MINUTES)
    hourly_rate = rules.get("hourly_rate", DEFAULT_HOURLY_RATE)
    daily_cap = rules.get("daily_cap", DEFAULT_DAILY_CAP)

    started_at = parse_datetime(entry_time)
    ended_at = parse_datetime(exit_time)
    minutes = max(0, (ended_at - started_at).total_seconds() / 60)

    if minutes <= free_minutes:
        return {
            "duration_hours": round(minutes / 60, 2),
            "amount": 0,
            "free_minutes": free_minutes,
            "rate": hourly_rate,
            "daily_cap": daily_cap,
        }

    billable_hours = ceil((minutes - free_minutes) / 60)
    days = billable_hours // 24
    remaining_hours = billable_hours % 24
    amount = days * daily_cap + min(remaining_hours * hourly_rate, daily_cap)

    return {
        "duration_hours": round(minutes / 60, 2),
        "amount": round(amount, 2),
        "free_minutes": free_minutes,
        "rate": hourly_rate,
        "daily_cap": daily_cap,
    }
