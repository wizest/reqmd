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
- 2단계 커밋 246bdfd. 격리된 Codex app-server 세션에서 스킬 1개 발견, MCP 연결, 도구 8개 호출 성공을 확인했다. SW_BLC_CONTROL 조회에서 선언 포함 참조 9건, 연결 71건을 반환했다.
- tests/test_mcp.py에 임시 프로젝트와 실제 MCP·LSP 프로세스를 사용하는 테스트 4개를 추가했다. Ruff 검사 통과 후 전체 테스트를 시작했다.
- 전체 검증 결과 python3 -m unittest discover -s tests 32개 모두 통과(12.252초). 문서 70개 검증 오류 0건, 기존 미사용 helper 경고 1건. git diff --cached --check 통과.
- 파일 추가·수정·삭제 반영, 이름 중복과 원문 누락 구분, 인수 거부, CLI 결과 일치, 미리보기 전후 Markdown 내용 보존을 확인했다.
- 완료 2026-12-15T20:54:45Z. 이번 범위의 남은 작업은 없다. 후속 과제는 별도로 합의한 의미적 품질 검토다. GitHub에는 게시하지 않았다.

## 4. AI 독립 동작과 사양 일치성 검토

- 시작 2026-12-15 21:56:59 UTC. development 3107d8c에서 작업 트리가 깨끗함을 확인했다.
- 현재 작업은 문법·기능·LSP 사양과 CLI, VS Code, MCP 동작 대조다. 코드 영역 처리, 진단 누락, 모호한 대상, 전체 검증 표시를 우선 확인한다.
- 다음 단계는 공통 처리와 편집기 수정, 스킬의 결정적 검증 절차 보완, 전체 테스트 및 VSIX 실행 검증이다.
- 22:00 UTC 중간 점검. 전체 검증 결과 미게시, 중복 정의의 임의 선택, 코드 범위와 도움자 개요 불일치, 잘못된 본문 fragment 및 도움자 이름의 색인 반영을 수정했다.
- 기존 32개 테스트는 통과했다. 추가 테스트에서 중복 대상을 not_found로 잘못 분류하고 새 문서에 색인이 전혀 없으면 일부 진단의 위치를 찾지 못하는 문제를 재현해 보완했다. 전체 재검증 중이다.
- 변경 파일은 .codex/skills/reqmd/scripts/{update_index,validate_reqmd,move_requirement}.py, bridge/{client,server}.py, vscode/server/{features,model,server}.py, vscode/src/extension.ts, vscode/test-host.cjs, tests/{test_reqmd,test_lsp,test_mcp}.py이다.
- 전체 진단에 오류·경고·수정 가능 건수, 검토 필요 여부와 다음 조치를 포함했다. 수동 검증은 실시간 진단 설정과 분리하고 이전 버전의 편집은 무시한다.
- 38개 테스트와 서버·브리지 Ruff 통과. 빌드 시 spawnSync EPERM이 발생해 승인된 환경에서 다시 빌드했다. 새 VSIX 압축 해제본과 예제 복사본으로 Linux VS Code 1.109.5 호스트 테스트 통과(노드 72개, 정의 1건, 참조 9건, 이름 변경 4개 파일).
- 완료 2026-12-15T22:01:46Z. 다음 단계는 문서·스킬 동기화 및 성능·최종 검증이다.

## 5. 사양과 스킬 동기화 및 최종 점검

- 시작 2026-12-15T22:01:46Z. 색인 파일 생성 조건, 경로 범위, EARS 권장 기준, 품질 검토 구분과 MCP 사용 절차를 맞춘다.
- 4단계 커밋 839325b. 변경 문서는 reqmd/{markdown_for_requirements,reqmd,reqmd-lsp}.md, README.md, vscode/README.md, .codex/skills/reqmd/SKILL.md와 references/{mcp,workflows,syntax,validation}.md이다.
- 문서 제목과 YAML은 선택 사항으로 명시했다. 본문 범위는 코드 밖의 다음 제목까지이며 하위 요구사항은 독립 섹션이다. 색인은 대상 종류별로 필요할 때 생성하고 EARS와 의미 검토는 구조 검사와 분리했다. 경로 이탈 금지와 다중 루트 예외가 충돌하여 기존 폴더별 격리를 기준으로 정리했다.
- vscode/server/model.py, vscode/src/extension.ts, tests/{test_lsp,test_mcp}.py에서 빈 프로젝트와 폴더 경계를 보완했다. 외부 문서 요청을 시험하면서 Python 버전별 경로 오류 메시지 차이를 발견해 명시적으로 범위를 검사한다. 기존 설치본과 구분하기 위해 vscode/package.json과 package-lock.json의 버전을 0.1.1로 올렸다.
- 최종 회귀 테스트 40개 통과. 3107d8c 기준 Git 관계 비교 및 문서 70개 검사 통과. LSP 집계는 요구사항 520개, 오류 0건, 기존 미사용 도움자 wp_15_51_analysis_result 경고 1건이다. 격리한 Codex app-server에서 MCP 도구 8개 호출 성공, 색인 변경 제안 0건이다.
- Linux에서 패키지 서버에 임시 문서 1,000개와 링크 20,000개를 입력한 표본 시험은 초기 탐색 1.435초였다. 문서 열기 직후 첫 진단은 870ms였고 이후 2,000행 문서 변경부터 버전별 진단 수신까지 274, 276, 289ms였다. 전체 성능 보장 수치는 아니다.
- 남은 차이로 섹션 단위 증분 파싱은 파일 단위 캐시로 동작하고 진단별 심각도 설정과 일반 이름 변경 비활성화 설정은 제공하지 않는다. 향후 우선순위는 큰 실제 프로젝트의 편집 지연 측정과 설정 보강이다. Windows·macOS와 모델 성능별 비교는 시험하지 않았다. 의미 검토는 후속 범위다.
- 완료 2026-12-15T22:05:20Z. Linux VS Code 1.109.5에서 최종 VSIX 0.1.1 압축 해제본 호스트 테스트 통과. VSIX 내부의 언어 서버와 공통 스크립트 원본 일치, Ruff 및 Git 공백 검사 통과. 로컬로만 제공한다.

## 6. 30B급 모델용 ReqMd 작업 지원

