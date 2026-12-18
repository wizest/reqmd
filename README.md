# Requirements as Markdown

이 저장소는 Markdown으로 요구사항과 문서 추적성을 관리하기 위한 두 가지 형식을 정의합니다.

## Markdown for Requirements (ReqMd)

ReqMd는 일반 Markdown의 heading, link, YAML code block을 사용합니다. 별도의 Markdown 확장 문법을 만들지 않고, 요구사항 본문과 `@.md`/`=.md` 색인을 일관되게 작성하고 검증하는 것이 목적입니다.

## Programmable Documentation (ProDoc)

ProDoc은 문서의 YAML frontmatter에 `reqmd_prodoc`을 선언해 에이전트가 어떤 요구사항을 만족해야 하는지, 어떤 지식 파일을 참고해야 하는지, 어떤 문서로 변경을 전파해야 하는지 알 수 있게 합니다. ProDoc 문서 자체도 일반 Markdown이며, 필요할 때 ReqMd 요구사항과 색인을 참조합니다.

## 문서

- [ReqMd 요구사항](reqmd/reqmd.md)과 [LSP 요구사항](reqmd/reqmd-lsp.md)은 ReqMd 형식으로 작성한 사양서입니다. 두 사양서의 색인은 [식별자](reqmd/@.md)와 [도움자](reqmd/=.md)로 나뉩니다.

- [`reqmd/markdown_for_requirements.md`](reqmd/markdown_for_requirements.md): ReqMd 핵심 문법과 작성 규칙
- [`reqmd/quick_start.md`](reqmd/quick_start.md): ReqMd 빠른 시작
- [`reqmd/programmable_documentation.md`](reqmd/programmable_documentation.md): ProDoc 개념, frontmatter, propagation 규칙
- [`reqmd/example/`](reqmd/example/): Brake Lamp Controller ReqMd 예제
- [`reqmd/example-aspice/`](reqmd/example-aspice/): ASPICE 기반 ReqMd 요구사항 예제
- [`reqmd/example-project/`](reqmd/example-project/): ProDoc 기반 프로젝트 문서 예제

## 구성

```plaintext
.
├── reqmd/                    # ReqMd/ProDoc 설명 문서와 예제
├── reqmd/example/            # Brake Lamp Controller ReqMd 예제
├── reqmd/example-aspice/     # ASPICE 기반 ReqMd 요구사항 예제
├── reqmd/example-project/    # ProDoc 기반 프로젝트 문서 예제
├── .codex/skills/reqmd/      # Codex용 ReqMd agent skill
└── .codex/skills/prodoc/     # Codex용 ProDoc agent skill
```

## VS Code

[ReqMd 확장](vscode/README.md)은 Python 3.10 이상과 로컬 VS Code에서 실행합니다. VSIX를 설치하고 `reqmd/example` 폴더를 열면 탐색기와 편집기에서 요구사항을 확인할 수 있습니다. 저장 시에는 색인 변경을 제안하고 사용자가 선택한 변경만 적용합니다.

- 활동 표시줄의 ReqMd에서 요구사항과 도움자를 경로별로 탐색합니다.
- F12, Shift+F12, F2로 정의 이동, 참조 검색, 이름 변경을 실행합니다.
- 명령 팔레트에서 `ReqMd`를 검색해 영향 그래프, 추적성 매트릭스, Git 변경 영향을 확인합니다.

Windows에서는 VSIX 설치 후 **파일 → 폴더 열기**로 프로젝트를 여세요. 0.2.4부터 인코딩된 드라이브 경로를 처리하며 탐색기 요청이 실패하면 마지막 정상 목록과 오류 이유, **목록 다시 불러오기**가 표시됩니다. [설치와 복구 안내](vscode/README.md)를 참고하세요.

### 로컬 빌드

Node.js 22 이상과 Python 환경의 PyYAML이 필요합니다.

```sh
python3 -m pip install -r .codex/skills/reqmd/requirements.txt
cd vscode
npm ci
npm run package
```

빌드 결과는 `vscode/reqmd-0.2.4.vsix`입니다. 확장에 포함되는 공통 Python 모듈은 빌드 시 Codex 스크립트에서 복사합니다.

## Agent Skill

이 저장소는 ReqMd와 ProDoc을 agent coding 환경에서 다룰 수 있도록 Codex용 skill을 함께 제공합니다.

ReqMd skill은 다음 작업을 돕습니다.

- 요구사항 섹션 작성 및 수정
- `@.md` identifier index와 `=.md` helper index 갱신
- Markdown fragment link 검증
- 프로젝트 루트 기준 부분 검증과 명시적인 요구사항 이동
- 양방향 추적과 직접·간접 영향 분석

