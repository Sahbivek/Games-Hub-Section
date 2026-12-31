from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import SecurityAuditLog, VerificationOTP
from accounts.security import (
    generate_otp_code,
    hash_otp_code,
    is_login_locked,
    record_failed_login,
    validate_standard_email,
)

from .engine import (
    GOAL,
    YARD,
    apply_forfeit,
    apply_move,
    apply_roll,
    create_initial_state,
)
from .models import (
    LudoGame,
    LudoPointTransaction,
    LudoSeat,
    OrganizationGiftClaim,
    get_or_create_ludo_profile,
)
from .scoring import ORGANIZATION_GIFT_TARGET_POINTS

Player = get_user_model()


class SecurityAuthTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_standard_email_validation_accepts_good_formats(self):
        self.assertEqual(
            validate_standard_email("  Alice.Smith@Gmail.COM "),
            "alice.smith@gmail.com",
        )
        self.assertEqual(
            validate_standard_email("player_01@company.org"),
            "player_01@company.org",
        )

    def test_standard_email_blocks_disposable_and_invalid(self):
        for bad in ["fake@mailinator.com", "temp@yopmail.com", "bad..dot@gmail.com", ".start@gmail.com", "notanemail"]:
            with self.assertRaises(ValidationError):
                validate_standard_email(bad)

    def test_brute_force_lockout_after_five_failures(self):
        ip = "127.0.0.1"
        ident = "alice.smith@gmail.com"
        for i in range(4):
            attempts, locked = record_failed_login(ip, ident)
            self.assertEqual(attempts, i + 1)
            self.assertFalse(locked)
        attempts, locked = record_failed_login(ip, ident)
        self.assertEqual(attempts, 5)
        self.assertTrue(locked)
        is_locked, remaining = is_login_locked(ip, ident)
        self.assertTrue(is_locked)
        self.assertGreater(remaining, 0)

    def test_otp_verification_flow(self):
        user = Player.objects.create_user(
            username="VerifyTester",
            email="verify.tester@gmail.com",
            password="StrongPassword!99",
            country="NP",
        )
        client = Client()
        client.force_login(user)

        # Send OTP
        res = client.post(reverse("accounts:verify_contact"), {"action": "send_otp", "channel": "email"}, follow=True)
        self.assertEqual(res.status_code, 200)
        otp = VerificationOTP.objects.filter(player=user, channel="email", consumed=False).first()
        self.assertIsNotNone(otp)

        # Replace with known code hash to test verification
        code = generate_otp_code()
        otp.code_hash = hash_otp_code(code, otp.salt)
        otp.save(update_fields=["code_hash"])

        res2 = client.post(
            reverse("accounts:verify_contact"),
            {"action": "verify_otp", "channel": "email", "code": code},
            follow=True,
        )
        self.assertEqual(res2.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.email_verified)
        self.assertTrue(user.is_contact_verified)
        self.assertTrue(SecurityAuditLog.objects.filter(player=user, event="otp_verified").exists())


