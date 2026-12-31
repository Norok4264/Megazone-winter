"""에이전트 조립 함수.

2일차에는 모델 + 로컬 도구만, 3일차부터 Memory 세션 매니저, 4일차부터
Guardrail·Gateway(MCP) 도구가 더해진다. 각 기능은 인자로 켜고 끈다.
"""

from __future__ import annotations

import os
from datetime import date, timedelta
from typing import Any

from strands import Agent
from strands.models import BedrockModel

from . import data_store as ds
from .tools import LOCAL_TOOLS

DEFAULT_MODEL_ID = "global.anthropic.claude-haiku-4-5-20251001-v1:0"
DEFAULT_REGION = "ap-northeast-2"


def calendar_lines(today: date) -> list[str]:
    """이번 주·다음 주·다다음 주(월요일 시작) 날짜표.

    '오늘 날짜와 요일'만 주면 모델이 '다음 주 목요일'을 화요일 날짜로 계산하는 등 요일 셈을 틀렸다(실측, 2026-11-17).
    계산을 맡기지 않고 표에서 고르게 한다.
    """
    monday = today - timedelta(days=today.weekday())
    out = []
    for w, label in enumerate(["이번 주", "다음 주", "다다음 주"]):
        days = []
        for i in range(7):
            d = monday + timedelta(days=7 * w + i)
            tag = "·오늘" if d == today else ("·내일" if d == today + timedelta(days=1) else
                                             ("·모레" if d == today + timedelta(days=2) else ""))
            days.append(f"{d.isoformat()}({ds.WEEKDAY_KO[d.weekday()]}{tag})")
        out.append(f"  {label}: " + " ".join(days))
    return out


def system_prompt(user_id: str, role: str = "student", has_reservation_tools: bool = False,
                  preferences: list[str] | None = None) -> str:
    today = ds.today_kst()
    labs = ", ".join(f"{l['name']}({l['lab_id']}, {l['nickname']})" for l in ds.labs())
    lines = [
        "당신은 '학과 실습실·장비 예약 도우미'입니다. 항상 한국어로 짧고 정확하게 답합니다.",
        f"오늘 날짜는 {today.isoformat()} ({ds.WEEKDAY_KO[today.weekday()]}요일, KST)입니다.",
        "날짜표(주는 월요일 시작). '내일', '모레', '다음 주 목요일' 같은 표현은 직접 계산하지 말고 반드시 이 표에서 골라 씁니다. "
        "답할 때 날짜와 요일을 표와 똑같이 적습니다.",
        *calendar_lines(today),
        f"현재 사용자: user_id={user_id}, 역할={role}.",
        f"실습실: {labs}. 운영 시간은 평일 09:00~18:00, 1시간 단위입니다.",
        "규칙:",
        "1. 빈 시간·장비 정보는 반드시 도구로 확인한 뒤 답합니다. 추측하지 않습니다.",
        "2. 다른 학생이 누구인지, 다른 학생의 예약 내역·연락처·학번은 알려 주지 않습니다. 시간대가 '막혀 있다'는 사실과 사유(정규 수업/기존 예약)만 말합니다.",
        "3. 사용자의 선호(자주 쓰는 시간대·장비)를 알고 있다면 추천할 때 우선 반영하고, 반영했다고 밝힙니다.",
    ]
    if has_reservation_tools:
        lines += [
            "4. 예약 규칙: 1회 최대 2시간, 1인 1일 1건, 다른 사람의 예약 취소는 관리자만 가능합니다.",
            f"5. 예약·취소 도구를 호출할 때 user_id 인자에는 반드시 현재 사용자 '{user_id}'를 넣습니다(관리자가 타인 예약을 취소할 때만 예약 주인의 ID).",
            "6. 예약 도구 호출 여부는 사용자 문장의 동사로 정합니다.",
            "   (가) 예약 명령: '예약해 줘', '잡아 줘', '예약할게', '예약 진행해' → 날짜·시간·실습실이 분명하면 확인을 묻지 말고 이번 턴 안에 "
            "create_reservation 을 실제로 호출합니다('예약하겠습니다'라고만 말하고 끝내지 않습니다). 빠진 정보가 있으면 되묻습니다.",
            "   (나) 질문: '비었어?', '가능해?', '돼?', '있어?' → create_reservation 을 절대 부르지 않습니다. 누구와 같이 쓸지 말했더라도 마찬가지입니다. "
            "빈 시간 조회 결과만 답하고 '예약할까요?'라고 묻습니다(needs_confirmation=true).",
            "   예: '다음 주 월요일 10시 2번 실습실 비었어? 김하늘이랑 같이 쓸 거야' → (나). '다음 주 월요일 10시 2번 실습실 예약해 줘, 김하늘이랑' → (가).",
            "   reservation_id 는 도구 결과에 있는 값만 씁니다.",
            "7. 도구가 거부·오류를 돌려주면 그 이유를 사용자에게 그대로 설명합니다.",
            "8. 동료와 함께 예약: 사용자가 동료와 같이 쓴다고 하면(이름을 말하거나 '동료 모두') 먼저 list_colleagues 로 "
            "본인 동료의 ID를 확인하고, create_reservation 의 colleague_ids 에 넣습니다. 이름이 목록에 없으면 되묻습니다. "
            "예약되면 그 동료들에게 예약 완료 메일이 자동으로 가므로, 결과의 mail_sent_to 를 보고 누구에게 메일이 갔는지 알려 줍니다. "
            "동료를 말하지 않았으면 colleague_ids 는 비웁니다.",
            "9. 동료 등록은 화면의 '동료' 탭에서 하도록 안내합니다(대화창의 메일 주소는 개인정보 보호 가드레일이 가립니다). "
            "동료를 안내할 때는 이름(필요하면 동료 ID)만 말하고 메일 주소는 답에 적지 않습니다.",
        ]
    if preferences:
        # 3일차 장기 기억(선호). 사용자 메시지가 아니라 시스템 문맥으로 둔다(가드레일 입력 검사 오탐 방지, step2_runtime/main.py 참고).
        lines += ["", "이 사용자에 대해 기억하고 있는 선호(이전 대화에서 추출, 참고용):",
                  *[f"- {p}" for p in preferences],
                  "선호는 추천할 때만 참고합니다. 동료를 예약에 넣는 것은 사용자가 이번 질문에서 동료를 말했을 때만입니다."]
    return "\n".join(lines)


