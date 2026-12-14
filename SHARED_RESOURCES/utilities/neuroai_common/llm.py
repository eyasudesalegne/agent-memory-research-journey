"""Local LLM and embedding client (Ollama HTTP API) with a persistent response cache.

Every call is keyed by (endpoint, model, payload) so that reruns are deterministic and free.
Each cache row also stores token counts and wall time, which the cost analysis reads.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

DEFAULT_HOST = "http://127.0.0.1:11435"


@dataclass
class LLMResult:
    text: str
    prompt_tokens: int
    completion_tokens: int
    seconds: float
    cached: bool


class Cache:
    def __init__(self, path: str | Path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        # Several processes share this file. A long busy timeout plus retries avoids "database is locked".
        self._db = sqlite3.connect(str(path), check_same_thread=False, timeout=600.0)
        self._retry(lambda: self._db.execute("PRAGMA journal_mode=WAL"))
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._db.execute("PRAGMA busy_timeout=600000")
        self._retry(lambda: (self._db.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL)"),
                             self._db.commit()))

    @staticmethod
    def _retry(fn, tries: int = 60):
        for attempt in range(tries):
            try:
                return fn()
            except sqlite3.OperationalError as e:
                if "locked" not in str(e) and "busy" not in str(e) or attempt == tries - 1:
                    raise
                time.sleep(0.5 + 0.25 * attempt)

    @staticmethod
    def key(obj) -> str:
        return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()

    def get(self, k: str):
        with self._lock:
            row = self._retry(lambda: self._db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone())
        return json.loads(row[0]) if row else None

    def put(self, k: str, v) -> None:
        self.put_many([(k, v)])

    def put_many(self, pairs) -> None:
        rows = [(k, json.dumps(v, ensure_ascii=False)) for k, v in pairs]

        def write():
            try:
                self._db.executemany("INSERT OR REPLACE INTO kv VALUES (?,?)", rows)
                self._db.commit()
            except sqlite3.OperationalError:
                self._db.rollback()
                raise
        with self._lock:
            self._retry(write)


class OllamaClient:
    """Chat and embedding calls. Thread-safe. Tracks cumulative usage, split by `tag`."""

    def __init__(self, cache_path: str | Path, host: str = DEFAULT_HOST, timeout: float = 600.0):
        self.host = host.rstrip("/")
        self.cache = Cache(cache_path)
        self.http = httpx.Client(timeout=timeout)
        self._lock = threading.Lock()
        self.usage: dict[str, dict[str, float]] = {}

    def _account(self, tag: str, r: LLMResult) -> None:
        with self._lock:
            u = self.usage.setdefault(tag, {"calls": 0, "cached_calls": 0, "prompt_tokens": 0,
                                           "completion_tokens": 0, "seconds": 0.0})
            u["calls"] += 1
            u["cached_calls"] += int(r.cached)
            u["prompt_tokens"] += r.prompt_tokens
            u["completion_tokens"] += r.completion_tokens
            u["seconds"] += r.seconds

    def chat(self, model: str, messages: list[dict], *, seed: int = 0, temperature: float = 0.0,
             max_tokens: int = 512, json_mode: bool = False, num_ctx: int = 8192, tag: str = "default") -> LLMResult:
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {"seed": seed, "temperature": temperature, "num_predict": max_tokens, "num_ctx": num_ctx},
        }
        if json_mode:
            payload["format"] = "json"
        k = Cache.key({"ep": "chat", **payload})
        hit = self.cache.get(k)
        if hit is not None:
            r = LLMResult(hit["text"], hit["pt"], hit["ct"], hit["s"], True)
            self._account(tag, r)
            return r
        last_err = None
        for attempt in range(4):
            try:
                t0 = time.perf_counter()
                resp = self.http.post(f"{self.host}/api/chat", json=payload)
                resp.raise_for_status()
                d = resp.json()
                r = LLMResult(d["message"]["content"], int(d.get("prompt_eval_count", 0)),
                              int(d.get("eval_count", 0)), time.perf_counter() - t0, False)
                self.cache.put(k, {"text": r.text, "pt": r.prompt_tokens, "ct": r.completion_tokens, "s": r.seconds})
                self._account(tag, r)
                return r
            except (httpx.HTTPError, KeyError, json.JSONDecodeError) as e:  # transient server errors
                last_err = e
                time.sleep(2.0 * (attempt + 1))
        raise RuntimeError(f"LLM call failed after retries: {last_err!r}")

    def embed(self, model: str, texts: list[str], batch: int = 64) -> list[list[float]]:
        out: list[list[float] | None] = [None] * len(texts)
        keys = [Cache.key({"ep": "embed", "model": model, "text": t}) for t in texts]
        missing = []
        for i, k in enumerate(keys):
            hit = self.cache.get(k)
            if hit is None:
                missing.append(i)
            else:
                out[i] = hit
        for s in range(0, len(missing), batch):
            idx = missing[s:s + batch]
            resp = self.http.post(f"{self.host}/api/embed", json={"model": model, "input": [texts[i] for i in idx]})
            resp.raise_for_status()
            embs = resp.json()["embeddings"]
            for i, e in zip(idx, embs):
                out[i] = e
            self.cache.put_many([(keys[i], e) for i, e in zip(idx, embs)])
        return out  # type: ignore[return-value]


def parse_json_object(text: str):
    """Best-effort extraction of the first JSON object from a model reply. Returns None on failure."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            return None
    return None


