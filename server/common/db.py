"""서비스 개선용 데이터 저장소 (SQLite, 파일 하나).

- 사용자가 '서비스 개선 참여'를 켠 경우에만 /collect 로 들어온다.
- 원문 문자는 저장하지 않는다. privacy.mask_text 로 가린 문자만 저장한다.
- 발신번호·기기 정보·IP는 저장하지 않는다. 날짜도 '일' 단위까지만 남긴다.
- 모델 담당자는 /admin/export.csv 로 내려받아 학습·평가에 쓴다.
파일 위치는 환경변수 SAFEMATE_DB (기본: server/data/collected.db).
"""
import hashlib
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(os.environ.get("SAFEMATE_DB", Path(__file__).resolve().parent.parent / "data" / "collected.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS submissions (
    id            TEXT PRIMARY KEY,
    created_on    TEXT NOT NULL,          -- YYYY-MM-DD (시각은 남기지 않음)
    text_masked   TEXT NOT NULL,          -- 개인정보를 가린 문자
    text_hash     TEXT NOT NULL,          -- 같은 문자 중복 확인용 (가린 문자의 sha256)
    mask_counts   TEXT NOT NULL,          -- 서버에서 추가로 가린 항목 수 (JSON)
    sender_type   TEXT NOT NULL,          -- none/mobile/landline/business/international/other
    input_method  TEXT NOT NULL,          -- paste/ocr
    verdict       TEXT NOT NULL,          -- 모델 판정
    score         REAL NOT NULL,
    model         TEXT NOT NULL,
    app_version   TEXT,
    feedback      TEXT,                   -- correct/wrong (사용자 응답, 없으면 NULL)
    user_label    TEXT                    -- smishing/normal (사용자가 알려 준 정답)
);
CREATE INDEX IF NOT EXISTS idx_hash ON submissions(text_hash);
"""


@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init() -> None:
    with connect() as con:
        con.executescript(SCHEMA)


def add_submission(*, text_masked: str, mask_counts: dict, sender_type: str, input_method: str,
                   verdict: str, score: float, model: str, app_version: str | None) -> str:
    sid = uuid.uuid4().hex
    with connect() as con:
        con.execute(
            "INSERT INTO submissions (id, created_on, text_masked, text_hash, mask_counts, sender_type, input_method,"
            " verdict, score, model, app_version) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (sid, datetime.now(timezone.utc).date().isoformat(), text_masked,
             hashlib.sha256(text_masked.encode()).hexdigest(), json.dumps(mask_counts, ensure_ascii=False),
             sender_type, input_method, verdict, score, model, app_version),
        )
    return sid


def set_feedback(sid: str, label: str, user_label: str) -> bool:
    with connect() as con:
        cur = con.execute("UPDATE submissions SET feedback=?, user_label=? WHERE id=?", (label, user_label, sid))
        return cur.rowcount > 0


def stats() -> dict:
    with connect() as con:
        total = con.execute("SELECT COUNT(*) FROM submissions").fetchone()[0]
        unique = con.execute("SELECT COUNT(DISTINCT text_hash) FROM submissions").fetchone()[0]
        by_verdict = dict(con.execute("SELECT verdict, COUNT(*) FROM submissions GROUP BY verdict").fetchall())
        by_feedback = dict(con.execute(
            "SELECT COALESCE(feedback, 'none'), COUNT(*) FROM submissions GROUP BY feedback").fetchall())
        by_method = dict(con.execute("SELECT input_method, COUNT(*) FROM submissions GROUP BY input_method").fetchall())
    answered = by_feedback.get("correct", 0) + by_feedback.get("wrong", 0)
    return {
        "total": total, "unique_texts": unique, "by_verdict": by_verdict, "by_feedback": by_feedback,
        "by_input_method": by_method,
        "user_reported_accuracy": round(by_feedback.get("correct", 0) / answered, 3) if answered else None,
    }


EXPORT_COLUMNS = ["id", "created_on", "text_masked", "text_hash", "sender_type", "input_method",
                  "verdict", "score", "model", "feedback", "user_label"]


def export_rows(only_labeled: bool = False):
    q = f"SELECT {', '.join(EXPORT_COLUMNS)} FROM submissions"
    if only_labeled:
        q += " WHERE user_label IS NOT NULL"
    with connect() as con:
        return [tuple(r) for r in con.execute(q + " ORDER BY created_on, id").fetchall()]


def delete_all() -> int:
    with connect() as con:
        return con.execute("DELETE FROM submissions").rowcount
