# ReqMd Quick Start

이 문서는 ReqMd를 처음 사용할 때 필요한 최소 작성 절차를 설명합니다. 상세 기준은 `markdown_for_requirements.md`를 따릅니다.

Codex 검증 도구에는 PyYAML이 필요합니다. 저장소 루트에서 `python -m pip install -r .codex/skills/reqmd/requirements.txt`로 설치합니다.

## 1. 요구사항 경로 만들기

요구사항 경로는 요구사항 문서와 두 색인 파일을 함께 두는 디렉토리입니다.

```plaintext
sw/
  SwReq.md
  @.md
  =.md
```

- `SwReq.md`: 요구사항 섹션(RequirementSection)과 일반 섹션(GeneralSection)을 담는 문서입니다.
- `@.md`: 식별자 관계와 식별자가 사용한 도움자를 기록하는 색인입니다.
- `=.md`: 도움자 연결과 도움자를 사용한 식별자를 기록하는 색인입니다.

두 색인에는 본문에서 추출한 정보와 직접 작성한 관계가 함께 있습니다. 색인에만 기록한 식별자 간 관계와 도움자 간 연결은 본문에서 복원할 수 없으므로 기존 색인을 보존하면서 갱신합니다.

색인 파일은 링크 목록만 포함합니다. YAML 속성자는 요구사항 섹션 안의 요구사항 속성(RequirementAttributes)에만 작성합니다.

## 2. 요구사항 섹션 작성하기

요구사항 하나는 하나의 요구사항 섹션으로 작성합니다. 요구사항 제목(RequirementHeader)은 식별자 링크로 시작합니다.

````markdown
# Software Requirements

## [SW_BRAKE_LAMP_REQUEST](@) 브레이크 램프 요청

```yaml
Type: Functional
Status: Draft
Priority: Must
Verification: Test
```

- [brake_pedal_status](=)가 눌림 상태인 경우, 제동 제어기는 [brake_lamp_request](=)를 활성화해야 합니다.
- [brake_pedal_status](=)가 해제 상태인 경우, 제동 제어기는 [brake_lamp_request](=)를 비활성화해야 합니다.

## 배경 설명

이 일반 섹션은 요구사항 식별자로 시작하지 않으므로 색인 대상이 아닙니다.
````

기본 규칙:

- 식별자는 `SCREAMING_SNAKE_CASE`를 사용합니다.
- 일반 도움자는 `snake_case`를 사용합니다.
- 구현 도움자는 `[=ActualName](=)`처럼 표시 텍스트를 `=`로 시작하고 실제 코드, 모델, 포트 이름을 보존합니다.
- 일반 섹션은 색인 생성, 색인 검증, 추적성 계산의 대상이 아닙니다.
- 요구사항 본문은 EARS(Easy Approach to Requirements Syntax) 형식을 권장합니다. 조건과 기대 응답은 품질 검토에서 확인합니다.
- 검증 목적이 독립적이면 섹션을 나눕니다. 같은 목적에 필요한 여러 동작은 함께 작성할 수 있습니다.
- 하위 요구사항은 속성을 상속하지 않습니다. 제목 깊이와 본문 식별자 참조는 자동으로 추적 관계를 만들지 않습니다. 본문 참조 대상은 실제로 존재해야 합니다.
- 추적이나 영향 분석이 필요한 대상을 도움자로 선택합니다. 이름이 같아도 대상 색인 경로가 다르면 서로 다른 식별자 또는 도움자입니다.
- 정의에는 `(@)`만 쓰고 외부 경로는 참조에만 씁니다. YAML은 제목 직후 한 블록까지 허용하고 중복 키는 금지합니다.
- 본문 표의 링크는 포함하고 코드 안의 링크는 제외합니다. 기존 요구사항에서 더 이상 쓰지 않는 도움자의 사용 링크는 자동 제거합니다. 미사용 도움자 정의는 보존하고 경고합니다. 색인의 자기 참조는 오류입니다.
- 삭제로 끊어진 링크는 작성자 확인 후 처리합니다. 같은 색인에서 앵커가 충돌하면 작성자가 해결합니다.

## 3. 식별자 색인 작성하기

`@.md`에는 요구사항 식별자별 관계를 적습니다.

````markdown
# Identifier Index

## [SW_BRAKE_LAMP_REQUEST](SwReq.md#sw_brake_lamp_request-브레이크-램프-요청)

