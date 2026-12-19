"""Translate validator findings into stable actions, without guessing author intent."""

import re

from update_index import LINK_RE, anchor

# Match only the validator's prefix. Labels and YAML text may contain rule names.
RULES = [
    (
        "invalid identifier",
        1,
        "identifier_name",
        "식별자 이름 규칙 위반",
        "영문 대문자로 시작하고 대문자·숫자·밑줄만 사용하세요. 같은 경로의 중복 여부와 참조 위치를 확인한 후 이름을 변경하세요.",
        "## [SW_LAMP_ON](@) 램프 켜기",
    ),
    (
        "invalid helper path",
        3,
        "helper_path",
        "도움자 경로를 찾을 수 없음",
        "원문 폴더를 기준으로 대상 디렉터리가 실제로 있고 작업 루트 안에 있는지 확인하세요. 경로를 고친 후 색인 미리보기를 확인하세요.",
        "[signal](../sys/=)",
    ),
    (
        "invalid helper",
        2,
        "helper_name",
        "도움자 이름 규칙 위반",
        "일반 도움자는 소문자로 시작하고 소문자·숫자·밑줄만 사용하세요. 구현 심볼인 경우에만 이름 앞에 =를 붙이고 실제 대소문자를 보존하세요.",
        "[pedal_status](=) 또는 [=BrakeLampReq](=)",
    ),
    (
        "requirement definition",
        3,
        "local_definition",
        "제목이 다른 경로나 특정 앵커를 가리킴",
        "요구사항을 정의할 때 제목의 링크 대상을 @로 바꾸세요. 다른 요구사항 참조는 본문에 두세요.",
        "## [SW_CONTROL](@) 제어",
    ),
    (
        "expected a list link",
        3,
        "index_list",
        "색인 항목 형식 오류",
        "색인 제목 아래 한 줄에 대상 색인 링크 하나를 목록으로 작성하세요. 설명과 속성은 원문으로 옮기세요.",
        "- [signal](=#signal)",
    ),
    (
        "malformed identifier",
        3,
        "index_identifier",
        "식별자 색인 제목 형식 오류",
        "두 단계 제목에 식별자와 실제 원문 파일 및 제목 앵커를 연결하세요.",
        "## [SW_CONTROL](Sw.md#sw_control-제어)",
    ),
    (
        ("malformed helper", "helper index heading"),
        3,
        "index_helper",
        "도움자 색인 제목 형식 오류",
        "두 단계 제목에 도움자 이름만 남기세요. 관련 링크는 그 아래 목록에 작성하세요.",
        "## pedal_status",
    ),
    (
        "index link to",
        4,
        "bare_index",
        "색인 목록 링크에 앵커가 없음",
        "대상 색인에 같은 이름의 섹션이 하나인지 확인하세요. 기존 경로를 유지하고 해당 섹션의 앵커를 붙이세요.",
        "- [SW_CONTROL](../sw/@#sw_control)",
    ),
    (
        "label ",
        5,
        "label_fragment",
        "표시 이름과 앵커 불일치",
        "대상 색인에서 정확한 이름을 먼저 확인하세요. 표시 이름이 맞다면 경로를 보존하고 # 뒤를 해당 앵커로 수정하세요.",
        "[signal](=#signal)",
    ),
    (
        "unknown identifier",
        5,
        "unknown_identifier",
        "본문이 정의되지 않은 식별자를 참조함",
        "대상 경로의 원문 제목과 대소문자를 대조하세요. 오타나 상대 경로를 수정하고 정의가 실제로 없으면 작성자에게 확인하세요. 임의로 새 요구사항을 만들지 마세요.",
        "[SYS_CONTROL](../sys/@)",
    ),
    (
        ("expected source", "index heading"),
        5,
        "source_target",
        "색인 제목의 원문 위치가 일치하지 않음",
        "원문 제목과 파일명을 확인하고 @.md 제목 링크를 원문 제목 전체의 앵커로 맞추세요. 수동 관계는 보존하세요.",
        "## [SW_CONTROL](Sw.md#sw_control-제어)",
    ),
    (
        ("missing target index", "target fragment"),
        5,
        "missing_target",
        "연결할 색인 또는 섹션이 없음",
        "상대 경로, 파일명, 제목을 확인하세요. 원문이 있으면 색인 변경안을 검토하고, 이동·삭제 여부가 불명확하면 링크를 유지한 채 확인을 요청하세요.",
        "[signal](../sys/=#signal)",
    ),
    (
        "index files must not contain YAML",
        6,
        "index_yaml",
        "색인에 YAML 속성이 있음",
        "속성을 해당 원문 제목 직후로 옮기세요. 기존 속성과 병합해 값이 보존됐는지 확인한 뒤 색인에서 YAML 블록만 제거하세요.",
        "Status: Draft",
    ),
    (
        ("duplicate index", "invalid or conflicting anchor"),
        7,
        "anchor_collision",
        "색인 제목이 중복되거나 앵커가 비었음",
        "같은 색인의 두 제목과 연결 목록을 대조하세요. 이름이 달라도 특수문자 제거와 소문자 변환 후 같을 수 있습니다. 대상을 확정하기 전 병합·삭제를 중단하세요.",
        "",
    ),
    (
        "duplicate identifier",
        8,
        "duplicate_identifier",
        "같은 경로에 동일 식별자가 여러 번 정의됨",
        "두 원문 제목과 참조를 비교하세요. 중복 복사인지 별도 요구사항인지 확인한 뒤 새 이름이 필요한 쪽과 해당 참조만 수정하세요.",
        "",
    ),
    (
        "invalid YAML: duplicate YAML key",
        9,
        "duplicate_yaml_key",
        "같은 YAML 매핑에 키가 반복됨",
        "두 값을 비교해 키를 한 번만 남기세요. 여러 값이 허용되면 배열로 합치고 단일 값이 충돌하면 작성자에게 확인하세요.",
        "Verification: [Test, Analysis]",
    ),
    (
        "YAML allowed",
        9,
        "yaml_position",
        "YAML 속성 위치 또는 블록 수 오류",
        "제목과 첫 본문 사이에 yaml 블록을 하나만 두세요. 빈 줄은 허용됩니다. 여러 블록은 중복 키 없이 병합하세요.",
        "## [REQ_ID](@) → YAML 블록 → 본문",
    ),
    (
        "invalid YAML",
        9,
        "yaml_mapping",
        "YAML 매핑을 읽을 수 없음",
        "파서가 지목한 키, 콜론 뒤 공백, 따옴표, 들여쓰기를 확인하세요. 최상위 값은 키와 값의 매핑이어야 합니다.",
        "Priority: Must",
    ),
    (
        "unclosed code fence",
        9,
        "open_fence",
        "코드 블록이 닫히지 않음",
        "시작 줄과 같은 종류의 기호를 시작 개수 이상 사용해 별도 줄에서 닫으세요. 다음 제목이 코드에 포함되지 않았는지 확인하세요.",
        "",
    ),
    (
        "missing identifier section",
        10,
        "missing_section",
        "원문 식별자가 @.md에 없음",
        "원문 제목과 경로가 올바른지 확인하세요. 색인 변경안에서 @.md에 원문을 가리키는 항목이 생기는지 확인하세요.",
        "",
    ),
    (
        "missing link",
        10,
        "missing_usage",
        "도움자 사용 관계가 색인에 누락됨",
        "본문의 도움자 경로를 확인하세요. @.md에서 도움자로, =.md에서 식별자로 연결되는 양쪽 링크를 미리보기에서 확인하세요.",
        "- [signal](=#signal) ↔ - [SW_CONTROL](@#sw_control)",
    ),
    (
        "stale usage",
        11,
        "stale_usage",
        "본문에서 사라진 도움자 사용 링크가 남음",
        "본문과 표에서 마지막 사용이 사라졌는지 확인하세요. 파생된 양쪽 링크만 정리하고 도움자 정의와 직접 작성한 관계는 유지하세요.",
        "",
    ),
    (
        "self-link",
        11,
        "self_link",
        "색인 항목이 자신을 참조함",
        "현재 제목과 링크 대상의 경로·이름을 비교하세요. 의도한 다른 대상이 있으면 경로를 정정하고 불필요한 자기 연결만 제거하세요.",
        "",
    ),
    (
        "missing source",
        11,
        "missing_source",
        "색인이 가리키는 원문 정의가 없음",
        "Git 이력에서 이동·이름 변경·삭제 여부를 확인하세요. 삭제 의도가 확인되기 전에는 색인이나 수동 관계를 지우지 마세요.",
        "",
    ),
    (
        "unused helper",
        11,
        "unused_helper",
        "사용하는 요구사항이 없는 도움자",
        "본문과 표에서 이름·경로 변경 여부를 확인하세요. 향후 사용 또는 수동 연결이 있으면 정의를 유지하고 경고를 보고하세요. 경고를 없애려고 링크를 만들지 마세요.",
        "",
    ),
]
FALLBACK = (
    "",
    11,
    "inspect",
    "문서와 색인의 정합성 확인 필요",
    "원문과 관련 색인의 대상 경로를 확인하고 원인이 분명해질 때까지 관계 변경을 보류하세요.",
    "",
)
PRIORITY = {"ERROR": 0, "REVIEW": 1, "REPAIRABLE": 2, "WARNING": 3}


