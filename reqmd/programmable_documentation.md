# 프로그래머블 문서 작성 시스템 (ProDoc)

Programmable Documentation System `ProDoc`은 Markdown 문서의 frontmatter를 선언적 설정으로 사용하여, 사람과 에이전트가 최신 근거로 문서를 작성하고 도구가 검증과 전파 검토를 지원하는 문서 작성 체계입니다.
frontmatter는 문서가 만족해야 할 산출물 기준, 참고할 지식, 변경 전파 대상을 선언합니다.

ProDoc은 ReqMd 위에서 동작합니다.
ProDoc에서 `requirement_specs`가 가리키는 요구사항은 문서 자체가 산출물로서 준수해야 하는 구조, 품질, 추적성 기준입니다.
반면 ProDoc 본문에 있는 ReqMd RequirementSection은 문서가 설명하는 제품, 시스템, 설계, 구현, 검증, 운영 요구사항입니다.
전자는 문서 작성과 검증의 기준이고, 후자는 전파와 추적의 대상입니다.

## Frontmatter의 구성

ProDoc 문서의 YAML frontmatter에는 `reqmd_prodoc` 키를 선언합니다.
그 아래에는 `requirement_specs`, `knowledge_files`, `propagation_docs`를 기술합니다.

ProDoc frontmatter 예제:

```yaml
---
reqmd_prodoc:
  requirement_specs:
    - reqmd/example-aspice:       # ReqMd 식별자 색인 경로
      - SWE_3_BP_1                # 적용할 문서 산출물 요구사항 ID
      - WP_04_05
    - path/to/reqmd-index:
      - REQ_ID_1
      - REQ_ID_2
  knowledge_files:
    - knowledge1.md
    - knowledge2.md
  propagation_docs:
    lateral:
      - path/to/reqmd_lateral1.md
      - path/to/reqmd_lateral2.md
    upstream:
      - path/to/reqmd_upstream.md
    downstream:
      - path/to/reqmd_downstream.md
---
```

frontmatter에 적힌 상대 경로는 ProDoc 문서가 위치한 디렉터리를 기준으로 해석합니다.

### 해석 기준과 오류 처리

ProDoc 1판은 위 예제의 YAML 부분집합을 사용합니다. UTF-8 문서 첫 줄의 `---`와 종료 줄이 필요합니다. 최상위 `reqmd_prodoc:`는 한 번만 선언합니다. 같은 줄에는 공백 뒤 주석만 덧붙일 수 있습니다. 들여쓰기는 단계마다 공백 두 칸이며 탭, 인용 경로, 별칭과 여러 줄 스칼라는 지원하지 않습니다. 경로 안에는 공백을 쓸 수 있습니다. 공백 뒤의 `#`부터는 주석입니다.

| 쟁점 | 처리 규칙 |
| --- | --- |
| 필수 선언 | `requirement_specs`는 생략할 수 없습니다. 한 경로에 하나 이상의 고유 ID가 필요합니다. 같은 경로 키를 반복하지 않습니다. |
| 선택 선언 | 지식과 전파 대상이 없으면 해당 필드를 생략합니다. 빈 `knowledge_files: []`, `propagation_docs: {}`, 방향별 빈 목록을 허용합니다. |
| 기준과 본문의 ID | 기준 ID는 참조한 색인과 원문 제목에서 일치해야 합니다. 본문 입력 ID는 직전 문서에, 출력 ID는 현재 문서에 속합니다. |
| 방향 충돌 | 같은 문서에서 한 대상 경로는 한 번만 선언합니다. 자기 자신을 대상으로 삼을 수 없습니다. 서로 다른 문서 사이의 양방향 연결은 허용합니다. |
| 직접 영향과 전파 | 같은 지식을 읽는 문서는 각각 검토합니다. 다른 문서의 검토 완료로 현재 문서의 직접 검토를 생략할 수 없습니다. 전파 경로로 도착한 내용이 이미 반영됐다면 추적만 남깁니다. |
| 입력이 달라진 경우 | 초안과 원본을 대조하고 최신 근거로 다시 판단합니다. 이전 토큰으로 결과를 확정할 수 없습니다. 상위 의도나 효력 판단이 불명확하면 보류합니다. |
| 자동 확정 범위 | 본문 섹션 추가·수정만 자동 전파할 수 있습니다. 삭제·식별자 교체·섹션 밖 편집은 영향을 별도로 검토합니다. 검사 성공은 의미적 합격을 보증하지 않습니다. |

### 편집기와 저장된 문서

언어 서버는 열린 ProDoc의 편집 중 텍스트를 검사합니다. 같은 로컬 경로의 URI 표기가 달라도 열린 편집 내용을 사용합니다. Windows 드라이브 구분자만 먼저 정규화하고 전체 경로의 퍼센트 인코딩은 한 번만 풉니다. 참조 대상과 전파 기준선은 디스크에 저장한 상태를 사용합니다. 검토 상태를 바꾸기 전에 현재 프로젝트 파일과 외부에서 참조한 지식·기준 색인·원문을 저장합니다. 다른 폴더의 무관한 미저장 파일은 영향을 주지 않습니다. 이력 조회는 편집 중에도 가능합니다. 기본 작업 단위는 VS Code에서 연 프로젝트 폴더 하나입니다. 언어 서버 진단이나 탐색만으로 기준선이나 대기열을 만들지 않습니다.

- PD001은 머리말 문법과 선언 구조를 확인합니다. 일반 Markdown에는 ProDoc 규칙을 적용하지 않습니다.
- PD002는 누락된 파일과 ID, 중복 선언, 전파 대상 관계를 점검합니다.
- PD003은 색인에서 찾은 ID의 실제 원문 제목과 링크 위치를 대조합니다.

- PD004는 미저장 근거, 기준선, 검토 상태, 인용 및 추적 입력 등 요청이 실패한 이유와 복구 방법을 안내합니다.
- PD005는 확장에서 Python 언어 서버를 시작하지 못했을 때 실행 파일과 환경을 점검하도록 안내합니다.

#### 사람과 에이전트가 함께 사용하는 진단

문서 오류는 종류 코드와 세부 규칙으로 구분합니다. 예를 들어 `PD002`의 `index.missing`은 기준 ID 부재, `knowledge.missing`은 지식 파일 부재입니다. 수정 과정은 메시지에서 영문 단어를 추출하는 대신 세부 규칙과 구조화된 필드를 사용합니다.

