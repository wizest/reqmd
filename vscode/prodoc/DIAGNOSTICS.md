# ProDoc 오류를 읽고 복구하는 방법

## 실제 진단 예시

예제 System_Requirements.md의 정상 ID SYS_2_BP_1을 메모리에서 SYS_2_BP_11로 바꿔 검사했습니다. 아래 출력은 저장소 경로를 <프로젝트>로 줄였습니다.

```text
[PD002 · index.missing] 색인에 기준 ID가 없습니다
위치 · <프로젝트>/reqmd/example-project/System_Requirements.md · 5행 9열
검사 기준 · 해당 ID의 로컬 원문으로 연결되는 색인 제목 한 개
확인된 값 · <프로젝트>/reqmd/example-aspice/@.md: SYS_2_BP_11 색인 항목이 0개입니다. 실제 링크를 하나만 두세요.
영향 · 문서 관계 또는 입력 근거가 확정되지 않았습니다. 최초 기준선 등록과 해당 문서의 검토가 차단됩니다. 기존 프로젝트의 독립 작업은 계속할 수 있습니다.
확인 근거 · 기준 ../example-aspice · ID SYS_2_BP_11 · 색인 <프로젝트>/reqmd/example-aspice/@.md · 유사 ID (확인 필요) SYS_2_BP_1, SYS_2_BP_6, SYS_2_BP_5
수정 순서
1. 지정한 @.md를 열어 철자와 적용할 기준 버전을 대조하세요.
2. 원문에 정의가 있고 색인만 오래됐다면 ReqMd 색인을 다시 생성하세요. 선언이 잘못됐다면 확인한 ID만 수정하세요.
중단 조건 · 유사한 이름은 검색 단서입니다. 일치 근거 없이 다른 ID로 바꾸거나 새 ID를 만들지 마세요.
재검증 · 저장 후 ProDoc 문서 다시 검사에서 이 오류가 사라졌는지 확인하고 프로젝트 전체를 검사하세요. 검토 중이면 next로 최신 근거를 확인하세요.
```

실습에서는 변경 전 ID가 확인되므로 원래 값으로 복구한 뒤 진단이 사라지는지 검사합니다. 실제 문서에서는 첫 후보가 맞다는 보장이 없습니다. 원문과 적용 기준을 먼저 대조하세요.

## 작업 순서

1. VS Code 문제 패널에서 해당 줄을 선택합니다. 탐색기 또는 명령 팔레트의 **ProDoc: 오류 상세 및 수정 가이드**에서 전체 내용을 확인합니다.
2. 작은 모델에는 **ProDoc: 첫 오류와 수정 단계 JSON 복사** 결과만 전달합니다. 먼저 수정 중인 파일을 저장하고 경로와 내용에 민감한 정보가 있는지 확인하세요.
3. 기준에 맞는 수정 근거가 하나로 좁혀졌을 때만 해당 항목을 변경합니다. 판단이 필요한 내용은 보류합니다.
4. 같은 파일을 다시 검사한 뒤 전체 프로젝트를 확인합니다. 보류된 작업이 있다면 최신 근거와 원래 보류 사유를 다시 대조합니다.

저장소 루트의 터미널에서도 같은 진단을 조회할 수 있습니다. 첫 명령은 파일 하나를 검사합니다. 두 번째는 프로젝트 전체를 검사합니다. 세 번째는 이미 기준선을 등록한 프로젝트에서 다음 작업을 조회하며 변경된 근거가 있으면 검토 작업을 등록합니다.

```sh
python -I -B .codex/skills/prodoc/scripts/prodoc_lsp.py --diagnose reqmd/example-project/System_Requirements.md
python .codex/skills/prodoc/scripts/validate_prodoc.py reqmd/example-project
python .codex/skills/prodoc/scripts/workflow.py --json-errors reqmd/example-project next
```

## 세부 규칙 목록

