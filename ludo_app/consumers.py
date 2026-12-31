"""Authenticated, server-authoritative WebSocket consumers for Online Ludo."""

from __future__ import annotations

import json
import re
import time
from datetime import timedelta

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.db import transaction
from django.utils import timezone

from .engine import (
    TURN_TIMEOUT_SECONDS,
    apply_forfeit,
    apply_move,
    apply_roll,
    current_color,
)
from .models import LudoGame

ROOM_CODE_RE = re.compile(r"^[A-Za-z0-9]{4,12}$")


class LudoGameConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return

        code = (self.scope["url_route"]["kwargs"].get("code") or "").upper()
        if not ROOM_CODE_RE.match(code):
            await self.close(code=4404)
            return

        self.user = user
        self.code = code
        self.group_name = f"ludo_game_{code}"
        self._last_chat_ts = 0.0

        game_data = await self._get_game_state(code)
        if game_data is None:
            await self.close(code=4404)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        await self.send(
            text_data=json.dumps(
                {
                    "type": "state",
                    "game": game_data,
                    "your_user_id": user.id,
                }
            )
        )

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data or len(text_data) > 4096:
            return
        try:
            payload = json.loads(text_data)
        except json.JSONDecodeError:
            return

        action = payload.get("action")

        if action == "roll_dice":
            result = await self._handle_roll()
            await self._broadcast_result(result)
        elif action == "move_token":
            token_index = payload.get("token_index")
            if not isinstance(token_index, int) or token_index < 0 or token_index > 3:
                await self.send_error("Invalid token selection.")
                return
            result = await self._handle_move(token_index)
            await self._broadcast_result(result)
        elif action == "forfeit":
            result = await self._handle_forfeit()
            await self._broadcast_result(result)
        elif action == "chat":
            msg = str(payload.get("message") or "").strip()[:180]
            if not msg:
                return
            now = time.monotonic()
            if now - self._last_chat_ts < 0.8:
                await self.send_error("Slow down — wait a moment before sending another message.")
                return
            self._last_chat_ts = now
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "chat_event",
                    "username": self.user.username,
                    "user_id": self.user.id,
                    "message": msg,
                },
            )
        elif action == "sync":
            game_data = await self._get_game_state(self.code)
            if game_data:
                await self.send(
                    text_data=json.dumps({"type": "state", "game": game_data, "your_user_id": self.user.id})
                )

    async def send_error(self, message: str):
        await self.send(text_data=json.dumps({"type": "error", "message": message}))

    async def _broadcast_result(self, result: dict):
        if result.get("error"):
            await self.send_error(result["error"])
            return
        await self.channel_layer.group_send(
            self.group_name,
            {
                "type": "game_update",
                "game": result["game"],
                "event": result.get("event"),
                "settlement": result.get("settlement"),
            },
        )

    async def game_update(self, event):
        await self.send(
            text_data=json.dumps(
                {
                    "type": "update",
                    "game": event["game"],
                    "event": event.get("event"),
                    "settlement": event.get("settlement"),
                }
            )
        )

    async def chat_event(self, event):
        await self.send(
            text_data=json.dumps(
                {
                    "type": "chat",
                    "username": event["username"],
                    "user_id": event["user_id"],
                    "message": event["message"],
                }
            )
        )

    @database_sync_to_async
    def _get_game_state(self, code: str) -> dict | None:
        game = LudoGame.objects.filter(code=code).first()
        if not game:
            return None
        return game.serialize_for_client()

    @database_sync_to_async
    def _handle_roll(self) -> dict:
        with transaction.atomic():
            game = LudoGame.objects.select_for_update().filter(code=self.code).first()
            if not game:
                return {"error": "Game room not found."}
            if game.status != "active":
                return {"error": "This match is not active yet."}
            seat = game.seats.filter(player=self.user).first()
            if not seat or seat.forfeited:
                return {"error": "Only active seated players can roll the dice."}
            if current_color(game.board_state) != seat.color:
                return {"error": "It is not your turn."}
            try:
                new_state, event = apply_roll(game.board_state, seat.color)
            except ValueError as exc:
                return {"error": str(exc)}
            game.board_state = new_state
            game.turn_deadline = timezone.now() + timedelta(seconds=TURN_TIMEOUT_SECONDS)
            game.save(update_fields=["board_state", "turn_deadline"])
            return {"game": game.serialize_for_client(), "event": event, "settlement": None}

    @database_sync_to_async
    def _handle_move(self, token_index: int) -> dict:
        with transaction.atomic():
            game = LudoGame.objects.select_for_update().filter(code=self.code).first()
            if not game:
                return {"error": "Game room not found."}
            if game.status != "active":
                return {"error": "This match is not active."}
            seat = game.seats.filter(player=self.user).first()
            if not seat or seat.forfeited:
                return {"error": "Only active seated players can move tokens."}
            if current_color(game.board_state) != seat.color:
                return {"error": "It is not your turn."}
            try:
                new_state, event = apply_move(game.board_state, seat.color, token_index)
            except ValueError as exc:
                return {"error": str(exc)}
            game.board_state = new_state
            settlement = None
            if new_state.get("phase") == "finished":
                game.status = "finished"
                game.save(update_fields=["board_state", "status"])
                settlement = game.settle_match_points()
            else:
                game.turn_deadline = timezone.now() + timedelta(seconds=TURN_TIMEOUT_SECONDS)
                game.save(update_fields=["board_state", "turn_deadline"])
            return {"game": game.serialize_for_client(), "event": event, "settlement": settlement}

    @database_sync_to_async
    def _handle_forfeit(self) -> dict:
        with transaction.atomic():
            game = LudoGame.objects.select_for_update().filter(code=self.code).first()
            if not game or game.status != "active":
                return {"error": "Cannot forfeit right now."}
            seat = game.seats.filter(player=self.user).first()
            if not seat or seat.forfeited:
                return {"error": "You are not an active player in this match."}
            seat.forfeited = True
            seat.save(update_fields=["forfeited"])
            new_state, event = apply_forfeit(game.board_state, seat.color)
            game.board_state = new_state
            settlement = None
            if new_state.get("phase") == "finished":
                game.status = "finished"
                game.save(update_fields=["board_state", "status"])
                settlement = game.settle_match_points()
            else:
                game.turn_deadline = timezone.now() + timedelta(seconds=TURN_TIMEOUT_SECONDS)
                game.save(update_fields=["board_state", "turn_deadline"])
            return {"game": game.serialize_for_client(), "event": event, "settlement": settlement}
