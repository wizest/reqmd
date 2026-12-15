# 요구사항을 기술하는 Markdown 문법

`ReqMd`는 요구사항을 일반 Markdown으로 작성하면서 추적, 색인, 검증에 필요한 규칙을 덧붙인 문서 형식입니다. 별도의 Markdown 확장 문법을 만들지 않고 링크, heading, YAML 코드블록만 사용하므로 일반 Markdown 도구와 함께 사용할 수 있습니다.

ReqMd는 네 가지 요소로 요구사항을 구조화합니다.

- `식별자(Identifier)`: 요구사항 섹션을 고유하게 가리키며 요구사항 간 관계 추적에 사용합니다.
- `도움자(Helper)`: 요구사항, 설계, 테스트, 구현에서 같은 대상이나 개념을 연결합니다.
- `속성자(Attribute)`: YAML 코드블록으로 요구사항의 분류, 상태, 검증 방법 같은 속성을 기록합니다.
- `색인(Index)`: `@.md`와 `=.md` 파일로 식별자 관계와 도움자 연결을 본문 밖에서 관리합니다.

요구사항을 정의한 경로에는 `@.md`를 만들고, 도움자를 사용하는 경우 해당 도움자의 대상 경로에 `=.md`를 만듭니다. 사용이 사라져도 기존 도움자 정의와 수동 관계는 유지합니다. 요구사항 문서는 요구사항 섹션(RequirementSection)과 일반 섹션(GeneralSection)을 포함할 수 있고, 색인 파일에는 제목과 링크 목록을 작성합니다.

| 용어 | 의미 |
| --- | --- |
| 요구사항 경로 | 식별자와 도움자 이름의 범위를 정하는 디렉토리. 필요한 종류의 색인만 생성 |
| 요구사항 섹션(RequirementSection) | 식별자(Identifier)로 시작하는 요구사항 작성 단위 |
| 일반 섹션(GeneralSection) | 식별자로 시작하지 않는 설명, 주석, 배경 정보 섹션 |
| 요구사항 제목(RequirementHeader) | Markdown 제목 깊이, 식별자, 선택적 부제목으로 구성되는 제목 |
| 요구사항 본문(RequirementBody) | 요구사항의 의도, 조건, 기대 결과를 작성하는 Markdown 본문 |
| 요구사항 속성(RequirementAttributes) | 요구사항 섹션 안에 작성하는 YAML 속성 블록 |
| 자식 요구사항(ChildRequirements) | 상위 요구사항보다 더 깊은 heading으로 작성하는 하위 요구사항 |

핵심 규칙은 다음과 같습니다.

- 요구사항 섹션은 하나의 식별자를 가지며, 요구사항 제목은 `[IDENTIFIER](@)`로 시작합니다.
- 식별자는 `SCREAMING_SNAKE_CASE`, 일반 도움자는 `snake_case`를 사용합니다.
- 표시 텍스트가 `=`로 시작하는 도움자는 실제 코드, 모델, 포트 이름을 보존하는 구현 도움자입니다.
- 일반 섹션은 색인 생성, 색인 검증, 추적성 계산의 대상이 아닙니다.
- 관계와 연결은 본문에 길게 설명하지 않고 `@.md`, `=.md`의 색인 섹션 목록으로 기록합니다.
- 색인 파일 안의 링크는 원문 섹션 또는 대상 색인 섹션으로 바로 이동할 수 있도록 반드시 fragment를 포함합니다.

간단한 요구사항 섹션 예시는 다음과 같습니다.

````markdown
## [SW_BRAKE_LAMP_REQUEST](@) 브레이크 램프 요청

```yaml
Type: Functional
Status: Draft
Verification: Test
```

- [brake_pedal_status](=)가 눌림 상태인 경우, 제동 제어기는 [brake_lamp_request](=)를 활성화해야 합니다.
- [brake_pedal_status](=)가 해제 상태인 경우, 제동 제어기는 [brake_lamp_request](=)를 비활성화해야 합니다.
````

- 식별자: SW_BRAKE_LAMP_REQUEST
- 도움자: brake_pedal_status, brake_lamp_request
- 속성자: Type,Status,Verification

## 문법

### 식별자 (Identifier)

`식별자(Identifier)`는 요구사항 섹션(RequirementSection) 하나를 고유하게 가리키는 이름입니다. Markdown 문법을 활용하여 특수 링크 대상 `@`을 링크합니다.
링크 대상 `@`은 현재 요구사항 경로의 `@.md` 식별자 색인을 의미합니다.

식별자는 다음과 같은 형식으로 구성됩니다:

- 기본 형식: `[identifier](@)`
- 상세 형식: `[identifier](pathto/@#fragment "description")`

이 형식에서 `[identifier](pathto/@#fragment "description")`는 Markdown 링크 문법을 활용하여 요구사항을 식별합니다.

각 요소의 의미는 다음과 같습니다:

- `identifier`: 해당 요구사항 경로 안에서 요구사항을 가리키는 유일한 문자열입니다.
- `pathto/`: 다른 요구사항 경로의 색인을 가리키는 상대 경로입니다. `pathto/@`는 `pathto/@.md`의 식별자 색인을 의미합니다. `pathto`는 식별자 이름 충돌을 방지하고, 식별자를 요구사항 계층별로 구조화할 때 사용합니다.
- `#fragment`: 색인 파일 안의 특정 섹션 위치를 지정합니다. 요구사항 본문(RequirementBody)에서는 생략할 수 있으나, `@.md` 색인 파일 안에서는 반드시 작성합니다. 색인 본문 목록의 fragment는 대상 색인 섹션 heading의 표시 텍스트를 반영한 VS Code 호환 anchor 문자열이어야 합니다.
- `"description"`: 식별자를 설명하는 문자열입니다.

`pathto/`, `#fragment`, `"description"` 요소는 선택적으로 생략할 수 있으며, 다음과 같은 다양한 형태로 사용될 수 있습니다:

- `[identifier](@)`
- `[identifier](pathto/@)`
- `[identifier](@#fragment)`
- `[identifier](@ "description")`

식별자 이름은 Markdown 표시 텍스트에 있는 `identifier`를 기준으로 합니다. 링크의 `pathto/`는 식별자의 범위를 정할 뿐, 식별자 이름의 일부가 아닙니다. 예를 들어 `[BRAKE_LAMP_REQUEST](sw/@)`와 `[BRAKE_LAMP_REQUEST](sys/@)`는 이름은 같지만 서로 다른 요구사항 경로의 식별자를 가리킵니다.

