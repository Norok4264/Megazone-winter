"""2일차 로컬 도구 2개: 빈 시간 조회, 장비 목록 조회.

도구의 docstring 은 LLM 이 읽는 '도구 설명'이므로 무엇을 언제 쓰는지 분명히 적는다.
"""

from __future__ import annotations

from datetime import date

from strands import tool

from . import data_store as ds


@tool
def get_available_slots(day: str, lab: str | None = None, hour: int | None = None) -> dict:
    """실습실의 빈 시간을 조회한다.

    Args:
        day: 조회할 날짜(YYYY-MM-DD). '내일' 같은 표현은 시스템 프롬프트의 오늘 날짜로 계산해서 넣는다.
        lab: 실습실 이름 또는 ID(예: '2번 실습실', 'LAB-2'). 생략하면 3개 실습실 모두 조회한다.
        hour: 특정 시작 시각(0~23)만 확인하고 싶을 때 지정한다(예: 10 → 10:00~11:00 슬롯).

    Returns:
        실습실별 빈 시간대, 막힌 시간대(사유만, 예약자 정보 없음), 요청 시각의 가능 여부.
    """
    try:
        d = date.fromisoformat(day)
    except ValueError:
        return {"error": f"날짜 형식이 잘못되었습니다: {day} (YYYY-MM-DD)"}

    lab_ids = [l["lab_id"] for l in ds.labs()]
    if lab:
        lid = ds.resolve_lab_id(lab)
        if not lid:
            return {"error": f"알 수 없는 실습실입니다: {lab}", "labs": [l["name"] for l in ds.labs()]}
        lab_ids = [lid]

    oh = ds.LABS_DOC["operating_hours"]
    result = {
        "date": d.isoformat(),
        "weekday": ds.WEEKDAY_KO[d.weekday()],
        "operating_hours": f"{oh['open']:02d}:00-{oh['close']:02d}:00 (평일만 운영)",
        "labs": [],
    }
    for lid in lab_ids:
        info = next(l for l in ds.labs() if l["lab_id"] == lid)
        free = ds.free_hours(lid, d)
        entry = {
            "lab_id": lid,
            "name": info["name"],
            "free_ranges": ds.hours_to_ranges(free),
            "busy": [
                {"time": f"{b['start']:02d}:00-{b['end']:02d}:00", "reason": b["reason"]}
                for b in ds.busy_blocks(lid, d)
            ],
        }
        if hour is not None:
            entry["requested_hour"] = f"{hour:02d}:00-{hour + 1:02d}:00"
            entry["requested_hour_available"] = hour in free
        result["labs"].append(entry)
    if d.weekday() >= 5:
        result["note"] = "주말에는 실습실을 운영하지 않습니다."
    return result


@tool
def list_equipment(keyword: str | None = None, lab: str | None = None, only_available: bool = False) -> dict:
    """실습 장비 목록을 조회한다.

    Args:
        keyword: 장비 이름·분류 검색어(예: '오실로스코프', '계측'). 생략하면 전체.
        lab: 실습실 이름 또는 ID로 필터(예: '1번 실습실').
        only_available: True 이면 '사용가능' 상태인 장비만 돌려준다.

    Returns:
        장비 ID, 이름, 분류, 위치(실습실), 보유 수량, 상태 목록.
    """
    items = ds.equipment()
    if keyword:
        k = keyword.replace(" ", "")
        items = [e for e in items if k in e["name"].replace(" ", "") or k in e["category"]]
    if lab:
        lid = ds.resolve_lab_id(lab)
        items = [e for e in items if e["lab_id"] == lid]
    if only_available:
        items = [e for e in items if e["status"] == "사용가능"]
    lab_names = {l["lab_id"]: l["name"] for l in ds.labs()}
    return {
        "count": len(items),
        "equipment": [{**e, "lab_name": lab_names[e["lab_id"]]} for e in items],
    }


LOCAL_TOOLS = [get_available_slots, list_equipment]