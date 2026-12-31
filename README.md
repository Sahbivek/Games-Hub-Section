# ChessArena — Real-Time Online Chess (Django + Channels)

A fast, easy-to-use online chess platform built with **Django 6**, **Django Channels (Daphne ASGI WebSockets)**, and **python-chess**, featuring a Chess.com-inspired dark sidebar UI.

## Key Features

- **Login via Email or Mobile Number**: Custom `Player` model & `EmailOrPhoneBackend` let users register and log in using either an **email address**, **mobile number** (e.g. `+9779800000001`), or **username**.
- **Zero-Delay Online Play**: Real-time bidirectional **WebSockets** (`GameConsumer` + `LobbyConsumer`) sync every move, clock tick, check highlight, capture, chat message, draw offer, and rematch instantaneously with zero polling delay.
- **Full Legal Chess Rules (`python-chess`)**: Castling, en passant, pawn promotion picker, check, checkmate, stalemate, threefold repetition, 50-move rule, insufficient material, resign, and mutual draw offers.
- **Countries & Crisp Flags**: World country selector on signup & profile edit, displaying crisp country flags everywhere (game player bars, sidebar card, match history, leaderboard, and win/loss modal) with offline ISO badge fallback.
- **Won / Lost / Drawn & ELO System**: Automatic ELO calculation, win/loss/draw counters, win rate %, current & best streaks, dramatic Game Over modal, PGN download, and step-by-step move review.
- **Easy Ways to Connect 2 Players**:
  1. **Quick Match** (auto-pairs two online players in the same time control)
  2. **Challenge a Friend** by Email, Mobile Number, or Username
  3. **Create Private Room** & share the 6-character room code or invite link
- **Complete Sidebar Sections**:
  - **Play**: Online lobby, time controls (Bullet, Blitz, Rapid, Unlimited)
  - **Puzzles**: Interactive tactical chess puzzles with hints & streak counter
  - **Learn**: Piece guides, special rules, opening principles
  - **Train**: Instant offline Play vs Computer AI (Easy / Medium / Hard)
  - **Watch**: Live spectate ongoing games & review recent matches
  - **Community**: Global leaderboard filterable by country with direct Challenge buttons

## Quick Start

```bash
pip install -r requirements.txt
python manage.py makemigrations accounts chess_app
python manage.py migrate
python manage.py seed_chess
python manage.py runserver
```

Then open **http://127.0.0.1:8000/** in two browser tabs (or normal + incognito window) to test real-time 2-player chess!

> Because `daphne` is placed first in `INSTALLED_APPS`, `python manage.py runserver` automatically serves both **HTTP** and **WebSockets** with zero extra Redis configuration needed. For multi-worker production deployment, set `REDIS_URL=redis://localhost:6379/0`.

## Demo Accounts (Password: `demo1234`)

| Username | Email | Mobile Number | Country |
|----------|-------|---------------|---------|
| `Sagar_NP` | `sagar@demo.local` | `+9779800000001` | Nepal (`NP`) |
| `Aarav_IN` | `aarav@demo.local` | `+919800000001` | India (`IN`) |
| `Sophia_US` | `sophia@demo.local` | `+15550000001` | United States (`US`) |
| `Magnus_NO` | `magnus@demo.local` | `+4790000001` | Norway (`NO`) |
| `Liam_GB` | `liam@demo.local` | `+447700900001` | United Kingdom (`GB`) |
| `Yuki_JP` | `yuki@demo.local` | `+819000000001` | Japan (`JP`) |