class LudoEngineTests(TestCase):
    def test_yard_exit_on_six_and_extra_turn(self):
        state = create_initial_state(["red", "yellow"])
        # Rolling 3 with all in yard -> no moves, turn passes to yellow
        state, ev = apply_roll(state, "red", dice_value=3)
        self.assertEqual(ev["type"], "no_moves")
        self.assertEqual(state["turn_index"], 1)

        # Yellow rolls 6 -> can move out of yard
        state, ev = apply_roll(state, "yellow", dice_value=6)
        self.assertEqual(ev["type"], "rolled")
        self.assertEqual(state["legal_tokens"], [0, 1, 2, 3])
        state, ev = apply_move(state, "yellow", 0)
        self.assertEqual(state["tokens"]["yellow"][0], 0)
        self.assertEqual(state["turn_index"], 1)  # extra turn!
        self.assertEqual(state["phase"], "roll")

    def test_three_consecutive_sixes_forfeits_turn(self):
        state = create_initial_state(["red", "yellow"])
        state, _ = apply_roll(state, "red", dice_value=6)
        state, _ = apply_move(state, "red", 0)
        state, _ = apply_roll(state, "red", dice_value=6)
        state, _ = apply_move(state, "red", 0)
        state, ev = apply_roll(state, "red", dice_value=6)
        self.assertEqual(ev["type"], "three_sixes")
        self.assertEqual(state["turn_index"], 1)

    def test_capture_sends_opponent_home_and_grants_extra_roll(self):
        state = create_initial_state(["red", "yellow"])
        # Red token at rel_pos=1 (abs=1), Yellow token at rel_pos=27 ((26+27)%52=1) -> non-safe!
        state["tokens"]["red"][0] = 0
        state["tokens"]["yellow"][0] = 27
        state, _ = apply_roll(state, "red", dice_value=1)
        state, ev = apply_move(state, "red", 0)
        self.assertEqual(ev["type"], "capture")
        self.assertEqual(state["tokens"]["yellow"][0], YARD)
        self.assertEqual(state["captures"]["red"], 1)
        self.assertEqual(state["phase"], "roll")
        self.assertEqual(state["turn_index"], 0)

    def test_exact_goal_finish_and_win(self):
        state = create_initial_state(["red", "yellow"])
        state["tokens"]["red"] = [GOAL, GOAL, GOAL, 53]
        state, _ = apply_roll(state, "red", dice_value=5)  # overshoot blocked
        self.assertEqual(state["turn_index"], 1)
        state["turn_index"] = 0
        state["phase"] = "roll"
        state, _ = apply_roll(state, "red", dice_value=3)  # exact win!
        state, ev = apply_move(state, "red", 3)
        self.assertEqual(ev["type"], "win")
        self.assertEqual(state["phase"], "finished")
        self.assertEqual(state["finish_order"], ["red", "yellow"])

    def test_forfeit_finishes_two_player_match(self):
        state = create_initial_state(["red", "yellow"])
        state, ev = apply_forfeit(state, "red")
        self.assertTrue(ev["match_over"])
        self.assertEqual(state["finish_order"], ["yellow", "red"])