- 시작 2026-12-15 22:07:37 UTC. development 377c671에서 시작했다. 기존 SKILL.md는 8,320바이트이며 조회와 검증, 영향 계산에 여러 도구 호출이 필요했다.
- 현재 작업은 한 번의 요청으로 대상과 전체 검증, 영향 요약을 조회하고 초안도 임시 복사본에서 확인할 수 있는 LSP 기능이다. VS Code와 MCP, CLI에서 공유한다.
- 다음 단계는 짧은 스킬 지침, 회귀 테스트, VSIX와 Codex 연결 검증이다. 로컬 모델 파일·런타임이 확인되지 않고 메모리 한도가 8GiB이므로 실제 30B 추론 결과와 도구 검증을 구분한다.
- LSP reqmd/taskContext, MCP task_context, CLI 및 VS Code 복사 명령을 구현했다. 단건 초안은 가상 문서에서 색인 보정 후 다시 검사한다. 원문 잘림과 목록 생략을 구분하고 JSON 결과를 4,096바이트 이내로 제한했다.
- MCP 통합 테스트 11개 통과. 한글·이모지 절단, 불명확한 대상, 잘못된 경로·이름 변경 차단, 파일·세션 불변성을 확인했다. 스킬 기본 지침을 8,320바이트에서 1,849바이트로 줄였다.
- 2026-12-15T22:10:49Z 전체 회귀 테스트, 문서 검증, Codex와 VSIX 0.2.0 호스트 검증을 시작한다.
- 변경 파일은 vscode/server/{task_context,features}.py, vscode/src/extension.ts, vscode/test-host.cjs, vscode/package*.json, vscode/README.md, tests/{test_mcp,test_lsp}.py, .codex/skills/reqmd 아래 SKILL.md, agents/openai.yaml, bridge/{client,server}.py, references/{decision-rules,mcp,workflows,maintenance,validation}.md, README.md, reqmd/{markdown_for_requirements,reqmd,reqmd-lsp}.md이다.
- 테스트 45개 및 Linux VS Code 1.109.5의 VSIX 압축 해제본 호스트 테스트 통과. 격리한 Codex 세션에서 MCP 9개 호출 성공. 문서 70개에서 미사용 도움자 기존 경고 1건, 색인 미리보기 변경 0건.
- 완료 2026-12-15T22:11:45Z. 다음 단계는 모델별 재현 가능한 시험 문항과 결과물 정리다.

## 7. 모델 평가 준비 및 배포본 검증

- 시작 2026-12-15T22:11:45Z. 동일한 문항을 사용해 모델별 판단을 비교할 수 있도록 시험 자료를 만든다. 모델 호출 없이도 기준값을 현재 LSP에서 재현하고 설치본과 소스를 대조한다.
- 변경 파일은 tests/skill_eval.py, tests/SKILL_EVAL.md, vscode/DEVELOPMENT.md이다. 한국어 질의 6개를 생성하고 응답을 채점할 수 있다.
- LSP 기준값 6개 일치. 채점기 성공·오답 입력 시험과 VSIX 내부 Python 모듈 대조 통과. 문서 검증 오류 0건, 기존 경고 1건. 실모델 점수는 측정하지 않았다.
- 완료 2026-12-15T22:12:41Z. 후속 과제는 실제 30B 모델을 연결해 같은 문항을 반복하고 오답과 호출 횟수를 비교하는 것이다. GitHub 게시 없이 로컬로 제공한다.

## 8. ASPICE 예제 미사용 도움자 경고 해소

- 시작 2026-12-15 22:27:15 UTC. WP_15_51 원문과 40ad474 변경 이력을 대조했다. 복수형으로 통일한 뒤 단수형 제목만 남아 있었고 수동 관계와 참조는 없었다.
- reqmd/example-aspice/=.md의 빈 단수형 항목만 제거하고 tests/skill_eval.py의 프로젝트 예상 경고 수를 0으로 변경한다. 검증기의 미사용 경고 동작은 유지한다.
- 다음 단계는 기준 커밋 비교, LSP 검사와 모델 평가 기준값, 회귀 테스트 확인이다.
- 완료 2026-12-15T22:28:02Z. d328515 기준 수동 관계 비교 통과. 문서 70개와 요구사항 520개에서 오류·경고·색인 변경안 모두 0건, LSP 기준값 6/6 일치, 회귀 테스트 45개 통과. 이 경고에 대한 남은 작업은 없다.

## 9. 경량화 전후 품질 보존

- 시작 2026-12-15 22:32:15 UTC. 3733707의 깨끗한 작업 트리에서 경량화 직전 377c671의 스킬 규칙과 현재 스킬을 대조한다.
- 우선 확인할 항목은 짧은 응답에서 생략된 본문과 YAML·연결의 보존, 상세 도구 조회와의 수치 일치, 작업별 지침 접근성이다. 이후 같은 문서로 이전 버전과 대조하고 회귀 검증한다.
- SW_BLC_CONTROL에서 YAML 키 4개와 도움자 6개를 모두 빼도 기존 구조 검사가 통과하는 현상을 재현했다. 색인 자동 동기화 뒤에도 삭제 의도를 구분하도록 교체 초안에서 최상위 키와 경로별 도움자·식별자 참조의 소실 및 요약이 잘렸던 섹션의 단축을 review_required로 보고한다.
- 변경 파일은 .codex/skills/reqmd 아래 SKILL.md, references/{mcp,workflows}.md, bridge/server.py, scripts/update_index.py, vscode/server/task_context.py, vscode/package*.json, reqmd/{reqmd,reqmd-lsp}.md, README.md, tests/test_mcp.py이다. 상세 조회와 편집 규칙을 보강한 지침은 2,481바이트로 377c671의 8,320바이트보다 약 70% 작다.
- 경량화 전 377c671과 동일 문서에서 기존 8개 도구의 28개 요청 결과가 일치했다. MCP 테스트 14개, Ruff, git diff --check 통과.
- 완료 2026-12-15T22:34:59Z. vscode/test-host.cjs에 패키지의 누락 검토 확인도 추가했다. 다음 단계는 버전별 문항 회귀 비교기 및 전체 검증이다.

## 10. 성능 회귀 비교 및 0.2.1 검증

