from asgiref.sync import async_to_sync
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Player
from chess_app.engine import apply_move, calculate_elo
from chess_app.models import ChessGame, Puzzle
from chess_app.routing import websocket_urlpatterns


class AuthAndPagesTest(TestCase):
    def setUp(self):
        self.email_user = Player.objects.create_user(
            username="emailhero",
            email="hero@example.com",
            password="password123",
            country="NP",
        )
        self.phone_user = Player.objects.create_user(
            username="phonehero",
            phone_number="+919876543210",
            password="password123",
            country="IN",
        )
        Puzzle.objects.create(
            title="Test Mate",
            fen="6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1",
            solution_uci="e1e8",
            rating=800,
        )

    def test_login_by_email_and_mobile(self):
        c = Client()
        # Login by email
        r1 = c.post(reverse("accounts:login"), {"identifier": "hero@example.com", "password": "password123"})
        self.assertEqual(r1.status_code, 302)
        c.logout()

        # Login by mobile number with '+'
        r2 = c.post(reverse("accounts:login"), {"identifier": "+919876543210", "password": "password123"})
        self.assertEqual(r2.status_code, 302)
        c.logout()

        # Login by mobile number without '+'
        r3 = c.post(reverse("accounts:login"), {"identifier": "919876543210", "password": "password123"})
        self.assertEqual(r3.status_code, 302)

    def test_signup_requires_email_or_phone(self):
        c = Client()
        r = c.post(
            reverse("accounts:signup"),
            {
                "username": "nophone",
                "country": "US",
                "password1": "secret12",
                "password2": "secret12",
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Player.objects.filter(username="nophone").exists())

    def test_signup_with_mobile_only(self):
        c = Client()
        r = c.post(
            reverse("accounts:signup"),
            {
                "username": "mobileonly",
                "phone_number": "+9779812345678",
                "country": "NP",
                "password1": "ChessArena!9482",
                "password2": "ChessArena!9482",
            },
        )
        self.assertEqual(r.status_code, 302)
        u = Player.objects.get(username="mobileonly")
        self.assertEqual(u.country, "NP")
        self.assertEqual(u.phone_number, "+9779812345678")

    def test_all_pages_return_200(self):
        c = Client()
        urls = [
            "/",
            "/play/",
            "/train/",
            "/puzzles/",
            "/learn/",
            "/watch/",
            "/community/",
            "/help/",
            "/accounts/login/",
            "/accounts/signup/",
            "/accounts/player/emailhero/",
        ]
        for url in urls:
            resp = c.get(url)
            self.assertEqual(resp.status_code, 200, f"Failed for {url}")

        c.force_login(self.email_user)
        self.assertEqual(c.get("/accounts/profile/").status_code, 200)
        self.assertEqual(c.get("/play/").status_code, 200)

    def test_security_headers_and_search_auth(self):
        c = Client()
        resp = c.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Content-Security-Policy", resp.headers)
        self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(resp.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")
        self.assertIn("Permissions-Policy", resp.headers)

        # Unauthenticated requests to player search API (email/phone lookup) must redirect to login
        api_unauth = c.get(reverse("accounts:search_players_api"), {"q": "hero@example.com"})
        self.assertEqual(api_unauth.status_code, 302)

        c.force_login(self.email_user)
        api_auth = c.get(reverse("accounts:search_players_api"), {"q": "phonehero"})
        self.assertEqual(api_auth.status_code, 200)
        self.assertEqual(len(api_auth.json()["players"]), 1)

        # Render host must be allowed without DisallowedHost
        render_resp = c.get("/", HTTP_HOST="games-hub-section-1.onrender.com")
        self.assertEqual(render_resp.status_code, 200)
        body = render_resp.content.decode("utf-8")
        self.assertNotIn("Play Online Ludo", body)
        self.assertNotIn("1,000-Pt Gift", body)
        self.assertNotIn("Ludo Online", body)

        # ChessArena auth pages should not display Ludo copy
        login_body = c.get("/accounts/login/", HTTP_HOST="games-hub-section-1.onrender.com").content.decode("utf-8")
        self.assertNotIn("Ludo", login_body)
        signup_body = c.get("/accounts/signup/", HTTP_HOST="games-hub-section-1.onrender.com").content.decode("utf-8")
        self.assertNotIn("Ludo", signup_body)

        # Learn page renders interactive piece step guides
        learn_resp = c.get("/learn/", HTTP_HOST="games-hub-section-1.onrender.com")
        self.assertEqual(learn_resp.status_code, 200)
        self.assertIn(b"pieceGuidesGrid", learn_resp.content)

        # Legal moves map includes explicit step type flags
        from chess_app.engine import get_legal_moves_map
        lmap = get_legal_moves_map("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
        e1_moves = {m["to"]: m for m in lmap["e1"]}
        self.assertTrue(e1_moves["g1"]["is_castle"])
        self.assertTrue(e1_moves["c1"]["is_castle"])
        self.assertIn("is_en_passant", e1_moves["g1"])

    def test_challenge_by_mobile_number(self):
        c = Client()
        c.force_login(self.email_user)
        r = c.post(
            reverse("chess:challenge_player"),
            {"identifier": "+919876543210", "time_control": 300, "increment": 3},
        )
        self.assertEqual(r.status_code, 302)
        g = ChessGame.objects.first()
        self.assertIsNotNone(g)
        self.assertEqual(g.invited_player, self.phone_user)

    def test_direct_challenge_seat_restricted_to_invited_player(self):
        intruder = Player.objects.create_user(
            username="intruder",
            email="intruder@example.com",
            password="password123",
            country="US",
        )
        game = ChessGame.objects.create(
            creator=self.email_user,
            white_player=self.email_user,
            black_player=None,
            invited_player=self.phone_user,
            status="waiting",
            time_control_seconds=300,
            increment_seconds=0,
            white_time_left=300,
            black_time_left=300,
            is_private=True,
        )

        c = Client()
        c.force_login(intruder)
        resp = c.get(reverse("chess:game_room", args=[game.code]))
        self.assertEqual(resp.status_code, 200)
        game.refresh_from_db()
        self.assertEqual(game.status, "waiting")
        self.assertIsNone(game.black_player_id)
        self.assertTrue(resp.context["is_spectator"])

        c.force_login(self.phone_user)
        resp = c.get(reverse("chess:game_room", args=[game.code]))
        self.assertEqual(resp.status_code, 200)
        game.refresh_from_db()
        self.assertEqual(game.status, "active")
        self.assertEqual(game.black_player_id, self.phone_user.id)
        self.assertFalse(resp.context["is_spectator"])

    def test_elo_and_scholars_mate_engine(self):
        nw, nb, dw, db = calculate_elo(1200, 1200, 1.0)
        self.assertEqual(nw, 1216)
        self.assertEqual(nb, 1184)
        self.assertEqual(dw, 16)
        self.assertEqual(db, -16)

        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        uci = []
        for f, t in [("e2", "e4"), ("e7", "e5"), ("f1", "c4"), ("b8", "c6"), ("d1", "h5"), ("g8", "f6"), ("h5", "f7")]:
            ok, res = apply_move(fen, uci, f, t)
            self.assertTrue(ok, f"Move {f}{t} failed: {res}")
            fen = res["fen"]
            uci.append(res["uci"])
        self.assertTrue(res["is_checkmate"])
        self.assertTrue(res["is_game_over"])
        self.assertEqual(res["result"], "1-0")
        self.assertEqual(res["reason"], "checkmate")


class WebSocketRealtimeTest(TransactionTestCase):
    def test_two_player_realtime_checkmate(self):
        async def run():
            from channels.db import database_sync_to_async

            @database_sync_to_async
            def setup_game():
                w = Player.objects.create_user(username="ws_white", email="w@t.com", password="pw", country="NP")
                b = Player.objects.create_user(username="ws_black", phone_number="+9199999999", password="pw", country="IN")
                g = ChessGame.objects.create(
                    creator=w,
                    white_player=w,
                    black_player=b,
                    status="active",
                    time_control_seconds=300,
                    increment_seconds=0,
                    white_time_left=300,
                    black_time_left=300,
                    started_at=timezone.now(),
                    turn_started_at=timezone.now(),
                )
                return w, b, g

            w, b, g = await setup_game()
            app = URLRouter(websocket_urlpatterns)
            cw = WebsocketCommunicator(app, f"/ws/game/{g.code}/")
            cw.scope["user"] = w
            cb = WebsocketCommunicator(app, f"/ws/game/{g.code}/")
            cb.scope["user"] = b

            ok_w, _ = await cw.connect()
            ok_b, _ = await cb.connect()
            self.assertTrue(ok_w and ok_b)

            # Drain initial game_state + presence
            await cw.receive_json_from()
            await cb.receive_json_from()

            async def drain_until(comm, target_type):
                for _ in range(10):
                    msg = await comm.receive_json_from(timeout=3)
                    if msg.get("type") == target_type:
                        return msg
                raise AssertionError(f"Did not receive {target_type}")

            moves = [
                (cw, "f2", "f3"),
                (cb, "e7", "e5"),
                (cw, "g2", "g4"),
                (cb, "d8", "h4"),  # Fool's Mate!
            ]
            for comm, f, t in moves:
                await comm.send_json_to({"action": "move", "from": f, "to": t})
                mw = await drain_until(cw, "move_made")
                mb = await drain_until(cb, "move_made")
                self.assertEqual(mw["state"]["fen"], mb["state"]["fen"])

            # Verify Black won!
            @database_sync_to_async
            def reload_all():
                return (
                    ChessGame.objects.get(code=g.code),
                    Player.objects.get(pk=w.pk),
                    Player.objects.get(pk=b.pk),
                )

            g2, w2, b2 = await reload_all()
            self.assertEqual(g2.status, "finished")
            self.assertEqual(g2.result, "0-1")
            self.assertEqual(g2.result_reason, "checkmate")
            self.assertEqual(g2.winner_id, b2.id)
            self.assertEqual(b2.wins, 1)
            self.assertEqual(w2.losses, 1)
            self.assertGreater(b2.rating, 1200)
            self.assertLess(w2.rating, 1200)

            await cw.disconnect()
            await cb.disconnect()

        async_to_sync(run)()
