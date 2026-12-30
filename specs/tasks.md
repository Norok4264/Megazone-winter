# 태스크 — 학과 실습실·장비 예약 도우미 에이전트

> 태스크 하나를 끝내면: 확인 → `[x]` 체크 → 커밋. `(REQ-xx)`는 requirements.md와 연결됩니다.

## 2일차 — 스펙 + 로컬 에이전트

- [ ] T2-1 가짜 데이터 확인: 실습실 3곳·시간표, 장비 10종, 시드 예약 5건 (`lab_agent/data/`)
- [ ] T2-2 빈 시간 계산 로직(KST, 시간표+예약, 주말 제외) (`lab_agent/data_store.py`) (REQ-01, 03, 04)
- [ ] T2-3 도구 2개 `get_available_slots`, `list_equipment` (`lab_agent/tools.py`) (REQ-01, 02)
- [ ] T2-4 구조화 출력 스키마 `AssistantReply` (`lab_agent/schemas.py`) (REQ-05)
- [ ] T2-5 시스템 프롬프트·에이전트 조립 (`lab_agent/agent_factory.py`)
- [ ] T2-6 로컬 실행 `python step1_local/run_local.py`
  - 완료 조건: 데모 4문항이 도구를 호출하고 JSON 으로 답한다 → `step1_local/evidence_local_run.json`