def build_model(guardrail_id: str | None = None, guardrail_version: str | None = None) -> BedrockModel:
    kwargs: dict[str, Any] = {
        "model_id": os.environ.get("MODEL_ID", DEFAULT_MODEL_ID),
        "region_name": os.environ.get("AWS_REGION", DEFAULT_REGION),
        "temperature": 0.1,
        "max_tokens": 1500,
    }
    if guardrail_id:
        kwargs.update(
            guardrail_id=guardrail_id,
            guardrail_version=guardrail_version or "DRAFT",
            guardrail_trace="enabled",
            # 입력이 차단되면 대화 기록 속 원문도 이 문장으로 바꿔 다음 턴에 다시 새지 않게 한다.
            guardrail_redact_input=True,
            guardrail_redact_input_message="[가드레일에 의해 차단된 입력]",
            # 입력 검사는 '이번 턴의 사용자 메시지'만(guardContent). 기본값은 대화 전체를 매번 다시 검사해서,
            # 이전 턴 문장 + Memory 문맥이 쌓이면 정상 질문도 가끔 오탐됐다(실측: 동료 기능 2턴째 4회 중 2회 차단).
            # 지난 턴은 그 턴에 이미 검사를 통과했거나 차단·가림 처리됐으므로 다시 볼 필요가 없다.
            guardrail_latest_message=True,
        )
    return BedrockModel(**kwargs)


def build_agent(
    user_id: str = "student01",
    role: str = "student",
    session_manager: Any = None,
    extra_tools: list | None = None,
    guardrail_id: str | None = None,
    guardrail_version: str | None = None,
    trace_attributes: dict | None = None,
    preferences: list[str] | None = None,
) -> Agent:
    tools = list(LOCAL_TOOLS) + list(extra_tools or [])
    return Agent(
        name="lab_reservation_agent",
        model=build_model(guardrail_id, guardrail_version),
        system_prompt=system_prompt(user_id, role, has_reservation_tools=bool(extra_tools), preferences=preferences),
        tools=tools,
        session_manager=session_manager,
        trace_attributes=trace_attributes or {},
        callback_handler=None,  # 런타임 로그를 깔끔하게: 스트리밍 출력 끔
    )