| 필드 | 사용 방법 |
| --- | --- |
| `code`, `rule`, `title` | 오류 분류, 세부 규칙과 요약을 확인합니다. |
| `location`, `file`, `line`, `column` | 해당 문서의 실제 위치로 이동합니다. 문서 행·열은 1부터 시작합니다. 프로젝트 단위 실패는 폴더와 요청 이름을 제공합니다. |
| `expected`, `actual`, `impact` | 기준과 관찰 결과를 대조하고 중단된 검사 범위를 파악합니다. |
| `evidence`, `candidates` | 제공된 경로와 후보를 원문에서 확인합니다. 이름의 유사성만으로 대체하지 않습니다. |
| `steps`, `example`, `stopIf` | 순서대로 처리하고 근거가 부족하면 보류합니다. 예시는 형식만 참고합니다. |
| `verify`, `recheck` | 저장 후 같은 파일을 다시 검사하고 전체 프로젝트와 최신 작업을 확인합니다. |

머리말 오류가 있으면 참조 검사를 진행할 수 없습니다. 오류 하나를 수정하면 가려진 다른 오류가 나타날 수 있습니다. 명령줄의 `--diagnose`는 현재 확인 가능한 오류 수와 첫 건을 반환합니다. 전체 진단은 `--inspect`로 조회합니다. 두 명령의 종료 코드 1은 오류가 있다는 뜻입니다. 일반 Markdown은 `prodoc=false`로 구분합니다. 검토 명령은 `workflow.py --json-errors ROOT next`처럼 실행하면 검토 실패의 상세 정보를 JSON으로 받을 수 있습니다.

### requirement_specs

`requirement_specs`는 ProDoc 문서가 산출물로서 준수해야 하는 요구사항 명세 목록입니다. 문서 본문이 설명하는 제품, 시스템, 설계, 구현, 검증, 운영 요구사항 목록과 혼용해서는 안 됩니다.
예를 들어 ProDoc 문서가 SW 상세 설계를 설명한다면, `requirement_specs`는 소프트웨어 기능 요구사항 목록이 아니라 SW 상세 설계서가 갖추어야 할 구조, 필수 내용, 품질, 추적성 기준을 가리킵니다.

각 항목은 문서 산출물 요구사항 명세가 작성된 ReqMd identifier index 경로를 키로 사용하고, 그 아래에 적용할 요구사항 ID를 나열합니다.
ProDoc 문서 작성 및 검증에서 `requirement_specs`는 필수 항목입니다.

작성 기준을 조회할 때는 각 색인에서 ID 링크가 하나인지 검사하고, 링크가 가리키는 파일에서 같은 ID의 로컬 정의 `[ID](@)`가 한 번만 등장하는지 확인합니다. 링크의 앵커는 그 정의가 있는 제목을 가리켜야 합니다. 코드 블록의 예시 제목과 외부 링크는 정의로 세지 않습니다. 같은 ID를 서로 다른 기준 색인에 선언한 경우 각 색인 경로와 ID를 함께 사용합니다.

색인 또는 원문이 잘못되면 해당 기준으로 이동하거나 검토를 확정할 수 없습니다. 색인과 원문을 대조해 복구한 뒤 `next`에서 현재 작업을 다시 확인합니다. 수정된 기준의 내용과 기존 초안을 비교하고 새 토큰으로 결과를 기록합니다.

### knowledge_files

`knowledge_files`는 문서 내용을 작성하는 데 필요한 도메인 지식 파일 목록입니다. 제품 설명, 설계 배경, 용어 정의, 운영 정책, 기존 작성 규칙처럼 요구사항만으로는 알 수 없는 문맥을 제공합니다.
`requirement_specs`가 문서의 준수 기준이라면, `knowledge_files`는 그 기준에 맞게 본문을 작성하기 위한 근거와 문맥입니다.
`knowledge_files`는 도메인 문맥을 제공하는 참고 자료이므로 ReqMd 형식일 필요는 없습니다.

#### 계속 갱신되는 지식

지식은 작업 시작 시점의 고정된 가정으로 취급하지 않습니다. 각 문서는 마지막으로 검토한 지식의 버전을 따로 기억합니다. 파일의 추가·수정·삭제와 연결 변경을 확인하고, 직접 참조하는 문서마다 영향 여부를 다시 판단합니다. 파일이 사라지면 선언을 임의로 삭제하지 않고 복구 또는 참조 변경을 검토합니다.

- 근거를 추가하거나 정정할 때 출처, 적용 범위, 효력 시점, 승인 상태와 대체한 결정을 기록합니다. 확인되지 않은 값은 미확정으로 남깁니다. 원문 이력은 버전 관리로 보존합니다.
- 최근에 편집된 초안이 유효한 승인을 자동으로 대체하지 않습니다. 출처 간 충돌, 효력 불명, 정책 변경은 판단이 끝날 때까지 보류합니다. 문서에서 추론한 내용을 스스로 승인해 지식에 다시 넣지 않습니다.
- 지식 변경은 직접 참조 문서의 검토를 시작합니다. 검토 결과 실제로 본문이 변경되면 그 문서의 전파 구조를 따릅니다. 매 단계에서 대상 문서의 최신 지식을 새로 읽습니다.
- 검토 중 근거가 다시 바뀌면 이전 확인은 만료됩니다. 근거가 삭제된 경우 이전 버전의 내용과 현재 적용 가능한 대체 근거를 대조합니다.

#### 지식 ID와 섹션 연결

세 관계는 따로 관리합니다. 지식 ID는 **왜 이 내용을 채택했는가**, 입력·출력 섹션의 추적은 **어느 요구사항을 구체화하거나 추상화했는가**, 전파 선언은 **어느 문서가 영향을 검토해야 하는가**에 답합니다. 어느 한 관계만으로 다른 관계를 생성하지 않습니다.

일반 지식 파일의 변경은 참조 문서 전체에 영향을 줍니다. ID 단위 검토가 필요하면 `knowledge_files`에 `brake.knowledge.jsonl`처럼 소문자 `.knowledge.jsonl`로 끝나는 UTF-8 파일을 등록합니다. 다음은 동작을 설명하기 위한 가상 승인 이력입니다.

```jsonl
{"id":"K001","version":1,"status":"approved","effective":"2025-01-01","scope":"brake","authority":"safety","source":"D1","text":"응답 상한 100 ms"}
{"id":"K002","version":1,"status":"approved","effective":"2025-01-01","scope":"brake","authority":"safety","source":"D2","text":"센서 고장 시 대체 동작 유지"}
{"id":"K001","version":2,"status":"approved","effective":"2025-03-01","scope":"brake","authority":"safety","source":"D3","text":"응답 상한 80 ms"}
```

한 줄에 위 여덟 필드만 갖는 객체 하나를 둡니다. `version`은 양의 정수이고 나머지는 빈칸이 아닌 문자열입니다. ID는 대문자 영문으로 시작하며 대문자 영문·숫자·밑줄만 씁니다. 한 문서가 읽는 여러 원장에서 같은 ID의 확정 이력을 중복 선언할 수 없습니다.

