# ReqMd 확장 개발

## 구조

- `src/extension.ts`는 폴더별 언어 클라이언트, 탐색기, 명령과 편집 미리보기를 관리합니다.
- `src/panel.ts`는 그래프, 매트릭스, Git 비교를 표시합니다. 문서에서 가져온 텍스트는 DOM의 textContent로 처리합니다.
- `server/server.py`는 표준 입출력에서 JSON-RPC와 LSP 메시지를 처리합니다. 개발용 로컬 TCP 연결은 `--tcp 2087`로 실행합니다.
- `server/model.py`는 변경한 Markdown 문서를 메모리와 임시 폴더에 반영합니다. 파일 단위로 파싱한 결과를 재사용합니다. 진단은 프로젝트 전체 관계를 대조합니다. 새 버전이 도착하면 이전 분석의 진단을 게시하지 않습니다.
- `server/features.py`는 표준 언어 기능과 편집 명령을 제공합니다. 별도 AI 서비스는 호출하지 않습니다.
- `../.codex/skills/reqmd/scripts`의 파서, 검증기, 양방향 그래프와 갱신·이동 함수를 사용합니다. 소스 실행과 VSIX가 같은 버전을 사용하도록 변경 후 다시 빌드합니다.

## 검증

저장소 루트에서 `python3 -m unittest discover -s tests`로 CLI와 서버 프로토콜을 검사합니다. VSIX는 `vscode` 디렉토리에서 `npm ci` 후 `npm run package`로 생성합니다. Node.js 22 이상과 Python 3.10 이상, PyYAML이 필요합니다. 빌드 시 `PYTHON`으로 Python 경로를 지정할 수 있습니다.

아래 통합 테스트는 저장소 루트에서 실행합니다. 테스트가 편집기에서 파일을 일시적으로 변경하고 되돌리므로 별도의 예제 복사본을 사용합니다.

```sh
tempdir=$(mktemp -d)
cp -R reqmd/example "$tempdir/sample"
code --user-data-dir="$tempdir/user" --extensions-dir="$tempdir/ext" \
  --extensionDevelopmentPath="$PWD/vscode" \
  --extensionTestsPath="$PWD/vscode/test-host.cjs" "$tempdir/sample"
```

## 범위

로컬 파일 시스템의 Markdown 폴더가 대상입니다. 저장 후 변경안을 적용하면 VS Code의 작업 영역 편집으로 전달하므로 변경한 문서를 저장해야 합니다. 그래프와 매트릭스는 색인 관계를 근거로 표시합니다. 원래 작업 폴더 밖의 링크와 다른 작업 폴더는 자동으로 합치지 않습니다. Git 비교는 현재 작업 폴더와 같은 경로에 있던 기준 커밋의 파일을 사용합니다. 대규모 변경 검토 시 전체 연결 탐색은 시간이 걸릴 수 있습니다.

## 모델 연동 평가

저장소 루트에서 `python3 -B tests/skill_eval.py --verify`로 한국어 평가 문항의 LSP 기준값을 확인합니다. 모델 응답은 [평가 절차](../tests/SKILL_EVAL.md)에 따라 별도로 채점합니다.
