import sqlite3
import os

os.makedirs("data", exist_ok=True)

class DatabaseAgent:

    def __init__(self):

        self.conn = sqlite3.connect(
            "data/leads.db"
        )

        self.create_table()

    def create_table(self):

        self.conn.execute("""
        CREATE TABLE IF NOT EXISTS leads (

            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT,
            signals TEXT,
            score INTEGER

        )
        """)

    def save(self, url, signals, score):

        self.conn.execute(
            """
            INSERT INTO leads
            (url, signals, score)

            VALUES (?, ?, ?)
            """,
            (
                url,
                ", ".join(signals),
                score
            )
        )

        self.conn.commit()