- `approved`와 `retired`는 ID별로 1부터 차례로 추가합니다. 다음 버전은 직전 결정을 대체합니다. 권한과 적용 범위는 고정하며 효력일은 이전보다 빠를 수 없습니다. UTC 검사일 이하에서 가장 높은 버전을 씁니다. 같은 날은 순번으로 구분합니다. 정정도 새 버전으로 남깁니다.
- `proposed`는 승인 순번을 소비하지 않으며 인용할 수 없습니다. 문서나 AI에서 얻은 후보는 원문 위치와 버전을 기록하고 독립 승인 전까지 제안으로만 둡니다. 출처·권한·효력일이 불명확하면 원장 밖 검토 기록에 남깁니다. 도구는 실제 결재 사실을 인증하지 않습니다.
- 폐기되면 그 ID에 의존하는 문서를 재검토합니다. 기준선 등록 시 이미 폐기된 의존 항목이나 유효 버전이 전혀 없는 원장만 있으면 첫 검토부터 보류 대상으로 표시합니다. 기존 요구사항을 자동 삭제하지 않습니다. 승인된 대체 근거를 연결하거나 새로운 승인 버전이 생길 때까지 해당 작업은 보류만 가능합니다. 서로 다른 ID나 일반 파일이 의미상 충돌하면 적용 범위와 결정권자를 확인하고 해소될 때까지 보류합니다.

#### 승인 이력 보존과 복구

최초 확정 버전은 approved입니다. retired는 같은 ID의 직전 확정 버전이 approved일 때만 허용합니다. proposed는 이 순서에서 제외합니다. 폐기 후 재승인은 다음 순번의 approved로 기록합니다. 예를 들어 위 K001을 폐기하려면 원래 두 버전을 유지하고 다음 줄을 추가합니다.

```jsonl
{"id":"K001","version":3,"status":"retired","effective":"2025-06-01","scope":"brake","authority":"safety","source":"D4","text":"기존 응답 상한 결정 폐기"}
```

문서별 최초 기준선 및 직접 검토에서 확인한 승인·폐기 이력은 ID별로 보존합니다. 선언된 미래 효력 버전도 이력에 포함합니다. 같은 ID를 다른 파일로 옮기면 이전 이력 전체를 함께 옮깁니다. 원장을 연결 해제해도 다른 원장의 보호는 유지되며, 다시 연결할 때 해제 전의 버전별 내용과 대조합니다. 원본은 Git 등에 보관합니다.

정적 검증은 현재 원장의 순서와 상태를 검사합니다. 이전 버전의 내용 변경·누락은 저장된 기준선이 있는 프로젝트에서 `scan`으로 확인합니다. `workflow.history`가 나오면 해당 ID의 최초 불일치 버전부터 복구합니다. 원장 이름이나 선언만 바꿔 검사를 통과시키지 않습니다. 재검사 후 같은 검토 번호로 재개하고 새 근거를 확인합니다.

#### 근거 연결 예시

다음 예시는 위 폐기 버전을 추가하기 전의 세 줄 원장을 사용합니다.

각 본문 섹션 안에서 아래 주석을 코드 블록 밖의 독립된 줄에 씁니다. 여러 ID는 한 줄에 하나씩 씁니다.

```md
## [BRAKE_RESPONSE](@) 응답 시간
<!-- prodoc-evidence: K001 -->
제동 응답 상한은 80 ms이다.
```

예제의 세 번째 줄이 추가되면 K001에 연결된 섹션을 검토하고 K002에만 연결된 섹션은 제외합니다. 연결이 없는 섹션은 선언된 원장 전체를 검토합니다. 섹션이 없는 문서도 전체 범위로 봅니다. 제안·미래 버전만 있는 ID를 명시하면 오류입니다. 근거 주석의 변경만으로 본문 변경을 전파하지 않습니다. `fact_delta`는 판정이 바뀐 ID와 구·신 버전, `affected_sections`는 현재 연결 기준의 검토 후보입니다. 일반 파일의 영향은 별도로 `knowledge_delta`에서 확인합니다.

`binding_delta`는 섹션별 적용 ID 집합의 이전 값과 현재 값을 기록합니다. 주석의 순서만 바뀌면 같은 집합입니다. 연결이 달라진 섹션은 `affected_sections`에 포함하며, 원장 자체의 값이 그대로여도 해당 섹션의 현재 근거를 모두 인용합니다. 예를 들어 두 섹션의 K001과 K002를 맞바꾸면 두 섹션을 검토하고 위 원장의 3행과 2행을 각각 확인합니다. 같은 줄을 여러 섹션이 사용하면 한 번만 인용합니다. 기존 연결을 해제한 이유는 요약에 남깁니다. 본문이 그대로면 무변경으로 기록하며 후속 전파는 없습니다.

### propagation_docs

`propagation_docs`는 현재 ProDoc 문서의 변경이 영향을 줄 수 있는 다른 ProDoc 문서 목록입니다. 선언되지 않으면 변경 전파 단계는 수행하지 않습니다.

전파 대상은 변경 영향의 방향에 따라 구분합니다.

- `lateral`: 현재 문서와 같은 추상화 수준에서 일관성을 유지해야 하는 문서입니다. 용어, 인터페이스, 제약, 결정, 추적성의 정합성을 맞춥니다.
- `upstream`: 현재 문서보다 상위 수준의 요구사항, 정책, 아키텍처, 의도를 담은 문서입니다. 상세 변경을 상위 수준의 의미로 추상화해서 반영하거나 검토합니다.
- `downstream`: 현재 문서를 근거로 더 구체적인 설계, 구현, 검증, 운영 내용을 작성하는 문서입니다. 상위 변경을 하위 문서의 실행 가능한 상세 항목으로 구체화합니다.

`propagation_docs`는 전파 가능성을 선언하는 지도입니다.

## 전파 방향과 의미 변환

Propagation은 변경 내용을 다른 문서에 단순 복사하는 절차가 아닙니다.
source 문서 본문에서 발생한 RequirementSection 변경은 target 문서의 추상화 수준, 책임 범위, `requirement_specs`가 요구하는 산출물 기준에 맞게 의미를 변환한 뒤 반영해야 합니다.
이 섹션에서 "본문 요구사항"은 ProDoc 본문에 있는 ReqMd RequirementSection을 뜻합니다. 전파의 핵심은 `upstream`의 추상화와 `downstream`의 구체화입니다.

### lateral: 같은 수준의 정합성 유지

`lateral` 전파는 source와 target이 같은 추상화 수준에 있을 때 사용합니다.
이 방향에서는 변경 내용을 더 추상화하거나 구체화하지 않고, 같은 수준의 문서들이 용어, 인터페이스, 제약, 결정, 추적 관계를 일관되게 유지하도록 맞춥니다.

