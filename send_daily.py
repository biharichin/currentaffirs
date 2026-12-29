"""Daily Telegram Quiz Bot Sender for OPSC & Teaching Exam Current Affairs.

Designed for 100% free lifelong execution via GitHub Actions.
Reads questions sequentially from data/questions.json (20/day by default),
tracks progress in data/state.json, and sends Telegram Quiz Polls followed
by an optional compact detailed revision note.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

ROOT_DIR = Path(__file__).resolve().parent
QUESTIONS_PATH = Path(os.getenv("QUESTIONS_PATH", ROOT_DIR / "data" / "questions.json"))
STATE_PATH = Path(os.getenv("STATE_PATH", ROOT_DIR / "data" / "state.json"))

POLL_QUESTION_LIMIT = 300
POLL_OPTION_LIMIT = 100
POLL_EXPLANATION_LIMIT = 200
MESSAGE_LIMIT = 4096


def truncate(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def load_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        if default is not None:
            return default
        raise FileNotFoundError(f"Missing required file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(state: dict[str, Any]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def telegram_post(token: str, method: str, payload: dict[str, Any], dry_run: bool = False) -> bool:
    if dry_run:
        if method == "sendPoll":
            print(f"  [DRY-RUN POLL -> {payload['chat_id']}] {payload['question']}")
            print(f"     Options: {payload['options']} | Answer idx: {payload['correct_option_id']}")
        else:
            preview = payload.get("text", "").replace("\n", " | ")[:140]
            print(f"  [DRY-RUN MSG  -> {payload['chat_id']}] {preview}")
        return True

    url = f"https://api.telegram.org/bot{token}/{method}"
    for attempt in range(1, 5):
        try:
            resp = requests.post(url, json=payload, timeout=20)
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
            if resp.status_code == 200 and data.get("ok"):
                return True
            if resp.status_code == 429:
                retry_after = int(data.get("parameters", {}).get("retry_after", 5)) + 1
                print(f"  Rate limited by Telegram. Waiting {retry_after}s (attempt {attempt}/4)...")
                time.sleep(retry_after)
                continue
            print(f"  Telegram API error ({resp.status_code}) on {method}: {data or resp.text}")
            if 400 <= resp.status_code < 500:
                return False
        except requests.RequestException as exc:
            print(f"  Network error on {method} (attempt {attempt}/4): {exc}")
        time.sleep(2 * attempt)
    return False


def format_poll_question(q_num: int, total: int, q: dict[str, Any]) -> str:
    raw_q = " ".join(str(q["question"]).split())
    topic = str(q.get("topic", "")).strip()
    full_header = f"Q{q_num}/{total} • {topic}\n" if topic else f"Q{q_num}/{total}\n"
    if len(full_header) + len(raw_q) <= POLL_QUESTION_LIMIT:
        return full_header + raw_q
    short_header = f"Q{q_num}/{total}: "
    if len(short_header) + len(raw_q) <= POLL_QUESTION_LIMIT:
        return short_header + raw_q
    return short_header + truncate(raw_q, POLL_QUESTION_LIMIT - len(short_header))


def send_quiz_poll(token: str, chat_id: str, q_num: int, total: int, q: dict[str, Any], dry_run: bool) -> bool:
    options = [truncate(opt, POLL_OPTION_LIMIT) for opt in q["options"]]
    payload: dict[str, Any] = {
        "chat_id": chat_id,
        "question": format_poll_question(q_num, total, q),
        "options": options,
        "type": "quiz",
        "correct_option_id": int(q["correct_index"]),
        "is_anonymous": True,
    }
    explanation = str(q.get("explanation", "")).strip()
    if explanation:
        payload["explanation"] = truncate(explanation, POLL_EXPLANATION_LIMIT)
    return telegram_post(token, "sendPoll", payload, dry_run=dry_run)


def build_note_chunks(batch: list[tuple[int, dict[str, Any]]], total: int) -> list[str]:
    start_num = batch[0][0]
    end_num = batch[-1][0]
    header = f"📚 Detailed Study Notes — Q{start_num} to Q{end_num} (of {total})\n"
    letters = ["A", "B", "C", "D"]
    entries = []
    for q_num, q in batch:
        ans_letter = letters[int(q["correct_index"])]
        ans_text = q["options"][int(q["correct_index"])]
        note = " ".join(str(q.get("detailed_note") or q.get("explanation", "")).split())
        topic = q.get("topic", "General")
        entries.append(f"Q{q_num} [{topic}] — Ans: {ans_letter}) {ans_text}\n{note}")

    chunks: list[str] = []
    current = header
    for entry in entries:
        addition = f"\n{entry}\n"
        if len(current) + len(addition) > MESSAGE_LIMIT:
            chunks.append(current.strip())
            current = f"📚 Study Notes (contd.) — Q{start_num}–Q{end_num}\n{entry}\n"
        else:
            current += addition
    if current.strip():
        chunks.append(current.strip())
    return chunks


def send_done_message(token: str, chat_ids: list[str], dry_run: bool) -> int:
    ok_chats = 0
    for chat_id in chat_ids:
        sent = telegram_post(
            token,
            "sendMessage",
            {"chat_id": chat_id, "text": "no question, we done"},
            dry_run=dry_run,
        )
        if sent:
            ok_chats += 1
    return ok_chats


def parse_bool(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def main() -> int:
    dry_run = parse_bool(os.getenv("DRY_RUN"), False) or ("--dry-run" in sys.argv)
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    raw_chat_ids = os.getenv("TELEGRAM_CHAT_IDS", "").strip()
    batch_size = int(os.getenv("BATCH_SIZE", "20"))
    send_notes = parse_bool(os.getenv("SEND_NOTES"), True)
    repeat_done = parse_bool(os.getenv("REPEAT_DONE_MESSAGE"), False)
    delay_seconds = float(os.getenv("SEND_DELAY_SECONDS", "0.7"))

    if not dry_run and not token:
        print("ERROR: TELEGRAM_BOT_TOKEN environment variable is not set.", file=sys.stderr)
        return 1
    if not raw_chat_ids:
        if dry_run:
            raw_chat_ids = "7695772994,8070930921"
        else:
            print("ERROR: TELEGRAM_CHAT_IDS environment variable is not set.", file=sys.stderr)
            return 1

    chat_ids = [cid.strip() for cid in raw_chat_ids.split(",") if cid.strip()]
    questions: list[dict[str, Any]] = load_json(QUESTIONS_PATH)
    total = len(questions)

    state: dict[str, Any] = load_json(
        STATE_PATH,
        default={"next_index": 0, "done": False, "last_sent_at": None, "total_sent": 0},
    )
    next_index = int(state.get("next_index", 0))

    print(f"Loaded {total} questions. Current next_index={next_index}, batch_size={batch_size}, chats={chat_ids}, dry_run={dry_run}")

    if next_index >= total:
        if state.get("done") and not repeat_done:
            print("All questions already finished and 'done' notice was previously sent. Exiting.")
            return 0
        print("All questions completed! Sending 'no question, we done'...")
        ok_chats = send_done_message(token, chat_ids, dry_run=dry_run)
        if ok_chats > 0 and not dry_run:
            state["done"] = True
            state["last_sent_at"] = datetime.now(timezone.utc).isoformat()
            save_state(state)
        return 0 if ok_chats > 0 else 1

    slice_end = min(next_index + batch_size, total)
    batch = [(idx + 1, questions[idx]) for idx in range(next_index, slice_end)]
    print(f"Sending questions Q{batch[0][0]} to Q{batch[-1][0]} (out of {total})...")

    note_chunks = build_note_chunks(batch, total) if send_notes else []
    succeeded_chats = 0

    for chat_id in chat_ids:
        print(f"-> Delivering batch to chat_id={chat_id}")
        header_msg = (
            f"🌅 Good Morning! Daily Current Affairs Quiz (Day {(next_index // batch_size) + 1})\n"
            f"📌 Questions {batch[0][0]} to {batch[-1][0]} of {total} (OPSC & Teaching Exams)\n"
            f"Tap an option to check your answer instantly!"
        )
        telegram_post(token, "sendMessage", {"chat_id": chat_id, "text": header_msg}, dry_run=dry_run)
        time.sleep(delay_seconds)

        chat_sent = 0
        for q_num, q in batch:
            if send_quiz_poll(token, chat_id, q_num, total, q, dry_run=dry_run):
                chat_sent += 1
            else:
                print(f"  WARN: Failed to send Q{q_num} to chat_id={chat_id}")
            if not dry_run:
                time.sleep(delay_seconds)

        if chat_sent > 0:
            succeeded_chats += 1
            for chunk in note_chunks:
                telegram_post(token, "sendMessage", {"chat_id": chat_id, "text": chunk}, dry_run=dry_run)
                if not dry_run:
                    time.sleep(delay_seconds)
        print(f"   Chat {chat_id}: sent {chat_sent}/{len(batch)} polls.")

    if succeeded_chats == 0:
        print("ERROR: Failed to deliver to any chat ID. State will NOT be advanced.", file=sys.stderr)
        return 1

    if not dry_run:
        state["next_index"] = slice_end
        state["done"] = False
        state["total_sent"] = int(state.get("total_sent", 0)) + len(batch)
        state["last_sent_at"] = datetime.now(timezone.utc).isoformat()
        state["last_range"] = f"{batch[0][0]}-{batch[-1][0]}"
        save_state(state)
        print(f"Updated state.json -> next_index={slice_end}/{total}")
    else:
        print(f"[DRY-RUN] Complete. State would advance from {next_index} to {slice_end}/{total}.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
