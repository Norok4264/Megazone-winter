"""실습실·장비 데이터 저장소.

- 2일차: 로컬 JSON(정규 수업 시간표 + 시드 예약)만 사용한다.
- 4일차 이후: 환경 변수 RESERVATION_TABLE 이 있으면 DynamoDB 예약도 함께 반영한다.

모든 날짜·시간은 한국 표준시(KST, UTC+9) 기준이다.
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

KST = timezone(timedelta(hours=9))
DATA_DIR = Path(__file__).parent / "data"
WEEKDAY_KO = ["월", "화", "수", "목", "금", "토", "일"]


def _load(name: str) -> dict[str, Any]:
    with open(DATA_DIR / name, encoding="utf-8") as f:
        return json.load(f)


LABS_DOC = _load("labs.json")
EQUIPMENT_DOC = _load("equipment.json")
SEED_DOC = _load("reservations_seed.json")


def today_kst() -> date:
    """오늘 날짜(KST). 테스트 재현을 위해 LAB_AGENT_TODAY=YYYY-MM-DD 로 고정할 수 있다."""
    fixed = os.environ.get("LAB_AGENT_TODAY")
    if fixed:
        return date.fromisoformat(fixed)
    return datetime.now(KST).date()


def labs() -> list[dict[str, Any]]:
    return LABS_DOC["labs"]


def equipment() -> list[dict[str, Any]]:
    return EQUIPMENT_DOC["equipment"]


def resolve_lab_id(text: str | None) -> str | None:
    """'2번 실습실', 'LAB-2', '회로' 같은 표현을 lab_id 로 바꾼다. 못 찾으면 None."""
    if not text:
        return None
    t = text.strip().upper().replace(" ", "")
    for lab in labs():
        cands = {lab["lab_id"], lab["name"].replace(" ", ""), lab["nickname"].replace(" ", "")}
        if t in {c.upper() for c in cands}:
            return lab["lab_id"]
    for lab in labs():
        num = lab["lab_id"].split("-")[1]
        if t in {num, f"{num}번", f"LAB{num}"}:
            return lab["lab_id"]
    return None


def seed_reservations(base: date | None = None) -> list[dict[str, Any]]:
    """시드 예약의 day_offset 을 실제 날짜로 바꿔 돌려준다(주말은 제외)."""
    base = base or today_kst()
    out = []
    for r in SEED_DOC["reservations"]:
        d = base + timedelta(days=r["day_offset"])
        if d.weekday() >= 5:
            continue
        item = {k: v for k, v in r.items() if k != "day_offset"}
        item["date"] = d.isoformat()
        item["status"] = "CONFIRMED"
        out.append(item)
    return out


def _dynamodb_reservations(day: str) -> list[dict[str, Any]]:
    table_name = os.environ.get("RESERVATION_TABLE")
    if not table_name:
        return []
    import boto3
    from boto3.dynamodb.conditions import Key

    table = boto3.resource("dynamodb").Table(table_name)
    resp = table.query(IndexName="by_date", KeyConditionExpression=Key("date").eq(day))
    items = []
    for it in resp.get("Items", []):
        if it.get("status") != "CONFIRMED":
            continue
        items.append(
            {
                "reservation_id": it["reservation_id"],
                "user_id": it["user_id"],
                "lab_id": it["lab_id"],
                "date": it["date"],
                "start": int(it["start"]),
                "duration": int(it["duration"]),
            }
        )
    return items


def reservations_on(day: str) -> list[dict[str, Any]]:
    """특정 날짜의 확정 예약 목록. DynamoDB 를 쓰면 시드도 DynamoDB 에 들어가 있으므로 DynamoDB 만 본다."""
    if os.environ.get("RESERVATION_TABLE"):
        return _dynamodb_reservations(day)
    return [r for r in seed_reservations() if r["date"] == day]


def busy_blocks(lab_id: str, day: date) -> list[dict[str, Any]]:
    """해당 실습실·날짜에 막혀 있는 시간 블록(정규 수업 + 예약). 개인 정보(누가 예약했는지)는 넣지 않는다."""
    blocks = []
    for t in LABS_DOC["timetable"]:
        if t["lab_id"] == lab_id and t["weekday"] == day.weekday():
            blocks.append({"start": t["start"], "end": t["end"], "reason": f"정규 수업({t['course']})"})
    for r in reservations_on(day.isoformat()):
        if r["lab_id"] == lab_id:
            blocks.append({"start": r["start"], "end": r["start"] + r["duration"], "reason": "기존 예약"})
    return sorted(blocks, key=lambda b: b["start"])


def free_hours(lab_id: str, day: date) -> list[int]:
    """비어 있는 1시간 슬롯의 시작 시각 목록."""
    oh = LABS_DOC["operating_hours"]
    if day.weekday() not in oh["open_weekdays"]:
        return []
    taken = set()
    for b in busy_blocks(lab_id, day):
        taken.update(range(b["start"], b["end"]))
    return [h for h in range(oh["open"], oh["close"]) if h not in taken]


def hours_to_ranges(hours: list[int]) -> list[str]:
    """[9,10,11,14] -> ['09:00-12:00', '14:00-15:00']"""
    ranges, start, prev = [], None, None
    for h in hours:
        if start is None:
            start = prev = h
        elif h == prev + 1:
            prev = h
        else:
            ranges.append(f"{start:02d}:00-{prev + 1:02d}:00")
            start = prev = h
    if start is not None:
        ranges.append(f"{start:02d}:00-{prev + 1:02d}:00")
    return ranges