예를 들어 한 컴포넌트 설계 문서에서 인터페이스 이름이 바뀌었다면, 같은 수준의 다른 컴포넌트 설계 문서에는 동일한 인터페이스 이름, 연결 방향, 제약 조건이 일관되게 반영되어야 합니다.
이때 target 문서에는 source 문서의 전체 설계 배경을 복사하지 않고, target 문서가 책임지는 범위에서 필요한 대응 설명만 갱신합니다.

### upstream: 상세 변경의 추상화

`upstream` 전파는 하위 또는 상세 문서에서 발생한 변경을 상위 문서가 다룰 수 있는 수준으로 끌어올리는 작업입니다.
하위 문서의 구현 방식, 테스트 조건, 운영 절차를 그대로 상위 문서에 옮기지 않고, 그 변경이 상위 수준의 요구사항, 정책, 설계 원칙, 아키텍처 의도에 어떤 의미를 갖는지 정리합니다.
즉 upstream은 여러 상세 RequirementSection을 상위 의미로 모으는 방향입니다. 여러 하위 변경이 하나의 상위 요구사항을 보강할 수도 있고, 공통 원인이 새로운 상위 요구사항이나 정책으로 정리될 수도 있습니다.

추상화할 때 보존해야 할 것은 변경의 이유, 제약, 영향 범위, 상위 의사결정에 필요한 판단 근거입니다.
특정 함수명, 세부 파라미터, 테스트 데이터, 구현 순서처럼 상위 문서의 책임 범위를 벗어나는 상세는 제거하거나 요약합니다. 상위 문서가 답해야 할 질문은 "무엇을 구현했는가"가 아니라 "이 상세 변경 때문에 상위 요구사항이나 설계 의도를 바꾸어야 하는가"입니다.
이때 target 문서의 `knowledge_files`는 상위 문서의 용어, 정책, 아키텍처 배경, 기존 의사결정을 해석하는 문맥으로 사용합니다.

예를 들어 하위 설계 문서에서 특정 외부 API 호출의 재시도 횟수와 backoff 정책이 바뀌었다고 가정합니다.
상위 문서에는 개별 재시도 횟수를 그대로 복사하기보다, 외부 시스템 연동에서 일시적 장애를 허용하고 재시도 정책을 둔다는 신뢰성 원칙, 오류 처리 정책, 연동 품질 요구사항으로 반영합니다.
다만 재시도 횟수 자체가 안전성, 성능, 법규 준수 같은 상위 의도를 바꿀 정도로 중요하다면 자동으로 확정하지 않고 검토 필요 항목으로 남깁니다.

upstream target 문서를 수정할 때 에이전트는 다음 기준을 적용합니다.

- source 변경이 기존 상위 RequirementSection의 범위 안에 있으면 상위 문서의 설명, 제약, 추적 관계를 보강합니다.
- 여러 source 변경이 하나의 상위 의미로 모이면, 중복 상세를 제거하고 공통 의도와 판단 근거를 중심으로 정리합니다.
- target 문서의 `knowledge_files`를 참고해 상세 변경이 어떤 상위 정책, 아키텍처 의도, 품질 기준과 연결되는지 판단합니다.
- source 변경이 기존 상위 RequirementSection과 충돌하면 충돌 내용을 명시하고 자동 수정하지 않습니다.
- source 변경이 상위 문서에 없는 새로운 원칙이나 요구를 드러내면 ReqMd 규칙에 따라 새 RequirementSection 또는 항목을 추가할 수 있습니다.
- 상위 문서의 의도, 정책, 아키텍처 결정을 바꾸는 판단은 검토 필요 항목으로 남깁니다.

### downstream: 상위 변경의 구체화

`downstream` 전파는 상위 또는 중간 수준 문서의 변경을 하위 문서에서 실행, 설계, 구현, 검증할 수 있는 형태로 풀어 쓰는 작업입니다.
상위 문서의 문장을 그대로 반복하는 것은 구체화가 아닙니다. 구체화는 target 문서의 책임 범위 안에서 누가 무엇을 만들고, 어떤 조건을 만족해야 하며, 어떻게 확인할 수 있는지를 명확히 하는 작업입니다.
즉 downstream은 하나의 상위 요구를 하위 산출물의 책임에 맞는 여러 RequirementSection, 설계 항목, 검증 조건으로 가르는 방향입니다. 상위 요구가 넓을수록 target 문서에서는 기능, 인터페이스, 데이터, 오류 처리, 검증 기준처럼 서로 다른 관심사로 분해될 수 있습니다.

구체화할 때 보존해야 할 것은 상위 변경의 의도, 필수 제약, 성공 기준, 추적 관계입니다. 여기에 target 문서의 `knowledge_files`가 제공하는 도메인 지식을 결합하여 상세 요구사항, 설계 항목, 구현 지침, 검증 조건, 운영 절차를 작성합니다.
상위 문서가 "무엇을 달성해야 하는가"를 말한다면, 하위 문서는 "그 목표를 이 산출물의 책임 범위에서 어떻게 실현하고 확인할 것인가"를 말해야 합니다.

예를 들어 상위 문서에 "보안 관련 이벤트는 감사 가능해야 한다"는 요구가 추가되었다면, 하위 설계 문서에는 감사 대상 이벤트, 필수 로그 필드, 저장 위치, 보존 기간, 실패 처리, 개인정보 마스킹, 검증 기준이 구체화될 수 있습니다.
검증 문서로 전파된다면 어떤 이벤트를 발생시키고 어떤 로그를 확인해야 하는지 테스트 조건으로 구체화됩니다.
운영 문서로 전파된다면 로그 접근 권한, 보관 정책, 장애 시 대응 절차로 구체화됩니다.

downstream target 문서를 수정할 때 에이전트는 다음 기준을 적용합니다.

- 상위 변경을 target 문서의 산출물 유형에 맞는 상세 항목으로 변환합니다.
- target 문서의 `requirement_specs`가 요구하는 구조, 품질, 추적성 조건을 만족하도록 작성합니다.
- 필요한 세부 내용은 target 문서의 `knowledge_files`에서 가져오되, 상위 RequirementSection의 의도를 약화하지 않습니다.
- 하나의 상위 요구가 여러 하위 RequirementSection으로 분해되면 각 출력 RequirementSection이 어떤 입력 RequirementSection에서 파생되었는지 추적합니다.
- target 문서에서 구현 또는 검증 방식이 여러 개 가능하면 근거가 있는 선택만 반영하고, 판단 근거가 부족한 선택지는 검토 필요 항목으로 남깁니다.

### 추적성 유지

