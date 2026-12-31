"""Server-authoritative Ludo rules engine with cryptographic CSPRNG dice."""

from __future__ import annotations

import secrets
from copy import deepcopy
from typing import Any

# Turn order clockwise around the board
COLORS = ["red", "green", "yellow", "blue"]

# For 2-player matches, place players diagonally opposite for fair symmetry
TWO_PLAYER_COLORS = ["red", "yellow"]

START_INDEX = {
    "red": 0,
    "green": 13,
    "yellow": 26,
    "blue": 39,
}

# 4 start squares + 4 star squares (8 safe squares total)
SAFE_ABS_SQUARES = frozenset({0, 8, 13, 21, 26, 34, 39, 47})

# Token relative progress values
YARD = -1
TRACK_LAST = 50      # 0..50 are on shared 52-cell outer loop (51 squares per player before home column)
HOME_COL_START = 51  # 51..55 are colored home column (5 cells)
GOAL = 56            # center finish triangle (exact roll required)
TOKENS_PER_PLAYER = 4
TURN_TIMEOUT_SECONDS = 30


def roll_csprng_dice() -> int:
    """Cryptographically secure fair die roll (1..6) generated strictly on the server."""
    return secrets.randbelow(6) + 1


def create_initial_state(seat_colors: list[str]) -> dict[str, Any]:
    """Initialize a fresh server-authoritative Ludo game state."""
    if not seat_colors or any(c not in COLORS for c in seat_colors):
        raise ValueError("Invalid seat colors.")
    return {
        "colors": list(seat_colors),
        "tokens": {c: [YARD] * TOKENS_PER_PLAYER for c in seat_colors},
        "turn_index": 0,
        "phase": "roll",  # "roll" | "move" | "finished"
        "last_dice": None,
        "consecutive_sixes": 0,
        "finish_order": [],  # list of colors in 1st, 2nd, 3rd, 4th order
        "captures": {c: 0 for c in seat_colors},
        "turns_taken": 0,
        "legal_tokens": [],
        "last_event": {
            "type": "start",
            "message": f"Match started! {seat_colors[0].title()} rolls first.",
        },
        "dice_history": [],
    }


def current_color(state: dict[str, Any]) -> str:
    return state["colors"][state["turn_index"]]


def abs_track_pos(color: str, rel_pos: int) -> int | None:
    """Convert a token's relative progress (0..50) into shared track index (0..51)."""
    if rel_pos < 0 or rel_pos > TRACK_LAST:
        return None
    return (START_INDEX[color] + rel_pos) % 52


def get_legal_moves(state: dict[str, Any], color: str, dice: int) -> list[int]:
    """Return list of token indices (0..3) that can legally move for `color` with `dice`."""
    if dice < 1 or dice > 6:
        return []
    tokens = state["tokens"][color]
    legal: list[int] = []
    for idx, pos in enumerate(tokens):
        if pos == GOAL:
            continue
        if pos == YARD:
            if dice == 6:
                legal.append(idx)
        else:
            if pos + dice <= GOAL:
                legal.append(idx)
    return legal


def _advance_turn(state: dict[str, Any]) -> None:
    """Move turn to the next color that has not yet finished all 4 tokens."""
    colors = state["colors"]
    finished = set(state["finish_order"])
    n = len(colors)
    for step in range(1, n + 1):
        nxt = (state["turn_index"] + step) % n
        if colors[nxt] not in finished:
            state["turn_index"] = nxt
            state["phase"] = "roll"
            state["consecutive_sixes"] = 0
            state["legal_tokens"] = []
            return
    state["phase"] = "finished"
    state["legal_tokens"] = []


def _check_match_completion(state: dict[str, Any]) -> bool:
    """Finalize match when only 1 active player remains (or all finished)."""
    colors = state["colors"]
    remaining = [c for c in colors if c not in state["finish_order"]]
    if len(remaining) <= 1:
        for c in remaining:
            state["finish_order"].append(c)
        state["phase"] = "finished"
        state["legal_tokens"] = []
        return True
    return False


