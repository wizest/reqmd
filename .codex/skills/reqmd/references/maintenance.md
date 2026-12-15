# ReqMd maintenance

## Editor parity

The VS Code client packages the shared Python modules at build time. When changing rules, keep the LSP overlay, CLI, examples, specifications and tests aligned. Run `python -m unittest discover -s tests` at repository root, then rebuild the VSIX. Manual links use the same undirected graph in the CLI and editor.

## Index Fragment Rules

Index files use different fragment targets. Keep them separate.

- `@.md` headings link to source requirement sections.
- `=.md` headings are plain helper names.
- Index body links point to other index sections and must include fragments.
- Never use bare index links such as `@`, `=`, `path/@`, or `path/=` inside index files.
- Use `python3 .codex/skills/reqmd/scripts/reqmd_fix.py <root>` to generate and repair fragments.
- Read `references/syntax.md` only when fragment details are needed.

## Scripts

- `python3 .codex/skills/reqmd/scripts/validate_reqmd.py <root>` checks naming, index YAML bans, index fragments, duplicate index sections, reachable index-section fragments, missing source index sections, and missing helper usage links.
- `python3 .codex/skills/reqmd/scripts/reqmd_fix.py <root>` runs the standard repair pipeline: `update_index.py`, `repair_index_links.py`, then `validate_reqmd.py`.
- `python3 .codex/skills/reqmd/scripts/update_index.py <root>` adds missing sections and synchronizes both directions of usage. Remove stale usage only for still-defined requirements. Preserve helper headings and manual relationships. It skips GeneralSection content.
- `python3 .codex/skills/reqmd/scripts/repair_index_links.py <root>` repairs bare index links such as `@`, `=`, `path/@`, and `path/=` when the target index section already exists.
- `python3 .codex/skills/reqmd/scripts/analyze_impact.py <root> <identifier-or-helper> [...]` accepts names or root-relative targets like `sys/=#signal` and reports confirmed direct and indirect connectivity. Review semantic impact separately.
- For an explicit Git comparison, run `validate_reqmd.py ROOT --baseline REV`. Report missing manual edges for review, including intentional moves. Never recreate them without checking intent.
- Use `validate_reqmd.py ROOT --target DIR` for scoped checks with full-root resolution.
- Use `move_requirement.py ROOT sw/@#control new/Doc.md` for explicit moves. Preview first and add `--apply` to execute an authorized move. Preserve identity and record history in Git. Avoid reusing deleted identifiers as a recommendation only.

Review script output before relying on it for traceability semantics.
