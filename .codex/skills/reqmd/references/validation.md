# ReqMd Validation

Use task_context for the project summary and validate_requirements for details. For CLI checks run `python .codex\skills\reqmd\scripts\validate_reqmd.py <root>` when possible. Use this checklist for manual review or when script output needs interpretation.

Treat validation output as the primary repair guide. For authorized repairs, review preview_indexes first and run `python .codex\skills\reqmd\scripts\reqmd_fix.py <root>` before hand-editing indexes. If validation still reports `REPAIRABLE`, run the named script once. Treat `REVIEW` as semantic or unresolved traceability work.

When checking a subtree use `validate_reqmd.py ROOT --target DIR`. Resolve links across ROOT. Treat duplicate definitions in a current path as errors. Historical reuse is discouraged and does not require a Git lookup. Allow cycles between distinct nodes.

## Git baseline

Compare the working files with a known revision using `--baseline HEAD` before committing or an earlier revision after committing. Combine with `--target DIR` to check relationships touching that subtree. Review losses in either index type. Only one direction needs to survive. Missing baseline data is a comparison error.

## Syntax

- Requirement headings use only local `[IDENTIFIER](@)`.
- GeneralSection headings do not start with identifiers and are excluded from requirement/index checks.
- Identifiers match `[A-Z][A-Z0-9_]*`.
- General helpers match `[a-z][a-z0-9_]*`.
- Implementation helpers start with `=` and are exempt from general helper naming.
- Allow one optional YAML mapping immediately after the heading, ignoring blank lines. Reject duplicate keys. Include body tables and skip code spans and blocks when checking links.
- `@.md` and `=.md` contain no YAML blocks.

## Indexes

- `@.md` section headings link to source requirement sections, for example `## [IDENTIFIER](SwReq.md#identifier-title)`.
- `=.md` section headings are plain helper names without links, for example `## helper`.
- Index body links point to other index sections and contain fragments, for example `../sys/@#sys_blc_control` or `../swdd/=#brakelampreq`.
- `@.md` source document links use the actual identifier text in the section heading.
- `@.md` sections include helper links used by that requirement when helpers appear in the RequirementSection body.
- `=.md` sections include identifier links for RequirementSections that use that helper.
- Every RequirementSection heading should have a matching section in the local `@.md`.
- Every helper used in a RequirementSection body should have a matching section in the referenced `=.md`.
- Reject duplicate sections and index self-links. Warn about unused helpers.
- Link fragments resolve to real index sections and target files must exist.
- Bare index links such as `@`, `=`, `path/@`, and `path/=` are not allowed inside index files.

## Traceability

- Requirement identifiers found in RequirementSection headings should have `@.md` sections.
- Helpers found in RequirementSection bodies should have `=.md` sections when significant for implementation or verification.
- Helpers that appear only in GeneralSection content are not required in `=.md`.
- Requirement-to-test and requirement-to-design links should be present when those artifacts exist.
- Check that identifier pairs and helper pairs can be traced both ways by scanning indexes. Require reciprocal links only when project policy mandates them.
- Always require both index links for helper usage in a requirement body.

## Quality

Report semantic quality as unassessed unless separately reviewed. The structural result does not measure this. EARS is a recommendation.

- One requirement should express one verifiable objective.
- RequirementBody statements should follow EARS-style structure with a clear condition, trigger, state, option, or exception when applicable, plus the expected response.
- Avoid vague words such as "appropriate", "quickly", "sufficiently", and "as needed".
- Include numeric limits, state conditions, timing, and exception behavior when required for verification.
- Avoid over-constraining implementation in software requirements unless the constraint is intentional.
