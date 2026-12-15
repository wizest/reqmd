# ReqMd Codex 연동 진행 기록

모든 시각은 UTC 기준이다. 중단 전 작업의 시작 시각은 확인되지 않아 재개 시점부터 기록한다.

## 1. 작업 복구와 MCP 연결 점검

- 시작 2026-12-15 20:52:26
- development의 12a5d10에서 VS Code 확장과 LSP 구현 완료를 확인했다. 기존 구현은 유지한다.
- 현재 작업은 미추적 파일 4개인 .agents/skills/reqmd, .codex/config.toml, .codex/skills/reqmd/bridge/{client,server}.py 점검이다.
- 중단 전 비동기 실행 제약으로 동기식 stdio를 사용했고 격리된 Codex에서 스킬 발견과 단건 조회까지 확인했다.
- 다음 단계는 스킬 지침과 문서 동기화, 통합 테스트 추가와 전체 검증이다. 의미적 품질 검토는 별도 과제로 남긴다.
- 원문이 사라진 식별자는 색인 내용을 원문으로 반환할 수 있어 missing_source 상태를 추가했다.
- 검증 결과 Ruff 통과, CLI에서 SW_BLC_CONTROL의 한국어 본문과 YAML, 원문 위치를 확인했다.
- 완료 2026-12-15T20:52:55Z

## 2. 스킬과 문서 동기화

- 시작 2026-12-15T20:52:55Z
- 현재 작업은 조회와 검증에 MCP를 우선 사용하고 변경 작업에 기존 스크립트를 사용하는 절차를 명시하는 것이다.
- 1단계 커밋 c529893. 기존 지침은 CLI만 안내해 MCP 도구 선택과 조회 전용 범위가 불명확했다.
- 변경 파일은 .codex/skills/reqmd 아래 SKILL.md, agents/openai.yaml, references/{workflows,validation,mcp}.md와 README.md, reqmd/reqmd.md이다. 조회, 모호한 이름 처리, 변경 미리보기, CLI 대체 절차를 맞췄다.
- 검증 결과 색인 미리보기 변경 0건, Git 기준 문서 70개 통과, 기존 미사용 helper 경고 1건(wp_15_51_analysis_result), git diff --check 통과.
- 완료 2026-12-15T20:53:42Z

## 3. 통합 테스트와 최종 검증

- 시작 2026-12-15T20:53:42Z
- 현재 작업은 MCP 도구 8개와 저장 후 갱신, 오류 처리, 읽기 전용 동작 검증이다. 이후 전체 회귀 테스트와 Codex 호출을 확인한다.
