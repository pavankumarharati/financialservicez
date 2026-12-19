"""A tiny in-memory stand-in for the parts of supabase-py the API uses."""
import uuid
from types import SimpleNamespace


class _Query:
    def __init__(self, db, table):
        self.db, self.table, self.filters = db, table, []
        self.op, self.payload, self._order, self._limit = "select", None, None, None

    def select(self, *_):
        self.op = "select"; return self

    def insert(self, row):
        self.op, self.payload = "insert", row; return self

    def update(self, row):
        self.op, self.payload = "update", row; return self

    def eq(self, col, val):
        self.filters.append((col, val)); return self

    def order(self, col, desc=False):
        self._order = (col, desc); return self

    def limit(self, n):
        self._limit = n; return self

    def _match(self):
        return [r for r in self.db[self.table] if all(r.get(c) == v for c, v in self.filters)]

    def execute(self):
        rows = self.db.setdefault(self.table, [])
        if self.op == "insert":
            row = {"id": str(uuid.uuid4()), **self.payload}
            rows.append(row)
            return SimpleNamespace(data=[row])
        if self.op == "update":
            hits = self._match()
            for r in hits:
                r.update(self.payload)
            return SimpleNamespace(data=hits)
        hits = self._match()
        if self._order:
            col, desc = self._order
            hits = sorted(hits, key=lambda r: r.get(col) or "", reverse=desc)
        if self._limit:
            hits = hits[: self._limit]
        return SimpleNamespace(data=[dict(r) for r in hits])


class FakeSupabase:
    def __init__(self):
        self.db = {}

    def table(self, name):
        self.db.setdefault(name, [])
        return _Query(self.db, name)