추상화와 구체화가 수행되면 문서 본문뿐 아니라 본문 RequirementSection 사이의 관계도 함께 확인해야 합니다.
상위 RequirementSection이 하위 RequirementSection, 설계 항목, 구현 항목, 검증 항목으로 구체화되면 downstream 관계로 추적하고, 하위 변경이 상위 RequirementSection이나 정책을 갱신하면 upstream 관계로 추적합니다.
같은 추상화 수준에서 서로 일관성을 유지해야 하는 문서나 RequirementSection은 lateral 관계로 추적합니다.

전파 과정에서 새 관계가 생기거나 기존 관계가 바뀌면 ProDoc 자체 형식을 만들지 않고 ReqMd `@.md` 식별자 색인의 기존 규칙과 형식을 따릅니다.
관계의 추가, 변경, 제거가 불명확하면 임의로 정리하지 않고 검토 필요 항목으로 남깁니다.

## Workflow

Workflow는 ProDoc 문서를 하나의 실행 가능한 문서 단위로 처리하는 절차입니다.
에이전트는 본문만 보고 작업하지 않고, 각 문서의 frontmatter를 실행 계획으로 사용합니다.

Workflow에서 사용하는 핵심 값은 다음과 같습니다.

- `incoming_change`: 현재 문서에 들어온 입력 변경입니다. 사용자의 요청 또는 source 문서의 변경 내용을 포함하며, 관련 RequirementSection이 식별된 경우 그 ID와 변경 내용을 함께 포함합니다.
- `changed_content`: 현재 문서 본문에 실제로 반영된 출력 변경입니다. 다음 문서로 전파할 수 있도록 변경된 RequirementSection ID와 변경 요약을 포함합니다.
- 추적 관계: 입력 RequirementSection과 출력 RequirementSection의 대응 관계입니다. upstream에서는 여러 입력이 하나의 출력으로 모일 수 있고, downstream에서는 하나의 입력이 여러 출력으로 나뉠 수 있습니다.
- UpdateContent 결과: 본문 변경 결과, 추적 관계 변경, 검토 필요 항목을 포함하는 처리 결과입니다.
- Queue item: 처리할 문서, 입력 변경, 전파 방향, source 문서를 담은 전파 작업 단위입니다. 입력 변경은 source 문서, 입력 RequirementSection 목록, RequirementSection별 변경 요약을 포함합니다.

### 1. 작업 대상 파싱

에이전트는 대상 Markdown 문서의 YAML frontmatter에 `reqmd_prodoc:` 키가 있는지 확인합니다.
해당 키가 있으면 ProDoc workflow를 적용하고 `requirement_specs`, `knowledge_files`, `propagation_docs`를 파싱합니다.
이 파싱은 최초 문서뿐 아니라 Queue에서 꺼낸 target 문서마다 반복합니다. 각 문서는 자신이 선언한 산출물 기준과 지식 파일을 기준으로 업데이트되어야 하기 때문입니다.

### 2. UpdateContent

UpdateContent는 ProDoc 문서의 본문을 입력 변경과 문서 자신의 frontmatter 기준에 맞게 작성하거나 수정하는 공통 절차입니다.

```text
UpdateContent(document, incoming_change, direction)
```

- `document`: 업데이트할 ProDoc 문서입니다.
- `incoming_change`: 이 문서에 반영해야 할 변경 내용입니다.
- `direction`: 변경이 전달된 방향입니다. 최초 문서에서는 `self`로 취급하고, 전파 문서에서는 `lateral`, `upstream`, `downstream` 중 하나입니다.

UpdateContent는 다음 순서로 수행합니다.

1. `document`의 `requirement_specs`를 읽고, 문서 검증 기준으로 사용할 요구사항 원문을 조회합니다.
2. 문서가 만족해야 할 구조, 필수 내용, 품질 기준, 추적성 조건을 정리합니다.
3. 필요한 `knowledge_files`를 읽어 제품, 시스템, 조직, 프로세스, 설계 배경, 용어, 기존 의사결정, 작성 규칙을 파악합니다.
4. 입력 변경에 포함된 RequirementSection ID를 기준으로 대상 RequirementSection을 식별하고, 필요한 경우 ReqMd `@.md` 색인과 원문 RequirementSection을 확인합니다.
5. `incoming_change`를 `direction`에 맞게 해석하여 유지할 내용, 수정할 내용, 추가할 내용을 식별합니다.
6. 본문을 수정하거나 새 RequirementSection을 만들 때 변경된 ID를 기록합니다. 새 RequirementSection이 필요하면 ReqMd 규칙에 따라 새 identifier를 부여합니다.
7. 입력 RequirementSection과 출력 RequirementSection 사이의 추적 관계를 기록합니다.
8. 본문을 수정한 뒤, 결과가 `requirement_specs`의 기준을 만족하는지 검증합니다.
9. 기준을 만족하지 못하거나 판단이 어려운 내용은 자동으로 확정하지 않고 검토 필요 항목으로 남깁니다.

UpdateContent 결과는 본문 변경 결과, 추적 관계 변경, 검토 필요 항목으로 구분합니다.
본문이 바뀌었더라도 변경된 RequirementSection을 식별할 수 없으면 전파하지 않고 검토 필요 항목으로 남깁니다.
추적 관계 변경이 있으면 필요한 경우 ReqMd 식별자 색인을 갱신합니다.
본문 변경은 없지만 추적 관계 갱신이 필요한 경우에는 후속 전파 없이 색인 갱신만 수행할 수 있습니다.
검토 필요 항목이 발생하면 해당 item의 자동 전파는 중단하고 사유를 기록합니다.

### 3. Queue 전파

Workflow는 Queue가 빌 때까지 반복합니다.
최초 Queue item은 사용자의 요청을 `incoming_change`로 담고 `direction`을 `self`로 둡니다. 사용자의 요청이 특정 RequirementSection을 가리키지 않으면 UpdateContent 단계에서 관련 RequirementSection을 식별합니다.
본문 변경 결과는 `changed_content`로 기록하고, 전파 Queue item은 source 문서의 `changed_content`를 target 문서의 `incoming_change`로 담습니다.
전파 Queue item의 `direction`은 `lateral`, `upstream`, `downstream` 중 하나입니다.

각 item을 처리할 때는 다음 규칙을 적용합니다.

- `document`가 ProDoc이 아니면 ProDoc workflow를 적용하지 않고 다음 item으로 넘어갑니다.
- `document`가 ProDoc이면 frontmatter를 파싱하고 `UpdateContent(document, incoming_change, direction)`을 실행합니다.
- 검토 필요 항목이 발생하면 새 Queue item을 만들지 않습니다.
- 본문 변경이 없으면 새 Queue item을 만들지 않습니다.
- 본문 변경이 있고 `propagation_docs`가 있으면 target 문서별 Queue item을 추가합니다.
- 추적 관계나 ReqMd 식별자 색인만 바뀐 경우에는 Queue item을 추가하지 않고 색인 갱신 결과만 보고합니다.

