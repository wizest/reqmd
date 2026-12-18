"""ProDoc repair instructions shared by diagnostics, JSON clients and VS Code."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    title: str
    expected: str
    steps: tuple[str, ...]
    example: str = ""
    stop: str = "수정할 근거가 하나로 확정되지 않으면 편집을 멈추고 원문과 판단이 필요한 사항을 보고하세요."


FIELDS = "requirement_specs, knowledge_files, propagation_docs"
DIRECTIONS = "lateral(동급), upstream(상위 추상화), downstream(하위 구체화)"
SPEC = "  requirement_specs:\n    - ../standards:\n      - DOC_01"
ROUTE = "  propagation_docs:\n    downstream:\n      - design.md"
RULES = {
    "fence.open": Rule(
        "머리말 시작 구분자가 없습니다",
        "첫 줄에 --- 한 줄",
        (
            "이 파일이 ProDoc인지 확인하세요.",
            "기존 메타데이터 위에 시작 구분자를 넣고 끝 구분자와 쌍을 맞추세요.",
        ),
    ),
    "fence.close": Rule(
        "머리말의 끝을 찾을 수 없습니다",
        "첫 줄의 --- 다음에 종료 구분자 --- 한 줄",
        (
            "설정 목록의 마지막 항목과 본문 첫 제목 사이를 확인하세요.",
            "들여쓰기 없이 --- 를 별도 줄에 넣으세요. 본문이나 코드 블록은 옮기지 마세요.",
        ),
        "---\n# 본문",
    ),
    "root.key": Rule(
        "최상위 선언을 구분할 수 없습니다",
        "맨 앞 열에서 reqmd_prodoc: 한 번",
        (
            "머리말에서 중복 선언과 들여쓰기를 확인하세요.",
            "설정과 참조를 보존해 한 키 아래에 합치세요.",
        ),
        "reqmd_prodoc:\n" + SPEC,
    ),
    "field.unknown": Rule(
        "지원하지 않는 설정 이름입니다",
        FIELDS,
        (
            "설정의 목적이 작성 기준, 지식, 전파 대상 중 무엇인지 확인하세요.",
            "해당 키의 철자와 공백 두 칸을 바로잡고 기존 목록을 유지하세요.",
        ),
        "  knowledge_files:\n    - facts.md",
    ),
    "field.duplicate": Rule(
        "같은 설정이 두 번 선언됐습니다",
        "설정별로 하나의 키",
        (
            "첫 선언과 중복 선언의 목록을 비교하세요.",
            "유효한 항목을 한 목록으로 합치고 빈 중복 키만 정리하세요.",
        ),
    ),
    "spec.required": Rule(
        "문서 작성 기준이 없습니다",
        "한 개 이상의 기준 경로와 그 아래의 ID",
        (
            "이 산출물에 적용할 기준 색인 @.md를 확인하세요.",
            "문서 기준 상대 경로와 색인에 존재하는 ID를 추가하세요. 제품 요구사항 ID를 대신 넣지 마세요.",
        ),
        SPEC,
    ),
    "spec.path": Rule(
        "작성 기준의 경로가 비어 있습니다",
        "기준 폴더 또는 @.md 경로 뒤에 콜론",
        (
            "적용할 기준 색인을 찾으세요.",
            "목록 기호 뒤에 실제 경로를 쓰고 그 아래에 적용할 ID를 배치하세요.",
        ),
        SPEC,
    ),
    "spec.orphan": Rule(
        "ID가 어느 기준에 속하는지 알 수 없습니다",
        "경로 항목 아래에 공백 6칸으로 시작하는 ID",
        (
            "해당 ID를 선언한 색인을 확인하세요.",
            "경로 항목을 먼저 쓰고 그 아래에 ID를 들여쓰세요.",
        ),
        SPEC,
    ),
    "spec.id": Rule(
        "작성 기준 ID의 형식이 잘못됐습니다",
        "첫 글자는 영문 대문자이고 이후에는 대문자·숫자·밑줄만 허용",
        (
            "색인 @.md에서 해당 기준 제목을 확인하세요.",
            "대소문자를 임의로 변환하지 말고 확인한 식별자를 그대로 쓰세요.",
        ),
        "      - DOC_01",
    ),
    "spec.empty": Rule(
        "이 경로에 적용할 ID가 없습니다",
        "각 경로에 실제 적용할 기준 ID가 한 개 이상",
        (
            "해당 색인에서 적용 기준을 확인하세요.",
            "경로 바로 아래에 공백 6칸과 목록 기호를 써서 해당 ID를 추가하세요.",
        ),
        SPEC,
    ),
    "entry.duplicate": Rule(
        "같은 항목이 반복됐습니다",
        "같은 목록 안에서 한 항목은 한 번만 선언",
        (
            "아래 위치와 첫 선언의 범위를 대조하세요.",
            "중복 경로에 서로 다른 기준이 있으면 ID를 보존해 합치고 같은 항목만 한 번 남기세요.",
        ),
    ),
    "route.direction": Rule(
        "전파 방향을 해석할 수 없습니다",
        DIRECTIONS,
        (
            "현재 문서와 대상 문서의 책임과 추상화 수준을 비교하세요.",
            "방향을 확정한 다음 해당 키의 이름만 수정하고 대상 목록을 보존하세요.",
        ),
        ROUTE,
    ),
    "route.orphan": Rule(
        "대상 문서에 전파 방향이 없습니다",
        DIRECTIONS,
        (
            "전파 대상의 책임을 확인하세요.",
            "공백 4칸 뒤에 방향 키를 쓰고 공백 6칸 뒤에 대상 파일을 나열하세요.",
        ),
        ROUTE,
    ),
    "layout": Rule(
        "머리말의 항목 구조를 읽을 수 없습니다",
        "공백으로 키 2칸, 경로·방향 4칸, ID·전파 대상 6칸",
        (
            "탭, 목록 기호(- 뒤 공백), 경로와 키 뒤의 콜론을 확인하세요.",
            "잘못된 줄과 부모 항목의 들여쓰기를 함께 맞추세요. 지식 파일은 공백 4칸입니다.",
        ),
        SPEC,
    ),
    "body.duplicate": Rule(
        "본문 ID가 여러 섹션을 가리킵니다",
        "한 문서에서 같은 로컬 ID의 정의는 하나",
        (
            "표시된 첫 정의와 중복 정의의 제목과 내용을 비교하세요.",
            "같은 요구사항인지 확인하세요. 별개라면 ReqMd 규칙으로 식별자를 정하고 참조와 색인을 함께 갱신하세요.",
        ),
    ),
    "knowledge.ledger": Rule(
        "지식 원장의 이력을 확정할 수 없습니다",
        "한 줄에 JSON 객체 하나 · id, version, status, effective, scope, authority, source, text",
        (
            "표시된 원장과 줄을 열어 필드 누락, 중복 키, ID와 승인 이력을 대조하세요.",
            "승인·폐기 이력은 ID별 1부터 연속된 정수 순번, 같은 권한·범위, 이전보다 이르지 않은 효력일이어야 합니다. 폐기는 직전 확정 버전이 approved일 때만 가능합니다. 제안은 proposed로 분리하세요.",
            "실제 승인 기록을 확인해 원본을 복구한 뒤 scan으로 다시 검사하세요.",
        ),
        stop="중복 승인이나 권한 충돌을 임의로 정렬하거나 삭제하지 말고 승인 담당자에게 확인하세요.",
    ),
    "knowledge.binding": Rule(
        "요구사항과 지식 ID를 연결할 수 없습니다",
        "본문 요구사항 안의 별도 줄에 현재 유효한 ID를 한 번씩 선언",
        (
            "코드 블록 밖에서 해당 섹션과 주석 문법을 확인하세요.",
            "knowledge_files에 선언된 원장의 ID·효력일(UTC)·승인 상태를 확인하세요. 제안 또는 미래 버전만 있는 ID는 연결할 수 없습니다.",
        ),
        "<!-- prodoc-evidence: K001 -->",
        stop="검사를 통과하기 위해 근거를 지우거나 임의 승인하지 마세요.",
    ),
    "knowledge.missing": Rule(
        "지식 파일을 찾을 수 없습니다",
        "문서 폴더에서 해석할 수 있는 실제 파일",
        (
            "아래 해석 경로에서 파일 이동, 이름, 확장자와 대소문자를 확인하세요.",
            "확인된 이동이면 knowledge_files 경로를 고치세요. 누락이면 이력에서 승인된 원본을 복구하세요.",
        ),
        stop="검사를 통과하려고 빈 파일을 만들거나 선언을 지우지 마세요. 출처 또는 효력이 불명확하면 보류하세요.",
    ),
    "route.missing": Rule(
        "전파 대상 파일이 없습니다",
        "해당 방향에서 참조할 실제 ProDoc 파일",
        (
            "대상 경로와 폴더 위치를 확인하세요.",
            "이동이 확인되면 방향을 보존해 경로를 고치고 삭제라면 전파 정책 변경 여부를 검토하세요.",
        ),
    ),
    "route.plain": Rule(
        "전파 대상에서 ProDoc 선언을 찾지 못했습니다",
        "대상 Markdown의 정상적인 reqmd_prodoc 머리말",
        (
            "대상 파일의 첫 줄과 끝 구분자, 최상위 키를 확인하세요.",
            "대상을 잘못 지정했다면 승인된 문서로 바로잡으세요. 일반 문서의 자동 변환은 피하세요.",
        ),
    ),
    "route.self": Rule(
        "문서가 자신에게 전파하도록 설정됐습니다",
        "현재 문서와 다른 경로",
        (
            "상대 경로가 현재 파일로 돌아오는지 확인하세요.",
            "전파가 필요한 다른 문서를 확인해 지정하세요. 자기 문서 검토는 start로 등록하세요.",
        ),
    ),
    "route.duplicate": Rule(
        "같은 전파 대상이 중복됐습니다",
        "같은 문서에는 하나의 방향과 경로만 선언",
        (
            "두 선언의 해석 경로와 방향을 대조하세요.",
            "책임 수준에 맞는 방향을 확정하고 하나의 목록에 한 번만 남기세요.",
        ),
        stop="상위와 하위의 책임이 충돌하면 임의로 한 방향을 선택하지 말고 보류하세요.",
    ),
    "index.read": Rule(
        "작성 기준 색인을 읽을 수 없습니다",
        "기준 경로에 있는 UTF-8 @.md 파일",
        (
            "해석한 경로와 읽기 권한, 인코딩을 확인하세요.",
            "올바른 기준 폴더로 경로를 고치거나 원래 색인을 복구하세요. 원문을 색인 대신 연결하지 마세요.",
        ),
    ),
    "index.missing": Rule(
        "색인에 기준 ID가 없습니다",
        "해당 ID의 로컬 원문으로 연결되는 색인 제목 한 개",
        (
            "지정한 @.md를 열어 철자와 적용할 기준 버전을 대조하세요.",
            "원문에 정의가 있고 색인만 오래됐다면 ReqMd 색인을 다시 생성하세요. 선언이 잘못됐다면 확인한 ID만 수정하세요.",
        ),
        stop="유사한 이름은 검색 단서입니다. 일치 근거 없이 다른 ID로 바꾸거나 새 ID를 만들지 마세요.",
    ),
    "index.duplicate": Rule(
        "색인에 같은 ID가 여러 번 나옵니다",
        "ID별 색인 링크 한 개",
        (
            "중복된 각 링크의 원문과 앵커를 대조하세요.",
            "ReqMd 원문 중복을 먼저 해소하고 색인을 다시 생성하세요. 첫 링크를 임의로 선택하지 마세요.",
        ),
    ),
    "source.read": Rule(
        "색인이 가리키는 기준 원문을 읽을 수 없습니다",
        "색인 폴더 기준으로 존재하는 UTF-8 원문",
        (
            "색인의 해당 줄에서 파일 경로와 읽기 권한을 확인하세요.",
            "승인된 원문을 복구하거나 실제 이동 경로로 색인을 다시 생성하세요.",
        ),
    ),
    "source.definition": Rule(
        "기준 ID의 로컬 정의를 하나로 확정할 수 없습니다",
        "코드 블록 밖에 같은 ID의 [ID](@) 제목 하나",
        (
            "원문에서 해당 ID 제목을 검색하고 외부 링크와 코드 예시를 제외하세요.",
            "정의가 없으면 이전 원문을 대조하고 중복이면 기준 소유자와 확인한 뒤 원문과 색인을 함께 정리하세요.",
        ),
    ),
    "source.anchor": Rule(
        "색인 앵커와 기준 제목이 일치하지 않습니다",
        "같은 ID의 실제 제목을 가리키는 앵커",
        (
            "색인 링크와 원문 제목의 ID, 부제목, 변경 이력을 비교하세요.",
            "확인된 원문으로 ReqMd 색인을 재생성하세요. 링크에 맞추려고 요구사항 내용을 바꾸지 마세요.",
        ),
    ),
    "file.read": Rule(
        "검사 대상 파일을 읽지 못했습니다",
        "저장되어 있고 읽을 수 있는 UTF-8 로컬 파일",
        (
            "아래 경로에서 파일 존재와 접근 권한, 인코딩을 확인하세요.",
            "원본을 보존하고 UTF-8로 저장한 뒤 다시 여세요.",
        ),
    ),
}


def span(line, start=0, end=0):
    return {
        "start": {"line": line, "character": start},
        "end": {"line": line, "character": end},
    }


def units(text):
    return len(text.encode("utf-16-le")) // 2


IMPACT = {
    "PD001": "선언을 해석할 수 없어 후속 참조 검사를 진행하지 않았습니다. 이 항목을 고친 다음 다시 검사하세요.",
    "PD002": "문서 관계 또는 입력 근거가 확정되지 않았습니다. 최초 기준선 등록과 해당 문서의 검토가 차단됩니다. 기존 프로젝트의 독립 작업은 계속할 수 있습니다.",
    "PD003": "색인이 가리키는 기준을 검증할 수 없어 해당 ID의 원문 이동과 검토 확정을 차단했습니다.",
    "PD004": "요청이 실패했습니다. 완료로 기록하지 말고 현재 작업 상태를 다시 확인하세요.",
}


def render(data):
    lines = [
        f"[{data['code']} · {data['rule']}] {data['title']}",
        f"위치 · {data['location']}",
        f"검사 기준 · {data['expected']}",
        f"확인된 값 · {data['actual']}",
        f"영향 · {data['impact']}",
    ]
    if data.get("evidence"):
        lines.append("확인 근거 · " + data["evidence"])
    lines.append("수정 순서")
    lines.extend(f"{i}. {step}" for i, step in enumerate(data["steps"], 1))
    if data.get("example"):
        lines.append("형식 예시 (값은 실제 근거로 교체)\n" + data["example"])
    lines.extend(["중단 조건 · " + data["stopIf"], "재검증 · " + data["verify"]])
    return "\n".join(lines)


def issue(path, lines, n, code, key, actual, evidence="", related=()):
    rule = RULES[key]
    n = max(0, min(n, len(lines) - 1))
    line = lines[n] if lines else ""
    offset = len(line) - len(line.lstrip())
    if line[offset:].startswith("- "):
        offset += 2
    start = units(line[:offset])
    data = dict(
        impact=IMPACT[code],
        code=code,
        rule=key,
        title=rule.title,
        location=f"{path} · {n + 1}행 {start + 1}열",
        file=str(path),
        line=n + 1,
        column=start + 1,
        expected=rule.expected,
        actual=actual,
        evidence=evidence,
        steps=list(rule.steps),
        example=rule.example,
        stopIf=rule.stop,
        blocking=True,
        verify="저장 후 ProDoc 문서 다시 검사에서 이 오류가 사라졌는지 확인하고 프로젝트 전체를 검사하세요. 검토 중이면 next로 최신 근거를 확인하세요.",
        recheck=["prodoc_lsp.py", "--diagnose", str(path)],
    )
    item = dict(
        source="ProDoc",
        severity=1,
        code=code,
        range=span(n, start, units(line)),
        data=data,
        message=render(data),
    )
    if related:
        item["relatedInformation"] = [
            dict(location=dict(uri=p.as_uri(), range=span(number - 1)), message=label)
            for p, number, label in related
        ]
    return item


class Blocked(ValueError):
    def __init__(self, data):
        self.data = data
        super().__init__(render(data))


# Runtime failures carry the original evidence alongside the recovery procedure.
WORKFLOW = {
    "unsaved": Rule(
        "검토에 쓰는 문서에 저장하지 않은 변경이 있습니다",
        "현재 프로젝트와 공유 근거가 디스크에 반영된 상태",
        (
            "표시된 파일에서 편집기와 저장본의 차이를 확인하세요.",
            "필요한 변경을 저장하거나 의도하지 않은 편집만 취소하세요. 다른 프로젝트의 무관한 파일은 저장할 필요가 없습니다.",
        ),
    ),
    "baseline": Rule(
        "이 프로젝트의 검토 기준선이 없습니다",
        "검토를 시작한 프로젝트의 .prodoc/workflow.sqlite",
        (
            "열린 폴더가 원래 프로젝트 루트인지 확인하세요.",
            "기존 프로젝트는 상태 백업을 복구하세요. 최초 수정 전의 검토된 문서라면 ‘프로젝트 기준선 등록’(init)을 한 번 실행하세요.",
        ),
        stop="편집이 이미 시작됐고 변경 전 기준을 알 수 없다면 init을 실행하지 마세요.",
    ),
    "initialized": Rule(
        "이미 기준선이 등록돼 있습니다",
        "기존 작업 이력을 보존한 상태",
        (
            "현재 폴더와 이력을 확인하세요.",
            "변경 영향은 scan, 이전 작업은 next로 확인하세요. init을 반복하지 마세요.",
        ),
    ),
    "stale": Rule(
        "확인한 뒤 문서·근거 또는 검토 순서가 바뀌었습니다",
        "동일 작업의 최신 본문과 근거에 대해 발급된 토큰",
        (
            "‘다음 검토 열기’(next)로 작업 번호·대상과 변경 ID를 다시 확인하세요.",
            "같은 대상에 다른 입력이 있으면 drafts의 원래 작업 번호와 related_inputs의 상태를 대조하세요. 만료·차단된 입력을 근거로 사용하지 마세요.",
            "knowledge_delta와 specs_changed를 확인하고 초안과 인용을 재검토한 뒤 새 토큰으로만 finish를 실행하세요.",
        ),
        stop="새 토큰만 복사해 기존 결론을 재전송하지 마세요. 근거가 충돌하면 review로 보류하세요.",
    ),
    "citation": Rule(
        "인용 근거가 없거나 경로·줄 번호가 잘못됐습니다",
        "선언된 파일과 citation_lines 범위 안의 줄 번호",
        (
            "next의 finish_requirements에서 required_files, min_citations, citation_lines를 확인하세요. 지식 원장에서는 evidence_lines의 현재 줄만 사용하고 required_citations를 모두 확인하세요.",
            "실제 판단을 뒷받침하는 줄을 읽고 각 필수 파일에 --cite 경로#줄 옵션을 반복하세요. [0, 0]인 파일만 전체를 확인한 뒤 #0을 씁니다.",
        ),
        '--cite "facts.md#8"',
        "줄 범위만 보고 인용 위치를 만들지 마세요. 근거를 읽을 수 없으면 review로 보류하세요.",
    ),
    "replacement": Rule(
        "ID 이관 대응 또는 재확인이 필요합니다",
        "사라진 각 ID를 실제 추가·수정된 섹션과 연결하고 보류 후 재확인",
        (
            "next의 removed와 changed를 읽고 원본·색인·과거 추적에서 실제 대응을 확인하세요. 분할·병합은 관계마다 --replace 이전ID=현재ID를 반복하세요.",
            "대응안을 --review로 보류하고 resume 후 next에서 replacement_pairs와 replacement_ready를 확인하세요. 만료된 대응안은 새로 검토하세요.",
            "승인과 기존 참조 갱신을 확인한 뒤 --changed --confirm-replacement에 최신 인용과 필요한 --trace를 함께 제출하세요.",
        ),
        stop="삭제만 했거나 제약 손실·승인 여부가 불명확하면 대응을 만들지 말고 일반 보류하세요.",
    ),
    "trace": Rule(
        "입력과 출력의 추적 관계를 확인할 수 없습니다",
        "입력은 input_sections의 실제 ID이며 변경된 출력마다 연결이 필요합니다",
        (
            "next에서 source_lines 원문과 trace_outputs를 비교하세요.",
            "입력과 출력의 인과 관계를 확인하고 출력마다 --trace 입력ID=출력ID를 기록하세요. 여러 관계는 옵션을 반복하세요.",
        ),
        "--trace SYS_01=SW_02",
        "목록 순서나 이름이 비슷하다는 이유로 연결하지 마세요. 대응이 불분명하면 review로 보류하세요.",
    ),
    "mode": Rule(
        "현재 변경 상태에 맞지 않는 검토 결과입니다",
        "finish_requirements.modes에 있는 처리 방식",
        (
            "next에서 removed, outside_changed, source_current와 changed를 확인하세요.",
            "삭제 또는 섹션 밖 변경은 별도 검토하세요. 입력이 만료되고 대상이 그대로라면 superseded로 이전 입력을 재검토할 수 있습니다.",
        ),
    ),
    "held": Rule(
        "보류 번호가 현재 목록에 없습니다",
        "현재 프로젝트의 held에 있는 숫자 ID",
        (
            "next로 현재 보류 목록과 사유를 확인하세요.",
            "보류 사유를 해결한 뒤 원래 ID로 resume을 실행하세요. 이미 재개됐다면 next를 사용하세요.",
        ),
    ),
    "queue": Rule(
        "요청한 작업과 대기열 상태가 일치하지 않습니다",
        "등록된 작업 한 건과 해당 작업의 최신 결과",
        (
            "next에서 pending과 held를 모두 확인하세요.",
            "이미 등록된 작업은 이어서 처리하고 새 요청만 start로 등록하세요. 근거 갱신은 scan을 사용하세요.",
        ),
    ),
    "root": Rule(
        "프로젝트 폴더를 확인할 수 없습니다",
        "전파 대상 문서를 포함한 로컬 프로젝트 폴더",
        (
            "파일 메뉴에서 ‘폴더 열기’로 작업 루트를 여세요.",
            "여러 폴더가 열려 있다면 해당 ProDoc 문서를 선택하고 다시 실행하세요.",
        ),
    ),
    "history": Rule(
        "기존 지식의 승인 이력이 훼손되었습니다",
        "기준선 또는 마지막 직접 검토에서 확정한 ID별 버전과 내용 보존",
        (
            "표시된 원장의 ID와 최초 불일치 버전을 Git 또는 승인 원본과 대조하세요. 원장을 이동했다면 이전 버전도 함께 옮겼는지 확인하세요.",
            "누락·수정된 버전을 원본대로 복구하세요. 정정 또는 폐기는 승인 확인 후 새 순번으로 추가하세요.",
            "저장 후 scan의 issues에서 해당 문서가 사라졌는지 확인하고 next로 재검토하세요.",
        ),
        stop="원장 선언이나 .prodoc을 지워 검사를 우회하지 마세요. 원본을 찾지 못하면 승인 담당자에게 확인하세요.",
    ),
    "project": Rule(
        "프로젝트 파일 또는 검토 상태를 확인할 수 없습니다",
        "읽을 수 있는 프로젝트 문서와 해당 프로젝트의 검토 상태",
        (
            "아래 경로·명령과 실행 중인 검토 작업을 확인하세요.",
            "누락된 파일을 복구하고 문서 다시 검사를 실행하세요. 데이터베이스가 사용 중이면 진행 중인 작업이 끝난 뒤 다시 시도하세요.",
        ),
        stop="검토 이력이나 기준선을 지우지 마세요. 복구할 근거가 없으면 작업을 중단하세요.",
    ),
    "request": Rule(
        "요청을 처리할 수 없습니다",
        "지원하는 명령과 해당 명령에 필요한 입력값",
        (
            "아래 명령과 입력 형식을 확인하세요.",
            "명령 팔레트에서 현재 파일의 ProDoc 문서 다시 검사를 실행하고 확장과 서버 버전이 같은지 확인하세요.",
        ),
    ),
}


def failure(exc, root, command):
    if isinstance(exc, Blocked):
        return exc.data
    actual = str(exc)
    key = "project"
    for prefix, category in [
        ("승인 이력 불일치", "history"),
        ("검토에 사용하는 파일", "unsaved"),
        ("run init", "baseline"),
        ("already initialized", "initialized"),
        ("stale task", "stale"),
        ("files changed", "stale"),
        ("no matching held", "held"),
        ("no pending", "queue"),
        ("self review already", "queue"),
        ("ProDoc 프로젝트", "root"),
        ("provide the project", "root"),
        ("initialize required", "root"),
        ("unknown evidence", "citation"),
        ("invalid citation", "citation"),
        ("repeat --cite", "citation"),
        ("cite current", "citation"),
        ("replacement:", "replacement"),
        ("invalid --trace", "trace"),
        ("missing --trace", "trace"),
        ("choose a finish", "mode"),
    ]:
        if actual.startswith(prefix):
            key = category
            break
    if "unavailable. Choose" in actual:
        key = "mode"
    if isinstance(exc, (NotImplementedError, KeyError, TypeError)):
        key = "request"
    rule = WORKFLOW[key]
    return dict(
        impact=IMPACT["PD004"],
        code="PD004",
        rule="workflow." + key,
        title=rule.title,
        location=f"{root or '폴더 미지정'} · {command}",
        expected=rule.expected,
        actual=actual,
        steps=list(rule.steps),
        example=rule.example,
        stopIf=rule.stop,
        blocking=True,
        verify="문제가 해소됐는지 다시 검사하세요. 검토를 이어갈 때 next로 작업 ID와 최신 근거를 확인한 뒤에만 결과를 확정하세요.",
    )
