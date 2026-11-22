#!/usr/bin/env node
// Gas report: prints a table and writes gas_report.json.
// Transaction rows are receipt gasUsed (includes the 21,000 base cost and calldata).
// Rows marked "internal" are measured inside the EVM with gasleft() around one library call.
"use strict";
const fs = require("fs");
const path = require("path");
const H = require("../test/helpers");
const { deploy } = require("./lib/chain");
const solc = require("solc");

const { assert, ethers, B, send } = H;
const rows = [];
const add = (group, op, gas, note = "") => rows.push({ group, op, gas: Number(gas), note });

async function main() {
  // Seven verifiers in seven singleton clusters. tStar = 5 (= ceil(2n/3) for n = 7) so that
  // 5-, 6- and 7-signer submissions all pass every gate and pay for the full path.
  const ctx = await H.deploySystem({ tStar: 5, developerBond: H.E(50) }); // bond covers every credit in escrow

  // ---- registration (governance)
  const sk = B.keyFromLabel("gas/verifier/10");
  const pk = B.g1Bytes(B.publicKey(sk));
  const pop = B.g2Bytes(B.provePossession(sk));
  let rc = await send(ctx.registry.registerVerifier(10, ctx.operators[10].address, pk, pop, ethers.id("w10"), 7, { value: ctx.o.minOperatorStake }));
  add("registry", "registerVerifier (key check + proof of possession)", rc.gasUsed);
  rc = await send(ctx.registry.setAdmitted(10, true));
  add("registry", "setAdmitted(true)", rc.gasUsed);
  await send(ctx.registry.setAdmitted(10, false)); // back to 7 verifiers, K = 7

  // ---- submit: one warm-up so the developer's locked-bond slot and the treasury are nonzero
  await H.mintEscrowed(ctx, [0, 1, 2, 3, 4, 5]);
  for (const n of [5, 6, 7]) {
    const r = await H.submit(ctx, H.attestation(ctx), [...Array(n).keys()]);
    assert.equal(r.reason, "None");
    add("submit", `submit, ${n} signers, accepted (mint into escrow)`, r.rc.gasUsed, "fresh (tileId, epoch)");
  }
  {
    const att = H.attestation(ctx);
    const s = H.signAtt(ctx, att, [0, 1, 2, 3, 4, 5]);
    let r = await H.submit(ctx, { ...att, quantityTco2e: 9001n }, null, s);
    assert.equal(r.reason, "BadSignature");
    add("submit", "submit, 6 signers, rejected at G1 (bad signature)", r.rc.gasUsed, "fee kept");
    r = await H.submit(ctx, H.attestation(ctx), [0, 1, 2, 3]);
    assert.equal(r.reason, "BelowThreshold");
    add("submit", "submit, 4 signers, rejected at G2 (below threshold)", r.rc.gasUsed, "fee kept");
    r = await H.submit(ctx, H.attestation(ctx, { quantityTco2e: 1n }), [0, 1, 2, 3, 4, 5]);
    assert.equal(r.reason, "QuantityOutOfBand");
    add("submit", "submit, rejected at G5 (quantity outside band)", r.rc.gasUsed, "fee kept");
  }

  // ---- BLS primitives, measured inside the EVM
  const h = await deploy("BLSHarness", ctx.gov);
  const att = H.attestation(ctx);
  const msg = B.payload(ctx.chainId, ctx.minterAddr, att); // 320-byte payload
  const dst = ethers.toUtf8Bytes(B.DST_SIG);
  add("bls", "hash_to_curve to G2 (320-byte payload)", await h.hashToG2Gas(msg, dst), "internal; precompiles: 2x MAP_FP2_TO_G2 47,600 + G2ADD 600 + 4x MODEXP 800 + 9x SHA-256");
  const Hm = B.hashToG2(msg);
  const ids = [0, 1, 2, 3, 4, 5];
  const aggPk = B.g1Bytes(B.aggregate(ids.map((i) => B.publicKey(ctx.keys[i]))));
  const sig = B.g2Bytes(B.aggregate(ids.map((i) => B.signHashed(ctx.keys[i], Hm))));
  const [pairGas, ok] = await h.verifyGas(aggPk, sig, B.g2Bytes(Hm));
  assert.equal(ok, true);
  add("bls", "pairing check, 2 pairs (signature verify)", pairGas, "internal; PAIRING_CHECK precompile alone: 37,700 + 2 x 32,600 = 102,900");
  const [badGas] = await h.verifyGas(aggPk, "0x" + "11".repeat(256), B.g2Bytes(Hm));
  add("bls", "pairing check on a malformed signature", badGas, "internal; gas forwarded to the precompile is capped");
  add("bls", "G1ADD, one aggregation step", await h.g1AddGas(B.g1Bytes(B.publicKey(ctx.keys[0])), B.g1Bytes(B.publicKey(ctx.keys[1]))), "internal; precompile 375");

  // ---- finalize (no dispute)
  const a1 = await H.mintEscrowed(ctx, ids);
  await H.increaseTime(ctx.o.params.disputeWindow + 1);
  rc = await send(ctx.minter.finalize(a1.tokenId));
  add("escrow", "finalize (escrow -> developer)", rc.gasUsed);

  // ---- disputes: panel of 5 drawn from a pool of 9. Both outcomes are measured on the same
  // panel from the same state (snapshot before the votes), so the numbers do not depend on
  // which jurors the blockhash draw happens to seat.
  const d1 = await H.mintEscrowed(ctx, ids);
  const c1 = await H.challenge(ctx, d1.tokenId);
  add("dispute", "challenge (bond + panel draw, 5 of 9)", c1.rc.gasUsed);
  const beforeVotes = await H.snapshot();
  const voteGas = [];
  for (const [i, j] of c1.panel.entries()) voteGas.push((await send(ctx.minter.connect(j).vote(c1.disputeId, i < 3))).gasUsed);
  add("dispute", "vote (first ballot)", voteGas[0]);
  add("dispute", "vote (later ballots, mean)", voteGas.slice(1).reduce((x, y) => x + y, 0n) / BigInt(voteGas.length - 1));
  rc = await send(ctx.minter.resolve(c1.disputeId));
  add("dispute", "resolve, upheld 3-2 (burn, slash bond, pay challenger + 3 jurors)", rc.gasUsed);
  rc = await send(ctx.minter.connect(ctx.challenger).withdraw());
  add("dispute", "withdraw (pull payment)", rc.gasUsed);
  await H.revert(beforeVotes);
  for (const [i, j] of c1.panel.entries()) await send(ctx.minter.connect(j).vote(c1.disputeId, i >= 3));
  rc = await send(ctx.minter.resolve(c1.disputeId));
  add("dispute", "resolve, rejected 3-2 (back to escrow, pay developer + 3 jurors)", rc.gasUsed);
  rc = await send(ctx.minter.connect(c1.panel[4]).leaveJurorPool());
  add("dispute", "leaveJurorPool", rc.gasUsed);
  rc = await send(ctx.minter.connect(c1.panel[4]).joinJurorPool({ value: ctx.o.params.jurorStake }));
  add("dispute", "joinJurorPool", rc.gasUsed);

  // ---- equivocation proof (two single signatures, two hash_to_curve, two pairings, slash)
  const ea = H.attestation(ctx);
  const eb = { ...ea, quantityTco2e: ea.quantityTco2e * 2n };
  const one = (a) => B.g2Bytes(B.sign(ctx.keys[4], B.payload(ctx.chainId, ctx.minterAddr, a)));
  rc = await send(ctx.minter.connect(ctx.outsider).proveEquivocation(4, ea, one(ea), eb, one(eb)));
  add("equivocation", "proveEquivocation (valid; slash + remove)", rc.gasUsed);

  // ---- output
  const report = {
    generated: new Date().toISOString(),
    evm: `Hardhat ${require("hardhat/package.json").version} (EDR), hardfork prague, chainId ${ctx.chainId}`,
    compiler: `solc-js ${solc.version()}, evmVersion prague, viaIR, optimizer runs 200`,
    setup: "7 verifiers in 7 singleton clusters (K = 7), tStar = 5 so 5/6/7-signer submissions pass; juror pool 9, panel 5; payload 320 bytes",
    units: "gas",
    rows,
  };
  fs.writeFileSync(path.join(H.ROOT, "gas_report.json"), JSON.stringify(report, null, 1) + "\n");
  const w = Math.max(...rows.map((r) => r.op.length));
  console.log(`${report.evm}\n${report.compiler}\n${report.setup}\n`);
  let group = "";
  for (const r of rows) {
    if (r.group !== group) console.log(`[${(group = r.group)}]`);
    console.log(`  ${r.op.padEnd(w)}  ${r.gas.toLocaleString("en-US").padStart(9)}${r.note ? "   " + r.note : ""}`);
  }
  console.log("\nwrote gas_report.json");
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
