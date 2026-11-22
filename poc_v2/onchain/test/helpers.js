// Shared fixtures for the test suite and the gas script.
"use strict";
const assert = require("node:assert/strict");
const fs = require("fs");
const path = require("path");
const { ethers, provider, deploy, accounts, now, increaseTime, snapshot, revert, ROOT } = require("../scripts/lib/chain");
const B = require("../scripts/lib/bls");

const E = (x) => ethers.parseEther(String(x));
const DAY = 86400;
const REJECT = ["None", "Replay", "UnknownScene", "StaleScene", "QuantityOutOfBand", "RadiusTooSmall", "NotAdmitted", "BelowThreshold", "TooFewClusters", "BadSignature"];
const STATUS = ["None", "Escrowed", "Disputed", "Finalized", "Burned"];

const DEFAULTS = {
  params: {
    submissionFee: E("0.01"),
    minBond: E(1),
    challengeBond: E("0.5"),
    jurorStake: E("0.2"),
    minRadius: 250_000, // 0.25 (L2), RADIUS_SCALE = 1e6
    disputeWindow: 3 * DAY,
    votingPeriod: DAY,
    panelSize: 5,
  },
  tStar: 6,
  minOperatorStake: E(2),
  unbonding: 7 * DAY,
  maxAge: 5 * DAY, // Sentinel-2 revisit cadence
  clusters: [[0], [1], [2], [3], [4], [5], [6]], // seven verifiers, singleton clusters
  bands: { 1: [2000, 16000], 2: [100, 4000], 5: [50, 1500] }, // Forest, HerbaceousVegetation, Pasture (tCO2e per tile)
  jurors: 9,
  developerBond: E(5),
};

// Every custom error of every contract, for decoding reverts that bubble up through calls.
const ERRORS = (() => {
  const seen = new Map();
  for (const f of fs.readdirSync(path.join(ROOT, "build")).filter((n) => n.endsWith(".json"))) {
    for (const frag of JSON.parse(fs.readFileSync(path.join(ROOT, "build", f))).abi) {
      if (frag.type !== "error") continue;
      const sig = `${frag.name}(${frag.inputs.map((i) => i.type).join(",")})`;
      if (!seen.has(sig)) seen.set(sig, frag);
    }
  }
  return new ethers.Interface([...seen.values()]);
})();

/** Decode a revert into { name, args } using every contract's custom errors. */
function decodeError(e) {
  if (e.revert?.name) return { name: e.revert.name, args: e.revert.args };
  const data = e.data ?? e.info?.error?.data ?? e.error?.data;
  if (typeof data === "string" && data.length >= 10) {
    try {
      const d = ERRORS.parseError(data);
      return { name: d.name, args: d.args };
    } catch {}
  }
  return { name: e.reason ?? e.shortMessage ?? e.message, args: [] };
}

/** Await a transaction (or a function returning one) and assert it reverts with custom error `name`. */
async function expectRevert(promiseOrFn, name) {
  try {
    const tx = await (typeof promiseOrFn === "function" ? promiseOrFn() : promiseOrFn);
    if (tx && typeof tx.wait === "function") await tx.wait();
  } catch (e) {
    const d = decodeError(e);
    assert.equal(d.name, name, `expected revert ${name}, got: ${d.name}`);
    return d;
  }
  assert.fail(`expected revert ${name}, but the call succeeded`);
}

const send = async (p) => (await p).wait();

async function registerVerifier(ctx, id, clusterId, { admit = true, stake = ctx.o.minOperatorStake, label } = {}) {
  const sk = B.keyFromLabel(label ?? `zt-maof/test/verifier/${id}`);
  ctx.keys[id] = sk;
  const pk = B.g1Bytes(B.publicKey(sk));
  const pop = B.g2Bytes(B.provePossession(sk));
  await send(ctx.registry.registerVerifier(id, ctx.operators[id].address, pk, pop, ethers.id(`weights/${id}`), clusterId, { value: stake }));
  if (admit) await send(ctx.registry.setAdmitted(id, true));
}

async function registerScene(ctx, name, ageSeconds) {
  const sceneId = ethers.sha256(ethers.toUtf8Bytes(name));
  await send(ctx.passes.connect(ctx.oracle).registerScene(sceneId, (await now()) - ageSeconds));
  return sceneId;
}

