"""구조화 출력(Structured Output) 스키마.

에이전트의 최종 답을 자유 문장이 아니라 정해진 JSON 모양으로 받으면
웹 화면·평가·다른 시스템이 결과를 안정적으로 쓸 수 있다.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SlotSuggestion(BaseModel):
    lab_id: str = Field(description="실습실 ID (예: LAB-2)")
    date: str = Field(description="날짜 YYYY-MM-DD")
    time_range: str = Field(description="시간대 HH:MM-HH:MM")


class AssistantReply(BaseModel):
    """실습실·장비 예약 도우미의 최종 응답."""

    intent: Literal[
        "check_availability", "list_equipment", "make_reservation", "cancel_reservation",
        "my_reservations", "recommendation", "usage_report", "colleagues", "refuse", "other",
    ] = Field(description="사용자 요청의 의도 분류")
    answer: str = Field(description="사용자에게 보여 줄 한국어 답변(2~5문장)")
    available: bool | None = Field(default=None, description="특정 시간 가능 여부를 물었을 때 true/false, 해당 없으면 null")
    suggestions: list[SlotSuggestion] = Field(default_factory=list, description="추천하거나 확인된 빈 시간대")
    equipment_names: list[str] = Field(default_factory=list, description="답변에 언급한 장비 이름")
    reservation_id: str | None = Field(default=None, description="예약·취소를 실행했다면 예약 ID")
    mail_sent_to: list[str] = Field(default_factory=list, description="예약·취소 결과로 메일이 발송된 동료 이름(도구 결과의 mail_sent_to)")
    needs_confirmation: bool = Field(default=False, description="예약 실행 전에 사용자 확인이 더 필요하면 true")