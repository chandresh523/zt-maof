// submit(): gates G1-G5 plus fee, bond and replay rules. Every gate has a pass and a fail path.
"use strict";
const { describe, it, before, beforeEach, afterEach } = require("node:test");
const H = require("./helpers");
const { assert, ethers, B, E, DAY, expectRevert, send, attestation, signAtt, submit, mintEscrowed } = H;

const SIX = [0, 1, 2, 3, 4, 5];

function suite(name, opts, body) {
  describe(name, () => {
    const s = { ctx: null, snap: null };
    before(async () => (s.ctx = await H.deploySystem(opts)));
    beforeEach(async () => (s.snap = await H.snapshot()));
    afterEach(async () => H.revert(s.snap));
    body(s);
  });
}

suite("accepted submission", {}, (s) => {
  it("mints into escrow when every gate passes (6 of 7 signers, seven clusters)", async () => {
    const { ctx } = s;
    const t0 = await ctx.minter.treasury();
    const { att, tokenId } = await mintEscrowed(ctx, SIX);
    assert.equal(tokenId, await ctx.minter.creditId(att.tileId, att.epoch));
    assert.equal(await ctx.minter.balanceOf(ctx.minterAddr, tokenId), att.quantityTco2e);
    assert.equal(await ctx.minter.balanceOf(ctx.developer.address, tokenId), 0n);
    const c = await ctx.minter.credits(tokenId);
    assert.equal(H.STATUS[Number(c.status)], "Escrowed");
    assert.equal(c.developer, ctx.developer.address);
    assert.equal(c.amount, att.quantityTco2e);
    assert.equal(await ctx.minter.lockedBond(ctx.developer.address), ctx.o.params.minBond);
    assert.equal((await ctx.minter.treasury()) - t0, ctx.o.params.submissionFee);
  });

  it("payload() on chain is byte-identical to the encoding the verifiers sign", async () => {
    const { ctx } = s;
    const att = attestation(ctx, { classId: 255, epoch: 2n ** 64n - 1n, quantityTco2e: 2n ** 200n });
    assert.equal(await ctx.minter.payload(att), B.payload(ctx.chainId, ctx.minterAddr, att));
  });
});

suite("G1 aggregate signature", {}, (s) => {
  it("rejects a signature over different content (quantity raised after signing)", async () => {
    const { ctx } = s;
    const att = attestation(ctx);
    const { bitmap, sig } = signAtt(ctx, att, SIX);
    const r = await submit(ctx, { ...att, quantityTco2e: att.quantityTco2e + 1n }, null, { bitmap, sig });
    assert.equal(r.reason, "BadSignature");
    assert.equal(await ctx.minter.balanceOf(ctx.minterAddr, r.tokenId), 0n);
  });

  it("rejects a bitmap naming a verifier whose share is missing", async () => {
    const { ctx } = s;
    const att = attestation(ctx);
    const { sig } = signAtt(ctx, att, SIX);
    const r = await submit(ctx, att, null, { bitmap: B.bitmapOf([0, 1, 2, 3, 4, 5, 6]), sig });
    assert.equal(r.reason, "BadSignature");
  });

  it("rejects a bitmap that leaves out a verifier who did sign", async () => {
    const { ctx } = s;
    const att = attestation(ctx);
    const { sig } = signAtt(ctx, att, [0, 1, 2, 3, 4, 5, 6]);
    const r = await submit(ctx, att, null, { bitmap: B.bitmapOf(SIX), sig });
    assert.equal(r.reason, "BadSignature");
  });

  it("rejects malformed signatures without reverting", async () => {
    const { ctx } = s;
    const att = attestation(ctx);
    const { bitmap, sig } = signAtt(ctx, att, SIX);
    for (const bad of ["0x", "0x" + "00".repeat(256), sig.slice(0, -2), ethers.hexlify(ethers.randomBytes(256))]) {
      const r = await submit(ctx, att, null, { bitmap, sig: bad });
      assert.equal(r.reason, "BadSignature");
    }
  });

  it("binds the beneficiary: a copied attestation cannot be redirected to another developer", async () => {
    const { ctx } = s;
    const att = attestation(ctx);
    const { bitmap, sig } = signAtt(ctx, att, SIX);
    await send(ctx.minter.connect(ctx.outsider).depositBond({ value: E(5) }));
    const stolen = { ...att, developer: ctx.outsider.address };
    const r = await submit(ctx, stolen, null, { from: ctx.outsider, bitmap, sig });
    assert.equal(r.reason, "BadSignature");
    await expectRevert(ctx.minter.connect(ctx.outsider).submit(att, bitmap, sig, { value: ctx.o.params.submissionFee }), "NotDeveloper");
  });

  it("binds chain id and contract address", async () => {
    const { ctx } = s;
    const att = attestation(ctx);
    const otherMinter = signAtt(ctx, att, SIX, { minter: ctx.outsider.address });
    assert.equal((await submit(ctx, att, null, otherMinter)).reason, "BadSignature");
    const otherChain = signAtt(ctx, att, SIX, { chainId: 1n });
    assert.equal((await submit(ctx, att, null, otherChain)).reason, "BadSignature");
  });
});