| 규칙 | 문제 | 확인해야 할 기준 |
| --- | --- | --- |
| `fence.open` | 머리말 시작 구분자가 없습니다 | 첫 줄에 --- 한 줄 |
| `fence.close` | 머리말의 끝을 찾을 수 없습니다 | 첫 줄의 --- 다음에 종료 구분자 --- 한 줄 |
| `root.key` | 최상위 선언을 구분할 수 없습니다 | 맨 앞 열에서 reqmd_prodoc: 한 번 |
| `field.unknown` | 지원하지 않는 설정 이름입니다 | requirement_specs, knowledge_files, propagation_docs |
| `field.duplicate` | 같은 설정이 두 번 선언됐습니다 | 설정별로 하나의 키 |
| `spec.required` | 문서 작성 기준이 없습니다 | 한 개 이상의 기준 경로와 그 아래의 ID |
| `spec.path` | 작성 기준의 경로가 비어 있습니다 | 기준 폴더 또는 @.md 경로 뒤에 콜론 |
| `spec.orphan` | ID가 어느 기준에 속하는지 알 수 없습니다 | 경로 항목 아래에 공백 6칸으로 시작하는 ID |
| `spec.id` | 작성 기준 ID의 형식이 잘못됐습니다 | 첫 글자는 영문 대문자이고 이후에는 대문자·숫자·밑줄만 허용 |
| `spec.empty` | 이 경로에 적용할 ID가 없습니다 | 각 경로에 실제 적용할 기준 ID가 한 개 이상 |
| `entry.duplicate` | 같은 항목이 반복됐습니다 | 같은 목록 안에서 한 항목은 한 번만 선언 |
| `route.direction` | 전파 방향을 해석할 수 없습니다 | lateral(동급), upstream(상위 추상화), downstream(하위 구체화) |
| `route.orphan` | 대상 문서에 전파 방향이 없습니다 | lateral(동급), upstream(상위 추상화), downstream(하위 구체화) |
| `layout` | 머리말의 항목 구조를 읽을 수 없습니다 | 공백으로 키 2칸, 경로·방향 4칸, ID·전파 대상 6칸 |
| `body.duplicate` | 본문 ID가 여러 섹션을 가리킵니다 | 한 문서에서 같은 로컬 ID의 정의는 하나 |
| `knowledge.missing` | 지식 파일을 찾을 수 없습니다 | 문서 폴더에서 해석할 수 있는 실제 파일 |
| `route.missing` | 전파 대상 파일이 없습니다 | 해당 방향에서 참조할 실제 ProDoc 파일 |
| `route.plain` | 전파 대상에서 ProDoc 선언을 찾지 못했습니다 | 대상 Markdown의 정상적인 reqmd_prodoc 머리말 |
| `route.self` | 문서가 자신에게 전파하도록 설정됐습니다 | 현재 문서와 다른 경로 |
| `route.duplicate` | 같은 전파 대상이 중복됐습니다 | 같은 문서에는 하나의 방향과 경로만 선언 |
| `index.read` | 작성 기준 색인을 읽을 수 없습니다 | 기준 경로에 있는 UTF-8 @.md 파일 |
| `index.missing` | 색인에 기준 ID가 없습니다 | 해당 ID의 로컬 원문으로 연결되는 색인 제목 한 개 |
| `index.duplicate` | 색인에 같은 ID가 여러 번 나옵니다 | ID별 색인 링크 한 개 |
| `source.read` | 색인이 가리키는 기준 원문을 읽을 수 없습니다 | 색인 폴더 기준으로 존재하는 UTF-8 원문 |
| `source.definition` | 기준 ID의 로컬 정의를 하나로 확정할 수 없습니다 | 코드 블록 밖에 같은 ID의 [ID](@) 제목 하나 |
| `source.anchor` | 색인 앵커와 기준 제목이 일치하지 않습니다 | 같은 ID의 실제 제목을 가리키는 앵커 |
| `file.read` | 검사 대상 파일을 읽지 못했습니다 | 저장되어 있고 읽을 수 있는 UTF-8 로컬 파일 |
| `workflow.unsaved` | 검토에 쓰는 문서에 저장하지 않은 변경이 있습니다 | 현재 프로젝트와 공유 근거가 디스크에 반영된 상태 |
| `workflow.baseline` | 이 프로젝트의 검토 기준선이 없습니다 | 검토를 시작한 프로젝트의 .prodoc/workflow.sqlite |
| `workflow.initialized` | 이미 기준선이 등록돼 있습니다 | 기존 작업 이력을 보존한 상태 |
| `workflow.stale` | 확인한 뒤 문서·근거 또는 검토 순서가 바뀌었습니다 | 동일 작업의 최신 본문과 근거에 대해 발급된 토큰 |
| `workflow.citation` | 인용 근거가 없거나 경로·줄 번호가 잘못됐습니다 | 선언된 파일과 citation_lines 범위 안의 줄 번호 |
| `workflow.trace` | 입력과 출력의 추적 관계를 확인할 수 없습니다 | 입력은 input_sections의 실제 ID이며 변경된 출력마다 연결이 필요합니다 |
| `workflow.mode` | 현재 변경 상태에 맞지 않는 검토 결과입니다 | finish_requirements.modes에 있는 처리 방식 |
| `workflow.held` | 보류 번호가 현재 목록에 없습니다 | 현재 프로젝트의 held에 있는 숫자 ID |
| `workflow.queue` | 요청한 작업과 대기열 상태가 일치하지 않습니다 | 등록된 작업 한 건과 해당 작업의 최신 결과 |
| `workflow.root` | 프로젝트 폴더를 확인할 수 없습니다 | 전파 대상 문서를 포함한 로컬 프로젝트 폴더 |
| `workflow.project` | 프로젝트 파일 또는 검토 상태를 확인할 수 없습니다 | 읽을 수 있는 프로젝트 문서와 해당 프로젝트의 검토 상태 |
| `workflow.request` | 요청을 처리할 수 없습니다 | 지원하는 명령과 해당 명령에 필요한 입력값 |
| `python.start` | 확장이 언어 서버를 시작하지 못함 | Python 3.10 이상과 prodoc.pythonPath 실행 경로 |

