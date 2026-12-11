import sqlite3
from datetime import date, datetime, timedelta

from flask import Flask, redirect, render_template, request, url_for

from database import init_db

DB = "studyflow.db"
INTERVALLES = [1, 2, 4, 7, 15, 30]

app = Flask(__name__)


def connect():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


@app.route("/")
def index():
    heures = request.args.get("heures", 2, type=float)
    if heures <= 0:
        heures = 2
    conn = connect()
    modules = conn.execute("SELECT * FROM modules").fetchall()
    dues = dict(
        conn.execute(
            "SELECT module_id, COUNT(*) FROM flashcards "
            "WHERE prochaine_revision <= ? GROUP BY module_id",
            (date.today().isoformat(),),
        ).fetchall()
    )
    conn.close()

    planning = []
    for m in modules:
        examen = datetime.strptime(m["date_examen"], "%Y-%m-%d").date()
        jours = (examen - date.today()).days
        if jours >= 0:
            planning.append(
                {
                    "nom": m["nom"],
                    "jours": jours,
                    "difficulte": m["difficulte"],
                    "cartes": dues.get(m["id"], 0),
                    "score": m["difficulte"] / (jours + 1),
                }
            )
    total = sum(p["score"] for p in planning)
    for p in planning:
        p["minutes"] = round(heures * 60 * p["score"] / total) if total else 0
    planning.sort(key=lambda p: p["minutes"], reverse=True)
    return render_template("index.html", planning=planning, heures=heures)


@app.route("/modules", methods=["GET", "POST"])
def modules():
    conn = connect()
    if request.method == "POST":
        nom = request.form["nom"].strip()
        date_examen = request.form["date_examen"]
        difficulte = int(request.form["difficulte"])
        if nom and date_examen and 1 <= difficulte <= 5:
            conn.execute(
                "INSERT INTO modules (nom, date_examen, difficulte) VALUES (?, ?, ?)",
                (nom, date_examen, difficulte),
            )
            conn.commit()
        conn.close()
        return redirect(url_for("modules"))
    liste = conn.execute("SELECT * FROM modules ORDER BY date_examen").fetchall()
    conn.close()
    return render_template("modules.html", modules=liste)


@app.route("/flashcards", methods=["GET", "POST"])
def flashcards():
    conn = connect()
    if request.method == "POST":
        module_id = int(request.form["module_id"])
        question = request.form["question"].strip()
        reponse = request.form["reponse"].strip()
        if question and reponse:
            conn.execute(
                "INSERT INTO flashcards (module_id, question, reponse, niveau, prochaine_revision) "
                "VALUES (?, ?, ?, 0, ?)",
                (module_id, question, reponse, date.today().isoformat()),
            )
            conn.commit()
        conn.close()
        return redirect(url_for("flashcards"))
    mods = conn.execute("SELECT id, nom FROM modules ORDER BY nom").fetchall()
    cartes = conn.execute(
        "SELECT f.question, f.reponse, f.niveau, m.nom FROM flashcards f "
        "JOIN modules m ON m.id = f.module_id ORDER BY m.nom, f.id"
    ).fetchall()
    conn.close()
    return render_template("flashcards.html", modules=mods, cartes=cartes)


@app.route("/review", methods=["GET", "POST"])
def review():
    conn = connect()
    if request.method == "POST":
        carte_id = int(request.form["id"])
        sait = request.form["reponse"] == "oui"
        carte = conn.execute(
            "SELECT niveau FROM flashcards WHERE id = ?", (carte_id,)
        ).fetchone()
        if carte:
            niveau = min(carte["niveau"] + 1, len(INTERVALLES) - 1) if sait else 0
            prochaine = date.today() + timedelta(days=INTERVALLES[niveau])
            conn.execute(
                "UPDATE flashcards SET niveau = ?, prochaine_revision = ? WHERE id = ?",
                (niveau, prochaine.isoformat(), carte_id),
            )
            conn.commit()
        conn.close()
        return redirect(url_for("review"))

    aujourdhui = date.today().isoformat()
    carte = conn.execute(
        "SELECT f.id, f.question, f.reponse, m.nom FROM flashcards f "
        "JOIN modules m ON m.id = f.module_id "
        "WHERE f.prochaine_revision <= ? ORDER BY f.prochaine_revision LIMIT 1",
        (aujourdhui,),
    ).fetchone()
    restantes = conn.execute(
        "SELECT COUNT(*) FROM flashcards WHERE prochaine_revision <= ?", (aujourdhui,)
    ).fetchone()[0]
    conn.close()
    return render_template("review.html", carte=carte, restantes=restantes)


@app.route("/stats")
def stats():
    conn = connect()
    lignes = conn.execute(
        "SELECT m.nom, COUNT(f.id) AS total, "
        "COALESCE(SUM(CASE WHEN f.niveau >= 3 THEN 1 ELSE 0 END), 0) AS maitrisees "
        "FROM modules m LEFT JOIN flashcards f ON f.module_id = m.id "
        "GROUP BY m.id ORDER BY m.nom"
    ).fetchall()
    conn.close()
    stats = [
        {
            "nom": l["nom"],
            "total": l["total"],
            "maitrisees": l["maitrisees"],
            "pct": int(100 * l["maitrisees"] / l["total"]) if l["total"] else 0,
        }
        for l in lignes
    ]
    return render_template("stats.html", stats=stats)


if __name__ == "__main__":
    init_db()
    app.run(debug=True)