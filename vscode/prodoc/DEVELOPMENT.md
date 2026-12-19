# ProDoc extension development

From the checkout root, run `npm --prefix vscode ci` and `npm --prefix vscode/prodoc run package`. The extension has an independent manifest and VSIX. Only the Node development dependencies and lockfile are shared. The build copies the skill scripts into dist/server. Do not edit generated copies.

Run `python -B -m unittest discover -s tests -p "test_prodoc*.py"` for the workflow and stdio contracts. Run the full suite before packaging. For integration use a clean temporary VS Code profile with the unpacked extension as --extensionDevelopmentPath and the absolute path to test-host.cjs as --extensionTestsPath. Open a **disposable copy** of reqmd/example-project beside a copy of example-aspice. The test creates a baseline and edits the fixture. Repeat with only the copied System_Requirements.md as the argument to check folder guidance.

Run `python vscode/prodoc/run_host.py /path/to/code` after packaging. The runner creates disposable marked fixtures and runs multi-root, single-folder and loose-file modes. The test refuses to edit a project without the .prodoc-host-test marker.

## Protocol

Start the skill's prodoc_lsp.py with Python 3.10+ in isolated mode using -I -B. Use standard LSP Content-Length framing, UTF-8 and full text sync. Each process serves one local folder. Initialize with rootUri or the first workspaceFolders URI. No-folder guidance belongs to the extension.

- prodoc/inspect accepts a textDocument with uri. It returns prodoc, uri, diagnostics, links and sections. It checks the current buffer against saved dependencies. The --inspect FILE command checks the disk copy with the same engine.
- prodoc/workflow accepts a command matching workflow.py. For start pass document and summary. For resume pass numeric id. For finish pass token, summary, mode, cite and trace. Arrays contain strings in the CLI format. Send dirtyUris as local file URI strings for unsaved files, including external dependencies. Save relevant files before changing state. History remains available. next and scan can change the persistent queue. Only init creates the baseline.
- Publish diagnostics, definition, hover, completion, document symbols and document links use standard LSP coordinates. The inspector's start_line and end_line are one-based. Workflow, skill and editor must refer to the same root folder.

For prodoc/workflow finish, review accepts optional replace (array of OLD=NEW strings). Resume and call next. Check replacement_pairs and replacement_ready. A confirmed changed decision requires confirmReplacement set to boolean true only for a current proposal. Downstream tasks expose source_replacements separately from input_sections.

Workflow scan and next include drafts keyed by project-relative target, each with id, source and direction. In next, task.related_inputs carries status (current, stale or blocked), reason and revision. Only current inputs expose a file URI and one-based source_lines. Use those for navigation only. A peer revision change invalidates the decision token.
