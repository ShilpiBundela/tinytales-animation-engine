"""Offline-first provider routing with conservative integer microdollar budgets."""
from dataclasses import dataclass
from threading import Lock
from time import monotonic
from typing import Protocol
import math
import sqlite3
from pathlib import Path
import hashlib
import json

class ProviderError(RuntimeError):
    pass

class BudgetExceeded(ProviderError):
    pass

@dataclass(frozen=True)
class Response:
    output: dict
    cost_micros: int = 0

class Provider(Protocol):
    def quote(self, request: dict) -> int: ...
    def generate(self, request: dict, *, timeout: float, key: str) -> Response: ...

def money(value):
    if type(value) is not int or value < 0:
        raise ValueError("cost must be nonnegative integer microdollars")
    return value

class Budget:
    def __init__(self, limit_micros):
        self.limit = money(limit_micros)
        self._used = 0
        self._lock = Lock()

    @property
    def used(self):
        with self._lock:
            return self._used

    def reserve(self, amount):
        amount = money(amount)
        with self._lock:
            if self._used + amount > self.limit:
                raise BudgetExceeded("budget exhausted")
            self._used += amount

    def refund(self, amount):
        with self._lock:
            if money(amount) > self._used:
                raise ValueError("refund exceeds reservations")
            self._used -= amount

class DurableBudget:
    """Shared conservative reservation ledger; use a separate DB from orchestration."""
    def __init__(self, database, limit_micros):
        self.database = str(Path(database).resolve())
        self.limit = money(limit_micros)
        with sqlite3.connect(self.database) as db:
            db.execute("CREATE TABLE IF NOT EXISTS budget (id INTEGER PRIMARY KEY CHECK(id=1), ceiling INTEGER, used INTEGER)")
            db.execute("INSERT OR IGNORE INTO budget VALUES (1,?,0)", (self.limit,))
            if db.execute("SELECT ceiling FROM budget").fetchone()[0] != self.limit:
                raise ValueError("budget ceiling differs from persisted ceiling")

    @property
    def used(self):
        with sqlite3.connect(self.database) as db:
            return db.execute("SELECT used FROM budget").fetchone()[0]

    def reserve(self, amount):
        amount = money(amount)
        with sqlite3.connect(self.database) as db:
            if db.execute("UPDATE budget SET used=used+? WHERE id=1 AND used<=ceiling-?",(amount,amount)).rowcount != 1:
                raise BudgetExceeded("budget exhausted")

    def refund(self, amount):
        amount = money(amount)
        with sqlite3.connect(self.database) as db:
            if db.execute("UPDATE budget SET used=used-? WHERE id=1 AND used>=?",(amount,amount)).rowcount != 1:
                raise ValueError("refund exceeds reservations")

class MockProvider:
    def quote(self, request):
        return 0

    def generate(self, request, *, timeout, key):
        encoded = json.dumps(request, sort_keys=True, allow_nan=False)
        return Response({"kind": request["kind"], "mock": True,
                         "digest": hashlib.sha256(encoded.encode()).hexdigest()})

class Router:
    def __init__(self, providers, budget):
        self.providers = dict(providers)
        self.budget = budget
        self.events = []

    def generate(self, request, candidates, *, timeout=10, key):
        if not isinstance(request, dict) or not isinstance(request.get("kind"), str):
            raise ValueError("request kind required")
        if type(timeout) not in (int,float) or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("positive finite timeout required")
        if not isinstance(key,str) or not key:
            raise ValueError("idempotency key required")
        candidates = tuple(candidates)
        if not candidates or any(n not in self.providers for n in candidates):
            raise ValueError("unknown or empty provider route")
        deadline = monotonic() + timeout
        for name in candidates:
            remaining = deadline - monotonic()
            if remaining <= 0:
                break
            provider = self.providers[name]
            started = monotonic()
            try:
                quote = money(provider.quote(request))
            except ProviderError:
                self.events.append({"provider":name,"status":"quote_failed","reserved":0})
                continue
            try:
                self.budget.reserve(quote)
            except BudgetExceeded:
                self.events.append({"provider":name,"status":"budget","reserved":0})
                continue
            try:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    self.budget.refund(quote)
                    break
                result = provider.generate(request, timeout=remaining, key=key+":"+name)
                actual = money(result.cost_micros)
                if actual > quote:
                    raise ValueError("provider violated maximum cost contract")
                json.dumps(result.output, allow_nan=False)
                self.budget.refund(quote-actual)
                if monotonic() > deadline:
                    self.events.append({"provider":name,"status":"timeout","reserved":actual})
                    break
                self.events.append({"provider":name,"status":"success","reserved":actual,
                                    "latency_ms":round((monotonic()-started)*1000)})
                return result.output
            except (ProviderError, TimeoutError, OSError) as exc:
                # Unknown billing on failure: retain the full reservation.
                self.events.append({"provider":name,"status":type(exc).__name__,
                                    "reserved":quote,"latency_ms":round((monotonic()-started)*1000)})
        raise ProviderError("no provider completed within route budget and deadline")

    def action(self, candidates, timeout=10):
        """Adapter for orchestration.Executor's registered action contract."""
        def invoke(payload, dependencies, key):
            return self.generate({"kind":payload["kind"],"payload":payload,
                                  "dependencies":dependencies}, candidates,
                                 timeout=timeout,key=key)
        return invoke
