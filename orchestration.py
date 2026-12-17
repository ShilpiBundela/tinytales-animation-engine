"""Durable sequential DAG executor. Actions must honor their idempotency key."""
import hashlib
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class Node:
    name: str
    action: str
    dependencies: tuple = ()
    attempts: int = 3

def plan(nodes):
    by_name = {}
    for n in nodes:
        if not n.name or not n.action or n.name in by_name or type(n.attempts) is not int or not 1 <= n.attempts <= 10:
            raise ValueError("invalid or duplicate node")
        by_name[n.name] = n
    ordered, visiting, done = [], set(), set()
    def visit(name):
        if name in visiting or name not in by_name:
            raise ValueError("cycle or unknown dependency: " + name)
        if name in done:
            return
        visiting.add(name)
        for dep in by_name[name].dependencies:
            visit(dep)
        visiting.remove(name)
        done.add(name)
        ordered.append(by_name[name])
    for name in by_name:
        visit(name)
    return ordered

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)

class WorkflowFailed(RuntimeError):
    pass

class Executor:
    def __init__(self, database, actions):
        self.database = str(database)
        self.actions = actions
        with sqlite3.connect(self.database) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS steps(run_id TEXT, name TEXT, attempts INTEGER NOT NULL,
                    state TEXT NOT NULL, result TEXT, error TEXT, PRIMARY KEY(run_id,name));
            """)

    def run(self, run_id, nodes, payload, revision="1"):
        if not isinstance(run_id,str) or not run_id:
            raise ValueError("run_id required")
        ordered = plan(nodes)
        if any(n.action not in self.actions for n in ordered):
            raise ValueError("unregistered action")
        fingerprint = hashlib.sha256(canonical([revision,payload,sorted([n.__dict__ for n in ordered],key=lambda x:x["name"])]).encode()).hexdigest()
        db = sqlite3.connect(self.database, timeout=30)
        try:
            with db:
                db.execute("INSERT OR IGNORE INTO runs VALUES (?,?)",(run_id,fingerprint))
                if db.execute("SELECT fingerprint FROM runs WHERE id=?",(run_id,)).fetchone()[0] != fingerprint:
                    raise ValueError("run ID reused with different workflow or inputs")
            results = {}
            for n in ordered:
                key = hashlib.sha256(canonical([run_id,n.name]).encode()).hexdigest()
                while True:
                    # Serialize workers using a database write transaction. A crash
                    # rolls back the active attempt; the same action key is reused.
                    db.execute("BEGIN IMMEDIATE")
                    row = db.execute("SELECT attempts,state,result,error FROM steps WHERE run_id=? AND name=?",(run_id,n.name)).fetchone()
                    if row and row[1] == "done":
                        results[n.name] = json.loads(row[2])
                        db.commit()
                        break
                    attempts = row[0] if row else 0
                    if attempts >= n.attempts:
                        db.rollback()
                        raise WorkflowFailed(f"{n.name}: {row[3]}")
                    try:
                        value = self.actions[n.action](json.loads(canonical(payload)),{d:json.loads(canonical(results[d])) for d in n.dependencies},key)
                        encoded = canonical(value)
                    except Exception as exc:
                        db.execute("INSERT OR REPLACE INTO steps VALUES (?,?,?,?,?,?)",(run_id,n.name,attempts+1,"failed",None,type(exc).__name__))
                        db.commit()
                        continue
                    db.execute("INSERT OR REPLACE INTO steps VALUES (?,?,?,?,?,?)",(run_id,n.name,attempts+1,"done",encoded,None))
                    db.commit()
                    results[n.name] = json.loads(encoded)
                    break
            return results
        finally:
            db.close()
