// End to end: committee outputs (JSON) -> Python keys and signatures -> registration -> submit -> finalize.
"use strict";
const { describe, it } = require("node:test");
const fs = require("fs");
const path = require("path");
const H = require("./helpers");
const { assert, ethers, E, DAY, send, outcome, attestPy, ROOT } = H;

const FIXTURE = path.join(ROOT, "test", "fixtures", "committee_outputs.json");

async function runEndToEnd(fx, { log = false } = {}) {
  const bands = Object.fromEntries(Object.entries(fx.bands).map(([name, b]) => [fx.classes[name], b]));
  const ctx = await H.deploySystem({
    clusters: [], // the committee comes from the fixture, keys from Python
    tStar: fx.tStar,
    bands,
    maxAge: fx.maxAgeDays * DAY,
    params: { minRadius: Math.round(fx.minRadius * 1e6) },
  });
  const input = JSON.stringify(fx);

  // 1. Python derives every verifier's key and proof of possession; governance registers and admits them.
  const keys = JSON.parse(attestPy(["keys", "--fixture", "-"], input));
  for (const v of keys.verifiers) {
    await send(ctx.registry.registerVerifier(v.id, ctx.operators[v.id].address, v.pk, v.pop, v.weightsHash, v.clusterId, { value: ctx.o.minOperatorStake }));
    await send(ctx.registry.setAdmitted(v.id, true));
  }
  assert.equal(await ctx.registry.clusterCount(), BigInt(fx.clusters.length));

  // 2. The satellite oracle registers the passes.
  for (const s of fx.scenes) await H.registerScene(ctx, s.scene, s.ageHours * 3600);

  // 3. Python signs every tile's consensus for this chain, this minter and this developer.
  const signed = JSON.parse(
    attestPy(["sign", "--fixture", "-", "--chain-id", String(ctx.chainId), "--contract", ctx.minterAddr, "--developer", ctx.developer.address], input)
  );
  assert.equal(signed.attestations.length, fx.tiles.length);
  await send(ctx.minter.connect(ctx.developer).depositBond({ value: E(20) })); // enough to cover every credit in escrow

  // 4. Submit everything; each tile must end as the fixture expects.
  const minted = [];
  const rows = [];
  for (const s of signed.attestations) {
    assert.equal(await ctx.minter.payload(s.attestation), s.payload, "Python payload bytes == contract payload bytes");
    const rc = await send(ctx.minter.connect(ctx.developer).submit(s.attestation, s.signerBitmap, s.signature, { value: ctx.o.params.submissionFee }));
    const r = outcome(ctx, rc);
    rows.push({ tile: s.tile, signers: s.signers.length, outcome: r.reason === "None" ? "escrowed" : r.reason, gas: Number(rc.gasUsed) });
    assert.equal(r.reason === "None" ? "mint" : r.reason, s.expect, `${s.tile}: expected ${s.expect}, got ${r.reason}`);
    if (r.ok) minted.push({ tokenId: r.tokenId, amount: BigInt(s.attestation.quantityTco2e) });
  }

  // 5. No disputes: after the window every credit is released to the developer.
  await H.increaseTime(ctx.o.params.disputeWindow + 1);
  for (const m of minted) {
    await send(ctx.minter.finalize(m.tokenId));
    assert.equal(await ctx.minter.balanceOf(ctx.developer.address, m.tokenId), m.amount);
    assert.equal(await ctx.minter.balanceOf(ctx.minterAddr, m.tokenId), 0n);
  }
  assert.equal(await ctx.minter.lockedBond(ctx.developer.address), 0n);
  if (log) console.table(rows);
  return { ctx, minted, rows };
}

describe("end to end from committee outputs", () => {
  it("signs the fixture with the Python library, mints 6 credits, rejects 4 at the right gates, finalizes", async () => {
    const fx = JSON.parse(fs.readFileSync(FIXTURE, "utf8"));
    const { minted } = await runEndToEnd(fx, { log: !!process.env.E2E_LOG });
    assert.equal(minted.length, fx.tiles.filter((t) => t.expect === "mint").length);
    assert.equal(minted.reduce((a, m) => a + m.amount, 0n), 10588n + 8742n + 1059n + 353n + 1765n + 212n);
  });

  it("takes the cluster map from the fixture: one shared-backbone cluster {A1,A2,A3}, tStar = 5", async () => {
    const fx = JSON.parse(fs.readFileSync(FIXTURE, "utf8"));
    fx.clusters = [["A1", "A2", "A3"], ["A4"], ["A5"], ["A6"], ["A7"]]; // K = 5, cluster quorum 4
    fx.tStar = 5;
    // Pasture_655 is now 5 signers (enough for tStar) but only 3 cluster votes: C1, A6, A7.
    fx.tiles = fx.tiles.map((t) => (t.tile === "Pasture_655" ? { ...t, expect: "TooFewClusters" } : t));
    fx.tiles.push({ ...fx.tiles[0], tile: "Forest_4410", quantityTco2e: 11020, agree: [0, 3, 4, 5, 6], expect: "mint" }); // C1 abstains, 4 votes
    await runEndToEnd(fx);
  });
});