- 시작 2026-12-15T22:34:59Z. 이전에 맞힌 문항을 잃었는데 총점만 같아 통과하는 경우를 검출하는 평가 도구와 테스트를 추가한다. 최종 VSIX 및 소스도 확인한다.
- 테스트 자료와 채점기 변경은 tests/{SKILL_EVAL.md,skill_eval.py,test_skill_eval.py}이다. 기존 6문항과 새 4문항을 구분하고 --baseline-answers로 정답에서 오답으로 바뀐 문항을 나열한다. 합계가 같은 5/6 입력 두 개로 회귀와 개선을 각각 검출했다.
- 사양서 수정 후 377c671과 비교를 반복하니 Git 영향 대상은 같아도 출발점 순서가 달랐다. .codex/skills/reqmd/bridge/client.py에서 페이지를 나누기 전 거리와 ID로 정렬하고 tests/test_mcp.py에 확인 절차를 추가했다. 동일 문서에서 정렬을 통일해 대조한 결과 8개 기존 도구의 28개 요청이 일치했다. Git 영향 항목 81개 전체를 포함했다.
- 회귀 테스트 50개, 확장 LSP 기준값 10/10, Codex MCP 9개 호출, VS Code Linux 호스트 0.2.1 초안 누락 검토, 패키지 내부 파이썬 파일 대조, Ruff와 공백 검사를 통과했다. 문서 70개 오류·경고 0건, 색인 변경안 0건.
- 완료 2026-12-15T22:37:39Z. 실제 30B 모델과 기준 응답이 없어 모델 수준의 정확도와 응답 시간 유지는 미검증이다. 다음 검증은 동일 설정의 모델로 두 버전의 답변을 수집해 문항별로 대조하는 것이다.

## 11. 오류별 수정 안내

- 시작 2026-12-15 22:38:54 UTC. 8e1501b에서 시작. 진단 문자열의 단어 검색으로 코드가 잘못 배정될 수 있고, 초안에는 메시지 앞부분만 남아 원인과 조치가 분리되지 않았다.
- 현재 작업은 오류별 한국어 안내, 위치와 근거, 다음 작업, 수정 예시 및 재검증 절차를 LSP·MCP·스킬에 연결하는 것이다. 이후 테스트와 VSIX 패키지 동작을 검증한다.
- 오류별 한국어 원인·수정 방법·예시·다음 행동·재검증을 vscode/server/guidance.py에 정의했다. model.py, task_context.py, features.py, .codex/skills/reqmd/bridge/{client,server}.py에서 같은 안내를 사용한다. scripts/{update_index,validate_reqmd}.py는 실제 본문 링크와 제목 및 YAML 블록 위치를 기록한다.
- 코드가 아닌 일반 링크와 앵커 오류를 구분하고, 색인 보정을 제안할 수 있는 경우에만 해당 빠른 수정을 표시한다. tests/{test_lsp,test_mcp}.py의 추가 테스트 3개 및 Ruff 통과. 기존 회귀 테스트 50개도 중간 확인했다.
- 완료 2026-12-15T22:42:19Z. vscode/package*.json, vscode/test-host.cjs에 0.2.2 버전과 실제 진단 표시 검사 반영. 다음 단계는 스킬·사양 동기화와 전체 검증이다.

## 12. 스킬 및 에디터 안내 동기화

- 시작 2026-12-15T22:42:19Z. 사양과 도구 사용 지침에 상세 조회·수정 순서와 예시의 한계를 명시하고 전체 테스트와 설치본을 확인한다.
- 변경 파일은 .codex/skills/reqmd/SKILL.md와 references/mcp.md, README.md, reqmd/reqmd-lsp.md, vscode/{README,DIAGNOSTICS}.md이다. 실제 LSP의 5가지 출력 예시를 기록했다.
- 회귀 테스트 53개 통과, 문서 70개 오류·경고 0건, 색인 변경안 0건. Codex MCP 9개 호출, VS Code Linux 호스트에서 설치본의 한국어 수정 안내 표시 및 VSIX 내부 모듈 원본 일치 확인.
- 완료 2026-12-15T22:43:14Z. 이번 구현의 남은 작업은 없다. 실제 30B 모델의 수정 성공률 비교는 해당 모델 환경 확보 후 진행할 과제다.

## 13. Windows 파일 URI와 LSP 초기화 오류 복구

- 시작 2026-12-16 03:10:33 UTC. 로컬 development c096aba는 깨끗하며 원격 master 730f850을 포함한다. 원격 development는 없다. 저장소 버전은 0.2.2이고 사용자가 별도로 검증한 도도 0.2.3과 구별하기 위해 신규 빌드는 0.2.4로 한다.
- 전달받은 수정 설명으로 재구현한다. Windows에서 0.2.3이 정상 동작했다는 사용자 확인은 새 빌드의 Windows 실측 결과와 구별한다.
- 계획은 URI 변환과 초기화, 클라이언트 상태 및 재시도 처리, VSIX 호스트 검증과 문서 갱신이다.
- vscode/server/model.py, server.py, .codex/skills/reqmd/scripts/reqmd_core.py와 bridge/client.py에 드라이브 구분자 전용 정규화, 루트 대체, 초기화 오류 보존, 문서 범위 예외 구분을 반영했다. tests/test_lsp.py에 추가한 항목을 포함한 LSP 테스트 14개 통과. Linux의 Python nturl2path로 Windows 변환을 시험했다.
- 완료 2026-12-16T03:12:24Z. 다음 단계는 목록 상태와 재시도 UI다.

## 14. 탐색기 복구와 VSIX 0.2.4

- 시작 2026-12-16T03:12:24Z. null 응답이 s.items.filter까지 전달되는 경로를 수정하고 갱신 순서, 복구 및 폴더 없는 사용을 시험한다.
- vscode/src/extension.ts에서 응답 배열과 항목을 검사하고 최신 요청만 적용한다. 실패 시 마지막 정상 목록과 오류, 재시도 명령을 표시하며 폴더가 없으면 열기 명령을 제공한다. vscode/test-host.cjs에 회귀 검사를 추가했다. README.md, vscode/README.md, vscode/package.json 및 package-lock.json을 0.2.4에 맞췄다.
- 신규 0.2.4 검증 결과는 Python 56건 통과(기존 53건 포함), Ruff 통과, 문서 70개 통과, TypeScript 및 VSIX 빌드 성공이다. VSIX 무결성과 포함된 서버 Python 파일의 원본 일치를 확인했다. 패키지 model.local에서 Windows 경로 변환을 모의 실행해 %3A, %3a, 콜론과 한글, 공백, 리터럴 %20 및 % 보존을 확인했다.
- VSIX를 풀어 Linux VS Code 1.109.5 확장 호스트에서 예제 폴더와 단일 Markdown 파일을 따로 열었다. 실제 목록 조회, 주입한 빈 배열·null·잘못된 응답·요청 예외, 이전 목록 보존, 응답 순서 역전, 수동 복구 및 폴더 열기 안내 검사를 통과했다.
- 완료 2026-12-16T03:15:23Z. 남은 확인은 Windows VS Code에서 이 0.2.4 설치본을 직접 실행하는 것이다. 사용자 Windows 확인은 도도 0.2.3에 한한다. 원격 배포 없이 로컬 커밋과 다운로드 파일을 제공한다.

