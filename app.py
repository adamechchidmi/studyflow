import sqlite3
from datetime import date, datetime
from database import init_db

DB = "studyflow.db"


def connect():
    return sqlite3.connect(DB)


def ajouter_module():
    nom = input("Nom du module : ").strip()
    if not nom:
        print("❌ Le nom est obligatoire.")
        return
    date_examen = input("Date de l'examen (AAAA-MM-JJ) : ").strip()
    try:
        datetime.strptime(date_examen, "%Y-%m-%d")
    except ValueError:
        print("❌ Format de date invalide (exemple : 2027-01-15).")
        return
    try:
        difficulte = int(input("Difficulté (1 à 5) : "))
        if not 1 <= difficulte <= 5:
            raise ValueError
    except ValueError:
        print("❌ La difficulté doit être entre 1 et 5.")
        return

    conn = connect()
    conn.execute(
        "INSERT INTO modules (nom, date_examen, difficulte) VALUES (?, ?, ?)",
        (nom, date_examen, difficulte),
    )
    conn.commit()
    conn.close()
    print(f"✅ Module '{nom}' ajouté.")


def lister_modules():
    conn = connect()
    modules = conn.execute(
        "SELECT id, nom, date_examen, difficulte FROM modules ORDER BY date_examen"
    ).fetchall()
    conn.close()
    if not modules:
        print("Aucun module pour le moment.")
        return []
    print("\n--- Modules ---")
    for m in modules:
        print(f"[{m[0]}] {m[1]} | examen : {m[2]} | difficulté : {m[3]}/5")
    return modules


def ajouter_flashcard():
    modules = lister_modules()
    if not modules:
        return
    try:
        module_id = int(input("\nID du module : "))
    except ValueError:
        print("❌ ID invalide.")
        return
    if module_id not in [m[0] for m in modules]:
        print("❌ Ce module n'existe pas.")
        return
    question = input("Question : ").strip()
    reponse = input("Réponse : ").strip()
    if not question or not reponse:
        print("❌ Question et réponse obligatoires.")
        return

    conn = connect()
    conn.execute(
        "INSERT INTO flashcards (module_id, question, reponse, niveau, prochaine_revision) "
        "VALUES (?, ?, ?, 0, ?)",
        (module_id, question, reponse, date.today().isoformat()),
    )
    conn.commit()
    conn.close()
    print("✅ Flashcard ajoutée.")


def lister_flashcards():
    conn = connect()
    cartes = conn.execute(
        "SELECT f.id, m.nom, f.question FROM flashcards f "
        "JOIN modules m ON m.id = f.module_id ORDER BY m.nom"
    ).fetchall()
    conn.close()
    if not cartes:
        print("Aucune flashcard pour le moment.")
        return
    print("\n--- Flashcards ---")
    for c in cartes:
        print(f"[{c[0]}] ({c[1]}) {c[2]}")
INTERVALLES = [1, 2, 4, 7, 15, 30]  # jours entre deux révisions


def reviser():
    from datetime import timedelta

    conn = connect()
    cartes = conn.execute(
        "SELECT f.id, m.nom, f.question, f.reponse, f.niveau "
        "FROM flashcards f JOIN modules m ON m.id = f.module_id "
        "WHERE f.prochaine_revision <= ?",
        (date.today().isoformat(),),
    ).fetchall()

    if not cartes:
        print("🎉 Aucune carte à réviser aujourd'hui.")
        conn.close()
        return

    print(f"\n{len(cartes)} carte(s) à réviser.\n")
    for carte_id, module, question, reponse, niveau in cartes:
        print(f"[{module}] {question}")
        input("Appuie sur Entrée pour voir la réponse...")
        print(f"👉 {reponse}")
        rep = input("Tu savais ? (o/n, q pour quitter) : ").strip().lower()
        if rep == "q":
            break
        if rep == "o":
            niveau = min(niveau + 1, len(INTERVALLES) - 1)
        else:
            niveau = 0
        prochaine = date.today() + timedelta(days=INTERVALLES[niveau])
        conn.execute(
            "UPDATE flashcards SET niveau = ?, prochaine_revision = ? WHERE id = ?",
            (niveau, prochaine.isoformat(), carte_id),
        )
        conn.commit()
        print()

    conn.close()
    print("✅ Session terminée.")
def planning():
    conn = connect()
    modules = conn.execute(
        "SELECT id, nom, date_examen, difficulte FROM modules"
    ).fetchall()
    dues = dict(
        conn.execute(
            "SELECT module_id, COUNT(*) FROM flashcards "
            "WHERE prochaine_revision <= ? GROUP BY module_id",
            (date.today().isoformat(),),
        ).fetchall()
    )
    conn.close()

    actifs = []
    for mid, nom, d, diff in modules:
        jours = (datetime.strptime(d, "%Y-%m-%d").date() - date.today()).days
        if jours >= 0:
            actifs.append((mid, nom, jours, diff))

    if not actifs:
        print("Aucun examen à venir. Ajoute un module avec une date future.")
        return

    try:
        heures = float(input("Combien d'heures peux-tu réviser aujourd'hui ? "))
        if heures <= 0:
            raise ValueError
    except ValueError:
        print("❌ Entre un nombre positif (exemple : 2 ou 1.5).")
        return

    minutes_total = int(heures * 60)
    scores = {m[0]: m[3] / (m[2] + 1) for m in actifs}
    total = sum(scores.values())

    print(f"\n--- Planning du {date.today().isoformat()} ({minutes_total} min) ---")
    for mid, nom, jours, diff in sorted(actifs, key=lambda m: scores[m[0]], reverse=True):
        minutes = round(minutes_total * scores[mid] / total)
        cartes = dues.get(mid, 0)
        print(
            f"📘 {nom} | J-{jours} | difficulté {diff}/5 | "
            f"{minutes} min | {cartes} carte(s) à réviser"
        )


def statistiques():
    conn = connect()
    lignes = conn.execute(
        "SELECT m.nom, COUNT(f.id), "
        "SUM(CASE WHEN f.niveau >= 3 THEN 1 ELSE 0 END) "
        "FROM modules m LEFT JOIN flashcards f ON f.module_id = m.id "
        "GROUP BY m.id ORDER BY m.nom"
    ).fetchall()
    conn.close()

    if not lignes:
        print("Aucun module pour le moment.")
        return

    print("\n--- Progression ---")
    for nom, total, maitrisees in lignes:
        maitrisees = maitrisees or 0
        pct = int(100 * maitrisees / total) if total else 0
        barre = "█" * (pct // 10) + "░" * (10 - pct // 10)
        print(f"{nom} : {barre} {pct}% ({maitrisees}/{total} cartes maîtrisées)")

def menu():
    init_db()
    while True:
        print("\n=== StudyFlow ===")
        print("1. Ajouter un module")
        print("2. Voir les modules")
        print("3. Ajouter une flashcard")
        print("4. Voir les flashcards")
        print("5. Réviser")
        print("6. Planning du jour")
        print("7. Statistiques")
        print("0. Quitter")
        choix = input("Choix : ").strip()
        if choix == "1":
            ajouter_module()
        elif choix == "2":
            lister_modules()
        elif choix == "3":
            ajouter_flashcard()
        elif choix == "4":
            lister_flashcards()
        elif choix == "5":
            reviser()
        elif choix == "6":
            planning()
        elif choix == "7":
            statistiques()
        elif choix == "0":
            print("À bientôt 👋")
            break
        else:
            print("❌ Choix invalide.")


if __name__ == "__main__":
    menu()