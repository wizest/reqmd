import * as v from "vscode";
import { LanguageClient } from "vscode-languageclient/node";

type Link = { label: string; kind: string; uri: string; line: number };
type Info = {
  prodoc: boolean;
  links: Link[];
  sections: { id: string; title: string; start_line: number }[];
  diagnostics: { message: string; range: { start: { line: number } } }[];
};
type Entry = {
  label: string;
  command?: v.Command;
  children?: Entry[];
  tooltip?: string;
};
type Task = {
  id: number;
  token: string;
  target: string;
  direction: string;
  summary: string;
  guide: string;
  changed: string[];
  input_sections: string[];
  finish_requirements: {
    modes: string[];
    min_citations: number;
    required_files: string[];
    citation_lines: Record<string, [number, number]>;
    trace_outputs: string[];
  };
  knowledge_delta: Record<string, unknown>;
  knowledge: Record<string, string>;
};
type State = {
  pending: number;
  held: { id: number; target: string; review: string }[];
  task?: Task | null;
};
const names: Record<string, string> = {
  knowledge_files: "지식 근거",
  criterion: "작성 기준 원문",
  requirement_specs: "기준 색인",
  upstream: "상위 · 추상화",
  downstream: "하위 · 구체화",
  lateral: "동급 · 정합성",
  self: "직접 검토",
};
const changed = new v.EventEmitter<void>();
const sessions = new Map<string, Session>();
function command(label: string, id: string, ...args: unknown[]): Entry {
  return { label, command: { title: label, command: id, arguments: args } };
}
function jump(label: string, uri: v.Uri, line: number) {
  return command(label, "vscode.open", uri, {
    selection: new v.Range(line, 0, line, 0),
  });
}
const error = (e: unknown) =>
  v.window.showErrorMessage("ProDoc · " + String(e));
