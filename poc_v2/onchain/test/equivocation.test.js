// Verifier slashing for provable equivocation, and nothing else.
"use strict";
const { describe, it, before, beforeEach, afterEach } = require("node:test");
const H = require("./helpers");
const { assert, ethers, B, expectRevert, send, attestation, submit } = H;

describe("equivocation proofs", () => {
  let ctx, snap;
  const single = (id, att) => B.g2Bytes(B.sign(ctx.keys[id], B.payload(ctx.chainId, ctx.minterAddr, att)));
  const prove = (id, a, sa, b, sb, from = ctx.outsider) => ctx.minter.connect(from).proveEquivocation(id, a, sa, b, sb);

  before(async () => (ctx = await H.deploySystem()));
  beforeEach(async () => (snap = await H.snapshot()));
  afterEach(async () => H.revert(snap));

  it("two quantities for one (tileId, epoch): stake slashed (half to the reporter), verifier removed for good", async () => {
    const id = 3;
    const a = attestation(ctx, { quantityTco2e: 9000n });
    const b = { ...a, quantityTco2e: 12000n };
    const stake = (await ctx.registry.verifier(id)).stake;
    assert.ok(stake > 0n);
    const rc = await send(prove(id, a, single(id, a), b, single(id, b)));
    const ev = rc.logs.map((l) => ctx.minter.interface.parseLog(l)).find((e) => e?.name === "EquivocationProven");
    assert.equal(ev.args.slashed, stake);
    const v = await ctx.registry.verifier(id);
    assert.equal(v.slashed, true);
    assert.equal(v.admitted, false);
    assert.equal(v.stake, 0n);
    assert.equal(await ctx.registry.withdrawable(ctx.outsider.address), stake / 2n);
    assert.equal(await ctx.registry.treasury(), stake - stake / 2n);
    assert.equal(await ctx.registry.clusterCount(), 6n);
    assert.equal(await ctx.registry.admittedCount(), 6n);
    await expectRevert(ctx.registry.setAdmitted(id, true), "IsSlashed");
    await expectRevert(prove(id, a, single(id, a), b, single(id, b)), "IsSlashed"); // no double slashing
    assert.equal((await submit(ctx, attestation(ctx), [0, 1, 2, 3, 4, 5])).reason, "NotAdmitted");
    assert.equal((await submit(ctx, attestation(ctx), [0, 1, 2, 4, 5, 6])).reason, "None");
    const before = await H.balance(ctx.outsider.address);
    const w = await send(ctx.registry.connect(ctx.outsider).withdraw());
    assert.equal((await H.balance(ctx.outsider.address)) - before + w.gasUsed * w.gasPrice, stake / 2n);
  });

  it("two classes for one (tileId, epoch) is equivocation too", async () => {
    const a = attestation(ctx, { classId: 5, quantityTco2e: 900n }); // Pasture
    const b = { ...a, classId: 1 }; // Forest, same number
    await send(prove(0, a, single(0, a), b, single(0, b)));
    assert.equal((await ctx.registry.verifier(0)).slashed, true);
  });

  it("a verifier already removed by governance is still slashable while its stake is unbonding", async () => {
    await send(ctx.registry.setAdmitted(2, false));
    const a = attestation(ctx);
    const b = { ...a, quantityTco2e: a.quantityTco2e * 2n };
    await send(prove(2, a, single(2, a), b, single(2, b)));
    assert.equal((await ctx.registry.verifier(2)).stake, 0n);
  });

  it("rejects pairs that are not conflicting statements about one (tileId, epoch)", async () => {
    const a = attestation(ctx);
    const cases = {
      identical: { ...a },
      onlyImageHashDiffers: { ...a, imageHash: ethers.id("other image") },
      otherTile: { ...a, tileId: ethers.id("other tile"), quantityTco2e: 1n },
      otherEpoch: { ...a, epoch: a.epoch + 1n, quantityTco2e: 1n },
    };
    for (const [name, b] of Object.entries(cases)) {
      const d = await expectRevert(prove(1, a, single(1, a), b, single(1, b)), "NotEquivocation");
      assert.ok(d, name);
    }
  });

  it("rejects evidence whose signatures do not check out against that verifier's key", async () => {
    const a = attestation(ctx);
    const b = { ...a, quantityTco2e: 15000n };
    const agg = B.g2Bytes(B.aggregate([0, 1, 2, 3, 4, 5].map((i) => B.sign(ctx.keys[i], B.payload(ctx.chainId, ctx.minterAddr, b)))));
    await expectRevert(prove(3, a, single(3, a), b, single(4, b)), "InvalidEvidence"); // someone else's share
    await expectRevert(prove(3, a, single(3, { ...a, quantityTco2e: 1n }), b, single(3, b)), "InvalidEvidence"); // other payload
    await expectRevert(prove(3, a, single(3, a), b, agg), "InvalidEvidence"); // an aggregate is not a single signature
    await expectRevert(prove(3, a, "0x" + "00".repeat(256), b, single(3, b)), "InvalidEvidence");
    await expectRevert(prove(3, a, ethers.hexlify(ethers.randomBytes(256)), b, single(3, b)), "InvalidEvidence");
    await expectRevert(prove(20, a, single(3, a), b, single(3, b)), "NotRegistered");
    assert.equal((await ctx.registry.verifier(3)).slashed, false);
  });
});
