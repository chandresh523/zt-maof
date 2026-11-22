// In-process EVM (Hardhat EDR, hardfork "prague") driven by ethers v6.
"use strict";
const path = require("path");
const fs = require("fs");

const ROOT = path.resolve(__dirname, "..", "..");
process.chdir(ROOT); // Hardhat finds hardhat.config.js from the working directory
process.env.HARDHAT_NETWORK = "hardhat";
// Keep Hardhat's config/cache/data files inside the project instead of the user's home.
for (const k of ["CONFIG", "CACHE", "DATA"]) process.env[`XDG_${k}_HOME`] = path.join(ROOT, ".hardhat", k.toLowerCase());
const hre = require("hardhat");
const { ethers } = require("ethers");

const provider = new ethers.BrowserProvider(hre.network.provider, undefined, { cacheTimeout: -1 });

function artifact(name) {
  const f = path.join(ROOT, "build", name + ".json");
  if (!fs.existsSync(f)) throw new Error(`missing ${f}; run "npm run build" first`);
  return JSON.parse(fs.readFileSync(f, "utf8"));
}

async function deploy(name, signer, ...args) {
  const a = artifact(name);
  const f = new ethers.ContractFactory(a.abi, a.bytecode, signer);
  const c = await f.deploy(...args);
  await c.waitForDeployment();
  return c;
}

const accounts = async (n = 20) => Promise.all([...Array(n).keys()].map((i) => provider.getSigner(i)));
const rpc = (method, params = []) => provider.send(method, params);
const now = async () => (await provider.getBlock("latest")).timestamp;
const increaseTime = async (s) => { await rpc("evm_increaseTime", [Number(s)]); await rpc("evm_mine"); };
const snapshot = () => rpc("evm_snapshot");
const revert = (id) => rpc("evm_revert", [id]);

module.exports = { hre, ethers, provider, artifact, deploy, accounts, rpc, now, increaseTime, snapshot, revert, ROOT };
