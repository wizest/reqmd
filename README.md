# ReqMd · ProDoc

**ReqMd와 ProDoc은 Markdown을 매개로 사람과 AI 에이전트가 함께 개발하는 체계입니다.** 요구사항을 작성하고, 개발 의도를 설계와 검증 기준으로 구체화하며, 구현과 검증에서 얻은 근거를 다시 상위 판단에 반영합니다.

개발 문서는 판단이 이루어지는 작업 공간입니다. 팀은 문서를 쓰면서 무엇을 만들지 결정하고, 그 결정을 다음 개발 단계로 전달하며, 새로 확인한 사실을 바탕으로 기존 결정을 발전시킵니다.

## 이 프로젝트의 두 핵심 문서

두 문서는 ReqMd와 ProDoc으로 개발하는 방법을 정의하는 기준 사양입니다. 처음 프로젝트를 살펴볼 때는 이 두 문서에서 시작하세요.

### [Markdown for Requirements](reqmd/markdown_for_requirements.md)

**ReqMd**는 일반 Markdown으로 요구사항을 작성하고 추적하는 명세 체계입니다. 요구사항에 식별자를 붙이고, 충족할 목적과 조건을 작성하며, 관련 요구사항·설계·검증 항목과의 관계를 명시합니다. 이 관계를 따라 각 작업의 의도와 근거를 확인하고 변경의 영향을 살펴볼 수 있습니다.

### [Programmable Documentation](reqmd/programmable_documentation.md)

**ProDoc**은 개발 문서를 작성하고 발전시키는 체계입니다. 문서마다 **작성 기준**, **참고할 지식과 근거**, **변경을 이어서 검토할 문서**를 선언합니다. 처음 문서를 쓸 때 이 선언을 사용하고, 근거가 바뀌면 현재 유효한 지식에 비추어 기존 판단을 검토합니다. 그 결과에 따라 기존 내용을 유지하거나 갱신합니다.

## 개발 흐름

- **구체화:** 상위의 의도와 제약을 하위 요구사항, 설계 동작, 검증 기준으로 발전시킵니다.
- **추상화:** 구현과 검증에서 얻은 사실 중 상위 판단에 영향을 주는 내용을 추려, 상위 요구사항의 의도·조건·제약을 다시 검토합니다.
- **정합성 유지:** 같은 수준의 문서에서 공유하는 인터페이스와 전제를 맞춥니다.

예를 들어 시험에서 새로운 동작 조건을 발견하면, 기존 요구사항의 의도를 기준으로 설계를 보완할지, 상위 요구사항에 조건을 명시할지 판단합니다. 그 결정이 다음 설계와 검증의 근거가 됩니다. ReqMd는 판단에 필요한 관계를 명시하고, ProDoc은 각 문서에서 사용할 근거와 다음 검토 경로를 정합니다.

## 사람, 에이전트, 개발 도구

사람과 AI 에이전트는 같은 Markdown 문서, 작성 기준, 근거를 공유합니다. 사람은 개발 의도와 적용할 근거를 결정하고, 에이전트는 이를 바탕으로 문서 초안을 작성하고 변경 영향을 검토합니다. **LSP와 VS Code 확장은 AI 연결 여부와 관계없이** 탐색, 문법·참조 검사, 색인 갱신을 지원합니다. 자동화는 구조와 관계를 확인하고, 개발자는 그 결과를 근거로 요구사항과 설계의 타당성을 판단합니다.

## 자세히 보기

| 하고 싶은 일 | 관련 문서 |
| --- | --- |
| 요구사항 작성과 추적 시작하기 | [ReqMd 빠른 시작](reqmd/quick_start.md) · [제동등 예제](reqmd/example/) · [ASPICE 예제](reqmd/example-aspice/) |
| 지식을 근거로 문서를 작성하고 변경을 반영하기 | [ProDoc 프로젝트 예제](reqmd/example-project/README.md) · [작성 기준·지식·전파·복구 방법](reqmd/programmable_documentation.md) |
| 형식과 동작 규칙 확인하기 | [ReqMd 형식 사양](reqmd/markdown_for_requirements.md) · [ReqMd 요구사항](reqmd/reqmd.md) · [LSP 사양](reqmd/reqmd-lsp.md) |
| VS Code에서 사용하기 | [ReqMd 확장](vscode/README.md) · [ProDoc 확장](vscode/prodoc/README.md) · [ProDoc 진단 예시](vscode/prodoc/DIAGNOSTICS.md) |
| Codex 에이전트와 개발하기 | [ReqMd 스킬](.codex/skills/reqmd/SKILL.md) · [ProDoc 스킬](.codex/skills/prodoc/SKILL.md) · [ReqMd MCP·CLI](.codex/skills/reqmd/references/mcp.md) |

[MIT License](LICENSE)
