"""Transparent, tamper-proof Ludo Win/Loss scoring & 1,000-Point Organization Gift constants."""

ORGANIZATION_GIFT_TARGET_POINTS = 1000
ORGANIZATION_GIFT_TITLE = "Organization Champion Gift (1,000 Points Reward)"

# Per-placement point deltas for verified online matches
POINTS_BY_PLACEMENT_2P = {
    1: 100,   # Winner: +100 pts
    2: -40,   # Loser:  -40 pts
}

POINTS_BY_PLACEMENT_3P = {
    1: 100,   # 1st: +100 pts
    2: 30,    # 2nd:  +30 pts
    3: -40,   # 3rd:  -40 pts
}

POINTS_BY_PLACEMENT_4P = {
    1: 100,   # 1st: +100 pts
    2: 40,    # 2nd:  +40 pts
    3: -20,   # 3rd:  -20 pts
    4: -50,   # 4th:  -50 pts
}

FORFEIT_PENALTY_DELTA = -50


def score_delta_for_placement(total_players: int, placement: int, forfeited: bool = False) -> int:
    if forfeited:
        return FORFEIT_PENALTY_DELTA
    if total_players <= 2:
        return POINTS_BY_PLACEMENT_2P.get(placement, -40)
    if total_players == 3:
        return POINTS_BY_PLACEMENT_3P.get(placement, -40)
    return POINTS_BY_PLACEMENT_4P.get(placement, -50)


def rank_tier_for_points(points: int) -> dict:
    """Return decorative competitive tier badge based on current score."""
    p = max(0, int(points or 0))
    if p >= ORGANIZATION_GIFT_TARGET_POINTS:
        return {"name": "Champion", "slug": "champion", "color": "#b45309", "bg": "#fef3c7", "next_target": p}
    if p >= 750:
        return {"name": "Diamond", "slug": "diamond", "color": "#0369a1", "bg": "#e0f2fe", "next_target": 1000}
    if p >= 500:
        return {"name": "Gold", "slug": "gold", "color": "#a16207", "bg": "#fef9c3", "next_target": 750}
    if p >= 250:
        return {"name": "Silver", "slug": "silver", "color": "#475569", "bg": "#f1f5f9", "next_target": 500}
    return {"name": "Bronze", "slug": "bronze", "color": "#9a3412", "bg": "#ffedd5", "next_target": 250}


def scoring_summary_rows() -> list[dict]:
    return [
        {"mode": "2-Player Match", "rank": "1st (Winner)", "delta": "+100 pts", "type": "win"},
        {"mode": "2-Player Match", "rank": "2nd (Loss)", "delta": "-40 pts", "type": "loss"},
        {"mode": "4-Player Match", "rank": "1st (Winner)", "delta": "+100 pts", "type": "win"},
        {"mode": "4-Player Match", "rank": "2nd Place", "delta": "+40 pts", "type": "win"},
        {"mode": "4-Player Match", "rank": "3rd Place", "delta": "-20 pts", "type": "loss"},
        {"mode": "4-Player Match", "rank": "4th (Last)", "delta": "-50 pts", "type": "loss"},
        {"mode": "Fair-Play Penalty", "rank": "Forfeit / Abandon", "delta": "-50 pts", "type": "loss"},
    ]