### 4. RequirementSection 추적성과 식별자 색인

전파는 문서 본문만 갱신하는 작업이 아닙니다.
전파 과정에서는 문서가 바뀌었는지만 확인하지 않고, 문서 안의 어떤 RequirementSection이 입력 변경에 포함되었고 어떤 RequirementSection이 출력 변경으로 추가, 수정, 삭제되었는지도 확인해야 합니다.

`incoming_change`는 현재 문서에 들어온 변경의 source RequirementSection 목록을 포함합니다.
`changed_content`는 현재 문서 본문에서 실제로 변경된 output RequirementSection 목록과 변경 요약을 포함합니다.

추적 관계는 다음 사항을 표현해야 합니다.

- 어떤 입력 RequirementSection이 어떤 출력 RequirementSection으로 반영되었는지
- 관계가 `lateral`, `upstream`, `downstream` 중 어느 방향으로 해석되는지
- 출력 RequirementSection이 새로 생성된 경우 어떤 입력 RequirementSection에서 파생되었는지
- 입력 RequirementSection과 출력 RequirementSection의 관계가 불명확하여 검토 필요 항목으로 남겨야 하는지

전파 과정에서 본문 RequirementSection 간 `lateral`, `upstream`, `downstream` 관계가 확인되거나 변경되면, 해당 관계는 ReqMd 식별자 색인에도 반영되어야 합니다.
문서 수준의 source-target 관계만 보고하지 않고, RequirementSection 수준의 input-output 관계도 함께 보고해야 합니다.

ProDoc은 ReqMd 식별자 색인 규칙을 새로 정의하지 않습니다.
에이전트는 ReqMd `@.md` 식별자 색인의 기존 규칙과 형식을 따르고, 필요한 경우 ReqMd skill을 사용하여 갱신과 검증을 수행합니다.
추가하거나 제거해야 하는 관계가 불명확하면 임의로 결정하지 않고 검토 필요 항목으로 남깁니다.

### 5. 중단 조건

다음 경우에는 해당 item의 자동 처리를 중단하고 사유를 보고합니다.

- 전파 대상 파일, ReqMd 식별자 색인, `requirement_specs`에 선언된 ID가 존재하지 않는 경우
- 자동 변경이 문서의 의도, 정책, 아키텍처 결정을 바꿀 수 있어 사용자 판단이 필요한 경우
- 동일한 Queue item이 이미 처리 이력에 기록되어 반복 처리가 되는 경우

현재 경로에 있는 문서로 돌아가는 전파는 해당 경로에서 중단하고 경로를 기록합니다. 독립적인 다른 경로의 검토는 계속합니다.
순환 경로는 현재 전파 경로의 문서 stack으로 판단합니다.
처리 이력은 동일한 Queue item이 반복 처리되는 것을 막기 위해 사용합니다.
동일 item 여부는 최소한 처리 문서, source 문서, 전파 방향, 입력 RequirementSection 목록, 입력 변경 내용을 기준으로 판단합니다.

### 6. 보고

최종 보고에는 다음 항목을 포함합니다.

- 수정한 ProDoc 문서와 주요 변경 요약
- 참조한 `requirement_specs` ID와 충족 여부
- 처리한 Queue item과 전파 source-target 관계
- 입력 RequirementSection, 출력 RequirementSection, 추적 관계 요약
- 갱신한 ReqMd 식별자 색인과 해당 갱신이 발생한 문서 또는 Queue item
- 전파 중단 사유
- 자동으로 판단하지 않은 검토 필요 항목

```mermaid
flowchart TD
    A["Request or knowledge scan"] --> B["Queue affected documents"]
    B --> C{"Queue has item?"}
    C -->|No| Z["Report results"]
    C -->|Yes| D["Dequeue item"]
    D --> E{"Processed item or cycle path?"}
    E -->|Yes| C
    E -->|No| F{"ProDoc document?"}
    F -->|No| C
    F -->|Yes| G["Parse frontmatter"]
    G --> H["Run UpdateContent"]
    H --> R{"Current evidence and no blocking review?"}
    R -->|No| P["Hold target or reassess"] --> C
    R -->|Yes| J{"Trace relation change?"}
    J -->|Yes| J2["Update ReqMd index if needed"]
    J -->|No| H2{"Content change?"}
    J2 --> H2
    H2 -->|No| C
    H2 -->|Yes| I["Prepare content change result"]
    I --> K{"Has propagation targets?"}
    K -->|No| C
    K -->|Yes| L["Enqueue propagation items"]
    L --> C
```

## 로컬 실행과 복구

프로젝트 폴더에는 전파 대상 문서를 모두 포함합니다. 아래 명령은 저장소 루트에서 실행합니다. 최초 기준선은 검토된 문서와 지식의 조합이며, 변경 전 한 번만 등록합니다.

```sh
python .codex/skills/prodoc/scripts/workflow.py reqmd/example-project init
python .codex/skills/prodoc/scripts/workflow.py reqmd/example-project scan
python .codex/skills/prodoc/scripts/workflow.py reqmd/example-project next
```

1. 지식과 명세를 갱신한 뒤에는 `scan`으로 영향을 확인합니다. 직접 수정 요청은 `start System_Requirements.md --summary "요청 내용"`으로 등록합니다. `next`도 매번 다시 검사합니다. 상시 감시는 하지 않습니다.
2. `next`가 준 대상, 방향, 입력 범위, 변경 줄과 문서 작성 기준을 확인합니다. 해당 문서만 작업하고 다시 `next`로 실제 변경 ID와 최신 토큰을 받습니다. 작업 재개 시에도 `next`부터 실행합니다.
3. `finish TOKEN --changed --summary "변경 근거" --cite "Project_Knowledge.md#5"`로 실제 변경을 기록합니다. 변경된 지식 파일마다 현재 근거 줄을 인용합니다. 다른 문서에서 받은 작업은 출력마다 `--trace 입력ID=출력ID`를 추가합니다. 여러 관계에는 옵션을 반복합니다.
4. 변경이 없으면 `--unchanged`로 이유를 남깁니다. 지식이 있으면 무변경에도 인용합니다. 지식 변경이 없는 전파의 무변경은 검증된 추적으로 대신할 수 있습니다. `--review`는 해당 문서를 보류하고 `resume 번호`로 재개합니다. 재개 전에 저장된 근거를 다시 검사합니다. 파일이 없거나 기준이 깨져 재검사에 실패하면 보류 상태와 사유를 유지합니다. 재개 후에는 최신 작업과 근거를 다시 확인합니다. 만료된 입력은 근거를 재검토합니다. 삭제된 식별자나 섹션 밖 변경은 자동 전파하지 않습니다.
5. `history`에서 경로, 근거 버전과 판단 이력을 확인합니다. 다시 검사해 대기·보류·오류가 모두 비어야 전체 완료입니다. 작업자는 문서·색인 검증과 의미 판단을 담당합니다. 실행기는 파일 변경을 대신 작성하지 않습니다.

