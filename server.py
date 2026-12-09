#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
期末急救站 —— 一个能在 7 天内上线、让真实用户当天就用起来的 AI 学习急救工具。

零第三方依赖，只用 Python 标准库。
启动：python3 server.py   （或 ./run.sh）
"""

import json
import os
import random
import re
import sqlite3
import string
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

import engine
import llm

ROOT = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(ROOT, "static")
DATA_DIR = os.path.join(ROOT, "data")
DB_PATH = os.path.join(DATA_DIR, "app.db")

MAX_BODY = 512 * 1024
_db_lock = threading.Lock()

ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


# --------------------------------------------------------------------------
# 存储
# --------------------------------------------------------------------------

def db():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS plans (
                id           TEXT PRIMARY KEY,
                created_at   TEXT NOT NULL,
                course       TEXT NOT NULL,
                exam_at      TEXT NOT NULL,
                plan_json    TEXT NOT NULL,
                checked_days TEXT NOT NULL DEFAULT '[]',
                answers      TEXT NOT NULL DEFAULT '[]',
                views        INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS events (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_id  TEXT,
                name     TEXT NOT NULL,
                payload  TEXT,
                at       TEXT NOT NULL
            );
            """
        )


def new_id(n=8):
    return "".join(random.choice(ALPHABET) for _ in range(n))


def load_plan(plan_id):
    with db() as conn:
        row = conn.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
    if not row:
        return None
    rec = dict(row)
    rec["plan"] = json.loads(rec.pop("plan_json"))
    rec["checked_days"] = json.loads(rec["checked_days"])
    rec["answers"] = json.loads(rec["answers"])
    return rec


def save_plan(rec):
    with _db_lock, db() as conn:
        conn.execute(
            "UPDATE plans SET plan_json=?, checked_days=?, answers=?, views=? WHERE id=?",
            (
                json.dumps(rec["plan"], ensure_ascii=False),
                json.dumps(rec["checked_days"]),
                json.dumps(rec["answers"], ensure_ascii=False),
                rec.get("views", 0),
                rec["id"],
            ),
        )


def log_event(plan_id, name, payload=None):
    try:
        with db() as conn:
            conn.execute(
                "INSERT INTO events (plan_id, name, payload, at) VALUES (?,?,?,?)",
                (plan_id, name, json.dumps(payload, ensure_ascii=False) if payload else None,
                 datetime.now().isoformat(timespec="seconds")),
            )
    except sqlite3.Error:
        pass


# --------------------------------------------------------------------------
# 业务
# --------------------------------------------------------------------------

def create_plan(payload):
    course = str(payload.get("course", "")).strip()
    exam_at = str(payload.get("exam_at", "")).strip()
    source = str(payload.get("source", "")).strip()

    if not course:
        return 400, {"error": "缺少课程名"}
    if not source or len(source) < 120:
        return 400, {"error": "资料太短了，至少贴 120 个字我才有东西可分析"}
    if len(source) > 40000:
        source = source[:40000]

    try:
        hours = float(payload.get("hours_per_day", 2))
    except (TypeError, ValueError):
        hours = 2.0
    level = str(payload.get("level", "once"))

    plan = engine.build_plan(course, exam_at, hours, level, source)

    # 有 LLM 就让它重排优先级，失败自动忽略
    if llm.is_enabled():
        try:
            enhanced = llm.enhance_plan(
                plan["course"], plan["days"] * hours * 60, plan["level_name"], source
            )
        except Exception:
            enhanced = None
        if enhanced:
            plan["engine"] = "llm"
            if enhanced.get("verdict"):
                plan["verdict"] = enhanced["verdict"]
            rebuilt = _rebuild_schedule(plan, enhanced["blocks"], enhanced["drop"])
            if rebuilt:
                plan = rebuilt

    plan.setdefault("engine", "local")

    plan_id = new_id()
    rec = {
        "id": plan_id,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "course": plan["course"],
        "exam_at": plan["exam_at"],
        "plan": plan,
        "checked_days": [],
        "answers": [],
        "views": 0,
    }
    with _db_lock, db() as conn:
        conn.execute(
            "INSERT INTO plans (id, created_at, course, exam_at, plan_json, checked_days, answers, views)"
            " VALUES (?,?,?,?,?,?,?,0)",
            (plan_id, rec["created_at"], rec["course"], rec["exam_at"],
             json.dumps(plan, ensure_ascii=False), "[]", "[]"),
        )
    log_event(plan_id, "plan_created", {"course": course, "days": plan["days"],
                                        "survival": plan["survival"]})
    return 200, {"id": plan_id, "plan": plan}


