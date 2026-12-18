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
  if (v.workspace.workspaceFolders.length === 2) {
    const other = v.workspace.workspaceFolders[1];
    await v.workspace.fs.stat(v.Uri.joinPath(other.uri, ".prodoc-host-test"));
    const peer = api.sessions.get(other.uri.toString());
    assert.equal((await s.workflow("init")).initialized, 10);
    const edit = async (uri) => {
      const ed = await v.window.showTextDocument(
        await v.workspace.openTextDocument(uri),
      );
      await ed.edit((b) => b.insert(new v.Position(0, 0), "draft "));
    };
    await edit(v.Uri.joinPath(other.uri, "Project_Knowledge.md"));
    assert.equal((await s.workflow("scan")).pending, 0);
    await assert.rejects(peer.workflow("init"), /저장/);
    await edit(v.Uri.joinPath(folder.uri, "..", "example-aspice", "@.md"));
    await assert.rejects(s.workflow("scan"), /저장/);
    assert(Array.isArray(await s.workflow("history")));
    console.log("PRODOC MULTI OK");
    return;
  }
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
  const details = await v.commands.executeCommand(
    "prodoc.diagnostics",
    folder.uri,
  );
  assert.match(details, /index.missing/);
  assert.match(details, /WRONG_ID/);
  assert.match(details, /재검증/);
  assert(
    api.tree.getChildren().some((row) => row.tooltip?.includes("중단 조건")),
  );
  const hover = await v.commands.executeCommand(
    "vscode.executeHoverProvider",
    uri,
    new v.Position(4, 9),
  );
  const hoverText = hover
    .flatMap((h) => h.contents.map((c) => String(c.value ?? c)))
    .join("\n");
  assert(
    hoverText.includes("수정") &&
      hoverText.includes("재검증") &&
      hoverText.includes("WRONG"),
    "Error hover: " + JSON.stringify(hoverText).slice(0, 220),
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
  assert.deepEqual(next.task.finish_requirements.modes, [
    "unchanged",
    "review",
  ]);
  const alternate = uri.toString().replace("System", "%53ystem");
  const viaAlias = await s.ask("prodoc/inspect", {
    textDocument: { uri: alternate },
  });
  assert.equal(viaAlias.sections.length, 5);
  const done = await s.workflow("finish", {
    token: next.task.token,
    mode: "unchanged",
    summary: "확인",
    cite: ["Project_Knowledge.md#1"],
  });
  assert.equal(done.pending, 0);
  const original = doc.getText();
  const oldId = "SYS_REQ_NORMAL_BRAKING_PRESERVATION";
  const replaceText = async (value) => {
    await editor.edit((b) =>
      b.replace(
        new v.Range(doc.positionAt(0), doc.positionAt(doc.getText().length)),
        value,
      ),
    );
    await doc.save();
  };
  await replaceText(original.replace("[" + oldId + "](@)", "[TEMP_SPLIT](@)"));
  const migration = (await s.workflow("next")).task;
  assert.deepEqual(migration.removed, [oldId]);
  const pair = oldId + "=TEMP_SPLIT";
  await s.workflow("finish", {
    token: migration.token,
    mode: "review",
    replace: [pair],
    summary: "색인 확인 대기",
  });
  await s.workflow("resume", { id: migration.id });
  const retry = (await s.workflow("next")).task;
  assert(retry.replacement_ready);
  assert(
    s.rows().some((r) => r.label.startsWith("초안 #" + migration.id + " · ")),
  );
  assert(s.rows().some((r) => r.label === "대응 재확인 · " + pair));
  await assert.rejects(
    s.workflow("finish", {
      token: retry.token,
      mode: "changed",
      summary: "확인 누락",
      cite: ["Project_Knowledge.md#1"],
    }),
    /workflow.replacement/,
  );
  await replaceText(original);
  const restored = (await s.workflow("next")).task;
  assert(!restored.replacement_ready);
  assert(!s.rows().some((r) => r.label.startsWith("초안 #")));
  await s.workflow("finish", {
    token: restored.token,
    mode: "unchanged",
    summary: "원본 복구",
    cite: ["Project_Knowledge.md#1"],
  });
  const k = v.Uri.joinPath(folder.uri, "Project_Knowledge.md");
  await v.workspace.fs.writeFile(k, Buffer.from("지식 변경\n"));
  const scan = await s.workflow("scan");
  assert.equal(Object.keys(scan.affected).length, 10);
  const before = (await s.workflow("next")).task;
  const held = await s.workflow("finish", {
    token: before.token,
    mode: "review",
    summary: "승인 대기",
  });
  assert.equal(held.held.length, 1);
  await v.workspace.fs.writeFile(k, Buffer.from("승인 범위 수정\n"));
  const resumed = await v.commands.executeCommand(
    "prodoc.resume",
    folder.uri,
    before.id,
  );
  assert.equal(resumed.task.id, before.id);
  assert.notEqual(resumed.task.token, before.token);
  assert.equal(resumed.held.length, 0);
  assert.equal(resumed.pending, 10);
  assert.deepEqual(resumed.task.finish_requirements.required_files, [
    "Project_Knowledge.md",
  ]);
  assert.deepEqual(
    resumed.task.finish_requirements.citation_lines["Project_Knowledge.md"],
    [1, 1],
  );
  const ledger = v.Uri.joinPath(folder.uri, "test.knowledge.jsonl");
  const fact = {
    id: "K1",
    version: 1,
    status: "approved",
    effective: "2020-01-01",
    scope: "system",
    authority: "owner",
    source: "signed",
    text: "limit",
  };
  await v.workspace.fs.writeFile(ledger, Buffer.from(JSON.stringify(fact)));
  const fresh = await v.workspace.openTextDocument(uri);
  const current = await v.window.showTextDocument(fresh);
  const text = fresh
    .getText()
    .replace(
      "    - Project_Knowledge.md",
      "    - Project_Knowledge.md\n    - test.knowledge.jsonl",
    )
    .replace(
      "support is unavailable,",
      "support is unavailable,\n<!-- prodoc-evidence: K1 -->\n",
    );
  await current.edit((b) =>
    b.replace(
      new v.Range(
        fresh.positionAt(0),
        fresh.positionAt(fresh.getText().length),
      ),
      text,
    ),
  );
  await fresh.save();
  await until(() =>
    s.rows().some((r) => r.label === "섹션별 지식 ID (1)"),
  ).catch(() => {
    throw Error(
      "Tree " +
        JSON.stringify([
          s.uri?.fsPath,
          s.failure,
          s.rows().map((r) => r.label),
          fresh.getText().includes("K1"),
        ]),
    );
  });
  const linked = s.rows().find((r) => r.label === "섹션별 지식 ID (1)");
  assert(
    linked.children[0].label.includes(
      "SYS_REQ_NORMAL_BRAKING_PRESERVATION → K1",
    ),
  );
  const row = text.split(/\r?\n/).indexOf("<!-- prodoc-evidence: K1 -->");
  const knowledgeDefs = await v.commands.executeCommand(
    "vscode.executeDefinitionProvider",
    uri,
    new v.Position(row, 23),
  );
  assert(
    knowledgeDefs.some((i) => (i.uri || i.targetUri).fsPath === ledger.fsPath),
  );
  await v.workspace.fs.writeFile(
    ledger,
    Buffer.from(
      JSON.stringify(fact) +
        "\n" +
        JSON.stringify({ ...fact, version: 3, status: "retired" }),
    ),
  );
  await until(() =>
    v.languages
      .getDiagnostics(uri)
      .some((d) => d.source === "ProDoc" && d.message.includes("원장")),
  );
  assert((await s.workflow("scan")).issues["System_Requirements.md"]);
  assert(s.rows().some((r) => r.label.includes("검토 차단")));
  await v.workspace.fs.writeFile(
    ledger,
    Buffer.from(JSON.stringify({ ...fact, status: "retired" })),
  );
  await until(() =>
    v.languages
      .getDiagnostics(uri)
      .some(
        (d) => d.source === "ProDoc" && d.message.includes("폐기 대상 없음"),
      ),
  );
  await v.workspace.fs.writeFile(ledger, Buffer.from(JSON.stringify(fact)));
  await until(
    () => !v.languages.getDiagnostics(uri).some((d) => d.source === "ProDoc"),
  );
  assert(!(await s.workflow("scan")).issues["System_Requirements.md"]);
  console.log("PRODOC HOST OK");
};
