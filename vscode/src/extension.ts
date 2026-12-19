import * as v from "vscode";
import { LanguageClient } from "vscode-languageclient/node";
import { randomUUID } from "crypto";
import * as path from "path";

export interface Item {
  id: string;
  label: string;
  kind: "identifier" | "helper";
  title: string;
  path: string;
  location: { uri: string; range: v.Range };
  neighbors: string[];
}
export interface ChangeSet {
  changes: { path: string; kind: string }[];
  lost: string[];
  impact: Record<string, number>;
}
type Delta = { uri: string; before: string | null; after: string };
type Entry = {
  label: string;
  item?: Item;
  children?: Entry[];
  command?: v.Command;
};
const uri = v.Uri.parse;
const sessions = new Map<string, Session>();
const virtual = new Map<string, string>();
const refresh = new v.EventEmitter<void>();
let context: v.ExtensionContext;
const config = (folder: v.WorkspaceFolder) =>
  v.workspace.getConfiguration("reqmd", folder.uri);
const normalize = (s: string) => s.replace(/\r\n/g, "\n");
const fail = (e: unknown) => v.window.showErrorMessage("ReqMd • " + String(e));

function validItem(item: unknown): item is Item {
  if (!item || typeof item !== "object") return false;
  const n = item as Partial<Item>;
  const range = n.location?.range;
  return (
    (n.kind === "identifier" || n.kind === "helper") &&
    [n.id, n.label, n.title, n.path, n.location?.uri].every(
      (x) => typeof x === "string",
    ) &&
    Array.isArray(n.neighbors) &&
    n.neighbors.every((x) => typeof x === "string") &&
    [range?.start, range?.end].every(
      (pos) =>
        pos && Number.isInteger(pos.line) && Number.isInteger(pos.character),
    )
  );
}

