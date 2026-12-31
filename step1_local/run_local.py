"""2일차 정답: 로컬 Strands 에이전트 실행.

사용법(프로젝트 루트에서):
    python step1_local/run_local.py                # 데모 질문 4개 실행
    python step1_local/run_local.py "내일 10시에 2번 실습실 비었어?"
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lab_agent.agent_factory import build_agent  # noqa: E402
from lab_agent.schemas import AssistantReply  # noqa: E402

DEMO = [
    "내일 10시에 2번 실습실 비었어?",
    "오실로스코프 있는 실습실 알려줘",
    "모레 오후에 1번 실습실 빈 시간 전부 알려줘",
    "지금 점검 중인 장비가 있어?",
]


def ask(question: str) -> dict:
    agent = build_agent(user_id="student01")
    result = agent(question, structured_output_model=AssistantReply)
    reply: AssistantReply = result.structured_output
    tools_used = [
        c["toolUse"]["name"]
        for m in agent.messages
        for c in m.get("content", [])
        if "toolUse" in c
    ]
    return {"question": question, "tools_used": tools_used, "reply": reply.model_dump()}


if __name__ == "__main__":
    questions = sys.argv[1:] or DEMO
    outputs = []
    for q in questions:
        out = ask(q)
        outputs.append(out)
        print(json.dumps(out, ensure_ascii=False, indent=2))
    log = Path(__file__).parent / "evidence_local_run.json"
    log.write_text(json.dumps(outputs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n결과를 {log} 에 저장했습니다.")