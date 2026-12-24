import os
import json
import random
import requests
from flask import Flask, render_template, request, redirect, url_for, session, flash

app = Flask(__name__)
app.secret_key = "secret-key-12345"

PORTAL_BASE_URL = "https://portal.example.com/api"
X_API_KEY = "YOUR_X_API_KEY_HERE"
DEMO_MODE = True

MOVES = ["rock", "scissors", "paper"]
MOVE_NAMES = {"rock": "Камень", "scissors": "Ножницы", "paper": "Бумага"}


def load_missions():
    with open("missions.json", "r", encoding="utf-8") as f:
        return json.load(f)


def get_mission(mid):
    for m in load_missions():
        if str(m["MissionId"]) == str(mid):
            return m
    return None


def fetch_player(session_id):
    if DEMO_MODE:
        return {"username": f"Игрок_{session_id[:4]}"}
    try:
        r = requests.get(f"{PORTAL_BASE_URL}/player",
                         params={"sessionId": session_id},
                         headers={"X-API-Key": X_API_KEY}, timeout=5)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


def send_score(session_id, mission_id, points):
    if DEMO_MODE:
        return True
    try:
        r = requests.post(f"{PORTAL_BASE_URL}/score",
                          json={"sessionId": session_id,
                                "missionId": mission_id,
                                "score": points},
                          headers={"X-API-Key": X_API_KEY}, timeout=5)
        return r.status_code in (200, 201)
    except Exception:
        return False


def round_result(p, b):
    if p == b:
        return 0
    if (p, b) in [("rock", "scissors"), ("scissors", "paper"), ("paper", "rock")]:
        return 1
    return -1


@app.route("/")
def index():
    if "session_id" not in session:
        return redirect(url_for("login"))
    return render_template("mission.html", player=session["player"], missions=load_missions())


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        sid = request.form.get("session_id", "").strip()
        if not sid:
            flash("Введите sessionId")
            return redirect(url_for("login"))
        player = fetch_player(sid)
        if player:
            session["session_id"] = sid
            session["player"] = player
            return redirect(url_for("index"))
        flash("Не удалось войти. Проверьте sessionId.")
    return render_template("login.html")


@app.route("/mission/<int:mission_id>", methods=["GET", "POST"])
def play_mission(mission_id):
    if "session_id" not in session:
        return redirect(url_for("login"))
    mission = get_mission(mission_id)
    if not mission:
        return redirect(url_for("index"))

    if "game" not in session or session["game"]["mission_id"] != mission_id:
        session["game"] = {"mission_id": mission_id, "round": 1,
                           "wins": 0, "draws": 0, "losses": 0, "history": []}
    game = session["game"]

    if request.method == "POST":
        move = request.form.get("move")
        bot = random.choice(MOVES)
        res = round_result(move, bot)
        if res == 1:
            game["wins"] += 1
        elif res == -1:
            game["losses"] += 1
        else:
            game["draws"] += 1
        game["history"].append({
            "round": game["round"],
            "player": MOVE_NAMES[move],
            "bot": MOVE_NAMES[bot],
            "result": "Победа" if res == 1 else ("Ничья" if res == 0 else "Поражение")
        })
        game["round"] += 1
        session["game"] = game

        if game["round"] > 3:
            points = min(3, game["wins"] + (game["draws"] * 0.5 if mission_id == 2 else 0))
            points = int(points)
            success = send_score(session["session_id"], mission_id, points)
            history = list(game["history"])
            session.pop("game", None)
            return render_template("result.html", mission=mission,
                                   points=points, success=success,
                                   history=history, player=session["player"])
        return redirect(url_for("play_mission", mission_id=mission_id))

    return render_template("play.html", mission=mission, player=session["player"], game=game)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)