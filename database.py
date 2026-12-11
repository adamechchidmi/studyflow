import sqlite3

def init_db():
    conn = sqlite3.connect("prepmaster.db")
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS modules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        date_examen TEXT,
        difficulte INTEGER DEFAULT 3)""")
    c.execute("""CREATE TABLE IF NOT EXISTS flashcards (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module_id INTEGER,
        question TEXT NOT NULL,
        reponse TEXT NOT NULL,
        niveau INTEGER DEFAULT 0,
        prochaine_revision TEXT,
        FOREIGN KEY (module_id) REFERENCES modules(id))""")
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Base de données créée ✅")