/** Deploy registry, pass registry and minter; register and admit the committee; fund bond and jurors. */
async function deploySystem(opts = {}) {
  const o = { ...DEFAULTS, ...opts, params: { ...DEFAULTS.params, ...(opts.params || {}) } };
  const all = await accounts(40);
  const [gov, oracle, developer, challenger, outsider, ...rest] = all;
  const ctx = {
    o, gov, oracle, developer, challenger, outsider, all,
    signerOf: (addr) => all.find((a) => a.address === addr),
    operators: rest.slice(0, 20), jurorAccts: rest.slice(20, 20 + o.jurors), keys: {},
  };
  ctx.registry = await deploy("VerifierRegistry", gov, o.tStar, o.minOperatorStake, o.unbonding);
  ctx.passes = await deploy("SatellitePassRegistry", gov, oracle.address, o.maxAge);
  ctx.minter = await deploy("CreditMinter", gov, await ctx.registry.getAddress(), await ctx.passes.getAddress(), o.params);
  ctx.minterAddr = await ctx.minter.getAddress();
  ctx.chainId = (await provider.getNetwork()).chainId;
  await send(ctx.registry.setSlasher(ctx.minterAddr));
  for (const [c, members] of o.clusters.entries()) for (const id of members) await registerVerifier(ctx, id, c);
  for (const [cls, [lo, hi]] of Object.entries(o.bands)) await send(ctx.minter.setBand(cls, lo, hi));
  if (o.developerBond > 0n) await send(ctx.minter.connect(developer).depositBond({ value: o.developerBond }));
  for (const j of ctx.jurorAccts) await send(ctx.minter.connect(j).joinJurorPool({ value: o.params.jurorStake }));
  ctx.scene = await registerScene(ctx, "S2A_MSIL2A_20171012T103021_N0205_R108_T32UMU", 3600);
  return ctx;
}

let tileCounter = 0;
function attestation(ctx, over = {}) {
  return {
    developer: ctx.developer.address,
    tileId: ethers.id(`EuroSAT-MS/Forest_${++tileCounter}`),
    classId: 1, // Forest
    quantityTco2e: 9000n,
    imageHash: ethers.id(`tensor/${tileCounter}`),
    sceneId: ctx.scene,
    epoch: 7n,
    certifiedRadiusL2: 410_000n, // 0.41
    ...over,
  };
}

/** Aggregate signature of verifiers `ids` over the attestation, signed with noble (JS). */
function signAtt(ctx, att, ids, { minter = ctx.minterAddr, chainId = ctx.chainId } = {}) {
  const H = B.hashToG2(B.payload(chainId, minter, att));
  return { bitmap: B.bitmapOf(ids), sig: B.g2Bytes(B.aggregate(ids.map((i) => B.signHashed(ctx.keys[i], H)))) };
}

/** Read the outcome of a submit() receipt. */
function outcome(ctx, rc) {
  for (const log of rc.logs) {
    const ev = ctx.minter.interface.parseLog(log);
    if (ev?.name === "CreditEscrowed") return { ok: true, reason: "None", tokenId: ev.args.tokenId, rc };
    if (ev?.name === "SubmissionRejected") return { ok: false, reason: REJECT[Number(ev.args.reason)], tokenId: ev.args.tokenId, rc };
  }
  throw new Error("submit() emitted neither CreditEscrowed nor SubmissionRejected");
}

async function submit(ctx, att, ids, { from = ctx.developer, value = ctx.o.params.submissionFee, bitmap, sig } = {}) {
  const s = sig === undefined || bitmap === undefined ? signAtt(ctx, att, ids) : {};
  const rc = await send(ctx.minter.connect(from).submit(att, bitmap ?? s.bitmap, sig ?? s.sig, { value }));
  return outcome(ctx, rc);
}

/** Submit a fresh credit signed by the given ids and return its token id. */
async function mintEscrowed(ctx, ids = [0, 1, 2, 3, 4, 5], over = {}) {
  const att = attestation(ctx, over);
  const r = await submit(ctx, att, ids);
  assert.equal(r.reason, "None");
  return { att, tokenId: r.tokenId, rc: r.rc };
}

/** Open a dispute; returns its id and the drawn panel (as signers). */
async function challenge(ctx, tokenId, from = ctx.challenger) {
  const rc = await send(ctx.minter.connect(from).challenge(tokenId, { value: ctx.o.params.challengeBond }));
  const ev = rc.logs.map((l) => ctx.minter.interface.parseLog(l)).find((e) => e?.name === "Challenged");
  return { disputeId: ev.args.disputeId, panel: ev.args.panel.map(ctx.signerOf), rc };
}

const balance = (addr) => provider.getBalance(addr);

// The Python attestation library (attest/attest.py), run in the project venv when present.
const PYTHON = process.env.PYTHON || (fs.existsSync(path.join(ROOT, ".venv/bin/python")) ? path.join(ROOT, ".venv/bin/python") : "python3");
function attestPy(args, input) {
  const opts = { encoding: "utf8", maxBuffer: 1 << 26, input };
  return require("child_process").execFileSync(PYTHON, [path.join(ROOT, "attest", "attest.py"), ...args], opts);
}

module.exports = {
  assert, ethers, provider, B, E, DAY, REJECT, STATUS, DEFAULTS, deploySystem, registerVerifier, registerScene,
  attestation, signAtt, submit, outcome, mintEscrowed, challenge, expectRevert, decodeError, send, now, increaseTime, snapshot,
  revert, balance, attestPy, PYTHON, ROOT,
};
