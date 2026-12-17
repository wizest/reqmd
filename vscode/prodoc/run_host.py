"""Run the packaged extension in an isolated local VS Code profile."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

here = Path(__file__).resolve().parent
version = json.loads((here / "package.json").read_text(encoding="utf8"))["version"]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("code", help="path to VS Code executable")
parser.add_argument("flags", nargs=argparse.REMAINDER)
args = parser.parse_args()

for loose in [False, True]:
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder)
        project = base / "한글 %20"
        source = here.parents[1] / "reqmd"
        shutil.copytree(
            source / "example-project",
            project,
            ignore=shutil.ignore_patterns(".prodoc"),
        )
        shutil.copytree(
            source / "example-aspice",
            base / "example-aspice",
            ignore=shutil.ignore_patterns("*.pdf"),
        )
        (project / ".prodoc-host-test").touch()
        with zipfile.ZipFile(here / f"prodoc-{version}.vsix") as bundle:
            assert bundle.testzip() is None
            bundle.extractall(base)
        cmd = [
            args.code,
            *args.flags,
            "--disable-updates",
            "--disable-telemetry",
            "--disable-workspace-trust",
            "--skip-welcome",
            "--skip-release-notes",
            "--user-data-dir=" + str(base / "profile"),
            "--extensions-dir=" + str(base / "extensions"),
            "--extensionDevelopmentPath=" + str(base / "extension"),
            "--extensionTestsPath=" + str(here / "test-host.cjs"),
            str(project / "System_Requirements.md" if loose else project),
        ]
        proc = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90
        )
        expected = b"PRODOC LOOSE OK" if loose else b"PRODOC HOST OK"
        if proc.returncode or expected not in proc.stdout:
            raise SystemExit(
                proc.stdout.decode(errors="replace")[-2200:]
                or "Host did not report success"
            )
        print(expected.decode())