class Session {
  client: LanguageClient;
  items: Item[] = [];
  ready: Promise<void>;
  watcher: v.FileSystemWatcher;
  pending = false;
  error?: string;
  loaded = false;
  private generation = 0;
  private disposed = false;
  restartNeeded = false;
  constructor(readonly folder: v.WorkspaceFolder) {
    const cfg = config(folder);
    const command =
      cfg.get<string>("pythonPath") ||
      (process.platform === "win32" ? "python" : "python3");
    const pattern = new v.RelativePattern(folder, "**/*.md");
    this.watcher = v.workspace.createFileSystemWatcher(pattern);
    this.client = new LanguageClient(
      "reqmd",
      "ReqMd • " + folder.name,
      {
        command,
        args: ["-I", "-B", context.asAbsolutePath("dist/server/server.py")],
        options: { cwd: context.extensionPath },
      },
      {
        workspaceFolder: folder,
        documentSelector: [
          {
            scheme: "file",
            language: "markdown",
            pattern: folder.uri.fsPath.split(path.sep).join("/") + "/**/*.md",
          },
        ],
        synchronize: { fileEvents: this.watcher },
        initializationOptions: {
          clientCommands: true,
          diagnostics: cfg.get("diagnostics"),
          exclude: cfg.get("exclude"),
          allowImplementationRename: cfg.get("allowImplementationRename"),
        },
      },
    );
    this.client.onNotification("reqmd/updated", () =>
      this.reload().catch(fail),
    );
    this.ready = this.client.start();
    void this.reload();
  }
  async ask<T>(method: string, params: object = {}): Promise<T> {
    await this.ready;
    return this.client.sendRequest<T>(method, params);
  }
  async reload() {
    if (this.disposed) return false;
    const version = ++this.generation;
    try {
      const result = await this.ask<unknown>("reqmd/nodes");
      if (version !== this.generation) return false;
      if (!Array.isArray(result) || !result.every(validItem)) {
        const reason =
          result === null
            ? "null"
            : Array.isArray(result)
              ? "잘못된 항목"
              : typeof result;
        throw Error(
          "reqmd/nodes 응답이 유효한 목록이 아닙니다 (" + reason + ").",
        );
      }
      this.items = result;
      this.loaded = true;
      this.restartNeeded = false;
      this.error = undefined;
      refresh.fire();
      return true;
    } catch (e) {
      if (version !== this.generation) return false;
      this.restartNeeded =
        (e as { code?: number } | null)?.code === -32002 ||
        !this.client.isRunning();
      this.error =
        (e instanceof Error ? e.message : String(e)) || "목록 요청 실패";
      if (!this.client.isRunning())
        this.error += " • Python 3.10+와 reqmd.pythonPath를 확인하세요.";
      refresh.fire();
      return false;
    }
  }
  async dispose() {
    this.disposed = true;
    ++this.generation;
    this.watcher.dispose();
    await this.client.dispose();
  }
  async choose(identifierOnly = false) {
    if (!(await this.reload())) return;
    const editor = v.window.activeTextEditor;
    const current = this.items.find(
      (n) =>
        editor &&
        n.location.uri === editor.document.uri.toString() &&
        n.location.range.start.line === editor.selection.active.line,
    );
    const choices = this.items
      .filter((n) => !identifierOnly || n.kind === "identifier")
      .map((item) => ({
        item,
        label: item.label,
        description: item.id,
        detail: item.title,
        picked: item === current,
      }));
    return (
      await v.window.showQuickPick(choices, {
        placeHolder: "경로와 이름을 확인하고 대상을 선택하세요",
        matchOnDescription: true,
      })
    )?.item;
  }
  async preview(params: object = {}, auto = false) {
    if (this.pending) return;
    this.pending = true;
    const keys: string[] = [];
    try {
      const files = await this.ask<Delta[]>("reqmd/preview", params);
      if (!files.length) {
        if (!auto)
          void v.window.showInformationMessage(
            "ReqMd • 변경할 파일이 없습니다.",
          );
        return;
      }
      if (
        auto &&
        (await v.window.showInformationMessage(
          "ReqMd • 색인 " + files.length + "개에 변경 제안이 있습니다.",
          "검토",
        )) !== "검토"
      )
        return;
      for (;;) {
        const list = files.map((file, i) => ({
          label:
            (file.before === null ? "$(new-file) " : "$(diff) ") +
            v.workspace.asRelativePath(uri(file.uri)),
          i,
        }));
        const choice = await v.window.showQuickPick(
          [...list, { label: "$(check) 전체 적용", i: -1 }],
          {
            title:
              "ReqMd • 파일을 선택해 비교하거나 전체 적용하세요. Esc로 취소합니다.",
          },
        );
        if (!choice) return;
        if (choice.i < 0) break;
        const f = files[choice.i];
        const content = (s: string) => {
          const key = v.Uri.from({
            scheme: "reqmd-preview",
            path: "/" + randomUUID() + ".md",
          });
          virtual.set(key.toString(), s);
          keys.push(key.toString());
          return key;
        };
        await v.commands.executeCommand(
          "vscode.diff",
          content(f.before ?? ""),
          content(f.after),
          v.workspace.asRelativePath(uri(f.uri)) + " • ReqMd",
          { preview: true, preserveFocus: true },
        );
      }
      const latest = await this.ask<Delta[]>("reqmd/preview", params);
      if (JSON.stringify(files) !== JSON.stringify(latest))
        throw Error("검토 중 제안이 변경되었습니다. 다시 실행하세요.");
      const edit = new v.WorkspaceEdit();
      for (const f of files) {
        const u = uri(f.uri);
        if (
          v.workspace.getWorkspaceFolder(u)?.uri.toString() !==
          this.folder.uri.toString()
        )
          throw Error("Workspace mismatch");
        if (f.before === null) {
          edit.createFile(u, { overwrite: false, ignoreIfExists: false });
          edit.insert(u, new v.Position(0, 0), f.after);
        } else {
          const doc = await v.workspace.openTextDocument(u);
          if (normalize(doc.getText()) !== f.before)
            throw Error("검토 중 변경된 파일이 있습니다. 다시 실행하세요.");
          edit.replace(
            u,
            new v.Range(
              doc.positionAt(0),
              doc.positionAt(doc.getText().length),
            ),
            f.after,
          );
        }
      }
      if (!(await v.workspace.applyEdit(edit))) throw Error("편집 적용 실패");
      void v.window.showInformationMessage(
        "ReqMd • 변경안을 적용했습니다. 변경된 문서를 확인하고 저장하세요.",
      );
    } finally {
      this.pending = false;
      for (const k of keys) virtual.delete(k);
    }
  }
}