## 15. ProDoc 검증 계약 정비
- 시작 2026-12-17T15:21:28Z. development 9f93b2e의 작업 트리가 깨끗함을 확인했다. 기존 ReqMd 작업은 보존한다.
- 1단계는 공통 파싱과 검증 누락 수정 및 회귀 테스트다. 2단계는 변화하는 지식의 영향 추적, 방향별 작업과 중단·재개, 3단계는 사양·Codex 스킬·예제 동기화 및 전체 검증이다.
- 재개 시 git status와 마지막 단계 기록을 확인하고 python3 -B -m unittest discover -s tests -p test_prodoc.py 를 실행한다.
- 완료 2026-12-17T15:23:27Z. .codex/skills/prodoc/scripts의 기존 5개 스크립트와 tests/test_prodoc.py 변경. 명세·전파 파싱을 공통화하고 빈 ID, 잘못된 입력·추적 방향, 검토 중 전파, 잘린 머리말을 차단했다. 코드 블록 안의 가짜 링크가 노출되던 실패도 수정했다.
- 예제 10개 명세 확인, ProDoc 테스트 4건, Ruff 통과. 전파 미리보기는 실행과 분리했다. 양방향 관계를 허용하기 위해 순환 경로만 중단하고 별도 경로는 계속한다.

## 16. 갱신되는 지식과 전파 이력
- 시작 2026-12-17T15:23:27Z. 지식 파일과 문서별 기준선을 저장하고 변경 후 직접 참조 문서를 다시 검토한다. 다음 작업은 실제 본문 차이와 근거를 확인하고 방향별 전파를 이어가는 로컬 실행기와 통합 테스트다.
- 완료 2026-12-17T15:27:01Z. scripts/workflow.py와 tests/test_prodoc.py, .gitignore 수정. 프로젝트별 .prodoc/workflow.sqlite에 지식·명세·본문 해시, 변경 줄, 처리 경로, 인용과 검토 이력을 보존한다. scan/next로 최신 지식을 확인하고 finish에서 근거와 본문을 재검사한다. 보류·재개와 만료된 전파 재검토를 지원한다.
- ProDoc 11건과 Ruff 통과. 예제 복사본에서 초기 실험 DB의 held 필드 누락을 발견해 버전 확인과 이전 상태 호환을 추가했다. 재실행 시 공유 지식 갱신으로 문서 10개가 검토 대상이 됐다. 원본 예제는 변경하지 않았다.

## 17. 사용 지침, 예제 및 최종 검증
- 시작 2026-12-17T15:27:01Z. 사양과 스킬의 수동 반복 지침을 실행기 기반으로 교체하고 실제 예제에서 근거 갱신과 방향별 처리를 검증한다.
- 완료 2026-12-17T15:30:12Z. README.md, reqmd/programmable_documentation.md, reqmd/example-project/README.md, .codex/skills/prodoc의 SKILL.md·agents/openai.yaml·references 두 문서와 tests/test_prodoc.py를 갱신했다. 승인 근거의 적용 범위와 대체 이력, 방향별 판단, 중단 복구와 예제를 정리했다.
- 전체 회귀 68건 통과(기존 56건과 ProDoc 12건). Markdown 70개 검증, ProDoc 10개, 예시 결과 보고서, 스킬 YAML 2개, Ruff와 git diff --check 통과. 예제 복사본에서 전용 지식 1개 변경 → 직접 검토 1건 → 실제 시스템 섹션 변경 → 6개 전파 후보 등록, 상위 무변경 추적과 하위 작업 확인, 공유 지식 재변경 → 직접 영향 10건을 확인했다.
- 구현 단계 완료. 재개 기준은 c1938b7, 51ec106 이후 이 단계 커밋이다. 실제 프로젝트는 기준선이 있으면 init을 반복하지 않고 python .codex/skills/prodoc/scripts/workflow.py ROOT next 로 재개한다. held는 사유를 해결한 뒤 resume ID로 복귀한다.
- 범위와 향후 검토 — scan과 next 실행 시 변경을 탐지한다. 원문 이력은 Git 등으로 관리하며 .prodoc 상태를 별도로 보존한다. 근거의 권위와 의미적 적합성은 작성자·AI의 판단이 필요하다. 실제 소형 모델 성능과 Windows 실행은 미측정이다. VS Code 확장과 ReqMd 구현은 이번 변경 범위에서 제외했다.

## 18. 독립 ProDoc LSP와 편집 중 검사
- 시작 2026-12-17T15:34:10Z. development a64d1fc, 작업 트리 깨끗함. 기존 ReqMd 확장과 분리하고 ProDoc 스킬의 공통 Python 엔진을 사용한다. 작업 순서는 사양·LSP·테스트, 독립 VSIX와 호스트 검증, 스킬 및 예제 검증이다.
- 야간 검토는 한국 시간 12월 18일 02·04·06시 무렵, 최종 보고는 08시 무렵으로 예약했다. 재개 시 현재 Git 상태와 마지막 검증을 확인한다.
- 완료 2026-12-17T15:36:26Z. 사양에 충돌·다중 경로·지식 갱신·미저장 처리 규칙을 명시했다. prodoc_lsp.py와 기존 파서·실행기에 편집 중 검사, 진단 PD001~003, 이동·호버·완성·기호·링크, JSON 단건 조회 및 명시적 워크플로 요청을 구현했다.
- tests/test_prodoc_lsp.py의 격리된 stdio 통신 3건과 Ruff 통과. 편집 중 오류 복구와 저장 전 확정 방지, 폴더 대체, 일반 문서, 스킬과 LSP 검사 결과 일치를 확인했다. 다음은 VS Code 독립 확장이다.

## 19. ProDoc VS Code 독립 확장
- 시작 2026-12-17T15:36:26Z. vscode/prodoc에 별도 매니페스트와 빌드를 만들고 기존 vscode 의 개발 도구만 공유한다. 설치 시 ReqMd 확장은 필요하지 않다.
- 완료 2026-12-17T15:38:51Z. vscode/prodoc의 매니페스트·클라이언트·빌드·README·호스트 테스트와 .gitignore를 추가했다. TypeScript 및 VSIX 0.1.0 빌드 성공. 패키지를 추출해 임시 프로필 Linux VS Code 1.109.5로 실행했다. 한글 및 리터럴 %20 폴더에서 트리, F12, 미저장 오류와 저장 후 복구, 기준선·작업 등록·조회·완료, 공유 근거 변경 10개 영향을 검증했다. 폴더 없이 파일을 열 때 안내도 통과했다.
- /tmp/checkpdhost와 /tmp/checkpdloose는 현 환경의 실행 보조 스크립트다. 이후 버전은 경로의 VSIX 파일명을 맞춰야 한다. 실제 Windows 호스트는 미검증이다.

