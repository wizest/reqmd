# Example Project ProDoc Set

This folder contains sample project work products written as ProDoc Markdown documents.
Each document uses `reqmd_prodoc` frontmatter and declares `requirement_specs` from the Automotive SPICE process and work product requirements in `../example-aspice`.

The sample project is a compact brake assist controller example used to demonstrate requirement, architecture, design, verification, validation, and support work products.

`Project_Knowledge.md` provides shared domain and responsibility context for ProDoc `UpdateContent` operations.

Propagation is intentionally connected through nearby abstraction levels. For example, a change in `SW_REQ_ACTIVATION_DECISION` should propagate downstream to software architecture and verification, while its upstream impact is summarized toward system requirements or system architecture rather than copied verbatim. RequirementSection-level relationships created by those updates are maintained in `@.md`.

## 지식 갱신과 방향별 판단 예제

실습은 이 폴더와 인접한 example-aspice 폴더를 함께 복사해서 진행합니다. 수정 전에 기준선을 등록합니다. 여기서 다루는 조건은 실습용 가정이며 실제 제품의 승인 근거로 사용할 수 없습니다.

공유 지식 Project_Knowledge.md에 새로운 판단 근거를 추가했다고 가정합니다. 예를 들어 “자체 시험 중 보조가 일시 중지돼도 일반 제동이 유지되어야 한다”는 결정이 승인된 경우입니다. 출처, 적용 범위, 효력 시점, 기존 결정과의 관계를 함께 남깁니다. scan을 실행하면 공유 지식을 참조하는 10개 문서가 검토 대상이 됩니다. 각 문서는 자기 책임 범위에서만 판단합니다.

| 검토 방향 | 문서와 식별자 | 판단 예시 |
| --- | --- | --- |
| 직접 영향 | System_Requirements.md의 SYS_REQ_NORMAL_BRAKING_PRESERVATION | 기존의 보조 불가 조건에 자체 시험이 포함되는지 확인하고 필요하면 명시합니다. |
| 상위 추상화 | Stakeholder_Requirements.md의 STK_REQ_BRAKE_ASSIST | 운전자 관점에서 일반 제동 보존이 이미 보장되면 구현 조건을 추가하지 않고 추적 근거만 남깁니다. |
| 하위 구체화 | Software_Requirements.md의 SW_REQ_FAIL_SILENT_OUTPUT | 자체 시험 상태를 소프트웨어가 판단할 책임과 신호 근거가 있으면 보조 압력 요청을 비활성화할 조건과 검증 기준을 명시합니다. 신호가 정의되지 않았으면 보류합니다. |
| 동급 정합성 | Support_Management.md | 변경 근거와 영향 기록의 일관성을 검토합니다. 상위 요구사항을 새로 정의하지 않습니다. |

최초 결정이 나중에 특정 차종에만 적용된다고 정정되면 해당 지식을 다시 갱신하고 scan을 실행합니다. 이전 결정의 적용 범위를 재평가하고 영향이 없어진 문서도 그 사유를 남깁니다. 변경 내용이 없는 경로에서는 추가 전파를 만들지 않습니다.
