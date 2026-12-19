import * as v from "vscode";
import { LanguageClient } from "vscode-languageclient/node";

type Link = {
  section?: string;
  status?: string;
  version?: number;
  label: string;
  kind: string;
  uri: string;
  line: number;
};
type Info = {
  prodoc: boolean;
  links: Link[];
  sections: { id: string; title: string; start_line: number }[];
  diagnostics: {
    message: string;
    data: Record<string, unknown>;
    range: { start: { line: number } };
  }[];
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
  removed: string[];
  source_current: boolean;
  outside_changed: boolean;
  replacement_ready: boolean;
  replacement_pairs: string[];
  source_replacements: string[];
  input_sections: string[];
  finish_requirements: {
    modes: string[];
    min_citations: number;
    required_files: string[];
    citation_lines: Record<string, [number, number]>;
    required_citations: string[];
    evidence_lines: Record<string, Record<string, string>>;
    trace_outputs: string[];
  };
  affected_sections: string[];
  binding_delta: Record<string, { before: string[]; after: string[] }>;
  retired_ids: string[];
  route_delta: Record<string, { added: string[]; removed: string[] }>;
  related_inputs: {
    status: "current" | "stale" | "blocked";
    reason: string;
    uri?: string;
    source_lines?: Record<string, [number, number]>;
    input_sections: string[];
    id: number;
    source: string;
    direction: string;
    summary: string;
  }[];
  knowledge_delta: Record<string, unknown>;
  knowledge: Record<string, string>;
};
type State = {
  pending: number;
  drafts: Record<
    string,
    { id: number; source: string | null; direction: string }
  >;
  issues: Record<
    string,
    {
      rule: string;
      title: string;
      actual: string;
      steps: string[];
      stopIf: string;
      verify: string;
    }
  >;
  held: { id: number; target: string; review: string }[];
  task?: Task | null;
};
const names: Record<string, string> = {
  knowledge_files: "지식 근거",
  evidence: "섹션별 지식 ID",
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
let output: v.OutputChannel;
function displayDetails(message: string) {
  output.clear();
  output.appendLine(message);
  output.show(true);
}
async function error(e: unknown) {
  const msg = e instanceof Error ? e.message : String(e);
  const body = msg.includes("수정 순서")
    ? msg
    : msg +
      "\n\n다음 확인 · 현재 프로젝트 폴더와 문서를 확인하고 ‘ProDoc: 문서 다시 검사’를 실행하세요. 검토 상태가 바뀌었으면 ‘다음 검토 열기’에서 최신 작업 번호와 근거를 확인하세요.";
  const choice = await v.window.showErrorMessage(
    "ProDoc · " + body.split("\n")[0],
    "상세 및 수정 방법",
    "오류 복사",
  );
  if (choice === "상세 및 수정 방법") displayDetails(body);
  if (choice === "오류 복사") await v.env.clipboard.writeText(body);
}
class Session {
  client: LanguageClient;
  ready: Promise<void>;
  watcher: v.FileSystemWatcher;
  info?: Info;
  uri?: v.Uri;
  failure?: string;
  startup?: string;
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
    const pattern = new v.RelativePattern(folder, "**/*.{md,knowledge.jsonl}");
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
      this.startup = this.failure = [
        "[PD005 · python.start] ProDoc 언어 서버를 시작할 수 없습니다.",
        "프로젝트 · " + folder.uri.fsPath,
        "실행 파일 · " + python,
        "확인된 값 · " + String(e),
        "수정 순서",
        "1. 터미널에서 해당 Python 실행 파일의 --version 결과가 3.10 이상인지 확인하세요.",
        "2. VS Code 사용자 설정 prodoc.pythonPath에 Python 실행 파일의 전체 경로를 입력하세요. 폴더나 추가 인자는 제외하세요.",
        "3. ‘Developer: Reload Window’를 실행한 뒤 프로젝트 폴더의 Markdown을 여세요.",
        "재검증 · ProDoc 문서 다시 검사에서 작성 기준과 본문 섹션을 확인하세요. 기존 .prodoc 상태는 보존하세요.",
      ].join("\n");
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
      if (ticket === this.generation) this.failure = this.startup ?? String(e);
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
        {
          ...command(
            "검사 오류 · " + this.failure.split("\n")[0],
            "prodoc.diagnostics",
            this.folder.uri,
          ),
          tooltip: this.failure,
        },
        command("다시 검사", "prodoc.refresh", this.folder.uri),
      );
    if (this.note) rows.push({ label: this.note });
    const task = this.state?.task;
    if (this.state)
      rows.push({
        label:
          "대기 " + this.state.pending + " · 보류 " + this.state.held.length,
      });
    for (const [target, draft] of Object.entries(this.state?.drafts ?? {})) {
      rows.push({
        ...jump(
          "초안 #" +
            draft.id +
            " · " +
            (draft.source ?? "직접 검토") +
            " → " +
            target,
          v.Uri.joinPath(this.folder.uri, target),
          0,
        ),
        tooltip:
          "이 초안은 해당 검토에서만 확정할 수 있습니다. 입력 오류를 복구하고 다음 검토에서 원래 번호를 확인하세요. 보류했다면 같은 번호로 재개하세요.",
      });
    }
    for (const [name, issue] of Object.entries(this.state?.issues ?? {}))
      rows.push({
        ...jump(
          "검토 차단 · " +
            name +
            " · " +
            (issue.rule === "workflow.history" ? issue.actual : issue.title),
          v.Uri.joinPath(this.folder.uri, name),
          0,
        ),
        tooltip: [
          issue.title,
          issue.actual,
          ...issue.steps,
          issue.stopIf,
          issue.verify,
        ].join("\n"),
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
        ...task.removed.map((id) => ({ label: "사라진 ID · " + id })),
        ...task.replacement_pairs.map((pair) => ({
          label:
            (task.replacement_ready ? "대응 재확인 · " : "만료된 대응 · ") +
            pair,
        })),
        ...task.source_replacements.map((pair) => ({
          label: "입력 문서 ID 이관 · " + pair,
        })),
        ...task.affected_sections.map((id) => ({
          label: task.binding_delta[id]
            ? "근거 교체 · " +
              id +
              " · " +
              (task.binding_delta[id].before.join(", ") || "없음") +
              " → " +
              (task.binding_delta[id].after.join(", ") || "없음")
            : "근거 변경 영향 · " + id,
        })),
        ...task.retired_ids.map((id) => ({
          label: "폐기 · " + id + " · 대체 근거 검토 필요",
        })),
        ...task.related_inputs.map((i): Entry => {
          const status = { current: "현행", stale: "만료", blocked: "차단" }[
            i.status
          ];
          const label =
            status +
            " · 같은 대상 #" +
            i.id +
            " · " +
            i.source +
            " · " +
            names[i.direction];
          const tooltip =
            i.reason +
            " · " +
            i.input_sections.join(", ") +
            "\n" +
            (i.status === "current"
              ? i.summary
              : "현재 검토의 근거로 사용하지 마세요. 원래 경로에서 재검토하세요.");
          const children: Entry[] = [];
          if (i.status === "current" && i.uri) {
            for (const [id, [line]] of Object.entries(i.source_lines ?? {}))
              children.push(jump(id, v.Uri.parse(i.uri), line - 1));
          }
          return children.length
            ? { label, tooltip, children }
            : { label, tooltip };
        }),
        ...Object.entries(task.route_delta).flatMap(([direction, r]) => [
          ...r.added.map((t) => ({ label: names[direction] + " 추가 · " + t })),
          ...r.removed.map((t) => ({
            label: names[direction] + " 제거 · " + t,
          })),
        ]),
        ...task.finish_requirements.required_citations.map((c) => ({
          label: "필수 인용 · " + c,
        })),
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
      command("지식·본문 변경 영향 검사", "prodoc.scan", this.folder.uri),
      command("다음 검토 열기", "prodoc.next", this.folder.uri),
    );
    const doc = this.info;
    if (!doc?.prodoc || !this.uri)
      return [...rows, { label: "reqmd_prodoc 머리말이 있는 문서를 여세요." }];
    const uri = this.uri;
    if (doc.diagnostics.length) {
      rows.push(
        command(
          "오류 상세 및 수정 가이드 (" + doc.diagnostics.length + ")",
          "prodoc.diagnostics",
          this.folder.uri,
        ),
      );
      for (const diag of doc.diagnostics) {
        const line = diag.range.start.line;
        rows.push({
          ...jump(line + 1 + "행 · " + diag.message.split("\n")[0], uri, line),
          tooltip: diag.message,
        });
      }
    }
    for (const k of Object.keys(names)) {
      const links = doc.links.filter((l) => l.kind === k);
      if (links.length)
        rows.push({
          label: names[k] + " (" + links.length + ")",
          children: links.map((l) =>
            jump(
              l.status
                ? l.section +
                    " → " +
                    l.label +
                    " · v" +
                    l.version +
                    " · " +
                    (l.status === "retired" ? "폐기" : "승인")
                : l.label,
              v.Uri.parse(l.uri),
              l.line,
            ),
          ),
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
  if (
    mode === "review" &&
    task.removed.length &&
    task.changed.length &&
    task.source_current &&
    !task.outside_changed
  ) {
    const pairs = await v.window.showInputBox({
      title: "ID 이관 보류 · 대응 미확정 시 비워 두세요",
      prompt:
        "이전ID=현재ID를 쉼표로 구분 · 이전 " +
        task.removed.join(", ") +
        " · 변경 " +
        task.changed.join(", "),
      validateInput(value) {
        if (!value.trim()) return;
        const seen = new Set<string>(),
          covered = new Set<string>();
        for (const entry of value.split(",")) {
          const pair = entry.trim(),
            [old, current, ...extra] = pair.split("=");
          if (
            extra.length ||
            !task.removed.includes(old) ||
            !task.changed.includes(current) ||
            seen.has(pair)
          )
            return "누락·중복 또는 잘못된 대응 · " + pair;
          seen.add(pair);
          covered.add(old);
        }
        const missing = task.removed.filter((id) => !covered.has(id));
        return missing.length
          ? "이전 ID 대응 누락 · " + missing.join(", ")
          : undefined;
      },
    });
    if (pairs === undefined) return;
    params.replace = pairs.trim() ? pairs.split(",").map((v) => v.trim()) : [];
  }
  if (mode === "changed" && task.replacement_ready) {
    const confirm = await v.window.showWarningMessage(
      "ID 이관 · " + task.replacement_pairs.join(", "),
      {
        modal: true,
        detail:
          "기존 제약·안전 조건, 승인 근거, 색인과 참조 갱신을 모두 확인했을 때만 확정하세요.",
      },
      "이관 확인",
    );
    if (confirm !== "이관 확인") return;
    params.confirmReplacement = true;
  }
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
            "개 인용 · 같은 파일의 여러 줄은 파일 선택 후 입력하세요.",
        },
      );
      if (!selected) return;
      const missing = rules.required_files.filter(
        (f) => !selected.some((i) => i.label === f),
      );
      if (missing.length || (rules.min_citations > 0 && !selected.length))
        throw Error(
          missing.length
            ? "누락된 필수 근거 · " + missing.join(", ")
            : "근거 파일을 한 개 이상 선택하세요.",
        );
      params.cite = [];
      for (const { label } of selected) {
        const [lo, hi] = rules.citation_lines[label];
        const permitted = rules.evidence_lines[label];
        const required = rules.required_citations
          .filter((c) => c.slice(0, c.lastIndexOf("#")) === label)
          .map((c) => c.slice(c.lastIndexOf("#") + 1));
        const numbers = await v.window.showInputBox({
          title: label,
          prompt: permitted
            ? "현행 ID와 줄 · " +
              Object.entries(permitted)
                .map(([line, id]) => id + "=" + line)
                .join(", ") +
              " · 필수 줄 " +
              (required.join(", ") || "없음") +
              " · 확인한 줄 번호를 쉼표로 구분"
            : hi
              ? "근거 줄 번호 " + lo + "~" + hi + " · 여러 줄은 쉼표로 구분"
              : "빈 파일 또는 바이너리 전체를 확인했다면 0을 입력하세요.",
          validateInput: (value) =>
            required.every((n) =>
              value
                .split(",")
                .map((x) => x.trim())
                .includes(n),
            ) &&
            value
              .split(",")
              .every(
                (n) =>
                  /^\d+$/.test(n.trim()) &&
                  Number(n) >= lo &&
                  Number(n) <= hi &&
                  (!permitted || !!permitted[n.trim()]),
              )
              ? undefined
              : permitted
                ? "현재 적용되는 ID의 줄 번호와 필수 줄을 확인하세요."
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
          : paths.length && !params.cite?.length
            ? "인용 생략 시 실제 추적 관계 필수"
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
  if (["refresh", "copy", "diagnostics", "copyFirst"].includes(op)) {
    if (s.startup) {
      displayDetails(s.startup);
      return;
    }
    const target = uri
      ? s.uri
      : active?.scheme === "file" && session(active) === s
        ? active
        : s.uri;
    if (!target) throw Error("분석할 프로젝트의 Markdown 문서를 먼저 여세요.");
    await s.inspect(target);
    if (s.failure) {
      displayDetails(s.failure);
      return;
    }
    const info = s.info;
    if (!info || s.uri?.toString() !== target.toString()) return;
    if (op === "copy")
      await v.env.clipboard.writeText(JSON.stringify(info, null, 2));
    if (op === "copyFirst" || op === "diagnostics") {
      const problems = info.diagnostics;
      const detail = problems.length
        ? problems
            .map(
              (d, i) =>
                "[" + (i + 1) + "/" + problems.length + "] " + d.message,
            )
            .join("\n\n")
        : info.prodoc
          ? "현재 문서의 구조 검사에서 오류가 없습니다. 근거의 의미와 적용 범위는 별도로 확인하세요."
          : "일반 Markdown입니다. 최상위 reqmd_prodoc 선언이 없어 검사를 적용하지 않았습니다.";
      if (op === "copyFirst" && problems.length) {
        await v.env.clipboard.writeText(
          JSON.stringify(
            { count: problems.length, first: problems[0].data },
            null,
            2,
          ),
        );
        void v.window.showInformationMessage(
          "ProDoc · 첫 오류의 근거와 수정 단계를 복사했습니다.",
        );
      } else
        displayDetails(
          target.fsPath +
            "\n검사 시점의 결과입니다. 수정 후 다시 실행하세요.\n\n" +
            detail,
        );
      return detail;
    }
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
  output = v.window.createOutputChannel("ProDoc · 오류 상세 및 수정 가이드");
  context.subscriptions.push(output);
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
        const active = v.window.activeTextEditor?.document;
        if (active?.languageId === "markdown" && session(active.uri) === s)
          s.schedule(active.uri);
        else if (s.uri) s.schedule(s.uri);
      }
    }),
  );
  for (const op of [
    "refresh",
    "diagnostics",
    "copyFirst",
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