## 20. 스킬 및 사용자 문서 연계
- 시작 2026-12-17T15:38:51Z. 일회성 LSP 검사와 영속 대기열의 경계를 스킬에 반영하고 전체 회귀, 패키지 일치와 다운로드를 검증한다.
- 완료 2026-12-17T15:40:37Z. SKILL.md와 agents/openai.yaml, README에 일회성 편집기 공통 검사와 실제 처리 명령을 구분했다. vscode/prodoc/DEVELOPMENT.md, run_host.py와 호스트 시험용 복사본 보호 검사를 추가했다.
- 전체 71건 통과(기존 68건 + 표준 입출력 LSP 3건), Markdown 70개와 ProDoc 10개, Ruff, YAML, 패키지 내 Python 코드 일치와 압축 무결성 통과. /tmp/checkpdportable로 run_host.py를 실행해 두 모드 모두 재검증했다.
- 다음 야간 회차 제안 ① 파서와 진단의 경계 조건, 특히 손상된 기준 원문과 주석·중복 키 ② 근거 갱신 도중 보류·재개와 여러 폴더 상태, 스캔 비용 ③ Windows URI·확장 단축 흐름과 소형 모델 지침 대조. 실제 재현과 수정에 따라 우선순위를 조정한다.
- 이후 빌드 방법은 npm --prefix vscode/prodoc run package, 호스트는 bash /tmp/checkpdportable (현재 환경) 또는 DEVELOPMENT.md 참고. 내용이 바뀌면 0.1.0보다 높은 새 버전으로 빌드한다. /workspace/shared/downloads의 새 ProDoc-버전.vsix, ProDoc-버전-skill.zip, ProDoc-버전-source.zip을 제공한다. 현재 Windows 실기와 소형 모델 정확도는 미검증이다.

## 21. 야간 1차 — 작성 기준 원문의 신뢰성
- 시작 2026-12-17T17:03:56Z. development 8d7267b, 작업 트리 깨끗함. 변조된 기준 색인과 중복 ID, 주석이 있는 머리말을 CLI·LSP·워크플로에서 비교하고 누락된 검사를 통일한다.
- 재현 결과 0.1.0 CLI는 다른 ID 제목을 가리키는 링크를 통과시켰고 원문 중복은 편집기에서도 통과했다. criteria.py로 색인·지역 정의·앵커 확인을 통합했다. 코드 블록 예시를 제외하고 주석이 붙은 키와 중복 키를 구분한다.
- 2026-12-17T17:06:16Z ProDoc 전용 18건, Ruff, VSIX 0.1.1 빌드 통과. 검토 중 기준 손상 후 재개와 토큰 갱신을 확인했다. 다음은 전체 검증과 산출물 갱신이다.
- 완료 2026-12-17T17:07:08Z. 00baf9a의 사양·스킬·Python 공통 검사와 tests/test_prodoc.py를 포함해 전체 회귀 74건, Markdown 70개, ProDoc 10개 통과. vscode/prodoc/package.json을 0.1.1로 올렸다. Linux VS Code 호스트의 폴더와 단일 파일 검사 통과. 두 VSIX를 풀어 기존 0.1.0 검토를 0.1.1에서 동일 토큰으로 재개·완료했다. workflow.py 직접 실행은 일반 Python -B를 사용하고 격리 모드 -I는 prodoc_lsp.py 진입점에만 사용한다.
- 새 VSIX 내부 Python 파일과 원본 일치 확인. 다음 회차는 여러 폴더에서의 미저장 파일 영향 범위, 최신 근거 변경과 보류·재개를 우선한다. Windows 실기 검증은 남아 있다.

## 22. 야간 2차 — 미저장 문서의 영향 범위와 보류 복구
- 시작 2026-12-17T18:55:38Z. development 350f8f1 작업 트리 깨끗함. 두 프로젝트 동시 사용과 근거 변경 중 보류·재개를 0.1.1에서 재현한 뒤 수정하고 패키지 회귀 검증을 진행한다.
- 2026-12-17T18:58:26Z 0.1.1 VSIX에서 다른 폴더의 지식 초안으로 검사 실패를 재현했다. 근거 삭제 후 보류 해제도 성공으로 처리됐다. prodoc_lsp.py와 extension.ts에서 현재 프로젝트 및 외부 참조 원문·색인·지식만 확인하며 이력은 편집 중 조회할 수 있다. workflow.py는 보류 해제 전에 근거를 재검사하고 실패 시 트랜잭션을 되돌린다.
- 사양·스킬·전파 지침과 tests/test_prodoc*.py를 갱신했다. 재개 응답에서 미정의 변수를 사용하던 중간 실패를 수정해 재개 테스트 두 건 통과. Ruff, 문서 70개, ProDoc 10개 통과. 다음은 최종 패키지와 회귀 검증이다.
- 완료 2026-12-17T18:59:05Z. ProDoc 0.1.2 배포본과 README·개발 지침, 다중 프로젝트용 run_host.py 및 test-host.cjs를 갱신했다. 전체 77건, Linux VS Code 다중 폴더·단일 폴더·단일 파일 호스트 검사, VSIX 무결성과 Python 원본 일치 통과. 공유 지식 변경 후 같은 보류 ID로 복귀하고 새 토큰과 실제 대기 건수를 표시함을 확인했다.
- 다음 야간 회차는 Windows 경로·URI, 소형 모델의 검토 입력과 오류 안내를 우선한다. 실제 Windows 호스트는 미검증이며 관련 없는 외부 초안이 있을 때 의존성 조회 비용이 추가될 수 있다.

