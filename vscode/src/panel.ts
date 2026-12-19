import type { ChangeSet, Item } from "./extension";
declare function acquireVsCodeApi(): { postMessage: (m: unknown) => void };
const api = acquireVsCodeApi();
const root = document.querySelector("main")!;
const css = document.createElement("style");
css.textContent = `
body{padding:24px;background:var(--vscode-editor-background);color:var(--vscode-foreground)}
main{max-width:1560px;margin:auto}h1{font-size:24px;font-weight:600;letter-spacing:-.6px;margin:8px 0}
h2{font-size:15px;margin:22px 0 12px}small,.muted{color:var(--vscode-descriptionForeground)}
.eyebrow{font:600 11px var(--vscode-editor-font-family);letter-spacing:2px;color:var(--vscode-textLink-foreground)}
.controls{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:16px 0}
select,input,button{max-width:340px;font:inherit;border-radius:4px;padding:7px 10px;color:var(--vscode-input-foreground);background:var(--vscode-input-background);border:1px solid var(--vscode-panel-border)}
button{cursor:pointer;background:transparent;color:var(--vscode-textLink-foreground)}
button:hover{background:var(--vscode-list-hoverBackground)}.scroll{overflow:auto;max-height:67vh;position:relative;border:1px solid var(--vscode-panel-border);border-radius:7px}
table{border-collapse:separate;border-spacing:0;font-size:12px;width:100%}
td,th{padding:7px;border-bottom:1px solid var(--vscode-panel-border);white-space:nowrap;text-align:center}
th{position:sticky;top:0;background:var(--vscode-editor-background);z-index:2}
td:first-child, th:first-child{position:sticky;left:0;text-align:left;background:var(--vscode-editor-background);z-index:1}
th:first-child{z-index:3}td button,th button{border:none} .linked{background:var(--vscode-diffEditor-insertedLineBackground)}
tr:hover td{background-color:var(--vscode-list-hoverBackground)}
.canvas{position:relative;background-image:radial-gradient(var(--vscode-panel-border) 1px,transparent 1px);background-size:18px 18px}
.card{position:absolute;width:230px;text-align:left;height:60px;background:var(--vscode-editor-background);border-left:3px solid var(--vscode-charts-blue);overflow:hidden;white-space:nowrap;text-overflow:ellipsis;font-weight:600}
.card.helper{border-left-color:var(--vscode-charts-yellow)}.card.active{border-color:var(--vscode-focusBorder);background:var(--vscode-editor-selectionBackground)}
.card small{display:block;font-weight:400;margin-bottom:5px}
svg{position:absolute;inset:0}path{stroke:var(--vscode-descriptionForeground);opacity:.5;fill:none}
.stats{display:flex;gap:32px;padding:18px 0;border-block:1px solid var(--vscode-panel-border);margin:20px 0}
strong{font-size:21px;display:block}p{line-height:1.6}code{overflow-wrap:anywhere}
`;
document.head.append(css);
function el<T extends keyof HTMLElementTagNameMap>(
  tag: T,
  parent: Element,
  text = "",
  cls = "",
) {
  const x = document.createElement(tag);
  x.textContent = text;
  x.className = cls;
  parent.append(x);
  return x;
}
function button(parent: Element, label: string, run: () => void) {
  const b = el("button", parent, label);
  b.onclick = run;
  return b;
}
function select(
  parent: Element,
  choices: [string, string][],
  initial: string,
  run: () => void,
) {
  const s = el("select", parent);
  for (const [value, label] of choices) el("option", s, label).value = value;
  s.value = initial;
  s.onchange = run;
  return s;
}
function open(id: string) {
  api.postMessage({ type: "open", id });
}
function stats(parent: Element, values: Record<string, number>) {
  const row = el("div", parent, "", "stats");
  for (const [name, count] of Object.entries(values)) {
    const x = el("div", row);
    el("strong", x, String(count));
    el("small", x, name);
  }
}
function graph(nodes: Item[], start: string) {
  const map = new Map(nodes.map((n) => [n.id, n]));
  const bar = el("div", root, "", "controls");
  const focus = select(
    bar,
    nodes.map((n) => [n.id, n.label + " · " + n.path]),
    start,
    draw,
  );
  const depth = select(
    bar,
    [
      ["1", "직접 연결"],
      ["2", "2단계"],
      ["Infinity", "전체 연결"],
    ],
    "2",
    draw,
  );
  const filter = el("input", bar);
  filter.placeholder = "이름 또는 경로 검색";
  filter.oninput = draw;
  button(bar, "원문 열기", () => open(focus.value));
  const detail = el("div", root);
  function draw() {
    detail.replaceChildren();
    const base = map.get(focus.value);
    if (!base) return;
    const distance = new Map([[base.id, 0]]);
    for (const [id, d] of distance)
      if (d < +depth.value)
        for (const other of map.get(id)?.neighbors || [])
          if (!distance.has(other) && map.has(other))
            distance.set(other, d + 1);
    const controls = el("div", detail, "", "controls");
    const options = nodes.filter(
      (n) => n.kind === base.kind && n.id !== base.id,
    );
    if (options.length) {
      const other = select(
        controls,
        options.map((n) => [
          n.id,
          (base.neighbors.includes(n.id) ? "● " : "") +
            n.label +
            " · " +
            n.path,
        ]),
        options[0].id,
        () => {},
      );
      button(controls, "관계 변경 미리보기", () =>
        api.postMessage({
          type: "relation",
          id: base.id,
          other: other.value,
          remove: base.neighbors.includes(other.value),
        }),
      );
      el(
        "small",
        controls,
        "● 연결됨 · 선택하면 기존 관계 삭제 또는 신규 연결을 제안합니다.",
      );
    }
    const coords = new Map<string, [number, number]>(),
      sizes: number[] = [];
    for (const [id, d] of distance) {
      if (d && !id.toLowerCase().includes(filter.value.toLowerCase())) continue;
      sizes[d] = (sizes[d] || 0) + 1;
      coords.set(id, [22 + 300 * d, 22 + 78 * (sizes[d] - 1)]);
    }
    el(
      "p",
      detail,
      "표시 " +
        coords.size +
        "개 · 파랑은 요구사항, 노랑은 도움자입니다. 항목을 누르면 중심이 바뀝니다.",
      "muted",
    );
    const wrap = el("div", detail, "", "scroll"),
      canvas = el("div", wrap, "", "canvas");
    canvas.style.width = 300 * sizes.length + "px";
    canvas.style.height =
      44 + 78 * Math.max(...sizes.map((x) => x || 0).filter(Boolean)) + "px";
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("width", "100%");
    svg.setAttribute("height", "100%");
    canvas.append(svg);
    for (const [id, [x, y]] of coords) {
      const n = map.get(id)!;
      for (const other of n.neighbors) {
        if (!coords.has(other) || id >= other) continue;
        const [a, b] = coords.get(other)!;
        const x1 = x + (a >= x ? 230 : 0),
          x2 = a + (x >= a ? 230 : 0),
          mid = x === a ? x + 278 : (x1 + x2) / 2;
        const line = document.createElementNS(ns, "path");
        line.setAttribute(
          "d",
          `M${x1},${y + 30} C${mid},${y + 30} ${mid},${b + 30} ${x2},${b + 30}`,
        );
        svg.append(line);
      }
      const btn = button(canvas, "", () => {
        focus.value = id;
        draw();
      });
      btn.className = "card " + n.kind + (id === base.id ? " active" : "");
      btn.style.left = x + "px";
      btn.style.top = y + "px";
      btn.title = n.title || id;
      el("small", btn, distance.get(id) + "단계 · " + n.path);
      btn.append(n.label);
    }
  }
  draw();
}
function matrix(nodes: Item[]) {
  const ids = nodes.filter((n) => n.kind === "identifier");
  const paths = [...new Set(ids.map((n) => n.path))].sort();
  if (!paths.length) {
    el("p", root, "표시할 요구사항이 없습니다.");
    return;
  }
  const bar = el("div", root, "", "controls");
  el("span", bar, "행");
  const a = select(
    bar,
    paths.map((p) => [p, p]),
    paths[0],
    draw,
  );
  el("span", bar, "열");
  const b = select(
    bar,
    paths.map((p) => [p, p]),
    paths[1] || paths[0],
    draw,
  );
  const only = el("input", bar);
  only.type = "checkbox";
  only.onchange = draw;
  el("span", bar, "미연결만");
  const page = el("input", bar);
  page.type = "number";
  page.min = "1";
  page.value = "1";
  page.style.width = "54px";
  page.onchange = draw;
  const total = el("small", bar);
  const body = el("div", root);
  function draw() {
    body.replaceChildren();
    const rows = ids.filter((n) => n.path === a.value),
      all = ids.filter((n) => n.path === b.value);
    const max = Math.max(1, Math.ceil(all.length / 30));
    page.max = String(max);
    page.value = String(
      Math.max(1, Math.min(max, Math.floor(Number(page.value) || 1))),
    );
    total.textContent = "/ " + max + " 열 페이지";
    const start = (Number(page.value) - 1) * 30;
    const cols = all.slice(start, start + 30);
    const set = new Set(all.map((n) => n.id));
    const linked = (n: Item) => n.neighbors.some((x) => set.has(x));
    const count = rows.filter(linked).length;
    stats(body, {
      "행 요구사항": rows.length,
      "직접 연결": count,
      미연결: rows.length - count,
      "연결률 (%)": Math.round((100 * count) / rows.length),
    });
    const table = el("table", el("div", body, "", "scroll"));
    const header = el("tr", table);
    el("th", header, "요구사항");
    for (const n of cols) button(el("th", header), n.label, () => open(n.id));
    for (const n of rows) {
      if (only.checked && linked(n)) continue;
      const row = el("tr", table);
      button(el("td", row), n.label, () => open(n.id));
      for (const c of cols) {
        const yes = n.neighbors.includes(c.id);
        const td = el("td", row, "", yes ? "linked" : "");
        if (c.id !== n.id)
          button(td, yes ? "●" : "＋", () =>
            api.postMessage({
              type: "relation",
              id: n.id,
              other: c.id,
              remove: yes,
            }),
          ).title = yes ? "관계 삭제 미리보기" : "관계 추가 미리보기";
      }
    }
    el(
      "p",
      body,
      "셀을 선택하면 관계 변경안을 미리 봅니다. 연결률은 직접 연결이 있는 행의 비율입니다.",
      "muted",
    );
  }
  draw();
}
function baseline(nodes: Item[], git: ChangeSet) {
  const results = Object.entries(git.impact).sort((a, b) => a[1] - b[1]);
  stats(root, {
    "변경 파일": git.changes.length,
    "직접 영향": results.filter((x) => x[1] === 1).length,
    "간접 영향": results.filter((x) => x[1] > 1).length,
    "사라진 관계": git.lost.length,
  });
  for (const msg of git.lost) el("p", root, msg);
  const list = el("details", root);
  el("summary", list, "변경 파일 보기");
  for (const f of git.changes) el("p", list, f.kind + " · " + f.path);
  el("h2", root, "변경된 항목과 연결 범위");
  const table = el("table", el("div", root, "", "scroll"));
  for (const [id, d] of results) {
    const row = el("tr", table),
      n = nodes.find((n) => n.id === id);
    if (n) button(el("td", row), n.label, () => open(id));
    else el("td", row, id);
    el("td", row, d === 0 ? "변경" : d === 1 ? "직접" : "간접 · " + d);
    el("td", row, n?.path || "이전 경로");
    if (n)
      button(el("td", row), "그래프", () =>
        api.postMessage({ type: "graph", id }),
      );
  }
}
window.addEventListener("message", ({ data }) => {
  const { mode, nodes, id, git } = data;
  root.replaceChildren();
  el("div", root, "REQMD   /   " + mode.toUpperCase(), "eyebrow");
  el(
    "h1",
    root,
    mode === "graph"
      ? "영향 그래프"
      : mode === "matrix"
        ? "추적성 매트릭스"
        : "Git 변경 영향",
  );
  if (mode === "graph") graph(nodes, id);
  else if (mode === "matrix") matrix(nodes);
  else baseline(nodes, git);
});
api.postMessage({ type: "ready" });