def apply_roll(state: dict[str, Any], color: str, dice_value: int | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Apply a dice roll for `color`. Returns (new_state, event_info)."""
    new_state = deepcopy(state)
    if new_state["phase"] != "roll":
        raise ValueError("Cannot roll dice right now.")
    if current_color(new_state) != color:
        raise ValueError("It is not your turn to roll.")

    dice = dice_value if (dice_value is not None and 1 <= dice_value <= 6) else roll_csprng_dice()
    new_state["last_dice"] = dice
    new_state["turns_taken"] += 1
    new_state["dice_history"] = (new_state.get("dice_history", []) + [{"color": color, "value": dice}])[-20:]

    if dice == 6:
        new_state["consecutive_sixes"] += 1
    else:
        new_state["consecutive_sixes"] = 0

    # Three consecutive 6s forfeits the turn (standard anti-streak rule)
    if new_state["consecutive_sixes"] >= 3:
        event = {
            "type": "three_sixes",
            "color": color,
            "dice": dice,
            "message": f"{color.title()} rolled three 6s in a row — turn forfeited!",
        }
        new_state["last_event"] = event
        _advance_turn(new_state)
        return new_state, event

    legal = get_legal_moves(new_state, color, dice)
    if not legal:
        event = {
            "type": "no_moves",
            "color": color,
            "dice": dice,
            "message": f"{color.title()} rolled {dice} — no legal moves. Turn passed.",
        }
        new_state["last_event"] = event
        _advance_turn(new_state)
        return new_state, event

    new_state["phase"] = "move"
    new_state["legal_tokens"] = legal
    event = {
        "type": "rolled",
        "color": color,
        "dice": dice,
        "legal_tokens": legal,
        "message": f"{color.title()} rolled a {dice}! Select a highlighted token.",
    }
    new_state["last_event"] = event
    return new_state, event


def apply_move(state: dict[str, Any], color: str, token_index: int) -> tuple[dict[str, Any], dict[str, Any]]:
    """Apply a legal token move for `color`. Returns (new_state, event_info)."""
    new_state = deepcopy(state)
    if new_state["phase"] != "move":
        raise ValueError("Roll the dice before moving a token.")
    if current_color(new_state) != color:
        raise ValueError("It is not your turn to move.")
    if not isinstance(token_index, int) or token_index not in new_state["legal_tokens"]:
        raise ValueError("Illegal token move.")

    dice = new_state["last_dice"]
    tokens = new_state["tokens"][color]
    old_pos = tokens[token_index]
    new_pos = 0 if old_pos == YARD else old_pos + dice
    tokens[token_index] = new_pos

    captured_tokens: list[dict[str, Any]] = []
    reached_goal = new_pos == GOAL
    left_yard = old_pos == YARD

    # Check captures on non-safe outer track squares
    if 0 <= new_pos <= TRACK_LAST:
        dest_abs = abs_track_pos(color, new_pos)
        if dest_abs is not None and dest_abs not in SAFE_ABS_SQUARES:
            for opp_color in new_state["colors"]:
                if opp_color == color:
                    continue
                opp_tokens = new_state["tokens"][opp_color]
                for oi, opos in enumerate(opp_tokens):
                    if 0 <= opos <= TRACK_LAST and abs_track_pos(opp_color, opos) == dest_abs:
                        opp_tokens[oi] = YARD
                        new_state["captures"][color] = new_state["captures"].get(color, 0) + 1
                        captured_tokens.append({"color": opp_color, "token_index": oi})

    # Check if this color finished all 4 tokens
    finished_now = False
    if all(p == GOAL for p in tokens) and color not in new_state["finish_order"]:
        new_state["finish_order"].append(color)
        finished_now = True

    match_over = _check_match_completion(new_state)

    extra_turn = (not match_over) and (not finished_now) and (dice == 6 or bool(captured_tokens) or reached_goal)

    if match_over:
        winner = new_state["finish_order"][0]
        event_type = "win"
        message = f"🏆 {winner.title()} wins the match!"
    elif finished_now:
        place = len(new_state["finish_order"])
        event_type = "player_finished"
        message = f"{color.title()} finished all 4 tokens in #{place} place!"
        _advance_turn(new_state)
    elif captured_tokens:
        victim = captured_tokens[0]["color"].title()
        event_type = "capture"
        message = f"💥 {color.title()} captured {victim}'s token and earned an extra roll!"
        new_state["phase"] = "roll"
        new_state["legal_tokens"] = []
    elif reached_goal:
        event_type = "goal"
        message = f"★ {color.title()} brought a token home and earned an extra roll!"
        new_state["phase"] = "roll"
        new_state["legal_tokens"] = []
    elif left_yard:
        event_type = "exit_yard"
        message = f"{color.title()} entered the board! Extra roll for rolling 6."
        new_state["phase"] = "roll"
        new_state["legal_tokens"] = []
    elif extra_turn:
        event_type = "move_extra"
        message = f"{color.title()} moved +{dice} and rolls again for rolling 6!"
        new_state["phase"] = "roll"
        new_state["legal_tokens"] = []
    else:
        event_type = "move"
        message = f"{color.title()} moved token {token_index + 1} by {dice}."
        _advance_turn(new_state)

    event = {
        "type": event_type,
        "color": color,
        "token_index": token_index,
        "from_pos": old_pos,
        "to_pos": new_pos,
        "dice": dice,
        "captured": captured_tokens,
        "extra_turn": extra_turn,
        "finished_now": finished_now,
        "match_over": match_over,
        "message": message,
    }
    new_state["last_event"] = event
    return new_state, event


def apply_forfeit(state: dict[str, Any], color: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Forfeit a player from the match (places them last among unfinished players)."""
    new_state = deepcopy(state)
    if new_state["phase"] == "finished":
        return new_state, {"type": "already_finished", "message": "Game is already over."}

    colors = new_state["colors"]
    if color not in new_state["finish_order"]:
        # Forfeit puts the forfeiting player at the very end once game finishes
        remaining = [c for c in colors if c not in new_state["finish_order"] and c != color]
        if len(remaining) == 1:
            new_state["finish_order"].append(remaining[0])
            new_state["finish_order"].append(color)
            new_state["phase"] = "finished"
            new_state["legal_tokens"] = []
            event = {
                "type": "forfeit_win",
                "color": color,
                "winner": remaining[0],
                "match_over": True,
                "message": f"{color.title()} forfeited. 🏆 {remaining[0].title()} wins!",
            }
            new_state["last_event"] = event
            return new_state, event
        else:
            # In 3-4 player match, push them aside by adding to a forfeit tail
            tail = new_state.setdefault("forfeited", [])
            if color not in tail:
                tail.append(color)
            if current_color(new_state) == color:
                # Advance past forfeited color
                for step in range(1, len(colors) + 1):
                    nxt = (new_state["turn_index"] + step) % len(colors)
                    if colors[nxt] not in new_state["finish_order"] and colors[nxt] not in tail:
                        new_state["turn_index"] = nxt
                        new_state["phase"] = "roll"
                        new_state["legal_tokens"] = []
                        break
            active = [c for c in colors if c not in new_state["finish_order"] and c not in tail]
            if len(active) <= 1:
                new_state["finish_order"].extend(active)
                new_state["finish_order"].extend(reversed(tail))
                new_state["phase"] = "finished"
                new_state["legal_tokens"] = []
                event = {
                    "type": "forfeit_win",
                    "color": color,
                    "winner": new_state["finish_order"][0],
                    "match_over": True,
                    "message": f"{color.title()} forfeited. 🏆 {new_state['finish_order'][0].title()} wins!",
                }
            else:
                event = {
                    "type": "forfeit",
                    "color": color,
                    "match_over": False,
                    "message": f"{color.title()} forfeited the match.",
                }
            new_state["last_event"] = event
            return new_state, event
    return new_state, {"type": "noop", "message": "Already finished."}
