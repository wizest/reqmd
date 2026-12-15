# ReqMd Workflows

Use these procedures when editing ReqMd documents.

## Default Workflow

For single-section edits and additions, run task_context with a draft before saving. For draft_checked, check the diff against the request. For review_required, compare the complete original with the draft and check every removal, including any omitted by truncation. Restore unintended losses and rerun. Accept an intentional removal only when supported by the user request. Do not save blocked drafts. Follow the separate move procedure below for moves. Follow `mcp.md` for saved-file queries. Before each repair below, review preview_indexes for unrelated changes. Only run the repair within the authorized scope. Check the resulting diff and validate_requirements afterward. For read-only tasks skip all writes.

1. Include referenced directories when validating and updating helper usage.
2. Use task_context for the section and direct connections. Inspect source and indexes only when more context is necessary.
3. Make the smallest RequirementSection body or YAML change that satisfies the request.
4. Run `python3 .codex/skills/reqmd/scripts/reqmd_fix.py <root>`.
5. If validation still reports `REPAIRABLE`, run the named script once before hand-editing.
6. Fix only `ERROR` items that are directly supported by source sections.
7. Report `REVIEW` items instead of deleting or inventing traceability.

For a section beyond the draft size limit or an atomic multi-section edit, test the entire change on a temporary copy of the project with the same CLI validator and index tools. Never split a requirement or discard the tail to fit a tool limit. Confirm that unrelated content and manual edges survive. If the user asks for quality review, apply `validation.md` separately. See `decision-rules.md` and `examples.md` when uncertain.

## Add Requirement

1. Choose the requirement path and document.
2. Create a stable `SCREAMING_SNAKE_CASE` identifier.
3. Add one RequirementSection whose heading starts with `[IDENTIFIER](@)`.
4. Write one verifiable objective, preferably in EARS style, in the RequirementBody.
5. Add helper links for concepts, signals, states, variables, tests, or model items.
6. Add optional YAML attributes only when needed.
7. Run `python3 .codex/skills/reqmd/scripts/reqmd_fix.py <root>`.
8. Fix only reported structural errors.
9. Report uncertain design/test traceability instead of inventing links.

## Edit Requirement

1. Resolve the identifier with task_context. Inspect find_references before changing it.
2. Preserve the identifier unless the user explicitly requests a rename.
3. Update body text and YAML attributes.
4. Re-scan helper links in the RequirementSection only.
5. Do not collect helper links from GeneralSection content.
6. Run `python3 .codex/skills/reqmd/scripts/reqmd_fix.py <root>`.
7. Review related identifier index links for design/test impact.
8. Report uncertain links instead of deleting them silently.

## Update Indexes

1. Collect requirement identifiers from RequirementSection headings.
2. Collect body and table links, excluding code spans and fenced blocks.
3. Skip GeneralSection content.
4. Create identifier indexes for definitions and helper indexes at referenced helper paths as needed.
5. Add missing `@.md` sections with source requirement links.
6. Add missing `=.md` sections with plain helper headings.
7. Add helper usage links to `@.md` and identifier usage links to `=.md`.
8. Run `python3 .codex/skills/reqmd/scripts/reqmd_fix.py <root>`.
9. Remove only stale usage links for existing requirements. Preserve manual links and helper definitions.
10. Keep indexes free of YAML blocks.

## Analyze Impact

1. Start from the changed identifiers and helpers.
2. Use analyze_impact for each target and get_related_context for focused excerpts. For offline analysis run `python3 .codex/skills/reqmd/scripts/analyze_impact.py <root> <identifier-or-helper> [...]`.
3. Follow `@.md` links to related requirements, design, and tests only when the script output needs local explanation.
4. Follow `=.md` links to related helpers, implementation helpers, and observed test values only when the script output needs local explanation.
5. Stop at indexed links and source-section links; do not infer new cross-directory links.
6. Report impacted requirements, design items, tests, and implementation symbols separately.
7. For ambiguous names, show candidates and await selection. Report direct and indirect confirmed connections separately. Review unresolved links and actual change needs.

## Move a requirement

Preview an explicit move with `move_requirement.py ROOT path/@#id destination/Doc.md`. Check the affected files, then use `--apply` for the authorized move. This moves one heading and its body, excluding following headings. Verify the full project afterward.

## Validate

Use task_context with no arguments for the summary. For details use validate_requirements and follow nextAction in `mcp.md`. Page through findings as needed. Use compare_baseline for requested Git comparisons. For offline or scoped validation run the CLI.

```powershell
python3 .codex/skills/reqmd/scripts/validate_reqmd.py reqmd
```

Pass the full project root. Add `--target sw` to limit diagnostics to a subtree.
