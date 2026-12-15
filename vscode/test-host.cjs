const v = require("vscode"),
  assert = require("assert"),
  path = require("path");
async function run() {
  const ext = v.extensions.getExtension("wizest.reqmd");
  assert(ext, "Extension registration");
  const { sessions } = await ext.activate();
  const f = v.workspace.workspaceFolders[0];
  const session = sessions.get(f.uri.toString());
  await session.ready;
  const doc = await v.workspace.openTextDocument(
    v.Uri.joinPath(f.uri, "sw", "SwReq.md"),
  );
  await v.window.showTextDocument(doc);
  await session.reload();
  assert(session.items.length >= 70, "Explorer");
  const pos = doc.positionAt(doc.getText().indexOf("SW_BLC_CONTROL") + 2);
  const get = (name, ...args) =>
    v.commands.executeCommand(
      "vscode.execute" + name + "Provider",
      doc.uri,
      ...args,
    );
  const defs = await get("Definition", pos);
  assert(
    defs.some(
      (d) =>
        d.uri?.fsPath.endsWith("@.md") || d.targetUri?.fsPath.endsWith("@.md"),
    ),
    "F12",
  );
  const refs = await get("Reference", pos);
  assert(refs.length >= 3, "references");
  const hover = await get("Hover", pos);
  assert(hover.length, "hover");
  const lens = await get("CodeLens");
  assert(
    lens.some((x) => x.command?.command === "reqmd.graph"),
    "lenses",
  );
  const symbols = await get("DocumentSymbol");
  assert(symbols.length, "outline");
  const rename = await get("DocumentRename", pos, "SW_TEST_RENAME");
  assert(rename.size >= 3, "rename");
  const complete = await get(
    "CompletionItem",
    doc.positionAt(doc.getText().indexOf("brake_pedal_status") + 3),
  );
  assert(
    complete.items.some((x) => x.label === "brake_pedal_status"),
    "completion",
  );
  const snapshot = await session.ask("reqmd/taskContext", {
    selector: "sw/@#sw_blc_control",
  });
  assert(
    snapshot.direct > 0 && snapshot.section.includes("SW_BLC_CONTROL"),
    "task context",
  );
  assert(
    (await v.commands.getCommands()).includes("reqmd.copyContext"),
    "context command",
  );
  const review = await session.ask("reqmd/taskContext", {
    selector: snapshot.id,
    draft: "## [SW_BLC_CONTROL](@) Title\nShort replacement",
  });
  assert.strictEqual(review.status, "review_required");
  assert.strictEqual(review.removalCount, 10);
  const report = await session.ask("reqmd/validate", { summary: true });
  assert.strictEqual(report.errors, 0, "offline validation");
  assert.strictEqual(report.semanticReview, "not_assessed");
  const outline = await session.ask("textDocument/documentSymbol", {
    textDocument: { uri: doc.uri.toString() },
  });
  assert(
    outline.some((node) =>
      node.children.some((child) => child.name === "brake_pedal_status"),
    ),
    "helper outline",
  );
  const edit = new v.WorkspaceEdit();
  edit.insert(
    doc.uri,
    doc.positionAt(doc.getText().length),
    "\n## [bad_name](@) Example\n",
  );
  assert(await v.workspace.applyEdit(edit));
  for (
    let i = 0;
    i < 40 &&
    !v.languages.getDiagnostics(doc.uri).some((x) => x.source === "ReqMd");
    i++
  )
    await new Promise((r) => setTimeout(r, 100));
  assert(
    v.languages
      .getDiagnostics(doc.uri)
      .some(
        (x) =>
          x.source === "ReqMd" &&
          x.code === "REQMD001" &&
          x.message.includes("수정") &&
          x.message.includes("전체 검증"),
      ),
    "diagnostics",
  );
  await v.commands.executeCommand("workbench.action.files.revert");
  await v.commands.executeCommand(
    "reqmd.graph",
    doc.uri.toString(),
    "sw/@.md#sw_blc_control",
  );
  await v.commands.executeCommand("reqmd.matrix", doc.uri.toString());
  console.log(
    "REQMD HOST TEST OK",
    session.items.length,
    defs.length,
    refs.length,
    rename.size,
  );
}
exports.run = run;