class Session {
  client: LanguageClient;
  ready: Promise<void>;
  watcher: v.FileSystemWatcher;
  info?: Info;
  uri?: v.Uri;
  failure?: string;
  generation = 0;
  state?: State;
  note?: string;
  timer?: ReturnType<typeof setTimeout>;
  constructor(
    readonly folder: v.WorkspaceFolder,
    context: v.ExtensionContext,
  ) {
    const python =
      v.workspace
        .getConfiguration("prodoc", folder.uri)
        .get<string>("pythonPath") ||
      (process.platform === "win32" ? "python" : "python3");
    const pattern = new v.RelativePattern(folder, "**/*.md");
    this.watcher = v.workspace.createFileSystemWatcher(pattern);
    this.client = new LanguageClient(
      "prodoc",
      "ProDoc · " + folder.name,
      {
        command: python,
        args: ["-I", "-B", context.asAbsolutePath("dist/server/prodoc_lsp.py")],
        options: { cwd: context.extensionPath },
      },
      {
        workspaceFolder: folder,
        documentSelector: [
          {
            scheme: "file",
            language: "markdown",
            pattern: folder.uri.fsPath.replace(/\\/g, "/") + "/**/*.md",
          },
        ],
        synchronize: { fileEvents: this.watcher },
      },
    );
    this.ready = this.client.start();
    this.ready.catch((e) => {
      this.failure =
        String(e) + " · Python 3.10 이상과 prodoc.pythonPath를 확인하세요.";
      changed.fire();
    });
  }
  async ask<T>(method: string, params: object) {
    await this.ready;
    return this.client.sendRequest<T>(method, params);
  }
  async inspect(uri: v.Uri) {
    const ticket = ++this.generation;
    if (this.uri?.toString() !== uri.toString()) this.info = undefined;
    this.uri = uri;
    try {
      const result = await this.ask<Info>("prodoc/inspect", {
        textDocument: { uri: uri.toString() },
      });
      if (ticket !== this.generation) return;
      if (
        !result ||
        ![result.links, result.sections, result.diagnostics].every(
          Array.isArray,
        )
      )
        throw Error("문서 분석 응답이 올바르지 않습니다.");
      this.info = result;
      this.failure = undefined;
    } catch (e) {
      if (ticket === this.generation) this.failure = String(e);
    }
    changed.fire();
  }
  schedule(uri: v.Uri) {
    clearTimeout(this.timer);
    ++this.generation;
    this.timer = setTimeout(() => void this.inspect(uri), 250);
  }
  async workflow(op: string, params: object = {}) {
    const dirtyUris =
      op === "history"
        ? []
        : v.workspace.textDocuments
            .filter((d) => d.isDirty && d.uri.scheme === "file")
            .map((d) => d.uri.toString());
    const data = await this.ask<any>("prodoc/workflow", {
      command: op,
      ...params,
      dirtyUris,
    });
    if (!data || typeof data !== "object")
      throw Error("작업 응답을 확인할 수 없습니다. 다음 검토를 다시 여세요.");
    if (op !== "history") {
      if (typeof data.pending === "number" && Array.isArray(data.held))
        this.state = data;
      else this.state = undefined;
      this.note =
        op === "init"
          ? "기준선 등록 · " + data.initialized + "개 문서"
          : undefined;
      changed.fire();
    }
    return data;
  }
  rows(): Entry[] {
    const rows: Entry[] = [];
    if (this.failure)
      rows.push(
        { label: "검사 오류 · " + this.failure },
        command("다시 검사", "prodoc.refresh", this.folder.uri),
      );
    if (this.note) rows.push({ label: this.note });
    const task = this.state?.task;
    if (this.state)
      rows.push({
        label:
          "대기 " + this.state.pending + " · 보류 " + this.state.held.length,
      });
    if (task) {
      rows.push(
        jump(
          (names[task.direction] || task.direction) + " · " + task.target,
          v.Uri.joinPath(this.folder.uri, task.target),
          0,
        ),
        { label: task.summary, tooltip: task.guide },
        { label: task.guide, tooltip: task.guide },
        command("검토 결과 기록", "prodoc.finish", this.folder.uri),
      );
    }
    for (const h of this.state?.held ?? [])
      rows.push(
        command(
          "보류 #" + h.id + " · " + h.target + " · " + h.review,
          "prodoc.resume",
          this.folder.uri,
          h.id,
        ),
      );
    rows.push(
      command("지식 변경 영향 검사", "prodoc.scan", this.folder.uri),
      command("다음 검토 열기", "prodoc.next", this.folder.uri),
    );
    const doc = this.info;
    if (!doc?.prodoc || !this.uri)
      return [...rows, { label: "reqmd_prodoc 머리말이 있는 문서를 여세요." }];
    const uri = this.uri;
    for (const diag of doc.diagnostics)
      rows.push(jump(diag.message.split("\n")[0], uri, diag.range.start.line));
    for (const k of Object.keys(names)) {
      const links = doc.links.filter((l) => l.kind === k);
      if (links.length)
        rows.push({
          label: names[k] + " (" + links.length + ")",
          children: links.map((l) => jump(l.label, v.Uri.parse(l.uri), l.line)),
        });
    }
    rows.push({
      label: "본문 섹션 (" + doc.sections.length + ")",
      children: doc.sections.map((s) =>
        jump(s.id + " · " + s.title, uri, s.start_line - 1),
      ),
    });
    return rows;
  }
  async dispose() {
    clearTimeout(this.timer);
    this.generation++;
    this.watcher.dispose();
    await this.client.stop();
  }
}
const session = (uri?: v.Uri) => {
  const folder = uri && v.workspace.getWorkspaceFolder(uri);
  return folder ? sessions.get(folder.uri.toString()) : undefined;
};
const tree: v.TreeDataProvider<Entry> = {
  onDidChangeTreeData: changed.event,
  getTreeItem(e) {
    const item = new v.TreeItem(
      e.label,
      e.children?.length
        ? v.TreeItemCollapsibleState.Collapsed
        : v.TreeItemCollapsibleState.None,
    );
    item.command = e.command;
    item.tooltip = e.tooltip || e.label;
    return item;
  },
  getChildren(e) {
    if (e) return e.children ?? [];
    if (!sessions.size)
      return [command("ProDoc 프로젝트 폴더 열기", "vscode.openFolder")];
    return [...sessions.values()].flatMap((s) =>
      sessions.size === 1
        ? s.rows()
        : [{ label: s.folder.name, children: s.rows() }],
    );
  },
};
async function finish(s: Session) {
  const task = s.state?.task;
  if (!task) throw Error("먼저 ‘다음 검토 열기’로 최신 변경을 확인하세요.");
  const rules = task.finish_requirements;
  const mode = await v.window.showQuickPick(rules.modes, {
    title: task.target + " · 변경 " + (task.changed.join(", ") || "없음"),
    placeHolder: "review는 보류, superseded는 만료된 입력을 재검토합니다.",
  });
  if (!mode) return;
  const summary = await v.window.showInputBox({
    prompt: "판단 근거 또는 보류 사유",
  });
  if (!summary) return;
  const params: any = { mode, summary, token: task.token };
  if (mode === "changed" || mode === "unchanged") {
    const paths = Object.keys(rules.citation_lines);
    if (paths.length) {
      const selected = await v.window.showQuickPick(
        paths.map((label) => ({
          label,
          picked: rules.required_files.includes(label),
          description: rules.required_files.includes(label)
            ? "갱신된 필수 근거"
            : "선택 근거",
        })),
        {
          canPickMany: true,
          title: "직접 확인한 근거 파일 선택",
          placeHolder:
            "최소 " +
            rules.min_citations +
            "개 · 판단이 어려우면 review로 보류하세요.",
        },
      );
      if (!selected) return;
      const missing = rules.required_files.filter(
        (f) => !selected.some((i) => i.label === f),
      );
      if (missing.length || selected.length < rules.min_citations)
        throw Error(
          missing.length
            ? "누락된 필수 근거 · " + missing.join(", ")
            : "근거 파일을 한 개 이상 선택하세요.",
        );
      params.cite = [];
      for (const { label } of selected) {
        const [lo, hi] = rules.citation_lines[label];
        const numbers = await v.window.showInputBox({
          title: label,
          prompt: hi
            ? "근거 줄 번호 " + lo + "~" + hi + " · 여러 줄은 쉼표로 구분"
            : "빈 파일 또는 바이너리 전체를 확인했다면 0을 입력하세요.",
          validateInput: (value) =>
            value
              .split(",")
              .every(
                (n) =>
                  /^\d+$/.test(n.trim()) && Number(n) >= lo && Number(n) <= hi,
              )
              ? undefined
              : "유효한 줄 번호 " + lo + "~" + hi + "를 입력하세요.",
        });
        if (numbers === undefined) return;
        for (const n of numbers.split(","))
          params.cite.push(label + "#" + n.trim());
      }
    }
    if (task.input_sections.length) {
      const trace = await v.window.showInputBox({
        title: rules.trace_outputs.length
          ? "필수 출력 · " + rules.trace_outputs.join(", ")
          : "추적 관계 (선택)",
        prompt:
          "입력ID=출력ID를 쉼표로 구분 · 입력 " +
          task.input_sections.join(", "),
      });
      if (trace === undefined) return;
      params.trace = trace
        .split(",")
        .map((x) => x.trim())
        .filter(Boolean);
    }
  }
  return s.workflow("finish", params);
}
async function run(op: string, uri?: v.Uri, id?: number) {
  const active = v.window.activeTextEditor?.document.uri;
  const s =
    session(uri || active) ??
    (sessions.size === 1 ? [...sessions.values()][0] : undefined);
  if (!s) throw Error("ProDoc 프로젝트 폴더의 문서를 열어 주세요.");
  if (op === "refresh" || op === "copy") {
    const target = uri ? s.uri : (active ?? s.uri);
    if (!target) return;
    await s.inspect(target);
    if (op === "copy" && s.info && !s.failure)
      await v.env.clipboard.writeText(JSON.stringify(s.info, null, 2));
    return;
  }
  let data;
  if (op === "init") {
    if (
      (await v.window.showWarningMessage(
        "현재 저장된 문서와 지식을 최초 기준선으로 등록합니다. " +
          s.folder.uri.fsPath,
        { modal: true },
        "등록",
      )) !== "등록"
    )
      return;
    data = await s.workflow("init");
  } else if (op === "start") {
    if (!active || session(active) !== s)
      throw Error("프로젝트의 ProDoc 문서를 먼저 여세요.");
    const summary = await v.window.showInputBox({
      prompt: "이 문서의 변경 목적",
    });
    if (!summary) return;
    data = await s.workflow(op, {
      document: v.workspace.asRelativePath(active, false),
      summary,
    });
  } else if (op === "resume") {
    const value = id ?? (await v.window.showInputBox({ prompt: "보류 번호" }));
    if (!value) return;
    await s.workflow(op, { id: value });
    data = await s.workflow("next");
  } else if (op === "finish") data = await finish(s);
  else data = await s.workflow(op);
  if (!data) return;
  if (data.task)
    await v.window.showTextDocument(
      v.Uri.joinPath(s.folder.uri, data.task.target),
    );
  if (op === "history" || op === "scan" || data.task) {
    const report = await v.workspace.openTextDocument({
      language: "json",
      content: JSON.stringify(data, null, 2),
    });
    await v.window.showTextDocument(report, {
      viewColumn: v.ViewColumn.Beside,
      preserveFocus: true,
      preview: true,
    });
  } else
    void v.window.showInformationMessage(
      "ProDoc · " +
        (s.note ??
          "대기 " +
            (data.pending ?? 0) +
            " · 보류 " +
            (data.held?.length ?? 0)),
    );
  return data;
}
export function activate(context: v.ExtensionContext) {
  function add(folder: v.WorkspaceFolder) {
    sessions.set(folder.uri.toString(), new Session(folder, context));
  }
  for (const f of v.workspace.workspaceFolders ?? []) add(f);
  const show = (editor?: v.TextEditor) => {
    if (editor?.document.languageId === "markdown")
      session(editor.document.uri)?.schedule(editor.document.uri);
  };
  context.subscriptions.push(
    v.window.registerTreeDataProvider("prodoc.inspector", tree),
    v.window.onDidChangeActiveTextEditor(show),
    v.workspace.onDidChangeWorkspaceFolders((e) => {
      for (const f of e.removed) {
        const key = f.uri.toString();
        sessions.get(key)?.dispose().catch(error);
        sessions.delete(key);
      }
      for (const f of e.added) add(f);
      show(v.window.activeTextEditor);
      changed.fire();
    }),
    v.workspace.onDidChangeTextDocument((e) => {
      if (e.document === v.window.activeTextEditor?.document)
        show(v.window.activeTextEditor);
    }),
    v.workspace.onDidSaveTextDocument((d) => {
      for (const s of sessions.values()) {
        if (
          s.info?.links.some(
            (l) =>
              l.kind === "knowledge_files" &&
              v.Uri.parse(l.uri).fsPath === d.uri.fsPath,
          )
        ) {
          s.note = "지식 파일 저장됨 · 영향 검사를 실행하세요.";
          changed.fire();
        }
        if (s.uri) s.schedule(s.uri);
      }
    }),
  );
  for (const op of [
    "refresh",
    "init",
    "scan",
    "start",
    "next",
    "finish",
    "resume",
    "history",
    "copy",
  ])
    context.subscriptions.push(
      v.commands.registerCommand("prodoc." + op, (uri, id) =>
        run(op, uri, id).catch(error),
      ),
    );
  show(v.window.activeTextEditor);
  return { sessions, tree };
}
export async function deactivate() {
  await Promise.all([...sessions.values()].map((s) => s.dispose()));
  sessions.clear();
}
