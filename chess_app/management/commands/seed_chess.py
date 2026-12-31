import chess
from django.core.management.base import BaseCommand

from accounts.models import Player
from chess_app.models import Puzzle

VERIFIED_PUZZLES = [
    {
        "title": "Back Rank Mate in 1",
        "fen": "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1",
        "solution_uci": "e1e8",
        "rating": 800,
        "theme": "Back Rank Mate",
        "difficulty": "Easy",
        "hint": "The Black king is trapped behind its own pawns on the 8th rank.",
        "expect_mate": True,
    },
    {
        "title": "Scholar's Mate Finish",
        "fen": "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4",
        "solution_uci": "h5f7",
        "rating": 850,
        "theme": "Mate in 1",
        "difficulty": "Easy",
        "hint": "Attack the weak f7 pawn supported by your bishop on c4.",
        "expect_mate": True,
    },
    {
        "title": "Rook Ladder Checkmate",
        "fen": "4k3/R7/1R6/8/8/8/8/6K1 w - - 0 1",
        "solution_uci": "b6b8",
        "rating": 820,
        "theme": "Mate in 1",
        "difficulty": "Easy",
        "hint": "Your a7 rook cuts off the 7th rank—deliver checkmate on the 8th!",
        "expect_mate": True,
    },
    {
        "title": "Arabian Checkmate",
        "fen": "7k/8/5N2/8/8/8/8/6RK w - - 0 1",
        "solution_uci": "g1g8",
        "rating": 900,
        "theme": "Mate in 1",
        "difficulty": "Easy",
        "hint": "Your knight on f6 defends g8—checkmate the king in the corner!",
        "expect_mate": True,
    },
    {
        "title": "Queen Diagonal Mate",
        "fen": "6k1/5p2/6p1/6N1/8/8/6Q1/6K1 w - - 0 1",
        "solution_uci": "g2a8",
        "rating": 940,
        "theme": "Long Range Check",
        "difficulty": "Easy",
        "hint": "Swing your Queen to the 8th rank along the long diagonal!",
        "expect_mate": False,
    },
    {
        "title": "Smothered Corner Mate",
        "fen": "6rk/6pp/8/6N1/8/8/6PP/6K1 w - - 0 1",
        "solution_uci": "g5f7",
        "rating": 960,
        "theme": "Smothered Mate",
        "difficulty": "Easy",
        "hint": "The Black king is completely boxed in by its own rook and pawns!",
        "expect_mate": True,
    },
    {
        "title": "Royal Knight Fork",
        "fen": "r3k3/ppp2ppp/8/3N4/8/8/PPP2PPP/6K1 w - - 0 1",
        "solution_uci": "d5c7",
        "rating": 1000,
        "theme": "Fork",
        "difficulty": "Medium",
        "hint": "Leap your knight to fork the Black king and rook at the same time.",
        "expect_mate": False,
    },
    {
        "title": "Free Queen in Center",
        "fen": "r3k2r/ppp1pppp/2n5/3q4/8/2B5/PPP2PPP/3R2K1 w kq - 0 1",
        "solution_uci": "d1d5",
        "rating": 920,
        "theme": "Free Piece",
        "difficulty": "Easy",
        "hint": "Capture the undefended Black queen right in the middle of the board!",
        "expect_mate": False,
    },
]

DEMO_PLAYERS = [
    ("Magnus_NO", "magnus@demo.local", "+4790000001", "NO", 1850, 42, 8, 6, "#3b82f6"),
    ("Sagar_NP", "sagar@demo.local", "+9779800000001", "NP", 1620, 31, 14, 5, "#ef4444"),
    ("Aarav_IN", "aarav@demo.local", "+919800000001", "IN", 1580, 27, 13, 4, "#f97316"),
    ("Sophia_US", "sophia@demo.local", "+15550000001", "US", 1490, 22, 15, 3, "#8b5cf6"),
    ("Liam_GB", "liam@demo.local", "+447700900001", "GB", 1410, 18, 16, 4, "#14b8a6"),
    ("Yuki_JP", "yuki@demo.local", "+819000000001", "JP", 1360, 15, 12, 2, "#ec4899"),
]


class Command(BaseCommand):
    help = "Seed verified chess puzzles and optional demo players for leaderboard."

    def handle(self, *args, **options):
        created_puzzles = 0
        Puzzle.objects.all().delete()
        for p in VERIFIED_PUZZLES:
            data = dict(p)
            expect_mate = data.pop("expect_mate", False)
            board = chess.Board(data["fen"])
            mv = chess.Move.from_uci(data["solution_uci"])
            if mv not in board.legal_moves:
                self.stdout.write(self.style.WARNING(f"Skipping illegal puzzle: {data['title']}"))
                continue
            board.push(mv)
            if expect_mate and not board.is_checkmate():
                self.stdout.write(self.style.WARNING(f"Skipping non-mate puzzle: {data['title']}"))
                continue
            Puzzle.objects.create(**data)
            created_puzzles += 1
        self.stdout.write(self.style.SUCCESS(f"Seeded {created_puzzles} verified puzzles."))

        created_players = 0
        for username, email, phone, country, rating, wins, losses, draws, color in DEMO_PLAYERS:
            if not Player.objects.filter(username=username).exists():
                Player.objects.create_user(
                    username=username,
                    email=email,
                    phone_number=phone,
                    password="demo1234",
                    country=country,
                    rating=rating,
                    wins=wins,
                    losses=losses,
                    draws=draws,
                    avatar_color=color,
                    bio="ChessArena demo opponent — challenge me anytime!",
                )
                created_players += 1
        self.stdout.write(self.style.SUCCESS(f"Seeded {created_players} demo players (password: demo1234)."))