## 원장 오류 구분

- PD002 knowledge.ledger는 원장 자체의 오류입니다. 폐기 대상이 없으면 직전 확정 버전을 확인하세요. proposed는 승인으로 인정되지 않습니다.
- PD004 workflow.history는 검토 기준선과의 불일치입니다. 예를 들어 원장 두 개 중 하나를 분리하고 나머지 K1 v1을 덮어쓰면 K1 v1 내용 변경으로 표시됩니다. 승인 원본을 복원한 다음 정정을 새 버전으로 추가하고 영향 검사를 반복합니다.

## ID 이관

PD004 workflow.replacement는 이전 ID 대응이 누락 또는 중복됐거나, 대상이 실제 변경된 ID가 아니거나, 유효한 대응안의 재확인이 빠진 경우입니다. 다음 검토에서 removed·changed와 replacement_pairs를 대조합니다. 보류 시에만 대응을 등록합니다. 재개 후 replacement_ready가 거짓이면 최신 근거로 다시 검토하세요. 대응 없는 삭제는 보류합니다.

## 복수 입력과 workflow.stale

현재 입력 문서를 편집하지 않아도 같은 대상으로 들어오는 다른 입력이 바뀌면 확인 요청이 만료됩니다. 지식·본문 변경 영향 검사에서 drafts와 issues를 확인하세요. 초안 번호와 원래 입력이 일치하는지 확인하고, 현행 입력만 비교한 뒤 새 결정을 기록합니다. 다른 입력의 ID로 초안을 대신 확정하지 마세요.
