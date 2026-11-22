// End to end on a real v4 seed: committee outputs from the experiment -> Python signatures -> contract.
"use strict";
const { describe, it } = require("node:test");
const fs = require("fs");
const path = require("path");
const H = require("./helpers");
const { assert, E, DAY, send, outcome, attestPy, ROOT } = H;

const FIXTURE = path.join(ROOT, "test", "fixtures", "committee_outputs_v4.json");

describe("end to end from a real v4 seed", { skip: !fs.existsSync(FIXTURE) && "no v4 fixture yet" }, () => {
  it("every tile ends as the committee's votes, clusters and the G5 band predict", async () => {
    const fx = JSON.parse(fs.readFileSync(FIXTURE, "utf8"));
    const bands = Object.fromEntries(Object.entries(fx.bands).map(([name, b]) => [fx.classes[name], b]));
    const ctx = await H.deploySystem({ clusters: [], tStar: fx.tStar, bands, maxAge: fx.maxAgeDays * DAY,
                                       params: { minRadius: Math.round(fx.minRadius * 1e6) } });
    const input = JSON.stringify(fx);
    const keys = JSON.parse(attestPy(["keys", "--fixture", "-"], input));
    for (const v of keys.verifiers) {
      await send(ctx.registry.registerVerifier(v.id, ctx.operators[v.id].address, v.pk, v.pop, v.weightsHash, v.clusterId, { value: ctx.o.minOperatorStake }));
      await send(ctx.registry.setAdmitted(v.id, true));
    }
    for (const s of fx.scenes) await H.registerScene(ctx, s.scene, s.ageHours * 3600);
    const signed = JSON.parse(attestPy(["sign", "--fixture", "-", "--chain-id", String(ctx.chainId), "--contract", ctx.minterAddr, "--developer", ctx.developer.address], input));
    await send(ctx.minter.connect(ctx.developer).depositBond({ value: E(100) }));
    const rows = [];
    const minted = [];
    for (const s of signed.attestations) {
      const rc = await send(ctx.minter.connect(ctx.developer).submit(s.attestation, s.signerBitmap, s.signature, { value: ctx.o.params.submissionFee }));
      const r = outcome(ctx, rc);
      rows.push({ tile: s.tile, signers: s.signers.length, outcome: r.reason === "None" ? "mint" : r.reason, gas: Number(rc.gasUsed) });
      assert.equal(r.reason === "None" ? "mint" : r.reason, s.expect, `${s.tile}: expected ${s.expect}, got ${r.reason}`);
      if (r.ok) minted.push(r.tokenId);
    }
    await H.increaseTime(ctx.o.params.disputeWindow + 1);
    for (const id of minted) await send(ctx.minter.finalize(id));
    const out = { tiles: rows.length, minted: minted.length, outcomes: {}, meanGasMint: 0 };
    for (const r of rows) out.outcomes[r.outcome] = (out.outcomes[r.outcome] || 0) + 1;
    const g = rows.filter((r) => r.outcome === "mint").map((r) => r.gas);
    out.meanGasMint = g.length ? Math.round(g.reduce((a, b) => a + b, 0) / g.length) : null;
    fs.writeFileSync(path.join(ROOT, "e2e_v4_report.json"), JSON.stringify({ summary: out, rows }, null, 1));
    if (process.env.E2E_LOG) console.table(rows);
  });
});
