"""Compare manually maintained undirected ReqMd relationships against a Git tree."""
from __future__ import annotations

import subprocess
from pathlib import Path

from analyze_impact import iter_index_sections, is_index
from update_index import index_path, target_base


def committed_indexes(root: Path, revision: str):
    def git(*args):
        result = subprocess.run(["git", *args], cwd=root, capture_output=True)
        if result.returncode:
            raise ValueError(result.stderr.decode(errors="replace").strip())
        return result.stdout

    commit = git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode().strip()
    found = False
    for record in git("ls-tree", "-rz", commit, "--", ".").split(b"\0"):
        if not record:
            continue
        info, name = record.split(b"\t", 1)
        path = root / name.decode()
        if not is_index(path):
            continue
        found = True
        oid = info.split()[2].decode()
        yield path, git("cat-file", "blob", oid).decode("utf-8-sig")
    if not found:
        raise ValueError(f"No ReqMd indexes in {revision} under {root}")


def relations(indexes, scope: Path):
    result = set()
    for path, text in indexes:
        for name, _, links in iter_index_sections(path, text):
            for label, dest in links:
                if Path(target_base(dest)).name not in (path.name, path.stem):
                    continue  # Exclude derived requirement-helper usage.
                target = index_path(path, dest)
                if path.is_relative_to(scope) or target.is_relative_to(scope):
                    result.add(tuple(sorted(((path, name), (target, label)))))
    return result


def removed_relations(root: Path, scope: Path, revision: str):
    before = relations(committed_indexes(root, revision), scope)
    after = relations(((p, None) for p in root.rglob("*.md") if is_index(p)), scope)
    for (left, a), (right, b) in sorted(before - after):
        yield f"REVIEW: missing relation since {revision}: {left.relative_to(root)} [{a}] <-> {right.relative_to(root)} [{b}]"