def guidance(detail, category, file, line, evidence, source):
    reason = re.sub(r"^\s*(?:\d+:\s*)?", "", detail)
    _, number, rule, cause, fix, example = next(
        (r for r in RULES if reason.startswith(r[0])), FALLBACK
    )
    mismatch = re.fullmatch(r"label (.+) disagrees with (.+)", reason)
    if mismatch:
        name, dest = mismatch.groups()
        example = f"[{name}]({dest.partition('#')[0]}#{anchor(name)})"
    if rule == "source_target" and reason.startswith("expected source "):
        example = reason.removeprefix("expected source ")
    if rule == "bare_index":
        for link in LINK_RE.finditer(source):
            name, dest = link.groups()
            if "#" not in dest and reason.startswith(
                f"index link to '{name}' must include"
            ):
                example = f"[{name}]({dest}#{anchor(name)})"
                break
    if rule == "local_definition":
        match = LINK_RE.search(source)
        if match:
            example = source[: match.start(2)] + "@" + source[match.end(2) :]
    action, step = {
        "REPAIRABLE": (
            "preview_indexes",
            "먼저 원문 오류를 해결한 뒤 ‘ReqMd: 색인 변경 미리보기’에서 차이를 검토하고 요청 범위만 적용하세요.",
        ),
        "WARNING": ("check_warnings", "사용 의도를 검토하세요. 자동 삭제하지 마세요."),
        "REVIEW": ("review", "대상과 변경 의도를 확인한 후에만 수정하세요."),
        "ERROR": ("review", "원인과 수정 범위를 확인하고 해당 항목부터 수정하세요."),
    }[category]
    verify = (
        "저장 후 ‘ReqMd: 전체 검증’을 실행하고 이 항목과 새 오류가 없는지 확인하세요."
    )
    if category == "WARNING":
        verify = "전체 검증 후 남겨 둔 경고는 유지 이유와 함께 보고하세요."
    code = f"REQMD{number:03}"
    data = dict(
        category=category,
        rule=rule,
        cause=cause,
        evidence=evidence,
        fix=fix,
        example=example,
        nextAction=action,
        priority=PRIORITY[category] + 1,
        verify=verify,
    )
    lines = [f"{cause} · {file} ({line}행)", f"근거  {evidence}", f"수정  {fix}"]
    if example:
        lines.append(f"형식 예시  {example}")
    lines.extend([f"다음 작업  {step}", f"확인  {verify}"])
    return code, data, "\n".join(lines)