## 23. 야간 3차 — URI 표기와 검토 입력 안내
- 시작 2026-12-17T21:03:48Z. development b54de9e 깨끗함. 동일 경로의 URI 표기가 바뀌어도 편집 중 내용이 유지되는지, 근거·추적 입력 오류를 받은 사용자가 재시도할 수 있는지 확인한다.
- 2026-12-17T21:06:07Z 0.1.2에서 System과 %53ystem으로 같은 파일을 조회하니 미저장 진단이 누락됐다. prodoc_lsp.py에서 정규화한 경로로 초기 URI를 찾고 최초 URI로 진단을 정리한다. Windows 드라이브 인코딩·한글·공백·리터럴 %20·%·#은 Python nturl2path 모의 시험으로 확인했다.
- workflow.py가 제공하는 finish_requirements로 현재 처리 방식, 필수 근거·줄 범위, 연결할 출력 ID를 실제 검증과 공유한다. 기존에는 유효 범위 없이 잘못된 인용만 통지했다. 사양, SKILL.md, references/propagation.md와 tests/test_prodoc*.py를 맞췄다. ProDoc 전용 25건과 Ruff 통과. 다음은 설치본과 전체 검증 결과 확인이다.
- 완료 2026-12-17T21:06:42Z. vscode/prodoc의 src/extension.ts, README.md, package.json, test-host.cjs 변경. 0.1.3에서는 사용자에게 가능한 처리 방식만 표시하고 근거 파일을 선택한 뒤 파일별 유효 줄 번호를 입력한다. 쉼표가 든 파일명도 직접 분할하지 않는다. 인용 근거와 추적 관계의 의미는 작성자가 판단한다.
- 전체 81건, Markdown 70개와 ProDoc 10개, 스킬 YAML, TypeScript 빌드, VSIX 무결성·서버 원본 일치 통과. Linux VS Code 다중 폴더·단일 폴더·단일 파일 호스트 검사 통과. 실제 Windows 환경, 소형 모델 정확도, 대화상자 직접 입력은 미검증이다.
- 야간 3회 완료. 아침 보고 시 Git 및 실제 산출물을 확인하고 /workspace/shared/downloads/ProDoc-0.1.3.vsix와 같은 버전의 -skill.zip, -source.zip을 사용한다. 원격 푸시 없음.

## 24. 상세 오류 진단과 스킬 복구 절차
- 시작 2026-12-17T21:20:21Z. development a6dea62, 작업 트리 깨끗함. ProDoc의 문법·참조·원문 오류와 워크플로 실패에 위치, 원인, 기대·실제값, 복구 순서, 재검증 조건을 제공한다. 이후 VS Code 상세 보기와 Codex 스킬을 같은 진단에 연결하고 패키지를 재검증한다.
- 완료 2026-12-17T21:24:45Z. .codex/skills/prodoc/scripts의 diagnostics.py, criteria.py, validate_prodoc.py, prodoc_lsp.py, workflow.py와 tests/test_prodoc*.py를 수정했다. 진단 26종과 실행 오류 13종을 구조화했다. 파서에서 원래 행을 보존해 중복과 오류 항목을 직접 표시하며 CLI --diagnose와 workflow --json-errors로 첫 문제를 읽을 수 있다.
- ProDoc 29건 및 Ruff 통과. 실제 진단과 호버, 단건 JSON과 전체 검사 일치, 근거 위치·중복·입력 만료·재시도 확인. 다음은 VS Code의 상세 보기와 스킬 복구 절차다.

## 25. ProDoc 0.1.4 편집기와 스킬
- 시작 2026-12-17T21:24:45Z. VS Code에서 상세 진단을 확인하고 복사할 수 있게 하고 작은 모델이 한 번에 한 건씩 복구하도록 스킬을 정리한다.
- 완료 2026-12-17T21:28:50Z. ProDoc 0.1.4는 진단 26종, 실행 오류 13종, Python 시작 오류 1종을 안내한다. VS Code 문제·호버·트리·출력·첫 오류 JSON 복사와 스킬의 단건 복구 절차를 연계했다. README, ProDoc 사양, 스킬 및 메타데이터, criteria.py와 diagnostics.py, vscode/prodoc의 클라이언트·매니페스트·사용 설명·진단 예제·호스트 검사를 갱신했다.
- 중간 호스트 실패는 잘못된 테스트 분기와 호버의 공백 표현에 의존한 단언을 정리했다. Linux VS Code에서 실제 오류를 넣고 출력·호버·트리와 수정 후 상태를 확인했다. 단일 폴더·다중 폴더·단일 파일 모드 모두 통과했다. 전체 85건, Markdown 70개, ProDoc 10개, Ruff·Prettier·YAML·TypeScript 및 VSIX 검사 통과.
- 예제 복사본의 SYS_2_BP_11 오타가 5행 9열로 진단됐다. 패키지와 스킬에서 --diagnose 결과가 바이트 단위로 일치하고 원래 ID 복구 후 0건이 됐다. 실제 소형 모델의 성공률, Windows 실기 및 클립보드 직접 조작은 미측정이다.
- 아침 보고는 기존 0.1.3 대신 /workspace/shared/downloads의 최신 ProDoc-0.1.4.vsix, ProDoc-0.1.4-skill.zip, ProDoc-0.1.4-source.zip, ProDoc-0.1.4-diagnostics.md를 기준으로 한다. 원격 푸시 없음.

## 26. ProDoc 아침 최종 검증
- 시작 2026-12-17T23:07:48Z. development 6030d06 작업 트리 깨끗함. 야간 3회와 0.1.4 상세 진단 개선을 포함해 다운로드 원본과 빌드 결과 일치, 회귀 및 VS Code 호스트를 재검증한다.
- 완료 2026-12-17T23:09:30Z. 최신 구현 6030d06은 ProDoc 0.1.4다. 회귀 85건(전용 29건 포함), Markdown 70개, ProDoc 10개, Ruff와 Prettier 통과. ZIP의 Git 추적 파일 145개와 스킬 파일 13개를 원본과 대조했다. 개발 도구를 심볼릭 링크로 연결한 첫 빌드는 라이선스 고지의 상대 경로가 달랐다. 같은 디렉터리 구조로 도구를 복사해 다운로드 소스에서 재빌드한 결과 설치본 안의 16개 파일이 배포용 VSIX와 각각 일치했다.
- 다운로드용 VSIX를 풀어 Linux VS Code 1.109.5에서 단일 폴더·다중 폴더·단일 파일 검사 통과. 격리된 화면의 임시 호스트 테스트에서 첫 오류와 전체 JSON을 각각 클립보드에서 읽고 첫 진단 데이터가 동일함을 확인했다. 실제 0.1.0 패키지로 시작한 예제 검토를 0.1.4에서 재개·완료했다. 공유 지식 수정 후 10개 문서를 감지했고 재수정 시 이전 토큰을 거부하고 대기 10건을 보존했다.
- 제품 변경 없이 기록만 갱신했다. VSIX SHA-256 47fd7a90c87518983a7ae979b234aa9e6492a0644225e8ec414e17f36923ab0b. 남은 검증은 실제 Windows 설치·입력창 수동 조작·30B 모델 수행률 측정이다. 원격 배포하지 않았다.