색인 파일 안에서는 `[identifier](@)` 또는 `[identifier](pathto/@)`처럼 파일만 가리키는 링크를 사용하지 않습니다. 같은 색인 파일의 다른 색인 섹션은 `[identifier](@#fragment)`로, 다른 경로의 색인 섹션은 `[identifier](pathto/@#fragment)`로 작성합니다. 이때 fragment는 **대상 색인 섹션 heading**의 표시 텍스트를 반영한 VS Code 호환 anchor 문자열이어야 합니다. 예를 들어 대상 색인 섹션이 `## [SYS_BLC_CONTROL](SysReq.md#sys_blc_control-브레이크-램프-제어-시스템)`이면 목록 링크는 `[SYS_BLC_CONTROL](../sys/@#sys_blc_control)`처럼 작성합니다.

표준 식별자 이름은 `SCREAMING_SNAKE_CASE`를 사용하며 `[A-Z][A-Z0-9_]*` 정규식을 따릅니다. 소문자, 공백, 하이픈, 마침표는 식별자 이름에 사용하지 않습니다. 외부 도구에서 가져온 식별자가 이 규칙을 따르지 않으면 원문 값은 속성자로 보존하고, ReqMd 식별자는 표준 형식으로 별도 부여합니다.

### 도움자 (Helper)

`도움자(Helper)`는 추상적인 표현과 구체적인 표현 간의 연결을 표현하는 이름입니다. Markdown 문법을 활용하여 특수 링크 대상 `=`을 링크합니다.
링크 대상 `=`은 현재 요구사항 경로의 `=.md` 도움자 색인을 의미합니다.

도움자는 다음과 같은 형식으로 구성됩니다:

- 기본 형식: `[helper](=)`
- 상세 형식: `[helper](pathto/=#fragment "description")`

이 형식에서 `[helper](pathto/=#fragment "description")`는 Markdown 링크 문법을 활용하여 연결하고자 하는 대상을 표현합니다.

각 요소의 의미는 다음과 같습니다:

- `helper`: 해당 요구사항 경로 안에서 특정 대상을 가리키는 고유한 문자열입니다. 일반 도움자는 `snake_case`를 사용하고, SW 구현에 사용한 실제 변수나 모델 요소를 직접 가리키는 구현 도움자는 표시 텍스트가 `=`로 시작합니다.
- `pathto/`: 다른 요구사항 경로의 색인을 가리키는 상대 경로입니다. `pathto/=`는 `pathto/=.md`의 도움자 색인을 의미합니다. `pathto`는 도움자 이름 충돌을 방지하고, 도움자를 요구사항 계층별로 구조화할 때 사용합니다.
- `#fragment`: 색인 파일 안의 특정 섹션 위치를 지정합니다. 요구사항 본문(RequirementBody)에서는 생략할 수 있으나, `=.md` 색인 파일 안에서는 반드시 작성합니다. 색인 본문 목록의 fragment는 대상 색인 섹션 heading의 표시 텍스트를 반영한 VS Code 호환 anchor 문자열이어야 합니다.
- `"description"`: 도움자를 설명하는 문자열입니다.

`pathto/`, `#fragment`, `"description"` 요소는 선택적으로 생략할 수 있으며 다양한 형태로 사용될 수 있습니다:

- `[helper](=)`
- `[helper](path/=)`
- `[helper](=#fragment)`
- `[helper](= "description")`

도움자 이름은 Markdown 표시 텍스트에 있는 `helper`를 기준으로 합니다. 링크의 `pathto/`는 도움자의 범위를 정할 뿐, 도움자 이름의 일부가 아닙니다.

색인 파일 안에서는 `[helper](=)` 또는 `[helper](path/=)`처럼 파일만 가리키는 링크를 사용하지 않습니다. 같은 색인 파일의 다른 색인 섹션은 `[helper](=#fragment)`로, 다른 경로의 색인 섹션은 `[helper](path/=#fragment)`로 작성합니다. 이때 fragment는 **대상 색인 섹션 heading**의 표시 텍스트를 반영한 VS Code 호환 anchor 문자열이어야 합니다. 예를 들어 대상 색인 섹션이 `## brake_lamp_request_signal`이면 목록 링크는 `[brake_lamp_request_signal](../swdd/=#brake_lamp_request_signal)`처럼 작성합니다. 구현 도움자도 같은 규칙을 따르며, 실제 구현 이름과 heading anchor를 함께 보존합니다.

표준 도움자 이름은 `snake_case`를 사용하며 `[a-z][a-z0-9_]*` 정규식을 따릅니다. 다만 실제 SW 구현 변수, 코드 심볼, 모델 포트, 데이터 사전 항목처럼 원래 이름을 보존해야 하는 대상은 표시 텍스트가 `=`로 시작하는 구현 도움자로 작성합니다. 구현 도움자는 첫 글자 `=` 뒤의 문자열에 대해 ReqMd naming convention을 강제하지 않습니다.

예:

- `[brake_lamp_request](=)`: 요구사항과 설계 사이에서 공유하는 개념적 도움자입니다.
- `[=BrakeLampReq](=)`: SW 구현에서 사용하는 실제 변수 또는 모델 신호를 특정하는 구현 도움자입니다.

구현 도움자는 개념적 도움자와 `=.md`에서 연결합니다.

### 속성자 (Attribute)

`속성자(Attribute)`는 사용자 변수를 명시하기 위해 Markdown 코드블록을 사용하여 YAML 형식으로 정의됩니다. 이 변수들은 해당 요구사항 섹션의 식별자 내에서 유효합니다. 속성자는 요구사항 속성(RequirementAttributes)으로 요구사항 섹션 안에 작성합니다. `@.md`, `=.md` 색인 파일에는 YAML 속성자를 작성하지 않습니다.

속성자는 다음과 같은 형식으로 작성됩니다:

``````markdown
```yaml
Attribute1: Value1
Attribute2: Value2
Attribute3: Value3
Attribute4: Value4
```
``````

요구사항 제목 바로 뒤에 빈 줄을 허용하며 YAML 속성 블록은 최대 하나만 둡니다. 본문이 시작된 뒤에는 속성 블록을 둘 수 없습니다. 최상위 값은 키와 값의 매핑이어야 합니다. 같은 매핑 안에서는 값이 같아도 키 중복을 금지합니다. 여러 값은 배열로 표현합니다.

예:

```yaml
Keyword:
  - startup
  - safety
```

### 식별자 색인 (`@.md` 파일)

`식별자 색인` 은 Markdown 파일로 작성되며, 각 식별자의 관계(relationship)와 그 요구사항에서 사용한 도움자를 보여줍니다. 이 색인을 보면 요구사항이 어떤 다른 요구사항과 연결되는지, 어떤 도움자를 사용하는지 알 수 있습니다. 속성의 원천 정보는 요구사항 속성(RequirementAttributes)에만 두고, 식별자 색인에는 YAML 속성자를 작성하지 않습니다.

식별자 색인은 다음과 같은 형식으로 작성됩니다:

````markdown
## [IDENTIFIER](SwReq.md#identifier-요구사항-제목)