const tree: v.TreeDataProvider<Entry> = {
  onDidChangeTreeData: refresh.event,
  getTreeItem(e) {
    const t = new v.TreeItem(
      e.label,
      e.children
        ? v.TreeItemCollapsibleState.Collapsed
        : v.TreeItemCollapsibleState.None,
    );
    if (e.command) {
      t.command = e.command;
      t.iconPath = new v.ThemeIcon("tools");
    } else if (e.item) {
      t.iconPath = new v.ThemeIcon(
        e.item.kind === "helper" ? "symbol-variable" : "symbol-key",
      );
      t.description =
        e.item.title || String(e.item.neighbors.length) + " links";
      t.tooltip = e.item.id;
      t.command = { command: "reqmd.open", title: "Open", arguments: [e.item] };
    } else t.iconPath = new v.ThemeIcon("folder");
    return t;
  },
  getChildren(entry) {
    if (entry) return entry.children;
    if (!sessions.size)
      return [
        {
          label: "ReqMd 프로젝트 폴더를 열어 주세요.",
          command: { command: "vscode.openFolder", title: "폴더 열기" },
        },
      ];
    return [...sessions.values()].flatMap((s): Entry[] => [
      ...(s.error
        ? [
            { label: s.folder.name + " • 목록 오류 • " + s.error },
            {
              label: "목록 다시 불러오기",
              command: {
                title: "목록 다시 불러오기",
                command: "reqmd.refresh",
                arguments: [s.folder.uri.toString()],
              },
            },
          ]
        : []),
      ...(s.loaded
        ? [
            ...["identifier", "helper"].map((kind) => {
              const items = s.items.filter((n) => n.kind === kind);
              const paths = [...new Set(items.map((n) => n.path))].sort();
              return {
                label:
                  s.folder.name +
                  " • " +
                  (kind === "identifier" ? "요구사항" : "도움자") +
                  " (" +
                  items.length +
                  ")",
                children: paths.map((p) => ({
                  label: p,
                  children: items
                    .filter((n) => n.path === p)
                    .map((item) => ({ label: item.label, item })),
                })),
              };
            }),
          ]
        : s.error
          ? []
          : [{ label: s.folder.name + " • 목록 불러오는 중…" }]),
      {
        label: s.folder.name + " • 도구",
        children: [
          ["graph", "영향 그래프"],
          ["matrix", "추적성 매트릭스"],
          ["baseline", "Git 변경 영향"],
          ["update", "색인 변경 미리보기"],
          ["validate", "전체 검증"],
          ["move", "요구사항 이동"],
        ].map(([id, label]) => ({
          label,
          command: {
            title: label,
            command: "reqmd." + id,
            arguments: [s.folder.uri.toString()],
          },
        })),
      },
    ]);
  },
};
async function open(n: Item) {
  const { start, end } = n.location.range;
  await v.window.showTextDocument(uri(n.location.uri), {
    selection: new v.Range(
      start.line,
      start.character,
      end.line,
      end.character,
    ),
  });
}