## 27. ProDoc 전파 경계와 복구
- 시작 2026-12-18T12:01:23Z. development bec0820에서 시작했다. 앞선 임시 프로젝트에서 확인한 미등록 편집 누락, 공백 전파, 독립 작업 차단, 선행 편집 오인과 원복 잔류를 회귀 테스트로 고정한다. 이어 지식 버전과 섹션 연결, 사양·편집기·스킬 동기화 후 패키지를 검증한다.
- 완료 2026-12-18T12:03:17Z. workflow.py와 tests/test_prodoc.py에 직접 편집 감지, 일반 줄 끝 공백 구분, 선행 편집 분리, 오류별 격리, 미열람 자동 항목 원복 및 경로 차이·동일 대상 입력 안내를 추가했다. 무변경 근거 검사를 강화하고 test-host.cjs의 직접 검토에 인용을 넣었다. 기존 29건과 신규 5건 통과. 선행 편집이 원복된 경우 대기 표식 제거도 추가해 최종 회귀에서 재확인한다.
## 28. 지식 이력과 섹션 근거
- 시작 2026-12-18T12:03:17Z. 선택형 지식 원장과 ID별 영향, 잘못된 근거 차단, 검증기·LSP 진단과 이동을 구현한다.
- 완료 2026-12-18T12:05:54Z. knowledge.py에서 선택형 원장, 적용일·권한·범위·순번·상태와 섹션별 근거를 해석한다. validate_prodoc.py, diagnostics.py, prodoc_lsp.py, workflow.py에서 진단·F12·호버·변경 ID·인용·이력 검사를 공유한다. 같은 대상의 경로를 구분하고 근거 주석만 바뀌면 다음 단계로 전파하지 않는다. tests/test_prodoc*.py에서 전용 37건과 추가 연결 전용 검사 1건 통과. 최종 전체 회귀 예정.
## 29. 편집기와 규칙 동기화
- 시작 2026-12-18T12:05:54Z. ProDoc 0.2.0으로 VS Code 표시와 인용 안내, 사양·스킬·예제 및 호스트 검증을 갱신한다.
- 구현 완료 2026-12-18T12:11:07Z. reqmd/programmable_documentation.md와 README, ProDoc SKILL.md와 references 두 파일, diagnostics.py, vscode/prodoc의 매니페스트·확장·진단 안내·README·호스트 테스트를 맞췄다. 원장 예시와 세 종류의 관계, 무변경 근거, 방향별 범위, 분할·병합 보류 및 관련 경로 대조 절차를 명시했다.
- 94건 회귀 통과 후 Linux 호스트에서 문서 전환 직후 저장하면 이전 트리로 돌아가는 현상을 재현해 현재 편집기를 우선했다. 유효한 폐기 기록을 오류로 기대한 테스트는 버전 2가 누락된 3으로 바꿨다. 세 모드 통과 후 workflow.py와 tests/test_prodoc.py에 최초 등록 시점의 폐기 근거 검사를 추가했다.
## 30. 최종 설치본 검증
- 시작 2026-12-18T12:10:24Z. 0.2.0 재빌드 후 17개 파일 압축 검사와 Python 원본 대조, 0.1.4 진행 상태 재개·완료·하위 전파, 사양의 JSONL 예제 3행 연결 및 패키지와 스킬 검사 일치를 확인했다. Markdown 70개, ProDoc 10개, Ruff와 Prettier 통과. 남은 단계는 최종 회귀·호스트 결과 및 다운로드 압축본 확인이다.
- 완료 2026-12-18T12:11:57Z. 최종 전체 회귀 95건 통과(82.316초). Linux VS Code의 단일·다중 폴더 및 단독 파일 모드 모두 최종 VSIX로 통과했다. 트리 전환 직후 저장, 지식 ID 이동, 원장 순번 오류 진단과 차단 표시 포함. ZIP 검사는 심볼릭 링크의 대상 문자열을 대조하도록 바로잡아 소스 146개·스킬 14개·설치본 1개 일치를 확인했다.
- 설치본 SHA-256 097a4d8f58429c08394e1ac04b54ea881278524a20b44d8eaf2828c2b1cb9155. 결과물은 /workspace/shared/downloads/ProDoc-0.2.0으로 시작한다. 원격 배포 없음.
- 남은 확인은 실제 Windows 설치 및 30B 모델 수행률이다. 실제 승인 진위와 서로 다른 문장의 의미 충돌은 사람이 검토한다. ID 소멸을 수반한 구조 이관은 자동화하지 않았다. 다음에는 승인된 이관 사례와 충돌 판정 평가 자료를 확보해 검토한다.

## 31. 섹션별 근거 교체 검토
- 시작 2026-12-18T12:43:40Z. development 50ddd21에서 별도 개선을 시작했다. 기존 예약은 유지한다. 문서가 사용하는 지식 ID 총합이 같아도 섹션별 연결 변경을 식별하고 인용을 검증하는지 확인한다.
- 완료 2026-12-18T12:45:03Z. 임시 두 섹션의 K1·K2를 맞바꾸자 영향과 필수 인용이 비었고 1행만 인용해도 완료됐다. workflow.py에서 섹션별 이전·현재 ID 집합을 비교해 binding_delta와 이력을 남기며 누락된 ID와 줄을 반환한다. knowledge.py에서 중복 주석의 최초 위치를 연결했고 prodoc_lsp.py는 섹션 ID를 링크와 호버에 제공한다. tests/test_prodoc.py 신규 2건, 수동 재현과 Ruff 통과. 전체 회귀 진행 중.
## 32. ProDoc 0.2.1 동기화와 패키지 검증
- 시작 2026-12-18T12:45:03Z. 편집기의 인용 개수와 파일 수 구분, 변경 표시, 사양 및 스킬 업데이트 후 설치본을 확인한다.
- 완료 2026-12-18T12:46:01Z. README.md와 reqmd/programmable_documentation.md, ProDoc SKILL.md 및 references/propagation.md, vscode/prodoc의 README·매니페스트·extension.ts·test-host.cjs에 섹션별 교체 표시와 여러 줄 인용 규칙을 반영했다. 0.2.1 전체 회귀 97건, Markdown 70개, ProDoc 10개, Prettier·TypeScript 통과. Linux VS Code에서 단일·다중 폴더 및 단독 파일 모드 통과. VSIX 내 Python 원본 일치, 설치본에서 신규 2건, 0.2.0 검토 재개·전파와 사양 예제 대조 통과.
- VSIX SHA-256 15b713332f04423ca642dd832fd462c85633f0301ebe5a3c5ec4b7d56696cd08. 남은 검증은 Windows 실기·다중 줄 입력창 수동 조작·실제 30B 평가다. 다음 검토에서는 지식 변경과 전파가 겹치는 사례 및 ID 이관을 살펴본다. 기존 예약 변경 및 원격 배포 없음.