suite("G2 admission and quorum (seven singleton clusters, tStar = 6)", {}, (s) => {
  it("rejects 5 of 7 signers (below tStar) and accepts 7 of 7", async () => {
    const { ctx } = s;
    assert.equal((await submit(ctx, attestation(ctx), [0, 1, 2, 3, 4])).reason, "BelowThreshold");
    assert.equal((await submit(ctx, attestation(ctx), [0, 1, 2, 3, 4, 5, 6])).reason, "None");
  });

  it("rejects a signer that is not admitted, even with a valid signature", async () => {
    const { ctx } = s;
    await send(ctx.registry.setAdmitted(6, false));
    const r = await submit(ctx, attestation(ctx), [0, 1, 2, 3, 4, 6]);
    assert.equal(r.reason, "NotAdmitted");
  });

  it("rejects a bitmap bit for an id that was never registered", async () => {
    const { ctx } = s;
    const att = attestation(ctx);
    const { sig } = signAtt(ctx, att, SIX);
    const r = await submit(ctx, att, null, { bitmap: B.bitmapOf([...SIX, 20]), sig });
    assert.equal(r.reason, "NotAdmitted");
  });

  it("halts below K = 4 clusters: submit reverts and the fee is refunded", async () => {
    const { ctx } = s;
    await send(ctx.registry.setAdmitted(6, false));
    await send(ctx.registry.setAdmitted(5, false));
    await send(ctx.registry.setThreshold(3));
    assert.equal(await ctx.registry.clusterCount(), 5n);
    assert.equal((await submit(ctx, attestation(ctx), [0, 1, 2, 3, 4])).reason, "None"); // K = 5 still mints
    await send(ctx.registry.setAdmitted(4, false));
    assert.equal((await submit(ctx, attestation(ctx), [0, 1, 2, 3])).reason, "None"); // K = 4 still mints
    await send(ctx.registry.setAdmitted(3, false));
    const t0 = await ctx.minter.treasury();
    const att = attestation(ctx);
    const { bitmap, sig } = signAtt(ctx, att, [0, 1, 2]);
    const e = await expectRevert(ctx.minter.connect(ctx.developer).submit(att, bitmap, sig, { value: ctx.o.params.submissionFee }), "Halted");
    assert.equal(e.args[0], 3n);
    assert.equal(await ctx.minter.treasury(), t0);
  });
});

