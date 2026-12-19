const fs = require("fs"),
  esbuild = require("esbuild"),
  path = require("path");
const dest = "dist/server";
fs.mkdirSync(dest, { recursive: true });
const dir = "../../.codex/skills/prodoc/scripts";
for (const name of fs.readdirSync(dir).filter((n) => n.endsWith(".py")))
  fs.copyFileSync(path.join(dir, name), path.join(dest, name));
fs.copyFileSync("../../LICENSE", "LICENSE");
const notices = new Set();
for (const name of ["extension"]) {
  const output = esbuild.buildSync({
    metafile: true,
    entryPoints: ["src/" + name + ".ts"],
    bundle: true,
    platform: "node",
    outfile: "dist/" + name + ".js",
    external: ["vscode"],
    minify: true,
    legalComments: "eof",
  });

  for (const file of Object.keys(output.metafile.inputs)) {
    if (!file.includes("node_modules/")) continue;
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