class LudoScoringAndGiftTests(TestCase):
    def setUp(self):
        self.p1 = Player.objects.create_user(
            username="PlayerOne",
            email="player.one@gmail.com",
            password="SafePassword!123",
            country="NP",
            email_verified=True,
        )
        self.p2 = Player.objects.create_user(
            username="PlayerTwo",
            email="player.two@gmail.com",
            password="SafePassword!123",
            country="IN",
            email_verified=True,
        )

    def test_unauthenticated_user_redirected_from_online_ludo(self):
        client = Client()
        res = client.post(reverse("ludo:quick_match"), {"mode": "2p"})
        self.assertEqual(res.status_code, 302)
        self.assertIn("/accounts/login/", res.url)

        res2 = client.get(reverse("ludo:rewards"))
        self.assertEqual(res2.status_code, 302)
        self.assertIn("/accounts/login/", res2.url)

    def test_match_settlement_awards_win_loss_and_prevents_double_settlement(self):
        game = LudoGame.objects.create(mode="2p", created_by=self.p1)
        LudoSeat.objects.create(game=game, player=self.p1, color="red", seat_order=0)
        LudoSeat.objects.create(game=game, player=self.p2, color="yellow", seat_order=1)
        self.assertTrue(game.start_if_full())

        # Give p2 some starting points so loss deduction (-40) is observable
        p2_prof = get_or_create_ludo_profile(self.p2)
        p2_prof.apply_point_delta(120, reason="Prior win bonus", tx_type="win")

        state = game.board_state
        state["finish_order"] = ["red", "yellow"]
        state["phase"] = "finished"
        game.board_state = state
        game.status = "finished"
        game.save(update_fields=["board_state", "status"])

        results = game.settle_match_points()
        self.assertEqual(len(results), 2)

        # Calling twice must be a no-op
        second = game.settle_match_points()
        self.assertEqual(second, [])

        p1_prof = get_or_create_ludo_profile(self.p1)
        p2_prof.refresh_from_db()
        self.assertEqual(p1_prof.points, 100)
        self.assertEqual(p1_prof.wins, 1)
        self.assertEqual(p2_prof.points, 80)  # 120 - 40
        self.assertEqual(p2_prof.losses, 1)

    def test_thousand_point_organization_gift_claim_requires_verified_contact(self):
        unverified = Player.objects.create_user(
            username="UnverifiedUser",
            email="unverified.user@gmail.com",
            password="SafePassword!123",
            country="US",
            email_verified=False,
        )
        uprof = get_or_create_ludo_profile(unverified)
        uprof.apply_point_delta(ORGANIZATION_GIFT_TARGET_POINTS, reason="Test score", tx_type="admin_adjust")

        client = Client()
        client.force_login(unverified)
        res = client.post(reverse("ludo:rewards"), {"delivery_note": "Desk 4"}, follow=False)
        self.assertEqual(res.status_code, 302)
        self.assertIn(reverse("accounts:verify_contact"), res.url)
        self.assertEqual(OrganizationGiftClaim.objects.count(), 0)

        # Verified user at 1000 points succeeds!
        p1_prof = get_or_create_ludo_profile(self.p1)
        p1_prof.apply_point_delta(ORGANIZATION_GIFT_TARGET_POINTS, reason="Tournament points", tx_type="admin_adjust")
        client.force_login(self.p1)
        res2 = client.post(reverse("ludo:rewards"), {"delivery_note": "HQ Office"}, follow=True)
        self.assertEqual(res2.status_code, 200)
        p1_prof.refresh_from_db()
        self.assertEqual(p1_prof.points, 0)
        self.assertEqual(p1_prof.total_gifts_claimed, 1)
        self.assertEqual(OrganizationGiftClaim.objects.filter(player=self.p1).count(), 1)
        self.assertTrue(LudoPointTransaction.objects.filter(player=self.p1, tx_type="gift_redeem").exists())

    def test_ludo_pages_render_cleanly(self):
        client = Client()
        for name in ["ludo:lobby", "ludo:bot", "ludo:leaderboard", "ludo:rules"]:
            resp = client.get(reverse(name))
            self.assertEqual(resp.status_code, 200, f"Failed rendering {name}")
        client.force_login(self.p1)
        for name in ["ludo:lobby", "ludo:rewards", "accounts:verify_contact"]:
            resp = client.get(reverse(name))
            self.assertEqual(resp.status_code, 200, f"Failed rendering authenticated {name}")

    def test_separate_domain_routing_ludo_nepal_vs_chess(self):
        client = Client()
        # Ludo Nepal domain serves Ludo Nepal directly at "/"
        ludo_root = client.get("/", HTTP_HOST="ludo-nepal.onrender.com")
        self.assertEqual(ludo_root.status_code, 200)
        self.assertContains(ludo_root, "Ludo<span class=\"brand-accent\" style=\"color:#fbbf24;\">Nepal</span>")
        self.assertNotContains(ludo_root, "Play Chess Online")

        # ChessArena domain serves ChessArena directly at "/"
        chess_root = client.get("/", HTTP_HOST="games-hub-section-1.onrender.com")
        self.assertEqual(chess_root.status_code, 200)
        self.assertContains(chess_root, "ChessArena")
        self.assertContains(chess_root, "Play Chess Online")

        # Any /ludo/ route also displays Ludo Nepal branding instead of ChessArena
        ludo_path = client.get("/ludo/", HTTP_HOST="games-hub-section-1.onrender.com")
        self.assertEqual(ludo_path.status_code, 200)
        self.assertContains(ludo_path, "Ludo<span class=\"brand-accent\" style=\"color:#fbbf24;\">Nepal</span>")
        self.assertNotContains(ludo_path, "<span>Chess<span class=\"brand-accent\">Arena</span></span>")