Python 3에 `python3 -m pip install -r .codex/skills/reqmd/requirements.txt`로 의존성을 설치하고 신뢰하는 저장소 루트에서 새 Codex 세션을 시작합니다. 프로젝트 설정은 `reqmd/`에 저장한 문서를 대상으로 읽기 전용 MCP 도구 9개를 제공합니다. VS Code 없이도 같은 언어 서버를 별도 프로세스로 실행합니다. 편집기에서 저장하지 않은 변경은 보이지 않습니다.

30B급 모델을 고려해 기본 지침을 줄였습니다. `task_context` 한 번으로 프로젝트 검증 결과, 선택한 원문과 직접·간접 연결 수를 조회할 수 있습니다. 수정 초안은 임시 복사본에서 색인 동기화와 검증을 거칩니다. 실제 파일은 변경하지 않습니다. 원문의 최상위 YAML 키나 참조가 사라지거나 요약에서 잘렸던 섹션이 짧아지면 `review_required`로 원문 대조를 요청합니다. 모델별 정확도는 별도 측정이 필요합니다.

예를 들어 `$reqmd SW_BLC_CONTROL의 직접·간접 영향을 구분해 보여줘`라고 요청할 수 있습니다. [도구별 매개변수와 CLI 사용법](.codex/skills/reqmd/references/mcp.md)을 참고하세요.

ProDoc skill은 다음 작업을 돕습니다.

- `reqmd_prodoc` frontmatter 작성 및 검증
- `requirement_specs`에 따른 문서 내용 준수 확인
- `knowledge_files`를 참고한 문서 작성
- `propagation_docs`에 따른 lateral/upstream/downstream 영향 분석과 전파
- 전파 과정에서 필요한 ReqMd 색인 갱신

### ProDoc 언어 서버와 VS Code 확장

[ProDoc 확장](vscode/prodoc/README.md)은 별도로 설치합니다. 탐색기에서 작성 기준 원문과 지식, 방향별 대상, 본문을 확인하고 저장된 프로젝트의 검토 작업을 진행할 수 있습니다. Python 표준 라이브러리만 사용합니다. Codex 스킬은 같은 언어 서버의 단건 검사 기능을 사용합니다.

```sh
python -I -B .codex/skills/prodoc/scripts/prodoc_lsp.py --diagnose reqmd/example-project/System_Requirements.md
```

한 번에 첫 오류와 수정 안내만 받으려면 위 명령을 사용합니다. 전체 진단과 링크는 `--inspect`로 확인합니다. VS Code에서는 **ProDoc: 오류 상세 및 수정 가이드**를 실행합니다. [실제 진단 예시](vscode/prodoc/DIAGNOSTICS.md)를 참고하세요.

개발 시에는 저장소 루트에서 Node.js 22 이상으로 아래 명령을 실행합니다. 첫 명령은 공통 개발 도구를 설치하고 두 번째 명령은 ProDoc VSIX만 생성합니다.

```sh
npm --prefix vscode ci
npm --prefix vscode/prodoc run package
```

### ProDoc 지식 변경 검토

ProDoc 0.2.1은 저장한 본문 편집과 지식 변경을 함께 검사합니다. 기존 파일은 그대로 사용하며, [선택형 지식 원장과 섹션 연결](reqmd/programmable_documentation.md#지식-id와-섹션-연결)을 사용하면 승인 버전별 영향을 확인할 수 있습니다. 검토를 마칠 때 대기·보류·오류를 함께 확인합니다.

최초 수정 전에 한 번만 `python .codex/skills/prodoc/scripts/workflow.py reqmd/example-project init`을 실행합니다. 같은 명령의 마지막 인자를 `scan`으로 바꾸면 바뀐 지식과 직접 영향을 받는 문서를, `next`로 바꾸면 이어서 검토할 한 건을 확인합니다. Python 3.10 이상 표준 라이브러리로 동작합니다.

지식 변경만으로 본문을 일괄 수정하지 않습니다. 최신 근거로 검토한 결과 실제 변경된 섹션을 따라 상위 의도, 하위 동작, 동급 인터페이스를 각각 점검합니다. [실행과 복구](reqmd/programmable_documentation.md#로컬-실행과-복구)와 [제동 보조 예제](reqmd/example-project/README.md)를 참고하세요.

## ReqMd 검증

저장소 루트에서 다음 명령을 실행하면 사양서와 예제를 함께 검사할 수 있습니다.

```sh
python -m pip install -r .codex/skills/reqmd/requirements.txt
python .codex/skills/reqmd/scripts/validate_reqmd.py reqmd
python -m unittest discover -s tests
```

직접 작성한 관계의 누락을 확인하려면 검증 명령에 `--baseline HEAD`를 추가합니다. 커밋을 마친 뒤에는 비교할 이전 커밋이나 태그를 지정합니다.

문법과 색인 일치 여부는 도구로 확인합니다. 검증 목적의 독립성, 도움자 선정, EARS 표현은 품질 검토에서 확인합니다.

## 라이선스

이 저장소는 MIT License로 배포됩니다. 자세한 내용은 [LICENSE](LICENSE)를 참고하세요.
