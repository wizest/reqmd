const v = require("vscode"),
  assert = require("node:assert/strict");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(check) {
  for (let i = 0; i < 100; i++) {
    if (check()) return;
    await wait(100);
  }
  throw Error("ProDoc host condition timed out");
}
exports.run = async () => {
  const api = await v.extensions.getExtension("wizest.prodoc").activate();
  if (!v.workspace.workspaceFolders?.length) {
    assert.equal(
      api.tree.getChildren()[0].command.command,
      "vscode.openFolder",
    );
    console.log("PRODOC LOOSE OK");
    return;
  }
  const folder = v.workspace.workspaceFolders[0],
    s = api.sessions.get(folder.uri.toString());
  await v.workspace.fs.stat(v.Uri.joinPath(folder.uri, ".prodoc-host-test"));
  const uri = v.Uri.joinPath(folder.uri, "System_Requirements.md");
  const doc = await v.workspace.openTextDocument(uri);
  const editor = await v.window.showTextDocument(doc);
  await s.ready;
  await until(() => s.info?.sections.length === 5);
  assert(api.tree.getChildren().some((i) => i.label === "하위 · 구체화 (3)"));
  const defs = await v.commands.executeCommand(
    "vscode.executeDefinitionProvider",
    uri,
    new v.Position(4, 9),
  );
  assert(defs.some((i) => (i.uri || i.targetUri).fsPath.includes("SYS_2")));
  assert.equal((await s.workflow("init")).initialized, 10);
  const range = doc.lineAt(4).range;
  const orig = doc.getText(range);
  await editor.edit((b) => b.replace(range, "      - WRONG_ID"));
  await until(() =>
    v.languages
      .getDiagnostics(uri)
      .some((d) => d.source === "ProDoc" && d.range.start.line === 4),
  );
  await assert.rejects(s.workflow("scan"), /저장/);
  await editor.edit((b) => b.replace(doc.lineAt(4).range, orig));
  await doc.save();
  await until(
    () => !v.languages.getDiagnostics(uri).some((d) => d.source === "ProDoc"),
  );
  const data = await s.workflow("start", {
    document: "System_Requirements.md",
    summary: "제동 검토",
  });
  assert.equal(data.pending, 1);
  const next = await v.commands.executeCommand("prodoc.next");
  assert.equal(next.task.direction, "self");
  const done = await s.workflow("finish", {
    token: next.task.token,
    mode: "unchanged",
    summary: "확인",
  });
  assert.equal(done.pending, 0);
  const k = v.Uri.joinPath(folder.uri, "Project_Knowledge.md");
  await v.workspace.fs.writeFile(k, Buffer.from("지식 변경\n"));
  const scan = await s.workflow("scan");
  assert.equal(Object.keys(scan.affected).length, 10);
  console.log("PRODOC HOST OK");
};