#### 변경 경계와 복구 순서

1. 기준선 등록은 전체 프로젝트가 유효할 때만 합니다. 이후 `scan`과 `next`는 저장된 본문도 비교합니다. 등록하지 않은 편집도 직접 검토 대상으로 잡습니다. 일반 줄의 끝 공백 한 칸은 무시합니다. 들여쓰기·인용·코드 울타리 내부·역슬래시 뒤 공백과 두 칸 이상은 보존합니다. 그 밖의 서식은 의미가 같다고 추정하지 않습니다.
2. 대상에 전파 등록 전부터 편집이 있으면 해당 편집의 직접 검토가 먼저입니다. 전파를 받은 뒤에는 한 번에 그 작업만 편집합니다. 도구는 편집자의 의도를 판정할 수 없으므로 무관한 편집이 섞이면 보류합니다. 이전 버전에서 이어받은 작업은 등록 시점의 차이를 알 수 없으므로 원본과 대조합니다.
3. `issues`에 있는 문서가 입력이나 대상인 작업은 건너뛰고 독립된 검토를 계속합니다. 실행 가능한 항목이 없고 오류가 남으면 `next`가 오류를 반환합니다. `scan`으로 전체 오류를 보고 복구한 뒤 재검사합니다. 미열람 자동 직접 검토는 원복 시에만 회수하고 이력에 남깁니다. 명시 요청·열람·보류·전파 항목은 유지합니다.
4. 같은 대상의 `related_inputs` 중 현행 입력을 함께 비교하되 각 경로의 입력과 판단은 개별 기록합니다. 상위 추상화는 공통 의도와 외부 제약, 예외, 안전 조건을 보존합니다. 충돌을 평균값으로 합치지 않습니다. 하위 구체화는 해당 산출물 기준과 책임 안에서 조건·관찰 결과·검증 방법을 설명할 수 있으면 멈춥니다. 이미 충족된 경로는 추적과 무변경 이유를 남깁니다.
5. `route_delta`의 추가 대상은 기존 요구사항 반영 여부를, 제거 대상은 남아 있는 추적의 유효성을 확인합니다. 방향 변경은 제거와 추가로 표시합니다. 경로만 변경되면 본문 전파는 없으므로 필요한 소급 검토는 대상별로 직접 등록합니다.
6. `added`와 `removed`는 관측한 차이입니다. 삭제는 이전 ID의 모든 참조, 이름 변경은 1대1, 분할은 1대다, 병합은 다대1 대응과 손실된 제약을 확인합니다. ID가 사라졌거나 섹션 밖이 바뀌면 보류합니다. 기존 ID를 복원하거나 아래 절차로 승인된 구조 변경을 이관합니다. 현재 도구는 ID 소멸을 자동 확정하지 않습니다.

#### 여러 입력이 같은 대상에 도착하는 경우

한 번에 한 작업자만 검토합니다. 작업자는 편집 전에 `next`로 대상과 입력을 확인합니다. 실행기는 대상마다 마지막으로 연 검토 번호를 기억합니다. 저장한 본문이 기준선과 다르면 `drafts`에 대상별 작업 번호·입력·방향을 표시합니다. 초안의 본문은 문서에만 있습니다. 작업자가 임의로 섞은 편집의 실제 의도까지 도구가 판정할 수는 없습니다.

| 상황 | 처리 |
| --- | --- |
| 같은 대상의 입력이 여러 개인데 아직 검토를 열지 않고 편집함 | 기존 직접 검토가 있으면 우선 사용합니다. 출처를 정할 수 없으면 직접 검토를 만들고 각 전파 항목을 유지합니다. |
| 편집 중 원래 입력의 파일이나 근거가 깨짐 | 해당 대상의 다른 입력으로 초안을 넘기지 않습니다. 독립 대상부터 진행하고 `scan`의 `issues`를 복구한 뒤 원래 검토를 확인합니다. 보류 중이면 같은 번호로 재개합니다. |
| 다른 입력이 현행임 | `related_inputs`의 `current`만 비교합니다. 해당 섹션의 줄 범위는 1부터 시작합니다. 실제 추적은 현재 작업의 `input_sections`로 한정합니다. |
| 다른 입력의 내용·경로·근거가 달라지거나 검사 불가 | `stale`은 만료, `blocked`는 검사 차단입니다. 두 상태 모두 기존 요약을 근거로 사용할 수 없습니다. 입력이 달라지면 이전 결정 토큰으로 확정할 수 없으므로 다시 읽고 판단합니다. 해결되지 않은 충돌은 보류합니다. |
| 초안이 원복되거나 확정됨 | 초안에 대한 제한을 해제합니다. 다른 경로는 각자의 검토를 거칩니다. |

예를 들어 상위 A와 C가 같은 설계 B에 전파하고 A의 검토 번호가 3이면, B의 초안을 저장한 후 A의 원장이 사라져도 C의 변경으로 기록하지 않습니다. A의 원장을 복구하고 3번에서 B를 검토합니다. B의 변경을 확정한 뒤 C의 입력은 새 기준선과 비교합니다. C의 의도도 이미 충족했다면 해당 경로의 추적과 무변경 판단만 남깁니다.

#### ID 변경을 보류한 뒤 확정하는 절차

같은 문서의 ID 이관은 `--replace 이전ID=현재ID`로 기록합니다. 다른 문서로부터 받은 입력을 현재 출력과 연결하는 `--trace 입력ID=출력ID`와 분리합니다. 제동 요구사항 하나를 정상 동작과 고장 대응으로 나누는 가상 예시는 다음과 같습니다. 토큰·번호·근거 줄은 실행 결과와 실제 원문에 맞게 선택합니다.

```sh
python workflow.py ROOT next
python workflow.py ROOT finish TOKEN --review --replace BRAKE=BRAKE_NORMAL --replace BRAKE=BRAKE_FAULT --summary "분할 후 고장 시 안전 조건 및 색인 확인 대기"
python workflow.py ROOT resume 7
python workflow.py ROOT next
python workflow.py ROOT finish NEW_TOKEN --changed --confirm-replacement --cite "facts.md#8" --summary "승인 기록 D7, 정상 및 고장 제약과 기존 참조 확인"
```

