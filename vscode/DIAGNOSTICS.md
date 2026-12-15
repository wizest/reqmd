# ReqMd 0.2.2 진단 예시

임시 예제 문서에서 LSP가 반환한 메시지입니다.

## REQMD005 · label_fragment

~~~text
표시 이름과 앵커 불일치 · Signal.md (3행)
근거  Signal.md:3: label signal disagrees with =#wrong
수정  대상 색인에서 정확한 이름을 먼저 확인하세요. 표시 이름이 맞다면 경로를 보존하고 # 뒤를 해당 앵커로 수정하세요.
형식 예시  [signal](=#signal)
다음 작업  원인과 수정 범위를 확인하고 해당 항목부터 수정하세요.
확인  저장 후 ‘ReqMd: 전체 검증’을 실행하고 이 항목과 새 오류가 없는지 확인하세요.
~~~

## REQMD010 · missing_section

~~~text
원문 식별자가 @.md에 없음 · Signal.md (1행)
근거  Signal.md:1: missing identifier section SW_CONTROL
수정  원문 제목과 경로가 올바른지 확인하세요. 색인 변경안에서 @.md에 원문을 가리키는 항목이 생기는지 확인하세요.
다음 작업  먼저 원문 오류를 해결한 뒤 ‘ReqMd: 색인 변경 미리보기’에서 차이를 검토하고 요청 범위만 적용하세요.
확인  저장 후 ‘ReqMd: 전체 검증’을 실행하고 이 항목과 새 오류가 없는지 확인하세요.
~~~

## REQMD009 · duplicate_yaml_key

~~~text
같은 YAML 매핑에 키가 반복됨 · Signal.md (2행)
근거  Signal.md:2: invalid YAML: duplicate YAML key 'Status'
수정  두 값을 비교해 키를 한 번만 남기세요. 여러 값이 허용되면 배열로 합치고 단일 값이 충돌하면 작성자에게 확인하세요.
형식 예시  Verification: [Test, Analysis]
다음 작업  원인과 수정 범위를 확인하고 해당 항목부터 수정하세요.
확인  저장 후 ‘ReqMd: 전체 검증’을 실행하고 이 항목과 새 오류가 없는지 확인하세요.
~~~

## REQMD005 · unknown_identifier

~~~text
본문이 정의되지 않은 식별자를 참조함 · Signal.md (6행)
근거  Signal.md:6: unknown identifier UNKNOWN in @.md
수정  대상 경로의 원문 제목과 대소문자를 대조하세요. 오타나 상대 경로를 수정하고 정의가 실제로 없으면 작성자에게 확인하세요. 임의로 새 요구사항을 만들지 마세요.
형식 예시  [SYS_CONTROL](../sys/@)
다음 작업  원인과 수정 범위를 확인하고 해당 항목부터 수정하세요.
확인  저장 후 ‘ReqMd: 전체 검증’을 실행하고 이 항목과 새 오류가 없는지 확인하세요.
~~~

## REQMD011 · unused_helper

~~~text
사용하는 요구사항이 없는 도움자 · =.md (3행)
근거  =.md: unused helper signal
수정  본문과 표에서 이름·경로 변경 여부를 확인하세요. 향후 사용 또는 수동 연결이 있으면 정의를 유지하고 경고를 보고하세요. 경고를 없애려고 링크를 만들지 마세요.
다음 작업  사용 의도를 검토하세요. 자동 삭제하지 마세요.
확인  전체 검증 후 남겨 둔 경고는 유지 이유와 함께 보고하세요.
~~~