suite("G2 cluster quorum (shared-backbone cluster C0 = {0,1,2} plus four singletons, tStar = 5)", { clusters: [[0, 1, 2], [3], [4], [5], [6]], tStar: 5 }, (s) => {
  it("rejects when the 5 signers span only 3 of the 4 required cluster votes", async () => {
    const { ctx } = s;
    assert.equal(await ctx.registry.clusterCount(), 5n); // K = 5, quorum ceil(10/3) = 4
    const r = await submit(ctx, attestation(ctx), [0, 1, 2, 3, 4]);
    assert.equal(r.reason, "TooFewClusters");
  });

  it("accepts 5 signers casting 4 cluster votes (2 of 3 in C0 is a strict majority)", async () => {
    const { ctx } = s;
    assert.equal((await submit(ctx, attestation(ctx), [0, 1, 3, 4, 5])).reason, "None");
  });

  it("does not count a cluster when only a minority of it signed", async () => {
    const { ctx } = s;
    await send(ctx.registry.setThreshold(4)); // raw floor ceil(2n/3) = 5 still applies
    assert.equal((await submit(ctx, attestation(ctx), [0, 3, 4, 5])).reason, "BelowThreshold");
    assert.equal((await submit(ctx, attestation(ctx), [0, 3, 4, 5, 6])).reason, "None"); // C0 abstains; 4 singleton votes
  });
});

suite("G3 certified radius (covers L2 perturbations only)", {}, (s) => {
  it("rejects a radius below minRadius and accepts one equal to it", async () => {
    const { ctx } = s;
    const min = BigInt(ctx.o.params.minRadius);
    assert.equal((await submit(ctx, attestation(ctx, { certifiedRadiusL2: min - 1n }), SIX)).reason, "RadiusTooSmall");
    assert.equal((await submit(ctx, attestation(ctx, { certifiedRadiusL2: min }), SIX)).reason, "None");
  });
});

suite("G4 freshness", {}, (s) => {
  it("rejects a scene the oracle never registered", async () => {
    const { ctx } = s;
    const r = await submit(ctx, attestation(ctx, { sceneId: ethers.id("never-seen") }), SIX);
    assert.equal(r.reason, "UnknownScene");
  });

  it("accepts a scene inside maxAge and rejects it once it is older", async () => {
    const { ctx } = s;
    const scene = await H.registerScene(ctx, "S2B_MSIL2A_20171015T103019", ctx.o.maxAge - 600);
    assert.equal((await submit(ctx, attestation(ctx, { sceneId: scene }), SIX)).reason, "None");
    await H.increaseTime(1200);
    assert.equal((await submit(ctx, attestation(ctx, { sceneId: scene }), SIX)).reason, "StaleScene");
  });

  it("only the oracle registers scenes, once, and never with a future time", async () => {
    const { ctx } = s;
    const t = await H.now();
    await expectRevert(ctx.passes.connect(ctx.outsider).registerScene(ethers.id("x"), t), "NotOracle");
    await expectRevert(ctx.passes.connect(ctx.oracle).registerScene(ethers.id("x"), t + 3600), "BadTime");
    await send(ctx.passes.connect(ctx.oracle).registerScene(ethers.id("x"), t));
    await expectRevert(ctx.passes.connect(ctx.oracle).registerScene(ethers.id("x"), t), "AlreadyRegistered");
  });
});

suite("G5 per-class carbon band", {}, (s) => {
  it("accepts both band edges and rejects one tonne outside either edge", async () => {
    const { ctx } = s;
    const [lo, hi] = ctx.o.bands[5].map(BigInt); // Pasture
    const q = async (n) => (await submit(ctx, attestation(ctx, { classId: 5, quantityTco2e: n }), SIX)).reason;
    assert.equal(await q(lo), "None");
    assert.equal(await q(hi), "None");
    assert.equal(await q(lo - 1n), "QuantityOutOfBand");
    assert.equal(await q(hi + 1n), "QuantityOutOfBand");
  });

  it("rejects a class with no band, including a zero quantity", async () => {
    const { ctx } = s;
    assert.equal((await submit(ctx, attestation(ctx, { classId: 8, quantityTco2e: 10n }), SIX)).reason, "QuantityOutOfBand");
    assert.equal((await submit(ctx, attestation(ctx, { classId: 8, quantityTco2e: 0n }), SIX)).reason, "QuantityOutOfBand");
    await expectRevert(ctx.minter.setBand(8, 0, 10), "BadParams");
    await expectRevert(ctx.minter.setBand(8, 11, 10), "BadParams");
    await expectRevert(ctx.minter.connect(ctx.outsider).setBand(8, 1, 10), "OwnableUnauthorizedAccount");
  });
});