- 이름 변경은 한 쌍, 분할은 같은 이전 ID에 여러 현재 ID를 연결합니다. 병합은 `--replace LEFT=COMBINED --replace RIGHT=COMBINED`처럼 현재 ID를 공유합니다. 기존 ID로 병합할 경우에도 대상 본문이 실제로 바뀌어야 합니다.
- 모든 `removed` ID에 한 쌍 이상이 필요합니다. 대상은 `changed`에 있는 실제 추가·수정 ID여야 합니다. 중복 쌍은 오류입니다. 관련 없는 새 섹션을 임의로 연결하지 않습니다. 대응을 알 수 없으면 옵션 없이 보류합니다. 일반 보류로 다시 기록하면 앞선 대응안은 해제되며 이전 기록은 이력에 남습니다.
- 보류 중 본문·기준·근거·입력 상태가 바뀌면 재개 후 `replacement_ready`를 확인합니다. 거짓이면 이전 안으로 확정할 수 없습니다. 대응을 다시 검토하고 보류합니다. `replacement_pairs`는 검토 자료입니다. 참이어도 허용된 처리 방식에 changed가 있어야 합니다.
- 승인 기록, 기존 제약과 예외, 색인과 참조를 확인한 담당자만 이관을 확인합니다. 도구는 대응의 형식과 현재 문서 상태를 검사합니다. 승인 진위나 의미 보존을 판정하거나 색인을 자동 수정하지 않습니다. 전파로 들어온 작업은 새 출력별 추적도 별도로 제출합니다.
- 다음 문서의 `source_replacements`에서 이전 대응을 확인합니다. 사라진 ID는 새 전파 입력에 포함하지 않습니다. 과거 이력은 그대로 유지합니다. 후속 검토에서 기존 참조를 현재 ID와 대조합니다.

#### 검토 확정에 필요한 입력

`next`의 `task.finish_requirements`에서 현재 사용 가능한 처리 방식(`modes`)을 확인합니다. 식별자 삭제나 섹션 밖 수정으로 변경 범위를 확정할 수 없으면 보류만 허용됩니다. 아래 조건은 변경 또는 무변경을 확정할 때 적용합니다.

- `min_citations`는 최소 인용 수이며 `required_files`에 표시된 각 파일을 인용합니다. `citation_lines`는 파일별로 양 끝을 포함한 줄 범위입니다. 빈 파일과 바이너리의 [0, 0]은 파일 전체를 뜻합니다. 범위 안에서도 판단의 근거가 되는 줄만 인용합니다.
- 원장은 `evidence_lines`의 현행 ID 줄만 인용합니다. `required_citations`에 나오는 모든 줄을 개별 인용합니다. 이 목록은 판정이 바뀐 현재 ID와 본문 또는 근거 연결이 바뀐 섹션의 현재 ID를 포함합니다.
- `trace_outputs`는 입력과 연결할 출력 ID입니다. 입력은 `input_sections`에서 확인하며 여러 관계는 각각 기록합니다. 배열 순서로 관계를 추정하지 않습니다.
- 입력이 맞지 않으면 대기열을 진행하지 않습니다. 오류가 지목한 근거와 추적 관계를 확인하고 최신 검토 결과로 다시 시도합니다. 판단할 근거가 부족하면 보류합니다.

상태는 프로젝트의 `.prodoc/workflow.sqlite`에 보관합니다. 원문 저장소와 함께 별도로 백업하고 협업 시 한 작업자가 순서대로 처리합니다. 원문을 소급 복구할 수 있는 이력은 Git 등으로 관리합니다. 실행 절차와 결과 형식은 [전파 지침](../.codex/skills/prodoc/references/propagation.md)을 따릅니다.

## Skill 전환 시 고려 항목

ProDoc을 에이전트 skill로 구현할 때 고려할 항목입니다.

### Skill trigger

ProDoc skill은 사용자가 ProDoc 문서를 작성, 수정, 검증, 전파하거나 ReqMd skill을 사용해 ReqMd 식별자 색인을 함께 갱신하도록 요청할 때 사용합니다.
특히 다음 요청은 ProDoc skill의 적용 대상입니다.

- `reqmd_prodoc` frontmatter를 가진 Markdown 문서를 작성하거나 수정하는 요청
- ProDoc 문서가 `requirement_specs`의 산출물 기준을 충족하는지 검증하는 요청
- `propagation_docs`에 선언된 문서로 변경 사항을 전파하는 요청
- 전파 과정에서 확인된 `lateral`, `upstream`, `downstream` 관계를 ReqMd skill을 사용해 ReqMd 식별자 색인에 반영하는 요청

### ProDoc 판별 규칙

Markdown 문서의 YAML frontmatter에 `reqmd_prodoc:` 키가 있으면 해당 문서를 ProDoc 문서로 판별합니다.
`reqmd_prodoc:` 키가 없으면 일반 Markdown 또는 ReqMd 문서로 보고, 사용자가 명시적으로 ProDoc으로 다루라고 요청하지 않는 한 ProDoc workflow를 적용하지 않습니다.
frontmatter가 없거나 YAML 파싱이 실패하면 문서를 수정하기 전에 문제를 보고하고, 필요한 경우 사용자가 의도한 ProDoc 설정을 확인합니다.

### 결과 검증 체크리스트

ProDoc 작업이 끝나면 에이전트는 결과를 보고하기 전에 다음 항목을 확인합니다.

- ProDoc 문서의 YAML frontmatter가 유효하고 `reqmd_prodoc` 구조를 가진다.
- `requirement_specs`에 선언된 ReqMd 식별자 색인과 요구사항 ID가 존재한다.
- 작성 또는 수정된 문서가 `requirement_specs`의 산출물 기준이 요구하는 구조, 내용, 품질, 추적성 기준을 충족한다.
- 입력 RequirementSection, 출력 RequirementSection, 추적 관계가 RequirementSection 단위로 식별되어 있다.
- `knowledge_files`에 선언된 파일이 존재하며, 문서 내용과 충돌하는 지식이 있으면 검토 필요 항목으로 남긴다.
- `propagation_docs`에 선언된 전파 대상 문서가 존재하고, 방향별 영향 분석 결과가 기록되어 있다.
- 전파 과정에서 변경된 본문 RequirementSection 간 `lateral`, `upstream`, `downstream` 관계의 ReqMd 식별자 색인이 ReqMd skill을 사용해 갱신 및 검증되어 있다.
- 다단계 propagation에서 현재 전파 경로와 Queue item 처리 이력이 관리되어 순환 또는 반복 처리가 발생하지 않는다.
- 자동 수정하지 않은 항목, 깨진 참조, 누락된 요구사항, 사용자 판단이 필요한 항목이 최종 보고에 포함되어 있다.
