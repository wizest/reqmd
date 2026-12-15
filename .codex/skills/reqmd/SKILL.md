---
name: reqmd
description: Create, edit, validate, and analyze ReqMd Markdown requirements, including RequirementSection and GeneralSection documents, RequirementSection YAML attributes, `@.md` identifier indexes, `=.md` helper indexes, traceability links, source-section fragments, index-section fragments, validation, and impact analysis using the ReqMd MCP server and LSP.
---

# ReqMd

Use this skill when working with ReqMd requirement documents.

ReqMd is normal Markdown with project conventions:

- Requirement sections start with identifier links such as `## [SW_BLC_PEDAL_ON](@)`.
- Write one verifiable objective per requirement. Recommend EARS during quality review.
- Resolve identifiers and helpers by normalized target index path and exact name. Select helpers for traceability or impact analysis. Run scripts from a root covering all referenced paths.
- Heading depth only structures the document. Never inherit attributes or infer trace links from nesting or body references. Check that referenced identifiers exist. Exclude nested general sections from indexing.
- Report broken links after deletion and ask before removing them. Stop on anchor collisions and let the author resolve them.
- General sections do not start with identifiers and are not indexed.
- Define requirements only with `[IDENTIFIER](@)`. Reserve remote paths for references.
- Allow at most one YAML mapping immediately after the heading, ignoring blank lines. Reject duplicate keys. Install PyYAML using this skill's requirements.txt.
- Include body tables and exclude inline and fenced code. Reject self-links in indexes. Warn about unused helpers without deleting them.
- Identifier indexes are named `@.md`; helper indexes are named `=.md`.
- Default to one link per identifier pair or helper pair, preferably from dependent to dependency. Preserve explicit reciprocal links. Trace in both directions by scanning indexes.
- Automatically record each requirement's helper usage in both indexes.
- Index files contain headings and link lists only; do not add YAML attributes to index files.
- Identifier index headings link to source requirement sections; helper index headings are plain helper names without links.

## Workflow

For the configured reqmd/ tree, prefer the read-only tools on the reqmd MCP server. Read `references/mcp.md` for parameters, paging, and the CLI fallback when MCP is unavailable or the root differs. Only saved files are visible.

1. For a structural check, call validate_requirements directly. Read its whole-project counts and nextAction first. The list can be paginated. Never infer success from a partial page, a failed tool or an empty search. For edits read `references/workflows.md`.
2. Use search_symbols and get_requirement to resolve the exact target. Resolve ambiguous names before proceeding. Stop on conflict or missing_source and inspect diagnostics. Use the returned section and neighbors. Read additional files only for missing or truncated evidence.
3. Use find_references for occurrences, analyze_impact for trace paths and get_related_context for focused excerpts. For Git comparisons use compare_baseline. Keep analysis read-only.
4. Load only the needed reference for the task:
   - Syntax details: `references/syntax.md`
   - Editing procedures: `references/workflows.md`
   - Ambiguous choices: `references/decision-rules.md`
   - Validation checklist: `references/validation.md`
   - Before/after examples: `references/examples.md`
5. Apply changes to RequirementSection content first. Do not hand-rewrite whole index files.
6. After saving, call validate_requirements. Follow nextAction in `references/mcp.md`. Inspect preview_indexes before a repair. For in-scope repairs run `python .codex\skills\reqmd\scripts\reqmd_fix.py <requirement-root>` and check the diff. Run validate_requirements after edits and for validation requests.
7. If validation still reports `REPAIRABLE`, run the named script once before editing by hand.
8. Treat `REVIEW` output as unresolved review items unless the source text makes the fix explicit.
9. Report changed sections, index files, total errors, warnings and open reviews. Mark semantic quality as unassessed unless separately reviewed.

For read-only analysis tasks, inspect only the relevant requirement paths and indexes before expanding scope.

When uncertain:

- Keep existing identifiers, helpers, implementation helpers, and semantic links unchanged.
- Add missing helper usage links inferred from RequirementSection bodies.
- Do not delete or rename links to make validation pass; report uncertain links instead.
- Ask the user to choose a qualified candidate for ambiguous names. Follow all explicit links both ways, handling cycles once per origin. Report shortest direct and indirect paths separately.
- Do not invent cross-directory impact links. Only report links already found in indexes or source sections.

## Core Rules

- Identifiers use `SCREAMING_SNAKE_CASE`.
- General helpers use `snake_case`.
- Implementation helpers start with `=`, for example `[=BrakeLampReq](=)`, and preserve actual code/model names.
- Prefer EARS-style conditions and responses, such as "When ...", "While ...", "Where ...", or "If ..., then ...".
- Derive source locations and helper usage from requirement sections. Preserve identifier-to-identifier and helper-to-helper links recorded only in indexes when updating them. Never rebuild existing indexes from source alone. Recover lost relationships from version history or backups.
- Do not collect identifiers or helpers from GeneralSection content for indexes.
- Do not rename identifiers or implementation helpers unless the user explicitly asks.
- Do not delete uncertain traceability links silently; report them as review items.

## Editor parity

The VS Code client packages the shared Python modules at build time. When changing rules, keep the LSP overlay, CLI, examples, specifications and tests aligned. Run `python -m unittest discover -s tests` at repository root, then rebuild the VSIX. Manual links use the same undirected graph in the CLI and editor.

## Index Fragment Rules

Index files use different fragment targets. Keep them separate.

- `@.md` headings link to source requirement sections.
- `=.md` headings are plain helper names.
- Index body links point to other index sections and must include fragments.
- Never use bare index links such as `@`, `=`, `path/@`, or `path/=` inside index files.
- Use `python .codex\skills\reqmd\scripts\reqmd_fix.py <root>` to generate and repair fragments.
- Read `references/syntax.md` only when fragment details are needed.

## Scripts

- `python .codex\skills\reqmd\scripts\validate_reqmd.py <root>` checks naming, index YAML bans, index fragments, duplicate index sections, reachable index-section fragments, missing source index sections, and missing helper usage links.
- `python .codex\skills\reqmd\scripts\reqmd_fix.py <root>` runs the standard repair pipeline: `update_index.py`, `repair_index_links.py`, then `validate_reqmd.py`.
- `python .codex\skills\reqmd\scripts\update_index.py <root>` adds missing sections and synchronizes both directions of usage. Remove stale usage only for still-defined requirements. Preserve helper headings and manual relationships. It skips GeneralSection content.
- `python .codex\skills\reqmd\scripts\repair_index_links.py <root>` repairs bare index links such as `@`, `=`, `path/@`, and `path/=` when the target index section already exists.
- `python .codex\skills\reqmd\scripts\analyze_impact.py <root> <identifier-or-helper> [...]` accepts names or root-relative targets like `sys/=#signal` and reports confirmed direct and indirect connectivity. Review semantic impact separately.
- For an explicit Git comparison, run `validate_reqmd.py ROOT --baseline REV`. Report missing manual edges for review, including intentional moves. Never recreate them without checking intent.
- Use `validate_reqmd.py ROOT --target DIR` for scoped checks with full-root resolution.
- Use `move_requirement.py ROOT sw/@#control new/Doc.md` for explicit moves. Preview first and add `--apply` to execute an authorized move. Preserve identity and record history in Git. Avoid reusing deleted identifiers as a recommendation only.

Review script output before relying on it for traceability semantics.
