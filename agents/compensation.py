"""Greater Anglia Delay Repay bands (single ticket). Source: greateranglia.co.uk/about-us/our-performance/delay-repay"""
from datetime import date

CLAIM_WINDOW_DAYS = 28


def refund_percent(delay_minutes: int, cancelled: bool = False) -> int:
    if cancelled or delay_minutes >= 60:
        return 100
    if delay_minutes >= 30:
        return 50
    if delay_minutes >= 15:
        return 25
    return 0


def estimate(delay_minutes: int, ticket_price_gbp: float, journey_date: str, cancelled: bool = False) -> dict:
    pct = refund_percent(delay_minutes, cancelled)
    age_days = (date.today() - date.fromisoformat(journey_date)).days
    in_window = 0 <= age_days <= CLAIM_WINDOW_DAYS
    return {
        "eligible": pct > 0 and in_window,
        "percent": pct,
        "amount_gbp": round(ticket_price_gbp * pct / 100, 2),
        "days_left_to_claim": max(0, CLAIM_WINDOW_DAYS - age_days),
    }
