"""Atomic run and preference storage with shared lexical similarity semantics."""
import hashlib
import json
import math
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from evo.research import terms

DIMS = 256
MIN_SIMILARITY = 0.30


def vector(text):
    features = [0] * DIMS
    for word in terms(text):
        digest = hashlib.blake2b(word.encode(), digest_size=4).digest()
        features[int.from_bytes(digest, "big") % DIMS] += 1
    length = math.sqrt(sum(v * v for v in features)) or 1
    return [round(v / length, 8) for v in features]


class Store:
    def __init__(self, target=None):
        self.target = target or os.getenv("DATABASE_URL") or "evo-data/evo.sqlite"
        self.pg = self.target.startswith(("postgres://", "postgresql://"))
        if not self.pg:
            Path(self.target).parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            if self.pg:
                db.execute("CREATE EXTENSION IF NOT EXISTS vector")
            db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, created TEXT NOT NULL, body TEXT NOT NULL)")
            kind = "vector(256)" if self.pg else "TEXT"
            db.execute(f"""CREATE TABLE IF NOT EXISTS lessons (
                run_id TEXT NOT NULL REFERENCES runs(id), origin TEXT NOT NULL,
                actions TEXT NOT NULL, note TEXT NOT NULL, embedding {kind} NOT NULL,
                PRIMARY KEY (run_id, origin))""")

    @contextmanager
    def connection(self):
        if self.pg:
            import psycopg
            db = psycopg.connect(self.target)
        else:
            db = sqlite3.connect(self.target, timeout=15)
            db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def execute(self, db, query, args):
        return db.execute(query.replace("?", "%s") if self.pg else query, args)

    def lesson(self, db, run, origin, actions, note):
        self.execute(db, """INSERT INTO lessons VALUES (?, ?, ?, ?, """ +
                     ("?::vector" if self.pg else "?") + """)
                     ON CONFLICT(run_id,origin) DO UPDATE SET actions=excluded.actions, note=excluded.note""",
                     (run["id"], origin, json.dumps(actions), note, json.dumps(vector(run["goal"]))))

    def save(self, run, learned):
        with self.connection() as db:
            self.execute(db, "INSERT INTO runs VALUES (?, ?, ?)", (run["id"], run["created"], json.dumps(run)))
            if learned:
                self.lesson(db, run, "critic", learned, "A revision passed previously failed rubric checks.")
            if run["unresolved"]:
                from evo.agents import POLICIES
                retry = sorted(set(run["unresolved"]) & POLICIES.keys())
                if retry:
                    self.lesson(db, run, "failure", retry, "Previous run ended with failed checks: " + ", ".join(run["unresolved"]))

    def get(self, run_id):
        with self.connection() as db:
            row = self.execute(db, "SELECT body FROM runs WHERE id=?", (run_id,)).fetchone()
            if not row:
                raise KeyError(run_id)
            result = json.loads(row[0])
            feedback = self.execute(db, "SELECT actions,note FROM lessons WHERE run_id=? AND origin='human'", (run_id,)).fetchone()
            result["feedback"] = {"priority": json.loads(feedback[0])[0], "note": feedback[1]} if feedback else None
            return result

    def feedback(self, run_id, data):
        run = self.get(run_id)
        with self.connection() as db:
            self.lesson(db, run, "human", [data.priority], data.note)

    def history(self):
        with self.connection() as db:
            rows = db.execute("SELECT body FROM runs ORDER BY created DESC LIMIT 50")
            results = []
            for (body,) in rows:
                run = json.loads(body)
                results.append({k: run[k] for k in ("id", "goal", "created", "status", "score", "mode")})
            return results

    def recall(self, goal):
        query = vector(goal)
        if not any(query):
            return []
        with self.connection() as db:
            if self.pg:
                rows = self.execute(db, """SELECT run_id, origin, actions, note, 1-(embedding <=> ?::vector) AS similarity
                    FROM lessons WHERE (embedding <=> ?::vector) <= ? ORDER BY similarity DESC,run_id,origin LIMIT 6""",
                    (json.dumps(query), json.dumps(query), 1-MIN_SIMILARITY)).fetchall()
            else:
                rows = [(rid, origin, actions, note, sum(a*b for a,b in zip(query, json.loads(v))))
                        for rid, origin, actions, note, v in db.execute("SELECT * FROM lessons")]
                rows = sorted((r for r in rows if r[4] >= MIN_SIMILARITY), key=lambda r: (-r[4], r[0], r[1]))[:6]
        return [dict(run_id=r, origin=o, actions=json.loads(a), note=n, similarity=round(s, 3)) for r,o,a,n,s in rows]
