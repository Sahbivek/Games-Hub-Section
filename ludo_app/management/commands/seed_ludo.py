from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Player
from ludo_app.models import LudoPointTransaction, LudoProfile

DEMO_STANDINGS = [
    ("Sagar_NP", 860, 11, 3, 18, 4, 5),
    ("Aarav_IN", 740, 9, 4, 15, 2, 4),
    ("Sophia_US", 620, 8, 5, 11, 1, 3),
    ("Magnus_NO", 510, 7, 4, 9, -1, 3),
    ("Liam_GB", 390, 5, 5, 7, 2, 2),
    ("Yuki_JP", 280, 4, 6, 6, -2, 2),
]


class Command(BaseCommand):
    help = "Seed realistic Ludo profiles across countries for the lobby & Country Cup leaderboard."

    @transaction.atomic
    def handle(self, *args, **options):
        created_count = 0
        for username, pts, wins, losses, captures, streak, best_streak in DEMO_STANDINGS:
            player = Player.objects.filter(username=username).first()
            if not player:
                continue
            profile, created = LudoProfile.objects.get_or_create(player=player)
            if created or profile.games_played == 0:
                profile.points = pts
                profile.highest_points_reached = max(profile.highest_points_reached, pts)
                profile.wins = wins
                profile.losses = losses
                profile.games_played = wins + losses
                profile.total_captures = captures
                profile.current_streak = streak
                profile.best_streak = best_streak
                profile.save()
                if not LudoPointTransaction.objects.filter(player=player).exists():
                    LudoPointTransaction.objects.create(
                        player=player,
                        tx_type="win",
                        delta=pts,
                        balance_after=pts,
                        reason="Verified Season Opening Standings",
                    )
                created_count += 1
                self.stdout.write(self.style.SUCCESS(f"Seeded {username} ({player.country}): {pts} pts"))
            else:
                self.stdout.write(f"Skipped {username} (already has match data)")
        self.stdout.write(self.style.SUCCESS(f"Done. Seeded {created_count} Ludo profile(s)."))
