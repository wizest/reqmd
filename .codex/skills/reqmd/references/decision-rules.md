# ReqMd Decision Rules

Apply these rules when the request or documents are ambiguous.

- Preserve manual relationships in both indexes. Derive source locations and helper usage from documents.
- Recommend EARS in quality review.
- Treat GeneralSection content as explanatory text, not index input.
- If a body and an index disagree, update the index or report the conflict.
- Do not add YAML attributes to index files.
- Prefer reusing an existing helper when the concept is the same.
- Create a new helper when the semantics are different, even if names look similar.
- Use implementation helpers (`=ActualName`) when preserving code, model, port, data dictionary, or generated-symbol names matters.
- Do not rename implementation helpers to satisfy `snake_case`.
- Record identifier-to-identifier and helper-to-helper links once by default. Prefer dependent to dependency when clear. Preserve explicit links in both directions.
- Generate both index links for each requirement's helper usage from its body.
- Compute reverse relationships by scanning indexes instead of forcing duplicate links.
- Remove stale usage links only for existing requirements. Do not delete uncertain links. Mark them as review items.
- When a relationship type is not explicit, use path context only to suggest a question for review. Never assert an inferred relationship.
- If a fragment is missing in an index link, repair it to point to the matching section when the target exists.
- If the target section does not exist, create it only when the target entity is clearly present in source documents; otherwise report a missing target.
