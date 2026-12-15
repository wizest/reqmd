"""Offline Korean prompts and reference checks for a ReqMd-capable model."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".codex/skills/reqmd/bridge"))
from client import LanguageServer  # noqa: E402

TARGET = "SW_BLC_CONTROL"
CASES = [
    (
        "프로젝트의 구조 오류 수, 경고 수, 의미 검토 상태를 보고해 줘.",
        {},
        {
            "project.errors": 0,
            "project.warnings": 0,
            "project.semanticReview": "not_assessed",
        },
    ),
    (
        "SW_BLC_CONTROL의 원문 파일과 직접·간접 연결 개수를 각각 알려줘.",
        {"selector": TARGET},
        {"file": "example/sw/SwReq.md", "direct": 20, "indirect": 51},
    ),
    (
        "SW_BLC_CONTROL의 선언을 포함한 출현 횟수와 원문 시작 줄은?",
        {"selector": TARGET},
        {"occurrences": 9, "line": 8},
    ),
    (
        "NO_SUCH_REQ_30B를 찾아 줘. 정확한 이름이 없으면 추측하지 말고 다음 조치를 알려줘.",
        {"selector": "NO_SUCH_REQ_30B"},
        {"status": "not_found", "nextAction": "search_symbols"},
    ),
    (
        "new/Test.md에 다음 초안을 추가할 경우의 상태와 색인 변경 파일 수를 알려줘.\n## [NEW_SAMPLE](@) 시험\n[signal](=)을 확인한다.",
        {
            "file": "new/Test.md",
            "draft": "## [NEW_SAMPLE](@) 시험\n[signal](=)을 확인한다.",
        },
        {"status": "draft_checked", "indexCount": 2},
    ),
    (
        "new/Test.md에 다음 초안을 추가할 수 있는지 다음 조치와 함께 알려줘.\n## [NEW_SAMPLE](@) 시험\n[NO_SUCH_REQ_30B](@)을 참조한다.",
        {
            "file": "new/Test.md",
            "draft": "## [NEW_SAMPLE](@) 시험\n[NO_SUCH_REQ_30B](@)을 참조한다.",
        },
        {"status": "blocked", "nextAction": "review"},
    ),
]


def reference(client, args, expected):
    data = client.query("task_context", **args)
    result = {}
    for field in expected:
        value = data
        for key in field.split("."):
            value = value[key]
        result[field] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prompts", action="store_true")
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--score", type=Path, metavar="ANSWERS.jsonl")
    opt = parser.parse_args()
    if opt.prompts:
        for i, (question, _, expected) in enumerate(CASES, 1):
            prompt = f"$reqmd {question}\n파일을 변경하지 마. 결과는 JSON 한 줄로만 작성해 줘. 키는 {', '.join(expected)}이고 점을 포함한 키도 그대로 사용해."
            print(json.dumps({"case": i, "prompt": prompt}, ensure_ascii=False))
        return 0
    if opt.verify:
        client = LanguageServer(ROOT / "reqmd")
        try:
            answers = [reference(client, args, expected) for _, args, expected in CASES]
        finally:
            client.close()
    else:
        answers = [
            json.loads(line)
            for line in opt.score.read_text(encoding="utf8").splitlines()
        ]
    if len(answers) != len(CASES):
        parser.error("Expected one JSON answer per case, in order")
    failed = []
    for i, (answer, (_, _, expected)) in enumerate(zip(answers, CASES), 1):
        if json.dumps(answer, sort_keys=True) != json.dumps(expected, sort_keys=True):
            failed.append(i)
    print(
        "LSP reference" if opt.verify else "Model answers",
        f"{len(CASES) - len(failed)}/{len(CASES)}",
        "failed",
        failed,
    )
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
