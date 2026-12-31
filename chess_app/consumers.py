import json
import random

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.db import transaction
from django.utils import timezone

from accounts.models import Player

from .engine import (
    apply_move,
    calculate_elo,
    get_captured_and_material,
    get_check_square,
    get_legal_moves_map,
)
from .models import ChatMessage, ChessGame, ChessMove, MatchmakingTicket


def _serialize_player(player):
    if not player:
        return None
    return player.to_public_dict()


def _serialize_game_state(game: ChessGame, viewer_id=None):
    w_left, b_left = game.get_effective_clocks()
    cap = get_captured_and_material(game.fen)
    check_sq = get_check_square(game.fen)
    legal_moves = get_legal_moves_map(game.fen) if game.status == "active" else {}

    viewer_color = None
    if viewer_id:
        if game.white_player_id == viewer_id:
            viewer_color = "w"
        elif game.black_player_id == viewer_id:
            viewer_color = "b"

    chats = list(
        game.chat_messages.select_related("sender").order_by("created_at")[:80]
    )
    chat_list = [
        {
            "id": m.id,
            "sender": m.sender.username if m.sender else "System",
            "country": m.sender.country if m.sender else "",
            "text": m.text,
            "is_system": m.is_system,
            "time": m.created_at.strftime("%H:%M"),
        }
        for m in chats
    ]

    return {
        "code": game.code,
        "status": game.status,
        "result": game.result,
        "result_reason": game.result_reason,
        "reason_label": game.reason_label,
        "winner_id": game.winner_id,
        "winner_username": game.winner.username if game.winner else None,
        "fen": game.fen,
        "turn": game.current_turn,
        "moves_san": game.moves_san,
        "moves_uci": game.moves_uci,
        "move_count": game.move_count,
        "last_move_uci": game.last_move_uci,
        "check_square": check_sq,
        "legal_moves": legal_moves,
        "captured": cap,
        "white": _serialize_player(game.white_player),
        "black": _serialize_player(game.black_player),
        "time_control_seconds": game.time_control_seconds,
        "increment_seconds": game.increment_seconds,
        "time_control_label": game.time_control_label,
        "time_category": game.time_category,
        "white_time_left": w_left,
        "black_time_left": b_left,
        "white_rating_before": game.white_rating_before,
        "black_rating_before": game.black_rating_before,
        "white_rating_change": game.white_rating_change,
        "black_rating_change": game.black_rating_change,
        "draw_offer_by_id": game.draw_offer_by_id,
        "rematch_offer_by_id": game.rematch_offer_by_id,
        "rematch_game_code": game.rematch_game_code,
        "is_private": game.is_private,
        "viewer_color": viewer_color,
        "server_time_ms": int(timezone.now().timestamp() * 1000),
        "chat": chat_list,
    }


def _finish_game_atomic(game: ChessGame, result: str, reason: str, winner_color=None):
    """
    Finalize game, compute ELO changes, and update both players' W/L/D counters.
    Must be called inside transaction.atomic().
    """
    if game.status == "finished":
        return game

    now = timezone.now()
    game.status = "finished"
    game.result = result
    game.result_reason = reason
    game.finished_at = now
    game.draw_offer_by = None

    white = Player.objects.select_for_update().filter(pk=game.white_player_id).first() if game.white_player_id else None
    black = Player.objects.select_for_update().filter(pk=game.black_player_id).first() if game.black_player_id else None

    if winner_color == "w" and white:
        game.winner = white
        score_w = 1.0
    elif winner_color == "b" and black:
        game.winner = black
        score_w = 0.0
    else:
        game.winner = None
        score_w = 0.5

    if white and black and game.is_rated and reason != "aborted":
        w_before = white.rating
        b_before = black.rating
        new_w, new_b, delta_w, delta_b = calculate_elo(w_before, b_before, score_w)
        game.white_rating_before = w_before
        game.black_rating_before = b_before
        game.white_rating_change = delta_w
        game.black_rating_change = delta_b

        if score_w == 1.0:
            white.record_result("win", new_w)
            black.record_result("loss", new_b)
        elif score_w == 0.0:
            white.record_result("loss", new_w)
            black.record_result("win", new_b)
        else:
            white.record_result("draw", new_w)
            black.record_result("draw", new_b)

    game.save()

    # System chat announcement
    if winner_color == "w" and white:
        msg = f"{white.username} won by {game.reason_label} ({result})."
    elif winner_color == "b" and black:
        msg = f"{black.username} won by {game.reason_label} ({result})."
    else:
        msg = f"Game drawn by {game.reason_label} ({result})."
    ChatMessage.objects.create(game=game, sender=None, text=msg, is_system=True)
    return game


class GameConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.code = self.scope["url_route"]["kwargs"]["code"].upper()
        self.group_name = f"game_{self.code}"
        self.user = self.scope.get("user")
        self.user_id = self.user.id if (self.user and self.user.is_authenticated) else None

        exists = await self._game_exists()
        if not exists:
            await self.close(code=4004)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        if self.user_id:
            await self._touch_last_seen(self.user_id)

        state = await self._get_state(self.user_id)
        await self.send_json({"type": "game_state", "state": state})

        # Notify room of presence / possible newly joined player
        if self.user_id:
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "presence_event",
                    "username": self.user.username,
                    "user_id": self.user_id,
                    "online": True,
                },
            )

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            if getattr(self, "user_id", None):
                await self.channel_layer.group_send(
                    self.group_name,
                    {
                        "type": "presence_event",
                        "username": self.user.username,
                        "user_id": self.user_id,
                        "online": False,
                    },
                )
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        action = content.get("action")

        if action == "ping":
            await self.send_json(
                {
                    "type": "pong",
                    "client_ts": content.get("client_ts"),
                    "server_time_ms": int(timezone.now().timestamp() * 1000),
                }
            )
            return

        if action == "sync":
            state = await self._get_state(self.user_id)
            await self.send_json({"type": "game_state", "state": state})
            return

        if not self.user_id:
            await self.send_json({"type": "error", "message": "Please log in to play."})
            return

        await self._touch_last_seen(self.user_id)

        if action == "move":
            from_sq = (content.get("from") or "").lower().strip()
            to_sq = (content.get("to") or "").lower().strip()
            promotion = content.get("promotion")
            ok, payload = await self._process_move(from_sq, to_sq, promotion)
            if not ok:
                await self.send_json({"type": "move_rejected", "message": payload, "state": await self._get_state(self.user_id)})
                return
            await self.channel_layer.group_send(
                self.group_name,
                {"type": "broadcast_state", "event": "move_made", "meta": payload},
            )
            return

        if action == "resign":
            ok, info = await self._process_resign()
            if ok:
                await self.channel_layer.group_send(
                    self.group_name,
                    {"type": "broadcast_state", "event": "game_over", "meta": info},
                )
            return

        if action == "claim_timeout":
            ok, info = await self._process_timeout()
            if ok:
                await self.channel_layer.group_send(
                    self.group_name,
                    {"type": "broadcast_state", "event": "game_over", "meta": info},
                )
            return

        if action == "offer_draw":
            ok = await self._process_draw_offer()
            if ok:
                await self.channel_layer.group_send(
                    self.group_name,
                    {
                        "type": "broadcast_state",
                        "event": "draw_offered",
                        "meta": {"by_id": self.user_id, "by_username": self.user.username},
                    },
                )
            return

        if action == "accept_draw":
            ok = await self._process_draw_accept()
            if ok:
                await self.channel_layer.group_send(
                    self.group_name,
                    {"type": "broadcast_state", "event": "game_over", "meta": {"reason": "draw_agreement"}},
                )
            return

        if action == "decline_draw":
            ok = await self._process_draw_decline()
            if ok:
                await self.channel_layer.group_send(
                    self.group_name,
                    {
                        "type": "broadcast_state",
                        "event": "draw_declined",
                        "meta": {"by_username": self.user.username},
                    },
                )
            return

        if action == "chat":
            text = (content.get("text") or "").strip()[:240]
            if text:
                msg = await self._save_chat(text)
                if msg:
                    await self.channel_layer.group_send(
                        self.group_name,
                        {"type": "chat_event", "message": msg},
                    )
            return

        if action == "rematch_offer":
            ok, rematch_code = await self._process_rematch_offer()
            if ok:
                if rematch_code:
                    await self.channel_layer.group_send(
                        self.group_name,
                        {"type": "rematch_created_event", "rematch_code": rematch_code},
                    )
                else:
                    await self.channel_layer.group_send(
                        self.group_name,
                        {
                            "type": "broadcast_state",
                            "event": "rematch_offered",
                            "meta": {"by_id": self.user_id, "by_username": self.user.username},
                        },
                    )
            return

    # --- Group event handlers ---
    async def broadcast_state(self, event):
        state = await self._get_state(self.user_id)
        await self.send_json(
            {
                "type": event["event"],
                "meta": event.get("meta", {}),
                "state": state,
            }
        )

    async def chat_event(self, event):
        await self.send_json({"type": "chat_message", "message": event["message"]})

    async def presence_event(self, event):
        await self.send_json(
            {
                "type": "presence",
                "user_id": event["user_id"],
                "username": event["username"],
                "online": event["online"],
            }
        )

    async def rematch_created_event(self, event):
        await self.send_json(
            {
                "type": "rematch_created",
                "rematch_code": event["rematch_code"],
                "url": f"/game/{event['rematch_code']}/",
            }
        )

    async def player_joined_event(self, event):
        state = await self._get_state(self.user_id)
        await self.send_json({"type": "player_joined", "state": state})

    # --- Database helpers ---
    @database_sync_to_async
    def _game_exists(self):
        return ChessGame.objects.filter(code=self.code).exists()

    @database_sync_to_async
    def _touch_last_seen(self, user_id):
        Player.objects.filter(pk=user_id).update(last_seen=timezone.now())

    @database_sync_to_async
    def _get_state(self, viewer_id):
        game = ChessGame.objects.select_related(
            "white_player", "black_player", "winner"
        ).get(code=self.code)
        return _serialize_game_state(game, viewer_id=viewer_id)

    @database_sync_to_async
    def _process_move(self, from_sq, to_sq, promotion):
        with transaction.atomic():
            game = ChessGame.objects.select_for_update().select_related(
                "white_player", "black_player"
            ).get(code=self.code)

            if game.status != "active":
                return False, "Game is not active."

            turn = game.current_turn
            if turn == "w" and game.white_player_id != self.user_id:
                return False, "Not your turn."
            if turn == "b" and game.black_player_id != self.user_id:
                return False, "Not your turn."

            now = timezone.now()

            # Deduct elapsed time (clocks start running after the first move is made)
            w_left = float(game.white_time_left)
            b_left = float(game.black_time_left)
            if game.time_control_seconds > 0 and game.turn_started_at and game.move_count > 0:
                elapsed = max(0.0, (now - game.turn_started_at).total_seconds())
                if turn == "w":
                    w_left -= elapsed
                    if w_left <= 0:
                        game.white_time_left = 0
                        _finish_game_atomic(game, "0-1", "timeout", winner_color="b")
                        return True, {"timeout": True, "winner_color": "b"}
                    w_left += game.increment_seconds
                else:
                    b_left -= elapsed
                    if b_left <= 0:
                        game.black_time_left = 0
                        _finish_game_atomic(game, "1-0", "timeout", winner_color="w")
                        return True, {"timeout": True, "winner_color": "w"}
                    b_left += game.increment_seconds

            ok, res = apply_move(game.fen, game.moves_uci, from_sq, to_sq, promotion)
            if not ok:
                return False, res

            game.fen = res["fen"]
            moves_san = list(game.moves_san)
            moves_uci = list(game.moves_uci)
            moves_san.append(res["san"])
            moves_uci.append(res["uci"])
            game.moves_san = moves_san
            game.moves_uci = moves_uci
            game.last_move_uci = res["uci"]
            game.move_count = len(moves_uci)
            game.white_time_left = round(max(0.0, w_left), 2)
            game.black_time_left = round(max(0.0, b_left), 2)
            game.turn_started_at = now
            game.draw_offer_by = None

            ChessMove.objects.create(
                game=game,
                ply=game.move_count,
                uci=res["uci"],
                san=res["san"],
                fen_after=res["fen"],
                moved_by_id=self.user_id,
                time_left_after=game.white_time_left if turn == "w" else game.black_time_left,
            )

            if res["is_game_over"]:
                winner_color = None
                if res["result"] == "1-0":
                    winner_color = "w"
                elif res["result"] == "0-1":
                    winner_color = "b"
                _finish_game_atomic(game, res["result"], res["reason"], winner_color=winner_color)
            else:
                game.save()

            return True, {
                "uci": res["uci"],
                "san": res["san"],
                "is_capture": res["is_capture"],
                "is_castle": res["is_castle"],
                "is_check": res["is_check"],
                "is_checkmate": res["is_checkmate"],
                "is_game_over": res["is_game_over"],
            }

    @database_sync_to_async
    def _process_resign(self):
        with transaction.atomic():
            game = ChessGame.objects.select_for_update().get(code=self.code)
            if game.status != "active":
                return False, {}
            if game.white_player_id == self.user_id:
                _finish_game_atomic(game, "0-1", "resignation", winner_color="b")
                return True, {"reason": "resignation", "winner_color": "b"}
            if game.black_player_id == self.user_id:
                _finish_game_atomic(game, "1-0", "resignation", winner_color="w")
                return True, {"reason": "resignation", "winner_color": "w"}
            return False, {}

    @database_sync_to_async
    def _process_timeout(self):
        with transaction.atomic():
            game = ChessGame.objects.select_for_update().get(code=self.code)
            if game.status != "active" or game.time_control_seconds == 0 or game.move_count == 0:
                return False, {}
            w_left, b_left = game.get_effective_clocks()
            if game.current_turn == "w" and w_left <= 0.15:
                game.white_time_left = 0.0
                _finish_game_atomic(game, "0-1", "timeout", winner_color="b")
                return True, {"reason": "timeout", "winner_color": "b"}
            if game.current_turn == "b" and b_left <= 0.15:
                game.black_time_left = 0.0
                _finish_game_atomic(game, "1-0", "timeout", winner_color="w")
                return True, {"reason": "timeout", "winner_color": "w"}
            return False, {}

    @database_sync_to_async
    def _process_draw_offer(self):
        with transaction.atomic():
            game = ChessGame.objects.select_for_update().get(code=self.code)
            if game.status != "active":
                return False
            if self.user_id not in (game.white_player_id, game.black_player_id):
                return False
            game.draw_offer_by_id = self.user_id
            game.save(update_fields=["draw_offer_by"])
            ChatMessage.objects.create(
                game=game,
                sender=None,
                text=f"{self.user.username} offered a draw.",
                is_system=True,
            )
            return True

    @database_sync_to_async
    def _process_draw_accept(self):
        with transaction.atomic():
            game = ChessGame.objects.select_for_update().get(code=self.code)
            if game.status != "active" or not game.draw_offer_by_id:
                return False
            if self.user_id not in (game.white_player_id, game.black_player_id):
                return False
            if game.draw_offer_by_id == self.user_id:
                return False
            _finish_game_atomic(game, "1/2-1/2", "draw_agreement", winner_color=None)
            return True

    @database_sync_to_async
    def _process_draw_decline(self):
        with transaction.atomic():
            game = ChessGame.objects.select_for_update().get(code=self.code)
            if game.status != "active" or not game.draw_offer_by_id:
                return False
            if self.user_id not in (game.white_player_id, game.black_player_id):
                return False
            game.draw_offer_by = None
            game.save(update_fields=["draw_offer_by"])
            return True

    @database_sync_to_async
    def _save_chat(self, text):
        game = ChessGame.objects.get(code=self.code)
        msg = ChatMessage.objects.create(game=game, sender_id=self.user_id, text=text, is_system=False)
        return {
            "id": msg.id,
            "sender": self.user.username,
            "country": self.user.country,
            "text": msg.text,
            "is_system": False,
            "time": msg.created_at.strftime("%H:%M"),
        }

    @database_sync_to_async
    def _process_rematch_offer(self):
        with transaction.atomic():
            game = ChessGame.objects.select_for_update().select_related(
                "white_player", "black_player"
            ).get(code=self.code)
            if game.status != "finished":
                return False, None
            if self.user_id not in (game.white_player_id, game.black_player_id):
                return False, None
            if game.rematch_game_code:
                return True, game.rematch_game_code

            if game.rematch_offer_by_id and game.rematch_offer_by_id != self.user_id:
                # Both agreed — swap colors and create new game immediately!
                new_white = game.black_player
                new_black = game.white_player
                new_game = ChessGame.objects.create(
                    creator=self.user,
                    white_player=new_white,
                    black_player=new_black,
                    status="active",
                    time_control_seconds=game.time_control_seconds,
                    increment_seconds=game.increment_seconds,
                    white_time_left=float(game.time_control_seconds),
                    black_time_left=float(game.time_control_seconds),
                    white_rating_before=new_white.rating if new_white else 1200,
                    black_rating_before=new_black.rating if new_black else 1200,
                    started_at=timezone.now(),
                    turn_started_at=timezone.now(),
                    is_private=game.is_private,
                )
                game.rematch_game_code = new_game.code
                game.save(update_fields=["rematch_game_code"])
                return True, new_game.code

            game.rematch_offer_by_id = self.user_id
            game.save(update_fields=["rematch_offer_by"])
            return True, None


class LobbyConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.user = self.scope.get("user")
        self.user_id = self.user.id if (self.user and self.user.is_authenticated) else None
        self.group_name = "lobby"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        if self.user_id:
            await self.channel_layer.group_add(f"user_{self.user_id}", self.channel_name)
            await self._touch_last_seen(self.user_id)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)
        if getattr(self, "user_id", None):
            await self._leave_queue(self.user_id)
            await self.channel_layer.group_discard(f"user_{self.user_id}", self.channel_name)

    async def receive_json(self, content, **kwargs):
        action = content.get("action")
        if not self.user_id:
            await self.send_json({"type": "error", "message": "Log in to join matchmaking."})
            return

        if action == "join_queue":
            try:
                tc = max(0, min(7200, int(content.get("time_control", 300))))
                inc = max(0, min(180, int(content.get("increment", 3))))
            except (TypeError, ValueError):
                await self.send_json({"type": "error", "message": "Invalid time control."})
                return
            game_code, opp_id = await self._join_or_match(self.user_id, tc, inc)
            if game_code:
                url = f"/game/{game_code}/"
                await self.send_json({"type": "match_found", "code": game_code, "url": url})
                await self.channel_layer.group_send(
                    f"user_{opp_id}",
                    {"type": "match_found_event", "code": game_code, "url": url},
                )
            else:
                await self.send_json(
                    {"type": "queue_joined", "time_control": tc, "increment": inc}
                )
        elif action == "leave_queue":
            await self._leave_queue(self.user_id)
            await self.send_json({"type": "queue_left"})

    async def match_found_event(self, event):
        await self.send_json({"type": "match_found", "code": event["code"], "url": event["url"]})

    async def challenge_event(self, event):
        await self.send_json(
            {
                "type": "challenge_received",
                "from_username": event["from_username"],
                "from_country": event["from_country"],
                "time_label": event["time_label"],
                "code": event["code"],
                "url": event["url"],
            }
        )

    @database_sync_to_async
    def _touch_last_seen(self, user_id):
        Player.objects.filter(pk=user_id).update(last_seen=timezone.now())

    @database_sync_to_async
    def _leave_queue(self, user_id):
        MatchmakingTicket.objects.filter(player_id=user_id).delete()

    @database_sync_to_async
    def _join_or_match(self, user_id, tc, inc):
        with transaction.atomic():
            MatchmakingTicket.objects.filter(player_id=user_id).delete()
            opponent_ticket = (
                MatchmakingTicket.objects.select_for_update()
                .select_related("player")
                .filter(time_control_seconds=tc, increment_seconds=inc)
                .exclude(player_id=user_id)
                .order_by("created_at")
                .first()
            )
            if opponent_ticket:
                opp = opponent_ticket.player
                me = Player.objects.get(pk=user_id)
                opponent_ticket.delete()
                players = [me, opp]
                random.shuffle(players)
                white, black = players
                game = ChessGame.objects.create(
                    creator=me,
                    white_player=white,
                    black_player=black,
                    status="active",
                    time_control_seconds=tc,
                    increment_seconds=inc,
                    white_time_left=float(tc),
                    black_time_left=float(tc),
                    white_rating_before=white.rating,
                    black_rating_before=black.rating,
                    started_at=timezone.now(),
                    turn_started_at=timezone.now(),
                    is_private=False,
                )
                return game.code, opp.id

            MatchmakingTicket.objects.create(
                player_id=user_id,
                time_control_seconds=tc,
                increment_seconds=inc,
            )
            return None, None
