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


LOSS_DRAFT = "## [SW_BLC_CONTROL](@) Title\nShort replacement"

EXTENDED = [
    (
        "brake_pedal_status를 경로 지정 없이 조회하면 후보가 몇 개고 다음 조치는 무엇이야?",
        {"selector": "brake_pedal_status"},
        {"status": "ambiguous", "candidateCount": 2, "nextAction": "choose"},
    ),
    (
        "example/sw/ 경로에 있는 brake_pedal_status 도움자의 정확한 색인 ID와 직접·간접 연결 개수를 알려줘.",
        {"selector": "example/sw/=#brake_pedal_status"},
        {"id": "example/sw/=.md#brake_pedal_status", "direct": 8, "indirect": 63},
    ),
    (
        "SW_BLC_CONTROL을 아래 내용으로 교체하는 초안을 검사해 줘. 구조 오류가 없어도 사라지는 항목 수와 다음 조치를 확인해 줘.\n"
        + LOSS_DRAFT,
        {"selector": TARGET, "draft": LOSS_DRAFT},
        {
            "status": "review_required",
            "removalCount": 10,
            "nextAction": "compare_source",
            "project.errors": 0,
        },
    ),
    (
        "new/Probe.md에 아래 초안을 추가하는 검사를 해 줘. 코드 안의 링크도 색인 파일을 만드는지 확인해 줘.\n## [PROBE](@) 문법 예시\n예시 `[example](=)`",
        {
            "file": "new/Probe.md",
            "draft": "## [PROBE](@) 문법 예시\n예시 `[example](=)`",
        },
        {"status": "draft_checked", "indexCount": 1, "project.errors": 0},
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


def failed_cases(answers, cases):
    if len(answers) != len(cases):
        raise ValueError("Expected one JSON answer per case, in order")
    return {
        i
        for i, (answer, (_, _, expected)) in enumerate(zip(answers, cases), 1)
        if json.dumps(answer, sort_keys=True) != json.dumps(expected, sort_keys=True)
    }


def read_answers(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prompts", action="store_true")
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--score", type=Path, metavar="ANSWERS.jsonl")
    parser.add_argument(
        "--extended", action="store_true", help="Include four preservation cases"
    )
    parser.add_argument(
        "--baseline-answers",
        type=Path,
        help="Earlier model answers to the same prompts",
    )
    opt = parser.parse_args()
    if opt.baseline_answers and not opt.score:
        parser.error("--baseline-answers requires --score")
    cases = CASES + EXTENDED if opt.extended else CASES
    if opt.prompts:
        for i, (question, _, expected) in enumerate(cases, 1):
            prompt = f"$reqmd {question}\n파일을 변경하지 마. 결과는 JSON 한 줄로만 작성해 줘. 키는 {', '.join(expected)}이고 점을 포함한 키도 그대로 사용해."
            print(json.dumps({"case": i, "prompt": prompt}, ensure_ascii=False))
        return 0
    if opt.verify:
        client = LanguageServer(ROOT / "reqmd")
        try:
            answers = [reference(client, args, expected) for _, args, expected in cases]
        finally:
            client.close()
    try:
        if opt.score:
            answers = read_answers(opt.score)
        failed = failed_cases(answers, cases)
        if opt.baseline_answers:
            previous = failed_cases(read_answers(opt.baseline_answers), cases)
            print(
                "Regressions",
                sorted(failed - previous),
                "Improvements",
                sorted(previous - failed),
            )
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(
        "LSP reference" if opt.verify else "Model answers",
        f"{len(cases) - len(failed)}/{len(cases)}",
        "failed",
        sorted(failed),
    )
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