suite("fee, bond and replay", {}, (s) => {
  it("reverts when the fee is short", async () => {
    const { ctx } = s;
    const att = attestation(ctx);
    const { bitmap, sig } = signAtt(ctx, att, SIX);
    await expectRevert(ctx.minter.connect(ctx.developer).submit(att, bitmap, sig, { value: ctx.o.params.submissionFee - 1n }), "FeeTooLow");
  });

  it("reverts without a posted bond, and when the bond cannot cover one more escrowed credit", async () => {
    const { ctx } = s;
    const dev = ctx.outsider; // has no bond yet
    const att = attestation(ctx, { developer: dev.address });
    const { bitmap, sig } = signAtt(ctx, att, SIX);
    const fee = ctx.o.params.submissionFee;
    await expectRevert(ctx.minter.connect(dev).submit(att, bitmap, sig, { value: fee }), "InsufficientBond");
    await send(ctx.minter.connect(dev).depositBond({ value: ctx.o.params.minBond }));
    assert.equal((await submit(ctx, att, null, { from: dev, bitmap, sig })).reason, "None");
    const att2 = attestation(ctx, { developer: dev.address });
    const s2 = signAtt(ctx, att2, SIX);
    await expectRevert(ctx.minter.connect(dev).submit(att2, s2.bitmap, s2.sig, { value: fee }), "InsufficientBond");
    await expectRevert(ctx.minter.connect(dev).withdrawBond(1n), "InsufficientBond"); // locked by the escrowed credit
  });

  it("keeps the fee on every rejected attempt, so resubmission costs money", async () => {
    const { ctx } = s;
    const fee = ctx.o.params.submissionFee;
    const t0 = await ctx.minter.treasury();
    const b0 = await H.balance(ctx.minterAddr);
    const att = attestation(ctx);
    const { bitmap, sig } = signAtt(ctx, att, SIX);
    for (let i = 1n; i <= 3n; i++) {
      const r = await submit(ctx, { ...att, quantityTco2e: att.quantityTco2e + i }, null, { bitmap, sig, value: fee * 2n });
      assert.equal(r.reason, "BadSignature");
    }
    assert.equal((await ctx.minter.treasury()) - t0, fee * 6n); // overpayment is kept as well
    assert.equal((await H.balance(ctx.minterAddr)) - b0, fee * 6n);
    assert.equal(await ctx.minter.lockedBond(ctx.developer.address), 0n);
    const before = await H.balance(ctx.gov.address);
    const rc = await send(ctx.minter.withdrawTreasury(ctx.gov.address));
    assert.equal((await H.balance(ctx.gov.address)) - before + rc.gasUsed * rc.gasPrice, (await ctx.minter.treasury()) + t0 + fee * 6n);
  });

  it("rejects a replay of (tileId, epoch), even with a new valid signature on new content; the next epoch mints", async () => {
    const { ctx } = s;
    const { att } = await mintEscrowed(ctx, SIX);
    assert.equal((await submit(ctx, att, SIX)).reason, "Replay");
    assert.equal((await submit(ctx, { ...att, classId: 2, quantityTco2e: 3000n }, SIX)).reason, "Replay");
    assert.equal((await submit(ctx, { ...att, epoch: att.epoch + 1n }, SIX)).reason, "None");
  });
});