- [brake_pedal_status](=#brake_pedal_status)
- [brake_lamp_request](=#brake_lamp_request)
````

색인 섹션 제목의 링크는 원문 요구사항 섹션으로 이동해야 합니다. 이때 fragment는 원문 heading 전체를 기준으로 작성합니다.

색인 섹션 본문의 목록 링크는 관계있는 식별자의 색인 섹션이나 현재 요구사항에서 사용한 도움자의 색인 섹션으로 이동해야 합니다. 목록 링크도 `@#sw_brake_lamp_request`, `../sys/@#sys_blc_pedal_on`, `=#brake_lamp_request`처럼 대상 색인 heading 기준의 fragment를 포함합니다.

식별자끼리 또는 도움자끼리는 한쪽에만 기록하는 것이 기본입니다. 의존 관계가 명확하면 의존하는 쪽에서 의존 대상으로 링크합니다. 양방향 기록도 허용하며, 도구는 어느 쪽에서든 관계를 찾을 수 있어야 합니다. 요구사항에서 사용한 도움자는 본문을 기준으로 도구가 `@.md`와 `=.md` 양쪽에 사용 관계를 기록해야 합니다.

## 4. 도움자 색인 작성하기

`=.md`에는 요구사항 본문에 나온 도움자별 연결 정보와 그 도움자를 사용한 식별자를 적습니다.

````markdown
# Helper Index

## brake_pedal_status

- [SW_BRAKE_LAMP_REQUEST](@#sw_brake_lamp_request)

## brake_lamp_request

- [SW_BRAKE_LAMP_REQUEST](@#sw_brake_lamp_request)
````

도움자 색인 섹션 제목은 링크 없이 도움자 이름만 적습니다. 도움자는 여러 요구사항에서 사용될 수 있으므로 섹션 제목에서 하나의 원문 위치로 링크하지 않습니다. 색인 섹션 본문의 목록 링크는 연결되는 도움자나 이 도움자를 사용한 식별자의 색인 섹션으로 이동해야 하며, `=#brake_lamp_request`, `../swdd/=#brakelampreq`, `@#sw_brake_lamp_request`처럼 fragment를 포함합니다.

## 5. 작성 후 확인하기

요구사항을 작성하거나 수정한 뒤에는 다음을 확인합니다.

- 요구사항 제목이 `[IDENTIFIER](@)`로 시작하는가?
- 일반 섹션이 색인 대상에서 제외되었는가?
- 식별자 이름이 `SCREAMING_SNAKE_CASE` 형식인가?
- 일반 도움자 이름이 `snake_case` 형식인가?
- 구현 도움자가 실제 구현 이름을 보존하는가?
- 같은 요구사항 경로 안에서 식별자가 중복되지 않는가?
- 요구사항 본문에 나온 주요 도움자가 `=.md`에 있는가?
- `@.md`의 제목 링크가 원문 요구사항 섹션 fragment를 정확히 가리키는가?
- `=.md`의 도움자 색인 섹션 제목에 링크가 없는가?
- `@.md`, `=.md`의 목록 링크가 대상 색인 섹션 fragment를 정확히 가리키는가?
- 색인 파일에 YAML 코드블록이 없는가?
- 요구사항 본문이 EARS 규칙에 따라 조건과 기대 응답을 구분해 표현하는가?
- 요구사항 하나가 하나의 검증 가능한 목적을 표현하는가?

## 6. 최소 템플릿

아래 예제는 같은 디렉토리에 `Document.md`, `@.md`, `=.md`를 저장합니다.

````markdown
## [REQ_ID](@) 짧은 제목

```yaml
Type: Functional
Status: Draft
Priority: Must
Verification: Test
Variant: Common
```

- 조건이 성립하는 경우, 시스템은 [target](=)을 기대 상태로 만들어야 합니다.
````

`@.md`:

```markdown
## [REQ_ID](Document.md#req_id-짧은-제목)

- [target](=#target)
```

`=.md`:

```markdown
## target

- [REQ_ID](@#req_id)
```

## 7. 다음 단계

문서가 늘어나면 다음 기준을 적용합니다.

- 시스템 요구사항, 소프트웨어 요구사항, 설계, 테스트는 경로를 나누어 관리합니다.
- 관계 종류는 링크 속성보다 경로와 문서 배치로 드러나게 합니다.

저장소 루트에서 기본 예제를 검사하면 13개 Markdown 파일이 통과합니다. 직접 만든 예제는 마지막 인자를 해당 디렉토리로 바꾸어 확인합니다.

```sh
python .codex/skills/reqmd/scripts/validate_reqmd.py reqmd/example
```

## 8. 부분 검증과 영향 분석, 이동 미리보기

저장소 루트에서 다음 명령을 실행합니다. 첫 번째 명령은 기본 예제 전체에서 링크를 해석하며 `sw`만 검사합니다. 마지막 명령은 파일을 변경하지 않습니다.

```sh
python .codex/skills/reqmd/scripts/validate_reqmd.py reqmd/example --target sw
python .codex/skills/reqmd/scripts/analyze_impact.py reqmd/example 'sw/@#sw_blc_control'
python .codex/skills/reqmd/scripts/move_requirement.py reqmd/example 'sw/@#sw_blc_control' sw/control/Control.md
```

이름이 중복되면 출력된 후보 중 하나를 경로와 함께 지정합니다. 직접·간접 연결은 최단 거리로 구분합니다. 확인된 경로를 바탕으로 실제 변경 필요성을 검토합니다.

이동을 적용하려면 마지막 명령에 `--apply`를 추가합니다. 선택한 제목과 본문만 이동하며 뒤따르는 제목은 그대로 둡니다. 변경 이력은 Git에서 관리합니다. 삭제된 식별자의 재사용은 피하도록 권장합니다.

## 9. 커밋 전 관계 누락 확인

```sh
python .codex/skills/reqmd/scripts/validate_reqmd.py reqmd/example --baseline HEAD
```

마지막 커밋과 현재 파일을 비교합니다. 이미 커밋했다면 `HEAD` 대신 변경 전 커밋을 지정합니다. `REVIEW: missing relation`이 나오면 삭제나 이동이 의도된 변경인지 확인합니다. 비교는 파일을 수정하지 않습니다.
