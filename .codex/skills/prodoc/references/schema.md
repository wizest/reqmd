# ProDoc Frontmatter Schema

Use this reference when creating, repairing, or validating `reqmd_prodoc` frontmatter.

## Detection

A Markdown document is ProDoc when its YAML frontmatter contains the top-level key `reqmd_prodoc`.
If the key is missing, do not apply the ProDoc workflow unless the user explicitly asks to convert the document to ProDoc.

## Fields

`requirement_specs` is required for ProDoc authoring and validation.
It declares ReqMd requirements the document artifact must satisfy.
These requirements are about document type, structure, required content, quality, and traceability. They are not the product, system, design, implementation, verification, or operation requirements described inside the ProDoc body.

Shape:

```yaml
requirement_specs:
  - path/to/reqmd-root-or-index:
    - REQ_ID_1
    - REQ_ID_2
```

`knowledge_files` is optional.
Use it for domain context such as product descriptions, design background, terminology, policies, and writing rules.

```yaml
knowledge_files:
  - knowledge.md
```

`propagation_docs` is optional.
Use it to declare documents affected by changes to the current document.

```yaml
propagation_docs:
  lateral:
    - peer.md
  upstream:
    - parent.md
  downstream:
    - child.md
```

## Path And Missing-Value Rules

- Resolve relative paths from the ProDoc document directory.
- Treat empty lists as explicitly declared with no targets.
- Treat missing optional fields as no work for that step.
- If a requirement index, requirement ID, knowledge file, or propagation target is missing, report it as a review item.
- Do not invent IDs, create placeholder target files, or silently remove missing references unless the user explicitly asks.

## Validation Script

When available, run:

```bash
python .codex\skills\prodoc\scripts\validate_prodoc.py <file-or-root>
```

The script validates the supported ProDoc frontmatter subset, checks that `requirement_specs` IDs exist in the referenced ReqMd `@.md` index, and checks that `knowledge_files` and `propagation_docs` targets exist.
It intentionally uses no external YAML dependency.

## Editing constraints

Use space indentation as shown, unquoted paths, one root or @.md per list item, and at least one distinct ID per root. Do not repeat a field or direction. Declare each target only once, under one direction. Do not link to the same document. Optional empty lists may be omitted. Use one top-level reqmd_prodoc key. A trailing comment separated by whitespace is allowed. The parser accepts the documented YAML subset only.

Treat knowledge_files as versioned sources. Record origin, scope, status, effective dates and supersession in the knowledge itself when available. Do not infer those values. Keep previous versions accessible. See propagation.md for rescanning and revision checks.

## Optional knowledge ledger

Only a declared file ending in .knowledge.jsonl uses this schema. Keep ordinary evidence files as they are. Each UTF-8 line contains exactly these eight fields. This is a fictional example.

```jsonl
{"id":"K001","version":1,"status":"approved","effective":"2025-01-01","scope":"brake","authority":"safety","source":"D1","text":"Maximum response time is 100 ms"}
```

Use a positive integer version and nonblank strings. Use uppercase IDs starting with a letter and containing only A-Z, digits and underscores. One ledger owns each confirmed ID per document. Append approved or retired versions in order from 1 with unchanged authority and scope and nondecreasing YYYY-MM-DD dates. The highest version effective today in UTC applies. A proposed row never consumes an approved version. Never fabricate approval. If any field is unknown, record the question outside the ledger. A requirement can become a proposal only with provenance and independent review.

Put `<!-- prodoc-evidence: K001 -->` on its own unindented line inside a requirement, once per applicable ID. Only narrow a section after checking all relevant sources. Without markers a section uses all effective ledger IDs. Use --inspect for bindings and source lines. For knowledge.ledger check the exact line and authoritative history. For knowledge.binding check the section, ID and effective decision. Preserve old decisions. Hold conflicting or retired dependencies.

Start confirmed history with approved. A retired row must follow an approved decision for that ID. Skip proposed rows when checking the predecessor. Reinstatement needs a new approved version. Preserve the entire confirmed chain when moving ledgers. Detached IDs remain reserved for their original history.
