# ReqMd for VS Code

일반 Markdown으로 작성한 ReqMd 요구사항과 색인을 탐색하고 검증하는 로컬 확장입니다. Python 3.10 이상이 필요합니다. PyYAML의 순수 Python 모듈은 VSIX에 포함됩니다.

## 설치

VS Code의 **Extensions → … → Install from VSIX**에서 패키지를 선택합니다. 기본 실행 파일은 Windows에서 `python`, 그 밖의 환경에서 `python3`입니다. 필요하면 사용자 설정의 `reqmd.pythonPath`에 Python 실행 파일의 전체 경로를 입력합니다. 신뢰하는 로컬 폴더를 열고 Markdown 파일을 편집하세요.

## 사용법

- F12로 색인과 원문을 오가고 Shift+F12로 참조를 찾습니다. F2로 동일 경로의 이름과 연결을 갱신합니다.
- Ctrl+Space로 식별자, 도움자, 경로, YAML 및 EARS 템플릿을 찾습니다. Ctrl+.로 색인 수정을 제안받습니다.
- 활동 표시줄의 ReqMd에서 항목을 선택하거나 제목 위 CodeLens를 클릭합니다.
- 명령 팔레트의 ReqMd 명령에서 영향 그래프, 추적성 매트릭스, Git 비교, 이동, 전체 검증을 실행합니다.
- 저장 시 색인 변경 제안에서 파일을 선택하면 차이를 볼 수 있습니다. 전체 적용 후 수정된 파일을 저장합니다. 자동 제안은 `reqmd.suggestOnSave`로 끌 수 있습니다.
- 그래프와 매트릭스는 색인 근거를 보여줍니다. 실제 변경 필요성은 별도로 검토합니다. Git 비교에는 Git 실행 파일과 기준 커밋이 필요합니다.