class BudgetExceeded(RuntimeError):
    """Raised before a paid call when the spend ledger has reached its cap."""


class SpendLedger:
    """Cumulative paid-API spend shared by all processes (SQLite). Costs are computed from the token counts the
    provider returns and the prices given by the caller; the provider's own billing page remains the authority."""

    def __init__(self, path: str | Path, cap_usd: float):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.cap = float(cap_usd)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(str(path), check_same_thread=False, timeout=600.0)
        Cache._retry(lambda: self._db.execute("PRAGMA journal_mode=WAL"))
        Cache._retry(lambda: (self._db.execute(
            "CREATE TABLE IF NOT EXISTS spend (ts REAL, provider TEXT, model TEXT, tag TEXT, prompt_tokens INTEGER, "
            "cached_tokens INTEGER, completion_tokens INTEGER, usd REAL)"), self._db.commit()))

    def total(self) -> float:
        with self._lock:
            row = Cache._retry(lambda: self._db.execute("SELECT COALESCE(SUM(usd), 0) FROM spend").fetchone())
        return float(row[0])

    def check(self) -> None:
        t = self.total()
        if t >= self.cap:
            raise BudgetExceeded(f"spend {t:.2f} USD has reached the cap {self.cap:.2f} USD")

    def add(self, provider: str, model: str, tag: str, pt: int, cached: int, ct: int, usd: float) -> None:
        def write():
            self._db.execute("INSERT INTO spend VALUES (?,?,?,?,?,?,?,?)",
                             (time.time(), provider, model, tag, pt, cached, ct, usd))
            self._db.commit()
        with self._lock:
            Cache._retry(write)


class ApiClient(OllamaClient):
    """Chat through an OpenAI-compatible endpoint; embeddings stay on the local Ollama server.

    The API key is read from the environment variable named by `key_env` and is never logged, cached or written.
    `prices` maps model -> {"in": USD per million input tokens, "cached_in": ..., "out": ...}. A call for a model
    without a price entry is refused, so that nothing is spent at an unknown price.
    """

    def __init__(self, cache_path: str | Path, *, base_url: str, key_env: str, provider: str, prices: dict,
                 ledger: SpendLedger, extra_body: dict | None = None, host: str = DEFAULT_HOST, timeout: float = 600.0):
        super().__init__(cache_path, host=host, timeout=timeout)
        import os
        key = os.environ.get(key_env, "")
        if not key:
            raise RuntimeError(f"environment variable {key_env} is not set")
        self._headers = {"Authorization": f"Bearer {key}"}
        self.base_url = base_url.rstrip("/")
        self.provider = provider
        self.prices = prices
        self.ledger = ledger
        self.extra_body = extra_body or {}

    def chat(self, model: str, messages: list[dict], *, seed: int = 0, temperature: float = 0.0,
             max_tokens: int = 512, json_mode: bool = False, num_ctx: int = 8192, tag: str = "default") -> LLMResult:
        if model not in self.prices:
            raise RuntimeError(f"no price entry for model {model!r}; refusing to call")
        payload = {"model": model, "messages": messages, "seed": seed, "temperature": temperature,
                   "max_tokens": max_tokens, **self.extra_body}
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        k = Cache.key({"ep": "api_chat", "provider": self.provider, **payload})
        hit = self.cache.get(k)
        if hit is not None:
            r = LLMResult(hit["text"], hit["pt"], hit["ct"], hit["s"], True)
            self._account(tag, r)
            return r
        last_err = None
        for attempt in range(40):       # raised from 6 on 2026-12-04: local antivirus intermittently breaks TLS
            self.ledger.check()
            try:
                t0 = time.perf_counter()
                resp = self.http.post(f"{self.base_url}/chat/completions", json=payload, headers=self._headers)
                if resp.status_code in (429, 500, 502, 503, 504, 529):
                    last_err = f"HTTP {resp.status_code}"
                    time.sleep(min(60.0, 3.0 * 2 ** attempt))
                    continue
                resp.raise_for_status()
                d = resp.json()
                u = d.get("usage") or {}
                pt, ct = int(u.get("prompt_tokens", 0)), int(u.get("completion_tokens", 0))
                cached = int((u.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
                             or u.get("prompt_cache_hit_tokens", 0) or 0)
                p = self.prices[model]
                usd = ((pt - cached) * p["in"] + cached * p.get("cached_in", p["in"]) + ct * p["out"]) / 1e6
                self.ledger.add(self.provider, model, tag, pt, cached, ct, usd)
                text = d["choices"][0]["message"].get("content") or ""
                r = LLMResult(text, pt, ct, time.perf_counter() - t0, False)
                self.cache.put(k, {"text": r.text, "pt": pt, "ct": ct, "s": r.seconds, "cached_in": cached, "usd": usd})
                self._account(tag, r)
                return r
            except (httpx.HTTPError, KeyError, IndexError, json.JSONDecodeError) as e:
                last_err = repr(e)
                time.sleep(min(20.0, 2.0 * (attempt + 1)))
        raise RuntimeError(f"API call failed after retries: {last_err}")