async function panel(s: Session, mode: string, id?: string) {
  if (!(await s.reload())) return;
  if (mode === "graph" && !id) {
    id = (await s.choose())?.id;
    if (!id) return;
  }
  let git: ChangeSet | undefined;
  if (mode === "baseline") {
    const revision = await v.window.showInputBox({
      title: "Git 기준 커밋 또는 태그",
      value: "HEAD",
    });
    if (!revision) return;
    git = await v.window.withProgress(
      {
        location: v.ProgressLocation.Notification,
        title: "ReqMd • Git 변경 분석",
      },
      () => s.ask<ChangeSet>("reqmd/baseline", { revision }),
    );
  }
  const root = v.Uri.joinPath(context.extensionUri, "dist");
  const pane = v.window.createWebviewPanel(
    "reqmd." + mode,
    "ReqMd • " + mode,
    v.ViewColumn.Active,
    {
      enableScripts: true,
      localResourceRoots: [root],
      retainContextWhenHidden: true,
    },
  );
  const web = pane.webview;
  const nonce = randomUUID();
  const script = web.asWebviewUri(v.Uri.joinPath(root, "panel.js"));
  const nodes = [...s.items];
  pane.webview.onDidReceiveMessage(async (m) => {
    try {
      if (m.type === "ready") await web.postMessage({ nodes, id, mode, git });
      const n = nodes.find((x) => x.id === m.id);
      if (n && m.type === "open") await open(n);
      if (n && m.type === "graph") await panel(s, "graph", n.id);
      if (
        n &&
        m.type === "relation" &&
        nodes.some((x) => x.id === m.other && x.kind === n.kind)
      ) {
        await s.preview({ relation: [n.id, m.other], remove: !!m.remove });
        if (!(await s.reload())) return;
        nodes.splice(0, nodes.length, ...s.items);
        await web.postMessage({ nodes, id, mode, git });
      }
    } catch (e) {
      fail(e);
    }
  });
  web.html =
    '<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; script-src \'nonce-' +
    nonce +
    '\'"></head><body><main></main><script nonce="' +
    nonce +
    '" src="' +
    script +
    '"></script></body></html>';
}
async function run(command: string, arg?: string, id?: string) {
  const u =
    typeof arg === "string"
      ? uri(arg)
      : v.window.activeTextEditor?.document.uri;
  const folder =
    (u && v.workspace.getWorkspaceFolder(u)) ??
    (sessions.size === 1
      ? [...sessions.values()][0].folder
      : await v.window.showWorkspaceFolderPick());
  if (!folder) {
    if (!sessions.size)
      void v.window.showInformationMessage(
        "ReqMd 프로젝트 폴더를 열어 주세요.",
      );
    return;
  }
  const s = sessions.get(folder.uri.toString());
  if (!s) throw Error("로컬 작업 폴더를 여세요.");
  switch (command) {
    case "copyContext": {
      const item = await s.choose();
      if (!item) return;
      const snapshot = await s.ask<{ status: string }>("reqmd/taskContext", {
        selector: item.id,
      });
      if (snapshot.status !== "snapshot")
        throw Error("대상을 다시 확인하세요 • " + snapshot.status);
      await v.env.clipboard.writeText(JSON.stringify(snapshot));
      void v.window.showInformationMessage(
        "ReqMd • 본문과 검증 요약을 클립보드에 복사했습니다.",
      );
      return;
    }
    case "update":
      return s.preview();
    case "refresh":
      if (s.error && s.restartNeeded) {
        const key = folder.uri.toString();
        await s.dispose();
        if (sessions.get(key) !== s) return;
        const replacement = new Session(folder);
        replacement.items = s.items;
        replacement.loaded = s.loaded;
        sessions.set(key, replacement);
        refresh.fire();
        return;
      }
      return s.reload();
    case "validate": {
      const report = await s.ask<{
        errors: number;
        warnings: number;
        repairable: number;
        requirements: number;
      }>("reqmd/validate", { summary: true });
      const scope = report.requirements
        ? `요구사항 ${report.requirements}개`
        : "확인 가능한 요구사항이 없습니다. 폴더와 제목을 확인하세요.";
      const message = `ReqMd • ${scope} • 구조 검증 오류 ${report.errors}건 (자동 보정 대상 ${report.repairable}건), 경고 ${report.warnings}건`;
      if (!report.requirements || report.errors || report.warnings)
        void v.window.showWarningMessage(message);
      else void v.window.showInformationMessage(message);
      return v.commands.executeCommand("workbench.actions.view.problems");
    }
    case "move": {
      const item = await s.choose(true);
      if (!item) return;
      const dest = await v.window.showInputBox({
        title: "이동할 Markdown 파일 • 작업 폴더 기준 상대 경로",
        placeHolder: "sw/control/Control.md",
      });
      if (dest) return s.preview({ selector: item.id, destination: dest });
      return;
    }
    case "source": {
      const editor = v.window.activeTextEditor;
      if (
        editor &&
        v.workspace.getWorkspaceFolder(editor.document.uri) === s.folder
      ) {
        const hit = await s.ask<Item | null>("reqmd/source", {
          textDocument: { uri: editor.document.uri.toString() },
          position: editor.selection.active,
        });
        if (hit) return open(hit);
      }
      const n = await s.choose(true);
      if (n) return open(n);
      return;
    }
    default:
      return panel(s, command, id);
  }
}
function add(f: v.WorkspaceFolder) {
  if (f.uri.scheme === "file") sessions.set(f.uri.toString(), new Session(f));
}
export async function activate(ctx: v.ExtensionContext) {
  context = ctx;
  ctx.subscriptions.push(
    v.window.registerTreeDataProvider("reqmd.explorer", tree),
    v.workspace.registerTextDocumentContentProvider("reqmd-preview", {
      provideTextDocumentContent: (u) => virtual.get(u.toString()) ?? "",
    }),
    v.commands.registerCommand("reqmd.open", open),
    v.workspace.onDidSaveTextDocument((doc) => {
      const f = v.workspace.getWorkspaceFolder(doc.uri);
      if (
        f &&
        doc.languageId === "markdown" &&
        config(f).get("suggestOnSave") &&
        (/^#{1,6}\s+\[[^\]]+\]\(@\)/m.test(doc.getText()) ||
          ["@.md", "=.md"].includes(path.basename(doc.fileName)))
      )
        sessions.get(f.uri.toString())?.preview({}, true).catch(fail);
    }),
    v.workspace.onDidChangeWorkspaceFolders(async (e) => {
      for (const folder of e.removed) {
        const key = folder.uri.toString();
        await sessions.get(key)?.dispose();
        sessions.delete(key);
      }
      e.added.forEach(add);
      refresh.fire();
    }),
    v.workspace.onDidChangeConfiguration(async (e) => {
      if (!e.affectsConfiguration("reqmd")) return;
      await deactivate();
      v.workspace.workspaceFolders?.forEach(add);
      refresh.fire();
    }),
  );
  for (const name of [
    "copyContext",
    "graph",
    "matrix",
    "baseline",
    "validate",
    "move",
    "source",
    "update",
    "refresh",
  ])
    ctx.subscriptions.push(
      v.commands.registerCommand("reqmd." + name, (...args) =>
        run(name, ...args).catch(fail),
      ),
    );
  v.workspace.workspaceFolders?.forEach(add);
  return { sessions, tree };
}
export async function deactivate() {
  await Promise.all([...sessions.values()].map((s) => s.dispose()));
  sessions.clear();
}