- [RELATED_IDENTIFIER_1](@#related_identifier_1)
- [RELATED_IDENTIFIER_2](pathto/@#related_identifier_2)
- [used_helper](=#used_helper)
- [used_helper_in_other_path](pathto/=#used_helper_in_other_path)
````

식별자 색인 섹션 제목은 원래 요구사항 위치를 가리키는 링크로 작성합니다. 제목 링크는 **원문 요구사항 섹션(RequirementSection)**으로만 이동해야 합니다.

섹션 본문 목록에는 원문 링크를 반복하지 않습니다. 대신 현재 식별자와 관련된 다른 식별자, 그리고 현재 요구사항에서 사용한 도움자를 적습니다. 각 항목은 해당 식별자 또는 도움자의 **색인 섹션**을 가리켜야 합니다. 예를 들어 대상 식별자 색인 섹션 제목이 `## [SYS_BLC_CONTROL](SysReq.md#sys_blc_control-브레이크-램프-제어-시스템)`이면 목록 항목은 `[SYS_BLC_CONTROL](../sys/@#sys_blc_control)`처럼 작성합니다. 대상 도움자 색인 섹션 제목이 `## brake_lamp_request`이면 목록 항목은 `[brake_lamp_request](=#brake_lamp_request)`처럼 작성합니다.

즉, 식별자 색인에서 `## [SW_BLC_CONTROL](SwReq.md#...)` 같은 **제목 링크**는 원문 요구사항으로 이동합니다. 목록의 `- [SYS_BLC_CONTROL](../sys/@#sys_blc_control)` 같은 **관계 링크**는 다른 식별자의 색인 섹션으로 이동하고, `- [brake_lamp_request](=#brake_lamp_request)` 같은 **도움자 링크**는 사용한 도움자의 색인 섹션으로 이동합니다.

색인 파일 안에서 다른 색인 엔트리를 가리키는 링크는 반드시 fragment를 포함합니다. fragment는 대상 색인 섹션 heading의 표시 텍스트를 반영해야 하며, 관계의 종류는 링크 대상의 경로, 문서 위치, 주변 설명, 프로젝트 맥락으로 해석합니다. 색인 파일은 기본적으로 관계 타입을 강제하지 않습니다.

예:

```markdown
## [SW_BLC_CONTROL](SwReq.md#sw_blc_control-브레이크-램프-제어-소프트웨어)

- [SYS_BLC_CONTROL](../sys/@#sys_blc_control)
- [SWQT_BLC_PEDAL_ON_001](../swqt/@#swqt_blc_pedal_on_001)
- [brake_pedal_status](=#brake_pedal_status)
- [brake_lamp_request](=#brake_lamp_request)
```

식별자 간의 관계 맥락은 경로를 활용하여 구분합니다. 예를 들어 `sysrq`, `swrq`, `swit`, `swqt`, `sysqt` 같은 요구사항 경로를 사용하면 현재 식별자가 시스템 요구사항, 소프트웨어 요구사항, 통합 테스트, 소프트웨어 테스트 중 어떤 항목과 연결되는지 추론할 수 있습니다.

어떤 도움자를 사용했는지는 요구사항 본문(RequirementBody)에서 확인합니다. 요구사항 섹션에서 도움자가 사용되면, 그 식별자 색인 섹션에 도움자 색인 링크를 함께 넣습니다. 일반 섹션(GeneralSection)에만 등장한 도움자는 식별자 색인에 포함하지 않습니다.

식별자 간 관계는 한 방향으로 기록하는 것을 기본으로 합니다. 의존 관계가 명확하면 의존하는 쪽에서 의존 대상으로 링크하는 것을 권장합니다. 예를 들어 테스트는 검증할 요구사항을 가리킵니다. 링크 방향만으로 관계의 종류를 단정하지 않습니다.

식별자 색인에서는 원문 위치와 본문에 나타난 도움자 사용 정보를 자동으로 갱신할 수 있습니다. 색인에만 기록한 식별자 간 관계는 직접 관리합니다. 상태, 우선순위, 검증 방법 같은 속성은 색인이 아니라 원문 요구사항 속성(RequirementAttributes)에 작성합니다.

### 도움자 색인 (`=.md` 파일)

`도움자 색인` 은 Markdown 파일로 작성되며, 각 도움자의 연결(mapping)과 그 도움자를 사용한 식별자를 보여줍니다. 이 색인을 보면 도움자가 어떤 다른 도움자와 연결되는지, 어떤 요구사항에서 사용되는지 알 수 있습니다. 도움자에 대한 속성이나 정의가 필요하면 원문 요구사항 섹션(RequirementSection), 설계 문서, 테스트 문서 같은 본문에 작성하고, 도움자 색인에는 YAML 속성자를 작성하지 않습니다.

도움자 색인은 다음과 같은 형식으로 작성됩니다:

````markdown
## helper

- [connected_helper_1](=#connected_helper_1)
- [connected_helper_2](pathto/=#connected_helper_2)
- [USING_IDENTIFIER](@#using_identifier)
- [USING_IDENTIFIER_IN_OTHER_PATH](pathto/@#using_identifier_in_other_path)
````

도움자 색인 섹션 제목은 링크 없이 도움자 이름만 작성합니다. 도움자는 여러 요구사항이나 여러 원문 위치에서 사용될 수 있으므로, 섹션 제목에서 하나의 원문 위치를 고르면 안 됩니다.

섹션 본문 목록에는 원문 링크를 반복하지 않습니다. 대신 현재 도움자와 연결되는 다른 도움자, 그리고 현재 도움자를 사용한 식별자를 적습니다. 각 항목은 해당 도움자 또는 식별자의 **색인 섹션**을 가리켜야 합니다. 예를 들어 대상 도움자 색인 섹션 제목이 `## brake_lamp_request_signal`이면 목록 항목은 `[brake_lamp_request_signal](../swdd/=#brake_lamp_request_signal)`처럼 작성합니다. 현재 도움자가 `SW_BLC_CONTROL` 요구사항에서 사용되면 목록 항목은 `[SW_BLC_CONTROL](../sw/@#sw_blc_control)`처럼 작성합니다.

즉, 도움자 색인에서 `## brake_lamp_request` 같은 **섹션 제목**은 링크가 아닙니다. 목록의 `- [brake_lamp_request_signal](../swdd/=#...)` 같은 **연결 링크**는 다른 도움자의 색인 섹션으로 이동하고, `- [SW_BLC_CONTROL](../sw/@#sw_blc_control)` 같은 **식별자 링크**는 이 도움자를 사용한 식별자의 색인 섹션으로 이동합니다.

색인 파일 안에서 다른 색인 엔트리를 가리키는 링크는 반드시 fragment를 포함합니다. fragment는 대상 색인 섹션 heading의 표시 텍스트를 반영해야 하며, 연결의 종류는 링크 대상의 경로, 문서 위치, 주변 설명, 프로젝트 맥락으로 해석합니다. 색인 파일은 기본적으로 연결 타입을 강제하지 않습니다.

예:

```markdown
## brake_lamp_request

- [brake_lamp_request_signal](../swdd/=#brake_lamp_request_signal)
- [observed_brake_lamp_request](../swqt/=#observed_brake_lamp_request)
- [SW_BLC_CONTROL](../sw/@#sw_blc_control)
```

도움자 간의 연결 맥락은 경로를 활용하여 구분합니다. 예를 들어 `swdd`, `code`, `test`, `swqt` 같은 경로를 사용하면 현재 도움자가 소프트웨어 상세 설계 항목, 코드 항목, 테스트 관찰값 중 어떤 항목과 연결되는지 추론할 수 있습니다.

어떤 식별자가 도움자를 사용했는지는 요구사항 본문(RequirementBody)에서 확인합니다. 요구사항 섹션에서 도움자가 사용되면, 그 도움자 색인 섹션에 요구사항 식별자 링크를 함께 넣습니다. 일반 섹션(GeneralSection)에만 등장한 도움자는 도움자 색인의 식별자 링크를 만들지 않습니다.

도움자 간 연결도 단방향 기록을 기본으로 합니다. 의존 관계가 명확하면 의존하는 도움자에서 의존 대상으로 링크하는 것을 권장합니다.

도움자 색인에서는 도움자를 사용한 요구사항 목록을 본문에서 추출할 수 있습니다. 색인에만 기록한 도움자 간 연결은 직접 관리합니다. 도움자의 종류, 단위, 값 범위 같은 메타정보는 색인이 아니라 해당 도움자가 설명되는 본문에 작성합니다.

### 색인의 혼합 관리 원칙

| 관계 | 기록 방식 | 역방향 추적 |
|---|---|---|
| 식별자 간 관계 | 직접 관리, 단방향 기본 | 대상 식별자를 참조하는 색인 링크 조회 |
| 도움자 간 연결 | 직접 관리, 단방향 기본 | 대상 도움자를 참조하는 색인 링크 조회 |
| 요구사항의 도움자 사용 | 본문에서 자동 생성, 양방향 필수 | `@.md`와 `=.md`에 서로를 가리키는 링크 기록 |

도구는 전체 색인을 분석해 모든 관계를 양방향으로 추적할 수 있어야 합니다. 직접 관리하는 관계는 양방향 기록도 허용합니다. 기존 양방향 링크는 보존하며, 프로젝트에서 양방향 기록을 요구할 때는 양쪽의 일치 여부를 검증합니다.

두 색인에는 본문에서 계산할 수 있는 파생 정보와 색인 자체가 원본인 관계 정보가 함께 있습니다. 예를 들어 요구사항에서 도움자를 사용했다는 사실은 본문에서 확인할 수 있지만, 그 도움자가 어떤 구현 변수에 대응하는지는 색인에만 기록될 수 있습니다.

자동 갱신 시 기존 색인을 읽고 직접 관리하는 관계를 보존합니다. 본문에 같은 링크가 없다는 이유만으로 직접 관리하는 관계를 삭제하거나 색인 전체를 본문에서 다시 생성하지 않습니다. 기존 색인을 잃어버렸다면 변경 이력이나 백업에서 관계를 복구한 뒤 본문과 대조합니다.

### 링크 수집과 사용 관계 갱신

- 요구사항 정의는 문서와 같은 경로의 `(@)`만 사용합니다. 다른 경로의 `(path/@)`는 참조할 때만 씁니다.
- 본문의 표에 있는 링크는 일반 문장과 동일하게 처리합니다. 인라인 코드와 코드 블록에 포함된 링크는 제외합니다.
- 기존 요구사항 본문에서 특정 도움자의 마지막 사용이 사라지면 두 색인에서 해당 사용 링크만 자동 제거합니다. 도움자 섹션 및 직접 관리하는 관계는 유지합니다. 요구사항 자체가 삭제된 경우에는 끊어진 링크를 보고하고 작성자의 확인을 기다립니다.
- 같은 경로와 이름의 식별자 또는 도움자가 색인에서 자기 자신을 가리키면 오류입니다. 어떤 요구사항에서도 사용하지 않는 도움자는 경고만 표시합니다.

## 구조

### 문서 구조

ReqMd 문서의 문서 구조를 McKeeman Form으로 표현하면 다음과 같습니다. 이 구조는 요구사항 섹션(RequirementSection)과 일반 섹션(GeneralSection)을 구분하여 요구사항 문서의 일관성을 유지하고, 다양한 요구사항과 설명 정보를 명확하게 표현하도록 돕기 위해 설계되었습니다.

```plaintext
ReqMd
  Sections
  DocumentHeader newline Sections

DocumentHeader
  "# " RequirementDocumentName newline MarkdownDescription

RequirementDocumentName
  "<Requirement Document Name>"

MarkdownDescription
  "<Requirement description as markdown>"

Sections
  Section
  Section newline Sections

Section
  RequirementSection
  GeneralSection

RequirementSection
  RequirementHeader newline RequirementBody
  RequirementHeader newline RequirementAttributes newline RequirementBody

RequirementHeader
  RequirementDepth Identifier
  RequirementDepth Identifier " " SubTitle

RequirementDepth
   "<Depth of requirement as number of '#'> "
   
Identifier
  "<Unique identifier for the requirement in ReqMd syntax>"

SubTitle
  "<Subtitle>"

RequirementAttributes
  "```yaml" newline AttributeList "```" newline

AttributeList
  Attribute
  Attribute newline AttributeList

Attribute
  "<Attribute definition as yaml syntax in ReqMd syntax>"

RequirementBody
  "<Markdown text describing one verifiable objective>"

RecommendedEARSExample
  UbiquitousRequirement
  EventDrivenRequirement
  StateDrivenRequirement
  OptionalFeatureRequirement
  UnwantedBehaviorRequirement

UbiquitousRequirement
  "<Subject> shall <Response>"

EventDrivenRequirement
  "When <Trigger>, <Subject> shall <Response>"

StateDrivenRequirement
  "While <State>, <Subject> shall <Response>"

OptionalFeatureRequirement
  "Where <Feature>, <Subject> shall <Response>"

UnwantedBehaviorRequirement
  "If <Condition>, then <Subject> shall <Response>"

Helper
  "<Relation of symbols in ReqMd syntax>"

GeneralSection
  GeneralHeader newline GeneralBody

GeneralHeader
  RequirementDepth GeneralTitle

GeneralTitle
  "<Markdown heading text that does not start with an Identifier>"

GeneralBody
  MarkdownDescription
```

위 구조에서 요구사항 섹션(RequirementSection)은 요구사항 제목(RequirementHeader), 선택적인 요구사항 속성(RequirementAttributes), 요구사항 본문(RequirementBody)으로 구성됩니다. 제목과 속성 사이에는 빈 줄을 둘 수 있습니다. 자식 요구사항은 독립된 섹션입니다. 일반 섹션(GeneralSection)은 일반 섹션 제목(GeneralHeader)과 일반 섹션 본문(GeneralBody)으로 구성됩니다.

요구사항 제목(RequirementHeader)은 Markdown 제목 깊이(RequirementDepth), 식별자(Identifier), 선택적 부제목(SubTitle)으로 구성됩니다. 요구사항 본문(RequirementBody)은 요구사항의 의도, 조건, 기대 결과를 담는 Markdown 설명이며, 도움자(Helper)를 포함할 수 있습니다. 요구사항 속성(RequirementAttributes)은 YAML 코드블록으로 작성하는 속성자(Attribute) 목록입니다.

EARS(Easy Approach to Requirements Syntax)는 조건과 기대 응답을 명확하게 작성하기 위한 권장 방식입니다. 품질 검토에서 다음 유형을 참고하며, 표현 형식만으로 문법 오류를 보고하지 않습니다.

- 보편 요구사항: 항상 적용되는 동작이나 제약을 작성합니다.
- 이벤트 기반 요구사항: 특정 사건이 발생할 때의 응답을 작성합니다.
- 상태 기반 요구사항: 특정 상태가 유지되는 동안의 동작을 작성합니다.
- 선택 기능 요구사항: 특정 기능이나 옵션이 존재하는 경우의 동작을 작성합니다.
- 예외 또는 원하지 않는 동작 요구사항: 오류, 예외, 비정상 조건에서의 응답을 작성합니다.

`RequirementDepth`는 Markdown 제목 깊이입니다. 부모 요구사항이 `##`이면 자식 요구사항(ChildRequirements)은 `###`처럼 더 깊은 제목으로 작성합니다. 코드 블록 밖에서 다음 제목이 시작되면 깊이에 관계없이 앞 섹션의 본문 수집을 종료합니다. 제목 계층은 문서 개요에만 사용하며 속성을 상속하거나 추적 관계를 만들지 않습니다. 일반 섹션은 식별자로 시작하지 않으며 색인 생성, 색인 검증, 추적성 계산의 대상이 아닙니다.

### 파일 구조

문서는 다음과 같은 파일 구조로 구성됩니다:

```plaintext
RequirementRoot/
  RequirementPath1/  # 요구사항 경로1
    Document1.md         # 요구사항 문서1
    Document2.md         # 요구사항 문서2
    Document3.md         # 요구사항 문서3
    DocumentN.md         # 요구사항 문서N
    @.md                 # 식별자 색인 파일
    =.md                 # 도움자 색인 파일

  RequirementPath2/  # 요구사항 경로2
    Document1.md
    Document2.md
    Document3.md
    DocumentN.md
    @.md
    =.md
```

- `RequirementRoot`: 모든 요구사항 문서의 최상위 디렉토리입니다. 이 디렉토리 아래에 여러 경로로 요구사항 문서를 구성합니다.
- `RequirementPath1`: 특정 주제나 기능에 대한 요구사항을 그룹화한 경로입니다.
- `Document1.md, Document2.md, Document3.md, DocumentN.md`: 각각의 요구사항 문서로, 특정 기능이나 사항에 대한 설명, 요구사항, 테스트 케이스 등을 포함합니다.
- `@.md`: 식별자 색인 파일입니다. 요구사항 식별자의 관계 링크와 그 식별자가 사용한 도움자 링크를 포함합니다.
- `=.md`: 도움자 색인 파일입니다. 도움자의 연결 링크와 그 도움자를 사용한 식별자 링크를 포함합니다.

## Agentic Coding 활용을 위한 작성 원칙

ReqMd 문서는 사람이 읽는 요구사항 문서이면서 agentic coding 도구가 검색, 수정, 검증, 추적할 수 있는 구조화된 입력입니다. 따라서 자연어 설명과 함께 식별자, 도움자, 속성자, 색인을 일관되게 유지해야 합니다.

### 에이전트가 수행할 수 있어야 하는 작업

ReqMd 기반 skill은 다음 작업을 안정적으로 수행할 수 있어야 합니다.

- 요구사항 섹션에서 식별자, 도움자, 속성자를 추출합니다.
- 요구사항 본문과 `@.md`, `=.md` 색인의 불일치를 찾고 갱신합니다.
- 상위 요구사항, 하위 요구사항, 설계, 테스트 사이의 추적 관계를 분석합니다.
- 개념 도움자와 구현 도움자(`=ActualVariable`)의 연결로 코드 또는 모델 심볼을 추적합니다.
- 속성자 값을 기준으로 요구사항을 분류, 필터링, 요약합니다.

### 경로와 추적 관계

본문에서 fragment를 생략할 수 있습니다. 명시한 경우에는 표시 이름으로 만든 대상 색인 앵커와 일치해야 합니다. 예를 들어 `[speed](=#speed)`는 유효하고 `[speed](=#rpm)`는 오류입니다.

식별자와 도움자는 각각 대상 색인의 정규화된 경로와 이름을 함께 비교합니다. 상대 경로는 링크가 있는 문서를 기준으로 해석합니다. 같은 경로에서 같은 식별자를 두 번 정의할 수 없습니다. 같은 도움자를 여러 번 사용하면 한 색인 섹션을 공유합니다.

예를 들어 `sw/SwReq.md`의 `[signal](=)`과 `[signal](../sys/=)`은 서로 다른 도움자입니다. 사용 관계는 `sw/@.md`에서 두 색인으로 연결하고, `sw/=.md`와 `sys/=.md`에서도 각각 사용한 요구사항으로 연결합니다.

- 제목 깊이는 문서 목차의 구조만 나타냅니다. 하위 요구사항은 상위 속성을 상속하지 않습니다. 추적 관계는 색인에 명시합니다.
- 본문의 식별자 링크는 참조 대상이 존재하는지 확인합니다. 언급만으로 추적 관계를 생성하지 않습니다.
- 요구사항 안에 일반 하위 섹션을 둘 수 있습니다. 일반 제목부터 다음 제목 전까지는 해당 요구사항의 본문에 포함하지 않으며 색인과 추적에서 제외합니다.
- 추적 또는 변경 영향 분석이 필요한 대상을 도움자로 선택합니다. 같은 색인에서 서로 다른 이름이 같은 앵커로 변환되면 오류입니다. 예를 들어 `=Lamp`와 `=lamp`가 충돌하면 작성자가 경로를 분리하는 등 직접 해결합니다.
- 식별자가 삭제되어 참조나 색인 링크가 끊어지면 오류로 보고합니다. 관계를 제거하거나 다른 대상으로 연결하기 전에 작성자에게 확인합니다.

### 프로젝트 범위와 영향 분석

검증은 프로젝트 루트에서 색인을 읽고, 선택한 하위 디렉토리의 문서와 사용 관계를 검사합니다. 루트 밖의 경로는 검증 대상으로 지정할 수 없습니다. 전체 검증이 기본입니다.

이름만으로 조회한 대상이 여러 개이면 대상 색인 경로와 앵커를 보여 주고 사용자가 선택한 뒤 분석합니다. 색인에 명시된 링크는 역방향에서도 확인된 근거입니다. 도구는 색인의 양방향 연결을 따라 도달 가능한 모든 대상을 탐색합니다. 출발점별로 최단 거리 1은 직접 연결, 2 이상은 간접 연결로 표시합니다. 순환을 허용하고 한 대상은 한 번만 방문합니다. `confirmed`는 경로가 확인되었다는 뜻입니다. 실제 변경 필요성은 별도로 검토합니다.

### 기준 커밋과 관계 비교

선택 사항인 `--baseline REV`는 같은 프로젝트 경로의 Git 커밋과 현재 작업 파일을 비교합니다. 식별자 간 관계와 도움자 간 연결은 양 끝의 색인 경로와 이름으로 비교합니다. 한쪽 링크가 남아 있거나 방향만 바뀐 경우는 보존된 관계입니다. 본문에서 계산하는 도움자 사용 관계는 일반 검증에서 처리합니다.

한쪽 끝이라도 검사 범위에 있는 기존 관계가 사라지면 `REVIEW`로 보고하고 종료 코드 1을 반환합니다. 의도적인 삭제나 경로 이동도 포함되므로 변경 의도를 확인합니다. 자동 복원은 하지 않습니다. 기준 커밋을 읽을 수 없거나 해당 경로에 기준 색인이 없으면 비교 실패로 종료합니다.

### 요구사항 이동과 이력

명시적 이동은 식별자 이름과 요구사항의 동일성을 유지합니다. 도구는 선택한 제목부터 다음 제목 전까지 옮기고 하위 섹션은 원래 위치에 둡니다. 색인 항목과 양쪽 방향의 ReqMd 링크를 갱신하고, 이동한 본문이 가리키던 도움자와 식별자도 기존 대상을 유지하도록 상대 경로를 조정합니다. 목적지 식별자가 충돌하면 중단합니다. 삭제 후 같은 이름으로 작성한 경우 자동으로 이동을 추정하지 않습니다.

문서에는 현재 상태를 기록하고 변경 이력은 기본적으로 Git에서 관리합니다. 이동한 경우 이전 경로와 새 경로를 커밋 메시지에 남기면 이력 확인에 도움이 됩니다.

### 작성 단위

요구사항 하나는 하나의 요구사항 섹션(RequirementSection)으로 작성합니다.

- 요구사항 제목(RequirementHeader)은 항상 `[IDENTIFIER](@)` 형식으로 시작합니다.
- 같은 경로 안에서 식별자 이름은 중복하지 않습니다.
- 제목의 식별자 뒤에는 사람이 읽기 쉬운 짧은 제목을 붙일 수 있습니다.
- 요구사항 본문(RequirementBody)은 요구사항의 의도, 조건, 기대 결과를 명확히 적습니다.
- 요구사항 본문(RequirementBody)은 가능한 한 `항상`, `...할 때`, `...인 경우`, `...동안`, `...가 제공되는 경우`처럼 적용 조건과 기대 응답이 드러나는 문장으로 작성합니다.
- 여러 요구사항을 한 문장에 섞지 않습니다. 독립적으로 검증해야 하는 내용은 별도 식별자로 분리합니다.
- 일반 섹션(GeneralSection)은 식별자로 시작하지 않으며 설명, 주석, 배경 정보처럼 색인 대상이 아닌 내용을 작성할 때 사용합니다.

### 식별자 작성 규칙

식별자는 요구사항 추적의 기준이므로 사람이 보기 쉽고 변경에 강해야 합니다.

- `SCREAMING_SNAKE_CASE`를 사용합니다.
- 대문자 영문, 숫자, 밑줄(`_`)을 기본 문자로 사용합니다.
- 의미 있는 접두사를 사용합니다. 예: `SYS_`, `SWRQ_`, `SWQT_`, `TC_`.
- 문서 제목이나 자연어 문장이 바뀌어도 식별자는 가능한 유지합니다.
- 삭제된 식별자는 재사용하지 않는 것을 권장합니다. 재사용 이력은 검증 오류나 차단 사유가 아닙니다.
- 이름 충돌 가능성이 있으면 경로를 활용합니다. 예: `[BRAKE_LAMP_REQUEST](sw/@)`, `[BRAKE_LAMP_REQUEST](sys/@)`.

### 도움자 작성 규칙

도움자(Helper)는 요구사항 본문(RequirementBody) 안의 대상, 개념, 신호, 함수, 상태, 테스트 관찰값을 연결하기 위한 이름입니다.

- `snake_case`를 사용합니다.
- SW 구현에 사용한 실제 변수, 포트, 모델 요소를 특정해야 하면 표시 텍스트가 `=`로 시작하는 구현 도움자를 사용합니다.
- 도움자는 요구사항의 구현 또는 검증에서 다시 찾아야 하는 대상을 표시합니다.
- 같은 개념에는 같은 도움자 이름을 반복해서 사용합니다.
- 추상 표현, 요구사항 표현, 구현 변수 사이의 연결은 본문에 길게 설명하지 않고 `=.md`에 기록합니다.

예:

```markdown
- [brake_pedal_status](=)가 눌림 상태이면 [brake_lamp_request](=)는 활성화되어야 합니다.
```

```markdown
## =BrakeLampReq

- [brake_lamp_request](../sw/=#brake_lamp_request)
```

### 속성자 작성 규칙

속성자는 에이전트가 요구사항을 분류하고 필터링하는 기준입니다. YAML 코드블록으로 작성하며, 필드 이름은 프로젝트 안에서 일관되게 유지합니다.

권장 기본 속성은 다음과 같습니다:

```yaml
Type: Functional
Status: Draft
Priority: Must
Source: Stakeholder
Verification: Test
Variant: Common
Owner: TeamName
```

필드 의미:

- `Type`: 요구사항 종류입니다. 예: `Container`, `Functional`, `Informational`, `Constraint`, `TestCase`.
- `Status`: 작성 상태입니다. 예: `Draft`, `Review`, `Approved`, `Deprecated`.
- `Priority`: 구현 또는 검증 우선순위입니다. 예: `Must`, `Should`, `May`.
- `Source`: 요구사항 출처입니다. 예: 상위 문서, 고객 요구, 표준, 이슈 번호.
- `Verification`: 검증 방법입니다. 예: `Review`, `Analysis`, `Test`, `Inspection`.
- `Variant`: 적용 대상 variant입니다.
- `Owner`: 담당 조직 또는 담당자입니다.

프로젝트별 속성자를 추가할 수 있지만, 동일한 의미의 필드를 여러 이름으로 만들지 않습니다. 예를 들어 `Owner`, `Assignee`, `Responsible`을 혼용하지 않습니다.

### 색인 작성 규칙

색인은 본문 밖에서 관계와 연결을 관리하기 위한 파일입니다. 에이전트가 색인을 자동 갱신할 수 있도록 색인 구조는 단순하고 반복 가능해야 합니다.

`@.md`의 각 섹션은 하나의 요구사항 섹션(RequirementSection) 식별자를 기준으로 작성합니다. 일반 섹션(GeneralSection)은 포함하지 않습니다. 섹션 본문 목록에는 현재 식별자와 관련된 다른 식별자와 현재 요구사항에서 사용한 도움자를 함께 작성합니다.

````markdown
## [SW_BLC_CONTROL](SwReq.md#sw_blc_control-브레이크-램프-제어-소프트웨어)

- [SYS_BLC_CONTROL](../sys/@#sys_blc_control)
- [SWQT_BLC_PEDAL_ON_001](../swqt/@#swqt_blc_pedal_on_001)
- [brake_pedal_status](=#brake_pedal_status)
- [brake_lamp_request](=#brake_lamp_request)
````

`=.md`의 각 섹션은 하나의 도움자 이름을 기준으로 작성합니다. 도움자는 여러 요구사항에서 사용될 수 있으므로 섹션 제목에는 링크를 걸지 않습니다. 일반 섹션(GeneralSection)에만 등장하는 도움자는 포함하지 않습니다. 섹션 본문 목록에는 현재 도움자와 연결되는 다른 도움자와 현재 도움자를 사용한 식별자를 함께 작성합니다.

````markdown
## brake_lamp_request

- [brake_lamp_request_signal](../swdd/=#brake_lamp_request_signal)
- [observed_brake_lamp_request](../swqt/=#observed_brake_lamp_request)
- [SW_BLC_CONTROL](../sw/@#sw_blc_control)
````

`@.md` 색인 섹션의 제목 링크는 원문 요구사항 섹션을 가리킵니다. `=.md` 색인 섹션의 제목은 링크 없이 도움자 이름만 적습니다. 색인 섹션 본문의 목록 링크는 관계 항목, 연결 항목, 사용 항목의 색인 섹션을 가리킵니다. 본문 목록 링크는 fragment를 포함해야 합니다. 관계의 종류는 링크 대상(`@` 또는 `=`), 경로, 주변 맥락으로 해석합니다.

## 검증 규칙

ReqMd 문서를 수정한 뒤에는 문법 검증, 추적성 검증, 품질 검증을 분리해서 확인합니다. 문법 검증과 추적성 검증은 가능한 스크립트로 자동화하고, 품질 검증은 사람이 리뷰하거나 에이전트가 보조 검토합니다.

### 문법 검증

- 모든 요구사항 제목(RequirementHeader)이 `[IDENTIFIER](@)`로 시작하는지 확인합니다. 일반 섹션(GeneralSection)은 이 검사 대상에서 제외합니다.
- 모든 식별자 이름이 `SCREAMING_SNAKE_CASE`와 `[A-Z][A-Z0-9_]*` 정규식을 따르는지 확인합니다.
- 모든 도움자 링크가 `[helper](=)` 또는 `[helper](path/=)` 형식인지 확인합니다.
- 일반 도움자 이름이 `snake_case`와 `[a-z][a-z0-9_]*` 정규식을 따르는지 확인합니다.
- 표시 텍스트가 `=`로 시작하는 구현 도움자는 첫 글자 `=` 뒤의 실제 구현 이름을 보존하며 일반 도움자 naming convention 검사에서 제외합니다.
- YAML 코드블록이 올바른 YAML인지 확인합니다.
- 같은 경로 안에서 요구사항 섹션(RequirementSection)의 식별자가 중복되지 않는지 확인합니다.
- 같은 색인 파일 안에서 같은 식별자 또는 도움자 색인 섹션이 중복되지 않는지 확인합니다.
- `@.md`, `=.md` 색인 파일에 YAML 코드블록이 없는지 확인합니다.
- `@.md`, `=.md` 색인 파일 안의 식별자/도움자 링크가 단순 `@`, `=`, `path/@`, `path/=`가 아니라 fragment를 포함한 `@#...`, `=#...`, `path/@#...`, `path/=#...` 형식인지 확인합니다. `@.md`의 도움자 링크와 `=.md`의 식별자 링크에도 같은 규칙을 적용합니다.

### 추적성 검증

- 본문에서 참조한 경로에 해당 식별자를 정의한 요구사항이 있는지 확인합니다.
- 요구사항 본문(RequirementBody)에 등장한 도움자가 `=.md`에 필요한 연결로 반영되었는지 확인합니다.
- 요구사항 본문(RequirementBody)에 등장한 도움자가 해당 요구사항 식별자의 `@.md` 색인 섹션에 반영되었는지 확인합니다.
- 요구사항 본문(RequirementBody)에 등장한 도움자의 `=.md` 색인 섹션에 해당 요구사항 식별자가 반영되었는지 확인합니다.
- `@.md`의 제목 링크가 실제 원문 요구사항 위치와 원문 heading anchor를 정확히 가리키는지 확인합니다.
- `=.md`의 도움자 색인 섹션 제목에 링크가 없는지 확인합니다.
- 색인 섹션 본문 목록의 링크가 실제 대상 색인 섹션과 그 색인 heading anchor를 정확히 가리키는지 확인합니다.
- 식별자 간 관계와 도움자 간 연결이 한 방향으로만 기록되어도 양쪽에서 추적 가능한지 확인합니다.
- 요구사항과 테스트 케이스 사이의 관계가 끊기지 않았는지 확인합니다.
- 양방향 관계를 문서에 모두 기록하는 프로젝트에서는 양쪽 색인 내용이 서로 일치하는지 확인합니다.

### 품질 검증

- 하나의 요구사항이 하나의 검증 가능한 목적을 표현하는지 확인합니다.
- 필요한 적용 조건과 기대 응답이 분명한지 검토합니다. EARS 형식은 선택 사항입니다.
- 모호한 표현을 줄입니다. 예: "적절히", "가능하면", "빠르게", "충분히".
- 수치 조건, 상태 조건, 예외 조건이 필요한 경우 본문에 명시합니다.
- 구현 상세가 요구사항을 불필요하게 제한하지 않는지 확인합니다.
- 속성자 필드 이름과 값이 프로젝트 규칙과 일치하는지 확인합니다.

## Agentic Coding Skill 구성 참고

이 문서를 기반으로 skill을 만들 때는 `SKILL.md`를 짧게 유지하고, 상세 문법과 예시는 reference 문서로 분리합니다. Skill의 목적은 문법을 다시 설명하는 것이 아니라, 에이전트가 요구사항 본문과 색인을 일관되게 읽고 수정하고 검증하도록 작업 절차를 제공하는 것입니다.

권장 파일 구조는 다음과 같습니다.

```plaintext
reqmd/
  SKILL.md
  references/
    syntax.md
    workflows.md
    decision-rules.md
    validation.md
    examples.md
    mcp.md
    maintenance.md
  scripts/
    validate_reqmd.py
    update_index.py
```

각 파일의 역할은 다음과 같습니다.

- `SKILL.md`: 언제 이 skill을 사용할지, 어떤 순서로 작업할지, 어떤 reference를 읽을지 안내합니다.
- `references/mcp.md`는 작업 요약과 초안 검사, 도구 호출 방법을 안내합니다.
- `references/maintenance.md`는 색인 유지와 스크립트 실행 방법을 안내합니다.
- `references/syntax.md`: 식별자, 도움자, 속성자, 색인 문법을 정의합니다.
- `references/workflows.md`: 요구사항 추가, 수정, 삭제, 색인 갱신, 영향 분석 작업 절차를 둡니다.
- `references/decision-rules.md`: 애매한 상황에서 에이전트가 적용할 판단 기준을 둡니다.
- `references/validation.md`: 문법, 추적성, 품질 검증 체크리스트와 자동 검증 대상을 둡니다.
- `references/examples.md`: 좋은 예와 나쁜 예, 요청별 변경 전후 예시를 둡니다.
- `scripts/validate_reqmd.py`: 반복 가능한 검증을 자동화합니다.
- `scripts/update_index.py`: 요구사항 제목에서 식별자를, 본문에서 도움자를 추출해 색인을 생성하거나 보강합니다.

- `scripts/analyze_impact.py`는 색인의 직접·간접 연결을 분석합니다.
- `scripts/move_requirement.py`는 명시적인 이동을 미리 검증하고 요청 시 적용합니다.

### 작업 절차

ReqMd skill은 모든 작업에서 다음 공통 절차를 따르도록 설계합니다.

1. 사용자의 요청이 작성, 수정, 검증, 추적성 분석 중 어디에 해당하는지 판단합니다.
2. `task_context`에서 대상 섹션과 검증 요약을 받고 필요한 경우에만 원문이나 관련 색인을 추가로 조회합니다.
3. 요구사항 섹션(RequirementSection)에서 식별자, 도움자, 속성자 목록을 추출합니다.
4. 단일 요구사항을 추가·수정할 때 임시 사본에서 초안을 검증한 뒤 요청 범위에 맞게 원문을 변경합니다.
5. 필요한 경우 `@.md`와 `=.md`를 함께 갱신합니다.
6. 저장 후 구조와 추적 관계를 다시 검사합니다. 의미적 품질 검토를 수행하지 않았다면 미검토로 표시합니다.
7. 변경된 요구사항, 갱신된 색인, 남은 검토 항목을 사용자에게 보고합니다.

작업별 세부 절차는 `references/workflows.md`에 분리합니다. 예를 들어 새 요구사항 추가, 기존 요구사항 수정, 색인 갱신, 영향 범위 분석은 서로 다른 절차로 작성합니다.

### 판단 기준

에이전트가 애매한 상황을 만났을 때는 다음 기준을 적용합니다:

- 본문에서 파생된 정보가 색인과 충돌하면 본문을 원천 정보로 보고 색인을 갱신 대상으로 봅니다.
- 속성자는 요구사항 속성(RequirementAttributes)의 YAML만 원천으로 인정하고, 색인에는 생성하지 않습니다.
- 관계 방향이 명확하지 않으면 현재 수정 중인 요구사항을 출발점으로 한 링크만 작성합니다.
- 반대 방향 관계는 문서에 강제로 추가하지 않고, 도구가 계산할 수 있는 정보로 둡니다.
- 동일한 개념의 도움자가 이미 있으면 새 이름을 만들기보다 기존 도움자를 재사용합니다.
- 실제 코드, 모델, 포트 이름을 보존해야 하면 `=ActualName` 구현 도움자를 사용합니다.
- 구현 도움자를 일반 `snake_case` 이름으로 바꾸지 않습니다.
- 삭제가 확실하지 않은 링크나 섹션은 임의로 제거하지 않고 검토 항목으로 보고합니다.

### 검증과 예제

Skill에는 최소한 다음 검증을 자동화하는 것이 좋습니다.

- 요구사항 제목(RequirementHeader)이 `[IDENTIFIER](@)`로 시작하는지 확인합니다.
- 식별자가 `SCREAMING_SNAKE_CASE` 규칙을 따르는지 확인합니다.
- 일반 도움자가 `snake_case` 규칙을 따르는지 확인합니다.
- 구현 도움자(`=ActualName`)가 일반 도움자 naming convention 검사에서 제외되는지 확인합니다.
- `@.md`, `=.md` 색인 파일에 YAML 코드블록이 없는지 확인합니다.
- 색인 내부 링크가 fragment 없는 `@`, `=`, `path/@`, `path/=`를 사용하지 않는지 확인합니다.
- 색인 내부 링크의 fragment가 실제 대상 색인 섹션에 존재하는지 확인합니다.
- 본문의 식별자 참조가 유효하고 도움자 사용 관계가 두 색인에 반영되었는지 확인합니다.
- `@.md`의 제목 링크가 실제 원문 요구사항 섹션과 VS Code 호환 원문 heading anchor를 가리키는지 확인합니다.
- `=.md`의 도움자 색인 섹션 제목에 링크가 없는지 확인합니다.

`references/examples.md`에는 완성된 예제만 두지 말고, 사용자가 실제로 요청할 법한 작업 단위의 변경 전후 예시를 포함합니다.

- 새 소프트웨어 요구사항을 추가하는 예시
- 요구사항 본문(RequirementBody) 수정 후 `@.md`, `=.md`가 함께 바뀌는 예시
- 개념 도움자와 구현 도움자를 연결하는 예시
- 테스트 요구사항을 추가하고 소프트웨어 요구사항과 연결하는 예시
- 색인 링크에 fragment가 빠진 오류를 수정하는 예시
- 색인에 YAML 속성자가 잘못 들어간 오류를 제거하는 예시

각 예시는 사용자 요청, 변경 전 파일 일부, 변경 후 파일 일부, 검증 결과를 함께 보여주는 형태가 좋습니다.

### Trigger 예시

Skill의 `description`에는 다음과 같은 사용 시점을 포함합니다.

- ReqMd 형식의 요구사항 문서를 작성하거나 수정할 때
- 요구사항 섹션(RequirementSection)에서 식별자, 도움자, 속성자를 추출할 때
- `@.md`와 `=.md` 색인을 생성하거나 갱신할 때
- 요구사항 간 추적성, 테스트 연결, 영향 범위를 분석할 때
- 요구사항 문서의 문법 오류, 중복 식별자, 끊어진 링크를 검증할 때
