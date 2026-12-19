# ProDoc propagation and recovery

Use Python 3.10+ from the skill scripts directory. ROOT is the project folder containing the graph. The CLI writes only ROOT/.prodoc/workflow.sqlite. Keep this private, back it up with the worktree and use one writer per project. It stores review summaries, paths, line hashes and trace history. Keep original text revisions in version control. Rules and knowledge may be outside ROOT. Targets must be inside it.

## Workflow

Run `python workflow.py ROOT COMMAND` with the following commands.

| Command | Behavior |
| --- | --- |
| init | Record current files as an accepted comparison baseline once. |
| scan | Compare saved sections, current evidence, criteria and routes against each document's last self review. New documents get a self review. |
| start DOC --summary "intent" | Queue one direct edit. Use next if a self review is already pending. |
| next | Scan, then return one task and a token. Repeat after edits or interruptions. |
| finish TOKEN --changed --summary "why" --cite "facts.md#8" --trace INPUT_ID=OUTPUT_ID | Confirm observed changes. Repeat flags for multiple citations and mappings. Omit trace for self. |
| finish TOKEN --unchanged --summary "why" --cite "facts.md#8" | Give evidence when declared. For unchanged incoming work with no knowledge delta a verified trace also suffices. No propagation. |
| finish TOKEN --review --summary "decision needed" | Hold this target. Leave unrelated work available. |
| resume ID | Check current dependencies before releasing the hold. Failure preserves the ID and reason. Run next and reassess after success. |
| history | Inspect previous changes, evidence, decisions and stopped edges. |

For changed and unchanged outcomes, finish_requirements lists the minimum citations, mandatory files, valid inclusive line ranges and target IDs requiring a trace. Only modes in its modes array are permitted. A range of [0, 0] denotes the whole empty or binary file.

A knowledge delta reports old and new SHA-256 and line ranges as [operation, old start, old count, new start, new count]. Starts are 1-based. A zero count means no lines on that side. Retrieve deleted content from the old revision. Cite each revised current file, even for unchanged decisions. For a changed target with knowledge, cite at least one current file. Use its declared path and a real line. For binary or empty files only, #0 refers to the entire file. If unreadable or insufficient, hold for review. Citations establish location, not truth.

## Direction and evidence

- self checks whether the latest applicable facts affect the document. Compare approved scope with proposals and retired decisions.
- upstream abstracts many details into external intent and constraints. Preserve exceptions and do not silently change policy.
- downstream refines an intent into specific conditions, outputs and verifiable acceptance criteria. Never invent thresholds.
- lateral aligns interfaces, terms and decisions at the same level.

Only actual section changes enqueue direct configured targets. Use this hop's output IDs as the next input. Trace each changed output to at least one real input for non-self tasks. Map one-to-many or many-to-one with repeated flags. The current path stops at a cycle. Independent branches continue. Duplicate work within a run is skipped. The preview may show deeper possibilities without input IDs. It cannot predict intermediate edits.

## Recovery

- If evidence or edits change after next, finish fails. Re-read next, compare the new facts and revise the draft before confirming.
- If source_current is false, preserve any local draft separately and reconcile the target with its baseline. Use `finish TOKEN --superseded --summary "reason"` only for an untouched target. The source is queued for reassessment. An outstanding input with unchanged content and route is retained for retry against refreshed knowledge. Changed source IDs require a fresh source decision.
- For deleted IDs, edits outside tracked sections, conflicting knowledge or missing authority, use review. Reconcile explicitly before resuming. Do not issue a second recursive plan.
- After init, scan lists issues and next skips impacted work when independent tasks remain. Restore blocked inputs before resuming those tasks. An unopened automatic self review is withdrawn on full reversion. Opened, held, incoming and explicit requests remain.
- Review external edits before incoming propagation. A target already modified when propagation is queued requires separate self review. For pre-upgrade queues inspect Git history. Changes after enqueue cannot be causally attributed by the tool alone.
- Compare related_inputs before deciding each path. Check route_delta for new and removed edges. Route-only and evidence-marker-only edits never send the body to a new target. Start a separate target review for historical coverage.
- For ledger changes use fact_delta, affected_sections and bindings. Check binding_delta even when the ledger did not change. If sections swap IDs, verify both current lines. Count each distinct path#line once. min_citations counts citations, not files. Read and cite all required_citations individually. Only evidence_lines are eligible. For a retired ID verify an approved replacement and resolve the dependency before resuming. Never delete a requirement just to remove a retired reference.
- Missing files, malformed declarations and broken criteria prevent initial baseline registration. Verify the project root and restore the intended files without creating placeholders.

## Standalone Markdown reports

Run `python validate_update_result.py RESULT --source SOURCE --target TARGET`. Use four unique headings. Use none alone for an empty group. Queue paths are relative to the current target document's folder. The queue source is the document just reviewed. A nonempty review or no changed content forbids a queue.

```md
## changed_content
- SW_REQ_FAIL_SILENT_OUTPUT: clarify the inhibition condition
## trace
- SYS_REQ_NORMAL_BRAKING_PRESERVATION -> SW_REQ_FAIL_SILENT_OUTPUT
## review
none
## next_queue
- target: Software_Architecture.md
  source: Software_Requirements.md
  direction: downstream
  input_sections: SW_REQ_FAIL_SILENT_OUTPUT
  change_summary: Check the pressure request interface
```

This standalone report checks structure. It never advances the persisted queue.

## Recover a ledger mismatch

Static validation cannot compare prior decisions. Run scan and check issues for workflow.history, including the input document. Compare the named ID and first mismatching version with the approved original. Restore that prefix before appending new decisions. Reconnecting a ledger checks its earlier history. Keep the database and pending item intact. Run scan and next again, then compare the task ID and evidence before finishing. If the original cannot be established, report the blocked ID and continue independent work.

## Recover removed IDs

1. Compare removed IDs with the original text, decisions and trace history. Only map to actual changed IDs in the same document. Never deduce intent from order. If no replacement exists, hold without a mapping.
2. For a split use `finish TOKEN --review --replace OLD=LEFT --replace OLD=RIGHT --summary "awaiting constraint and index check"`. For a merge use `--replace LEFT=NEW --replace RIGHT=NEW`. Cover every removed ID. No duplicate pairs. Plain review clears a prior proposal.
3. After independent review run resume ID and next. Check replacement_pairs and replacement_ready. If the proposal expired, review the new evidence and submit the mapping again. Never bypass a review-only mode.
4. Require recorded authorization and verified safety constraints, exceptions, references and indexes. Only then finish with --changed --confirm-replacement, an approval reference in the summary and all required citations. Incoming work still needs --trace for each changed output.
5. On the next hop inspect source_replacements for obsolete links. Use only current input_sections for --trace. History retains the former IDs. workflow.replacement errors preserve the pending item.

## Multiple inputs and draft recovery

Open next before editing. Check drafts[target].id against task.id. If A and C both propagate to B and the edit belongs to A, an unreadable A must never transfer that edit to C. Restore A, rerun next and check the task number. If held, resume the held ID. Continue independent work in the meantime. An unassigned draft with several possible inputs gets a direct review. Preserve the original incoming items.

Read related_inputs.status. Compare current entries using their one-based source_lines. Ignore stale and blocked summaries. When any compared input changes, fetch next and reassess before finishing. Check the replacement proposal again too. Trace only this task's input_sections. Use review for unresolved conflicts.
