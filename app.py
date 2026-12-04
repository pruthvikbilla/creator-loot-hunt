import sqlite3
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)
DB_NAME = "loothunt.db"


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    # SQL Schema
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS games (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            creator TEXT NOT NULL,
            prize_name TEXT NOT NULL,
            description TEXT NOT NULL,
            image_url TEXT NOT NULL,
            secret_pin TEXT NOT NULL,
            clue TEXT NOT NULL,
            hint TEXT NOT NULL,
            max_attempts INTEGER DEFAULT 5,
            status TEXT DEFAULT 'ACTIVE',
            winner_username TEXT DEFAULT NULL,
            participants INTEGER DEFAULT 0,
            attempts_total INTEGER DEFAULT 0,
            referrals INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS user_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game_id INTEGER NOT NULL,
            username TEXT NOT NULL,
            attempts_used INTEGER DEFAULT 0,
            UNIQUE(game_id, username)
        );
    """)

    # Seed presentation demo data if table is empty
    existing = cur.execute("SELECT COUNT(*) FROM games").fetchone()[0]
    if existing == 0:
        cur.execute("""
            INSERT INTO games (
                creator, prize_name, description, image_url, secret_pin,
                clue, hint, max_attempts, status, participants, attempts_total, referrals
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "@alexgaming",
            "Custom Pro Controller",
            "Signed custom DualSense controller. Crack the 4-digit PIN to claim!",
            "https://images.unsplash.com/photo-1606144042614-b2417e99c4e3?auto=format&fit=crop&w=800&q=80",
            "8427",
            "Check my pinned Instagram post from Dec 5 — the year I won my first tournament (84) + my jersey number (27).",
            "The first two digits are 84, and the last two are 27.",
            5,
            "ACTIVE",
            1420,
            4890,
            310
        ))

        cur.execute("""
            INSERT INTO games (
                creator, prize_name, description, image_url, secret_pin,
                clue, hint, max_attempts, status, participants, attempts_total, referrals
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "@sarahvlogs",
            "Sony Wireless Headphones",
            "Brand new noise-canceling headphones for one lucky subscriber.",
            "https://images.unsplash.com/photo-1618366712010-f4ae9c647dcb?auto=format&fit=crop&w=800&q=80",
            "1904",
            "My birthday month (19) and the day I hit 100K on YouTube (04).",
            "Starts with 19.",
            3,
            "ACTIVE",
            850,
            2100,
            145
        ))

    conn.commit()
    conn.close()


# --- Routes ---

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/games", methods=["GET"])
def list_games():
    username = request.args.get("user", "fan_demo")
    conn = get_db()
    games = conn.execute("SELECT * FROM games ORDER BY id DESC").fetchall()

    result = []
    for g in games:
        attempt_row = conn.execute(
            "SELECT attempts_used FROM user_attempts WHERE game_id = ? AND username = ?",
            (g["id"], username)
        ).fetchone()
        used = attempt_row["attempts_used"] if attempt_row else 0

        # Never send secret_pin to fan frontend
        result.append({
            "id": g["id"],
            "creator": g["creator"],
            "prize_name": g["prize_name"],
            "description": g["description"],
            "image_url": g["image_url"],
            "clue": g["clue"],
            "hint": g["hint"],
            "max_attempts": g["max_attempts"],
            "attempts_used": used,
            "status": g["status"],
            "winner_username": g["winner_username"],
            "participants": g["participants"],
            "attempts_total": g["attempts_total"],
            "referrals": g["referrals"]
        })
    conn.close()
    return jsonify(result)


@app.route("/api/games", methods=["POST"])
def create_game():
    data = request.json
    pin = str(data.get("secret_pin", "")).strip()
    if len(pin) != 4 or not pin.isdigit():
        return jsonify({"success": False, "message": "PIN must be 4 digits."}), 400

    conn = get_db()
    conn.execute("""
        INSERT INTO games (
            creator, prize_name, description, image_url, secret_pin,
            clue, hint, max_attempts, status, participants, attempts_total, referrals
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', 1, 0, 0)
    """, (
        data.get("creator", "@alexgaming"),
        data.get("prize_name"),
        data.get("description"),
        data.get("image_url") or "https://images.unsplash.com/photo-1593305841991-05c297ba4575?auto=format&fit=crop&w=800&q=80",
        pin,
        data.get("clue"),
        data.get("hint", "Check the creator's latest post!"),
        int(data.get("max_attempts", 5))
    ))
    conn.commit()
    conn.close()
    return jsonify({"success": True})


@app.route("/api/guess", methods=["POST"])
def submit_guess():
    data = request.json
    game_id = data.get("game_id")
    username = data.get("username", "fan_demo")
    guess_pin = str(data.get("pin", "")).strip()

    conn = get_db()
    game = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
    if not game:
        conn.close()
        return jsonify({"success": False, "message": "Game not found."}), 404

    if game["status"] != "ACTIVE" or game["winner_username"]:
        conn.close()
        return jsonify({
            "success": False,
            "message": f"Loot already claimed by @{game['winner_username']}!"
        })

    # Check or initialize fan attempts
    attempt_row = conn.execute(
        "SELECT attempts_used FROM user_attempts WHERE game_id = ? AND username = ?",
        (game_id, username)
    ).fetchone()

    used = attempt_row["attempts_used"] if attempt_row else 0
    if used >= game["max_attempts"]:
        conn.close()
        return jsonify({"success": False, "message": "No attempts remaining for your account."})

    # Increment attempts
    used += 1
    if attempt_row:
        conn.execute(
            "UPDATE user_attempts SET attempts_used = ? WHERE game_id = ? AND username = ?",
            (used, game_id, username)
        )
    else:
        conn.execute(
            "INSERT INTO user_attempts (game_id, username, attempts_used) VALUES (?, ?, ?)",
            (game_id, username, used)
        )

    conn.execute(
        "UPDATE games SET attempts_total = attempts_total + 1 WHERE id = ?",
        (game_id,)
    )

    # Check PIN
    if guess_pin == game["secret_pin"]:
        conn.execute(
            "UPDATE games SET status = 'CLAIMED', winner_username = ? WHERE id = ?",
            (username, game_id)
        )
        conn.commit()
        conn.close()
        return jsonify({
            "success": True,
            "won": True,
            "message": "Congratulations! You Cracked the Code!",
            "claim_id": f"#LH-{8840 + game_id}"
        })

    conn.commit()
    remaining = game["max_attempts"] - used
    conn.close()
    return jsonify({
        "success": True,
        "won": False,
        "remaining": remaining,
        "message": f"Incorrect PIN. {remaining} attempt(s) remaining."
    })


@app.route("/api/referral", methods=["POST"])
def track_referral():
    game_id = request.json.get("game_id")
    conn = get_db()
    conn.execute(
        "UPDATE games SET referrals = referrals + 1, participants = participants + 1 WHERE id = ?",
        (game_id,)
    )
    conn.commit()
    conn.close()
    return jsonify({"success": True})


if __name__ == "__main__":
    init_db()
    if __name__ == "__main__":
     app.run(host="0.0.0.0", port=5000)