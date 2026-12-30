# 설계 — 학과 실습실·장비 예약 도우미 에이전트

> 2일차 범위: 조회 기능만, 내 PC 에서만 실행한다. 예약·로그인·클라우드 배포는 없다.

## 1. 구성 요소
| 구성 요소 | 역할 | 파일 |
|---|---|---|
| 데이터 저장소 | 시간표·장비·시드 예약 로딩, 빈 시간 계산(KST) | `lab_agent/data_store.py`, `lab_agent/data/*.json` |
| 로컬 도구 | 빈 시간 조회, 장비 목록 조회 | `lab_agent/tools.py` |
| 구조화 출력 | `AssistantReply` (pydantic) | `lab_agent/schemas.py` |
| 에이전트 조립 | 시스템 프롬프트(오늘 날짜·사용자·규칙), 모델·도구 결합 | `lab_agent/agent_factory.py` |
| 로컬 실행 | 데모 질문 4개를 차례로 묻고 결과를 파일로 남김 | `step1_local/run_local.py` |

## 2. 데이터 모델
- 실습실(`labs.json` 의 `labs`): `lab_id`(LAB-1~3), `name`, `nickname`, `building`, `capacity`
- 시간표(`labs.json` 의 `timetable`): `lab_id`, `weekday`(0=월), `start`, `end`, `course` — 정규 수업이 있는 시간은 비어 있지 않다
- 장비(`equipment.json` 의 `equipment`): `equipment_id`(EQ-01~10), `name`, `category`, `lab_id`, `quantity`, `status`(사용가능/점검중)
- 예약(시드)(`reservations_seed.json` 의 `reservations`): `reservation_id`, `user_id`, `lab_id`, `day_offset`(오늘부터 며칠 뒤), `start`, `duration`, `equipment_ids`, `purpose`
- 운영 시간: 평일 09:00~18:00, 1시간 단위(`labs.json` 의 `operating_hours`)

## 3. 도구 명세
| 도구 | 위치 | 입력 | 출력 |
|---|---|---|---|
| `get_available_slots` | 로컬 | `day`(YYYY-MM-DD), `lab?`, `hour?` | 실습실별 빈 시간대, 막힌 시간(사유만), 요청 시각 가능 여부 |
| `list_equipment` | 로컬 | `keyword?`, `lab?`, `only_available?` | 장비 목록 |

- 입력 이름 뒤의 `?` 는 생략할 수 있다는 뜻이다. `get_available_slots` 는 `day` 만 필수다.
- 막힌 시간은 **사유만** 돌려주고 예약자는 돌려주지 않는다.
- 도구는 이 두 개뿐이다.

## 4. 모델·리전
- 모델: Amazon Bedrock `global.anthropic.claude-haiku-4-5-20251001-v1:0` (global 추론 프로필)
- 리전: `ap-northeast-2`
- 날짜·시간은 모두 KST 기준이다. ‘오늘’은 KST 의 오늘이다.