## 33. 다중 원장 변경과 승인 이력 보존
- 시작 2026-12-18T17:05:21Z. development 4fd4c8a 작업 트리가 깨끗하다. 원장 일부를 분리하거나 변경할 때 나머지 승인 이력의 보호 여부와 폐기 상태 전이를 검증한다.
- 완료 2026-12-18T17:06:59Z. 두 원장 중 하나를 제거하면서 다른 원장의 v1을 수정해도 issues가 비었고 최초 폐기도 유효했다. workflow.py는 ID별 원장과 해제한 이력 해시를 보존한다. knowledge.py에서 선행 승인 없는 폐기를 막고 diagnostics.py에 workflow.history 복구 지침을 추가했다. tests/test_prodoc.py 신규 3건 통과. 재연결 테스트에 남은 근거 인용을 추가했다. 전체 회귀 진행 중.
## 34. ProDoc 0.2.2 편집기 및 배포용 파일
- 시작 2026-12-18T17:06:59Z. 사양·예제·스킬과 VS Code에서 이력 손상 위치와 복구 순서를 맞추고 최종 패키지를 검증한다.
- 완료 2026-12-18T17:08:03Z. 사양서와 폐기 예제, README, SKILL.md 및 references 두 파일, vscode/prodoc의 README·DIAGNOSTICS·매니페스트·확장·호스트 테스트를 동기화했다. 기존 독립 ReqMd 구현은 유지했다.
- 전체 100건(63.543초), Markdown 70개, ProDoc 10개, Ruff·Prettier·TypeScript 통과. Linux VS Code 단일·다중 폴더와 단독 파일 통과. 첫 폐기 진단과 복원 후 해제 확인. VSIX 17개 파일 압축 검사, Python 원본 대조, 신규 3건과 사양 예제 실행, 0.2.1 작업 재개·전파 통과. VSIX SHA-256 ca4b6df44f45883fc9fd6b94d3f4b9acbff6a9b4f930c10595a7633e8e81302c.
- 과거에 이미 분리해 보존 기록이 없는 원장은 소급 복원할 수 없다. 실제 승인 진위·Windows 실기·30B 수행률은 미검증이다. 다음 회차는 ID 분할·병합과 전파 경로의 검토 재개를 우선한다. 원격 푸시·배포 없음.

## 35. ID 분할·병합 검토 재개
- 시작 2026-12-18T19:04:20Z. development f34ed7a에서 보류 후 ID 대응을 검증해 재개할 수 있는지 임시 문서로 확인한다.
- 완료 2026-12-18T19:05:37Z. A_ID를 LEFT·RIGHT로 나눈 뒤 보류·재개해도 review만 가능했다. workflow.py, diagnostics.py, prodoc_lsp.py에서 실제 변경 ID 대응 검증, 보류와 별도 확인, 근거 변경 시 만료 및 다음 경로에 이관 정보 전달을 구현했다. tests/test_prodoc.py에서 분할 전파·병합 만료 및 복구·단순 삭제 차단 3건 통과.
## 36. ProDoc 0.2.3 편집기와 사용자 지침
- 시작 2026-12-18T19:05:37Z. VS Code 대응 입력·확인, 사양·예제·스킬 및 실제 패키지를 검증한다.
- 완료 2026-12-18T19:07:23Z. README와 사양서의 ID 분할·병합 예제, SKILL.md 및 references/propagation.md, vscode/prodoc의 매니페스트·확장·호스트 검사·README·DEVELOPMENT·DIAGNOSTICS를 갱신했다. 입력 문서의 이관 정보와 현재 문서의 대응을 분리해 표시한다.
- 회귀 103건(91.480초), Markdown 70개, ProDoc 10개, Ruff·Prettier·TypeScript 통과. Linux VS Code 단일·다중 폴더 및 단독 파일에서 실행 성공. 호스트에서 대응 등록·재개·트리 표시·확인 누락 거부·원복 확인. 0.2.2 작업 재개, VSIX 17개 파일 압축 검사와 스킬 스크립트 대조, 패키지 신규 3건 통과. SHA-256 175fdbd42ad4798640935db319dc8e1dabb9bd36c9bfdc155a2773c7dc723fdb.
- 단순 삭제는 보류하며 승인 진위와 제약 보존, 기존 색인 갱신은 담당자가 확인한다. Windows 실기, 입력창 수동 조작, 실제 30B 성능은 미검증이다. 다음 회차는 여러 문서에서 동시에 유입된 전파와 오래된 입력의 재개를 점검한다. 원격 푸시·배포 없음.

## 37. 동시 전파와 검토 중 입력 변경
- 시작 2026-12-18T20:58:37Z. development c3b1b71에서 이전 작업과 깨끗한 상태를 확인했다. A와 C가 B에 전파할 때 한 입력의 오류가 다른 입력의 추적에 영향을 주는지 재현한다.
- 완료 2026-12-18T21:00:29Z. A와 C에서 B로 전파해 A 검토 중 작성한 B 초안을 A 근거 누락 후 C_ID=B_ID로 확정할 수 있음을 재현했다. workflow.py에서 마지막으로 연 대상별 검토 번호를 보존하고 복수 입력 미지정 편집은 직접 검토로 분리했다. 관련 입력의 상태와 버전을 토큰·이관 확인·이력에 반영했다. diagnostics.py와 prodoc_lsp.py에 복구 단계와 현행 입력 위치를 연결했다. tests/test_prodoc*.py 신규 4건 통과.
## 38. ProDoc 0.2.4 편집기와 패키지
- 시작 2026-12-18T21:00:29Z. 초안·입력 상태 표시, 사양·예제 및 스킬 동기화 후 전체 회귀와 실제 설치본을 검사한다.
- 완료 2026-12-18T21:02:22Z. README, 사양서와 A·C→B 예제, SKILL.md와 references/propagation.md, vscode/prodoc 매니페스트·확장·호스트 테스트·README·DEVELOPMENT·DIAGNOSTICS를 갱신했다. 초안 번호·입력 상태를 구분하고 현행 입력만 원문 이동을 제공한다.
- 자동 회귀 107건(101.992초), Markdown 70개, ProDoc 10개, Ruff·Prettier·TypeScript 통과. Linux VS Code 단일 폴더·다중 폴더·단독 파일 통과. VSIX 17개 파일 압축 검사 및 스킬 서버 대조, 설치본 신규 4건, 사양 예제 일치 및 0.2.3 작업 재개·전파 통과. SHA-256 aed2d8cc73ac04cfc22d91f888185ab9bdbbe4185fb258776206d19072abcc90.
- 추가 개선 예약 3회차를 마쳤다. 원격 푸시·배포 없음. 실제 Windows와 30B 모델은 미검증이다. 혼합 편집의 실제 의도와 의미 충돌은 사람이 판단한다. 후속 검증 후보는 실제 Windows에서 동시 입력 복구와 소형 모델의 잘못된 추적 방지율 측정이다.