def _rebuild_schedule(plan, blocks, drops):
    """把模型给的 blocks 重新塞回日期表里。"""
    try:
        dates = [s["date"] for s in plan["schedule"]]
        if not dates:
            return None
        items = list(blocks)
        per_day = plan["hours_per_day"] * 60
        schedule = []
        for i, s in enumerate(plan["schedule"]):
            left = len(dates) - i
            remaining = sum(b["minutes"] for b in items)
            target = min(per_day, max(per_day * 0.6, remaining / left))
            buf, used = [], 0
            while items and used < target:
                b = items.pop(0)
                buf.append(b)
                used += b["minutes"]
            schedule.append({**s, "blocks": buf, "minutes": used})
        if items:
            schedule[-1]["blocks"].extend(items)
            schedule[-1]["minutes"] += sum(b["minutes"] for b in items)
        plan["schedule"] = schedule
        plan["drop_list"] = [
            {"title": d["title"], "minutes": 0, "reason": d.get("reason", "")}
            for d in (drops or [])
        ]
        return plan
    except (KeyError, TypeError, IndexError):
        return None


def get_quiz(rec, day):
    plan = rec["plan"]
    key = str(day)
    cached = plan.get("quizzes", {}).get(key)
    if cached:
        return cached

    if llm.is_enabled():
        texts = []
        for d in plan["schedule"]:
            if d["day"] == day:
                titles = [b["title"] for b in d["blocks"]]
                for t in titles:
                    m = re.search(re.escape(t[:12]) + r".{0,600}", plan["source_text"], re.S)
                    if m:
                        texts.append(m.group(0))
                break
        try:
            qs = llm.build_quiz_llm(texts, 3) if texts else None
        except Exception:
            qs = None
    else:
        qs = None

    if not qs:
        qs = engine.build_quiz(plan, day, 3)

    plan.setdefault("quizzes", {})[key] = qs
    save_plan(rec)
    log_event(rec["id"], "quiz_generated", {"day": day, "n": len(qs)})
    return qs


def submit_answer(rec, payload):
    day = int(payload.get("day", 1))
    idx = int(payload.get("index", 0))
    chosen = int(payload.get("chosen", -1))

    qs = rec["plan"].get("quizzes", {}).get(str(day)) or []
    if not (0 <= idx < len(qs)):
        return 400, {"error": "题目不存在"}

    q = qs[idx]
    ok = chosen == q["answer"]
    rec["answers"].append({
        "day": day, "index": idx, "chosen": chosen,
        "correct": ok, "answer": q["answer"],
        "at": datetime.now().isoformat(timespec="seconds"),
    })
    save_plan(rec)
    log_event(rec["id"], "answer", {"day": day, "correct": ok})
    return 200, {
        "correct": ok,
        "answer": q["answer"],
        "answer_text": q["options"][q["answer"]],
        "tried": chosen,
        "hint": q.get("hint", ""),
        "from": q.get("from", ""),
    }


def checkin(rec, payload):
    day = int(payload.get("day", 1))
    if day not in rec["checked_days"]:
        rec["checked_days"].append(day)
    save_plan(rec)
    log_event(rec["id"], "checkin", {"day": day})
    return 200, {"checked_days": rec["checked_days"]}


def public_plan(rec):
    """给前端的数据，去掉大字段。"""
    plan = dict(rec["plan"])
    plan.pop("source_text", None)
    plan["quizzes"] = {k: [{"q": q["q"], "options": q["options"]} for q in v]
                       for k, v in plan.get("quizzes", {}).items()}
    return {
        "id": rec["id"],
        "course": rec["course"],
        "exam_at": rec["exam_at"],
        "created_at": rec["created_at"],
        "checked_days": rec["checked_days"],
        "answered": len(rec["answers"]),
        "correct": sum(1 for a in rec["answers"] if a["correct"]),
        "plan": plan,
    }


