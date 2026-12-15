const fs = require("fs"),
  esbuild = require("esbuild"),
  path = require("path"),
  cp = require("child_process");
const dest = "dist/server";
fs.mkdirSync(dest, { recursive: true });
for (const dir of ["../.codex/skills/reqmd/scripts", "server"])
  for (const name of fs.readdirSync(dir).filter((s) => s.endsWith(".py")))
    fs.copyFileSync(path.join(dir, name), path.join(dest, name));
fs.copyFileSync("../LICENSE", "LICENSE");
const yaml = cp
  .execFileSync(
    process.env.PYTHON || (process.platform === "win32" ? "python" : "python3"),
    ["-c", "import yaml;print(yaml.__path__[0])"],
    { encoding: "utf8" },
  )
  .trim();
fs.mkdirSync(dest + "/yaml", { recursive: true });
for (const name of fs.readdirSync(yaml).filter((s) => s.endsWith(".py")))
  fs.copyFileSync(path.join(yaml, name), path.join(dest, "yaml", name));
const license = cp
  .execFileSync(
    process.env.PYTHON || (process.platform === "win32" ? "python" : "python3"),
    [
      "-c",
      'import importlib.metadata as m; d=m.distribution("PyYAML"); print(next(d.locate_file(f) for f in d.files if f.name=="LICENSE"))',
    ],
    { encoding: "utf8" },
  )
  .trim();
fs.copyFileSync(license, dest + "/yaml/LICENSE");
const notices = new Set();
for (const name of ["extension", "panel"]) {
  const output = esbuild.buildSync({
    metafile: true,
    entryPoints: ["src/" + name + ".ts"],
    bundle: true,
    platform: name === "panel" ? "browser" : "node",
    outfile: "dist/" + name + ".js",
    external: ["vscode"],
    minify: true,
    legalComments: "eof",
  });

  for (const file of Object.keys(output.metafile.inputs)) {
    if (!file.startsWith("node_modules/")) continue;
    let dir = path.dirname(file);
    while (dir !== "." && !fs.existsSync(path.join(dir, "package.json")))
      dir = path.dirname(dir);
    const license = fs
      .readdirSync(dir)
      .find((n) => /^licen[cs]e(\..*)?$/i.test(n));
    if (license)
      notices.add(
        dir + "\n" + fs.readFileSync(path.join(dir, license), "utf8"),
      );
  }
}
fs.writeFileSync("dist/THIRD_PARTY_NOTICES.txt", [...notices].join("\n\n"));
