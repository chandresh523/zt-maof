#!/usr/bin/env node
// Compile every .sol file under contracts/ with solc-js (the compiler bundled in
// the `solc` npm package; nothing is downloaded). Writes build/<Name>.json.
// Skips the compile when sources, compiler and settings are unchanged (--force to rebuild).
"use strict";
const crypto = require("crypto");
const fs = require("fs");
const path = require("path");
const solc = require("solc");

const ROOT = path.resolve(__dirname, "..");
const SRC = path.join(ROOT, "contracts");
const OUT = path.join(ROOT, "build");
const EVM_VERSION = "prague";

function walk(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? walk(path.join(dir, e.name)) : e.name.endsWith(".sol") ? [path.join(dir, e.name)] : []
  );
}

function findImport(p) {
  for (const base of [path.join(ROOT, "node_modules"), ROOT]) {
    const f = path.join(base, p);
    if (fs.existsSync(f)) return { contents: fs.readFileSync(f, "utf8") };
  }
  return { error: "not found: " + p };
}

function build() {
  const sources = {};
  for (const f of walk(SRC)) sources[path.relative(ROOT, f)] = { content: fs.readFileSync(f, "utf8") };
  const input = {
    language: "Solidity",
    sources,
    settings: {
      evmVersion: EVM_VERSION,
      viaIR: true,
      optimizer: { enabled: true, runs: 200 },
      outputSelection: { "*": { "*": ["abi", "evm.bytecode.object", "evm.deployedBytecode.object"] } },
    },
  };
  const oz = require("@openzeppelin/contracts/package.json").version;
  const stamp = crypto.createHash("sha256").update(JSON.stringify([solc.version(), oz, input])).digest("hex");
  const stampFile = path.join(OUT, ".inputs.sha256");
  if (!process.argv.includes("--force") && fs.existsSync(stampFile) && fs.readFileSync(stampFile, "utf8") === stamp) {
    console.log("build/ is up to date (solc " + solc.version() + ")");
    return;
  }
  const out = JSON.parse(solc.compile(JSON.stringify(input), { import: findImport }));
  let failed = false;
  for (const e of out.errors || []) {
    if (e.severity === "error") failed = true;
    if (e.severity === "error" || !/SPDX|pragma/.test(e.message)) console.error(e.formattedMessage);
  }
  if (failed) process.exit(1);
  fs.mkdirSync(OUT, { recursive: true });
  for (const f of fs.readdirSync(OUT)) if (f.endsWith(".json")) fs.unlinkSync(path.join(OUT, f)); // no stale artifacts
  const sizes = [];
  for (const [file, contracts] of Object.entries(out.contracts)) {
    if (!file.startsWith("contracts/")) continue;
    for (const [name, c] of Object.entries(contracts)) {
      const bytecode = "0x" + c.evm.bytecode.object;
      if (bytecode === "0x" || c.abi.length === 0) continue; // interfaces, abstract contracts, internal-only libraries
      const deployed = "0x" + c.evm.deployedBytecode.object;
      fs.writeFileSync(path.join(OUT, name + ".json"), JSON.stringify({ contractName: name, sourceName: file, abi: c.abi, bytecode, deployedBytecode: deployed }, null, 1));
      sizes.push([name, (deployed.length - 2) / 2]);
    }
  }
  fs.writeFileSync(stampFile, stamp);
  console.log(`solc ${solc.version()} evmVersion=${EVM_VERSION} (deployed bytecode sizes)`);
  for (const [n, s] of sizes) console.log(`  ${n.padEnd(28)} ${String(s).padStart(6)} bytes${s > 24576 ? "  (over EIP-170 limit)" : ""}`);
}

build();