def stats():
    with db() as conn:
        plans = conn.execute("SELECT COUNT(*) c FROM plans").fetchone()["c"]
        users_answered = conn.execute(
            "SELECT COUNT(DISTINCT plan_id) c FROM events WHERE name='answer'"
        ).fetchone()["c"]
        answers = conn.execute(
            "SELECT COUNT(*) c FROM events WHERE name='answer'"
        ).fetchone()["c"]
    return {"plans": plans, "active_users": users_answered, "answers": answers}


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    server_version = "ExamRescue/1.0"

    def log_message(self, fmt, *args):
        pass  # 静音，保持终端干净

    # ---- helpers ----
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False)
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _read_json(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None
        if n <= 0 or n > MAX_BODY:
            return None
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None

    def _serve_static(self, name):
        path = os.path.join(STATIC_DIR, name)
        if not os.path.isfile(path):
            return self._send(404, {"error": "not found"})
        ctype = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".svg": "image/svg+xml",
            ".png": "image/png",
            ".ico": "image/x-icon",
        }.get(os.path.splitext(path)[1], "application/octet-stream")
        with open(path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    # ---- routing ----
    def do_GET(self):
        u = urlparse(self.path)
        path = u.path
        qs = parse_qs(u.query)

        if path == "/api/health":
            return self._send(200, {
                "ok": True,
                "engine": "llm" if llm.is_enabled() else "local",
                "stats": stats(),
            })

        if path == "/api/stats":
            return self._send(200, stats())

        m = re.match(r"^/api/plan/([a-z0-9]{4,16})$", path)
        if m:
            rec = load_plan(m.group(1))
            if not rec:
                return self._send(404, {"error": "计划不存在或已过期"})
            return self._send(200, public_plan(rec))

        m = re.match(r"^/api/plan/([a-z0-9]{4,16})/quiz$", path)
        if m:
            rec = load_plan(m.group(1))
            if not rec:
                return self._send(404, {"error": "计划不存在"})
            day = int(qs.get("day", ["1"])[0])
            return self._send(200, {"day": day, "questions": get_quiz(rec, day)})

        if path in ("/", "/index.html"):
            return self._serve_static("index.html")

        m = re.match(r"^/p/([a-z0-9]{4,16})$", path)
        if m:
            rec = load_plan(m.group(1))
            if rec:
                rec["views"] += 1
                save_plan(rec)
                log_event(rec["id"], "view")
            return self._serve_static("index.html")

        return self._serve_static(path.lstrip("/") or "index.html")

    def do_POST(self):
        u = urlparse(self.path)
        path = u.path
        payload = self._read_json()

        if path == "/api/plan":
            if not payload:
                return self._send(400, {"error": "请求体不是合法 JSON"})
            try:
                code, body = create_plan(payload)
            except Exception as exc:  # 兜底，别让用户看到 500 白屏
                log_event(None, "error", {"where": "create_plan", "msg": str(exc)[:200]})
                return self._send(500, {"error": "生成失败，请检查资料格式后重试"})
            return self._send(code, body)

        m = re.match(r"^/api/plan/([a-z0-9]{4,16})/(answer|checkin)$", path)
        if m:
            rec = load_plan(m.group(1))
            if not rec:
                return self._send(404, {"error": "计划不存在"})
            if not payload:
                return self._send(400, {"error": "缺少参数"})
            try:
                if m.group(2) == "answer":
                    code, body = submit_answer(rec, payload)
                else:
                    code, body = checkin(rec, payload)
            except (TypeError, ValueError):
                return self._send(400, {"error": "参数格式不对"})
            return self._send(code, body)

        return self._send(404, {"error": "not found"})


def main():
    init_db()
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "0.0.0.0")
    srv = ThreadingHTTPServer((host, port), Handler)
    engine_name = "LLM 增强" if llm.is_enabled() else "本地引擎"
    print("\n  期末急救站 Exam Rescue")
    print("  ------------------------------------")
    print(f"  地址   http://localhost:{port}")
    print(f"  引擎   {engine_name}")
    print(f"  数据库 {DB_PATH}")
    print("  ------------------------------------\n  Ctrl+C 停止\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n  已停止\n")
        srv.server_close()


if __name__ == "__main__":
    main()