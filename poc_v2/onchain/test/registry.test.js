// VerifierRegistry: keys, proofs of possession, admission, cluster arithmetic, stake.
"use strict";
const { describe, it, before, beforeEach, afterEach } = require("node:test");
const H = require("./helpers");
const { assert, ethers, B, E, DAY, expectRevert, send } = H;

describe("VerifierRegistry", () => {
  let ctx, snap;
  const key = (label) => {
    const sk = B.keyFromLabel(label);
    return { sk, pk: B.g1Bytes(B.publicKey(sk)), pop: B.g2Bytes(B.provePossession(sk)) };
  };
  const reg = (id, k, cluster = id, opts = {}) =>
    ctx.registry.registerVerifier(id, (opts.operator ?? ctx.operators[id]).address, k.pk, opts.pop ?? k.pop, ethers.id("w" + id), cluster, {
      value: opts.stake ?? E(2),
    });

  before(async () => {
    ctx = await H.deploySystem({ clusters: [] }); // empty committee
  });
  beforeEach(async () => (snap = await H.snapshot()));
  afterEach(async () => H.revert(snap));

  it("registers a key with a valid proof of possession; a new verifier starts unadmitted", async () => {
    const k = key("r0");
    await send(reg(0, k));
    assert.equal(await ctx.registry.publicKey(0), k.pk);
    const v = await ctx.registry.verifier(0);
    assert.equal(v.registered, true);
    assert.equal(v.admitted, false);
    assert.equal(v.stake, E(2));
    assert.equal(v.weightsHash, ethers.id("w0"));
  });

  it("rejects a missing or wrong proof of possession (rogue-key defence)", async () => {
    const k = key("r0");
    const other = key("r1");
    await expectRevert(reg(0, k, 0, { pop: other.pop }), "InvalidProofOfPossession");
    // the right key, but signed under the attestation DST instead of the PoP DST
    await expectRevert(reg(0, k, 0, { pop: B.g2Bytes(B.sign(k.sk, k.pk, B.DST_SIG)) }), "InvalidProofOfPossession");
    await expectRevert(reg(0, k, 0, { pop: "0x" + "00".repeat(256) }), "InvalidProofOfPossession");
    // a rogue key pk' = pk_attacker - pk_victim has no known secret key, so no PoP can be made for it
    const victim = key("victim");
    const rogue = B.publicKey(k.sk).subtract(B.publicKey(victim.sk));
    await expectRevert(reg(0, { pk: B.g1Bytes(rogue), pop: k.pop }), "InvalidProofOfPossession");
  });

  it("rejects invalid keys: identity, off-curve, short", async () => {
    const k = key("r0");
    await expectRevert(reg(0, { pk: "0x" + "00".repeat(128), pop: k.pop }), "InvalidKey");
    await expectRevert(reg(0, { pk: k.pk.slice(0, -2) + (k.pk.endsWith("00") ? "01" : "00"), pop: k.pop }), "InvalidKey");
    await expectRevert(reg(0, { pk: k.pk.slice(0, -2), pop: k.pop }), "InvalidKey");
  });

  it("rejects a reused key, a reused id, ids or clusters >= 32, and non-owners", async () => {
    const k = key("r0");
    await send(reg(0, k));
    await expectRevert(reg(0, key("r9")), "AlreadyRegistered");
    await expectRevert(reg(1, k), "KeyInUse");
    await expectRevert(reg(32, key("r32"), 0, { operator: ctx.outsider }), "BadId");
    await expectRevert(reg(2, key("r2"), 32), "BadId");
    await expectRevert(ctx.registry.setThreshold(0), "BadThreshold");
    await expectRevert(ctx.registry.setThreshold(33), "BadThreshold");
    await expectRevert(ctx.registry.connect(ctx.outsider).setAdmitted(0, true), "OwnableUnauthorizedAccount");
    const k3 = key("r3");
    await expectRevert(
      ctx.registry.connect(ctx.outsider).registerVerifier(3, ctx.outsider.address, k3.pk, k3.pop, ethers.ZeroHash, 3),
      "OwnableUnauthorizedAccount"
    );
  });

  it("admission needs operator stake; K and n follow admissions and removals", async () => {
    await send(reg(0, key("r0"), 0, { stake: E(1) }));
    await expectRevert(ctx.registry.setAdmitted(0, true), "StakeTooLow");
    await send(ctx.registry.connect(ctx.operators[0]).depositStake(0, { value: E(1) }));
    await send(ctx.registry.setAdmitted(0, true));
    await send(reg(1, key("r1"), 0));
    await send(ctx.registry.setAdmitted(1, true));
    await send(reg(2, key("r2"), 5));
    await send(ctx.registry.setAdmitted(2, true));
    assert.equal(await ctx.registry.clusterCount(), 2n);
    assert.equal(await ctx.registry.admittedCount(), 3n);
    await send(ctx.registry.setAdmitted(0, false));
    assert.equal(await ctx.registry.clusterCount(), 2n); // cluster 0 still has verifier 1
    await send(ctx.registry.setAdmitted(1, false));
    assert.equal(await ctx.registry.clusterCount(), 1n);
    assert.equal(await ctx.registry.admittedCount(), 1n);
    await expectRevert(ctx.registry.setAdmitted(1, false), "NoChange");
  });

  it("keeps all admitted verifiers of one operator in one cluster", async () => {
    const op = ctx.operators[0];
    await send(reg(0, key("r0"), 0, { operator: op }));
    await send(reg(1, key("r1"), 1, { operator: op }));
    await send(ctx.registry.setAdmitted(0, true));
    await expectRevert(ctx.registry.setAdmitted(1, true), "OperatorSplitAcrossClusters");
    await send(ctx.registry.setCluster(1, 0));
    await send(ctx.registry.setAdmitted(1, true));
    await expectRevert(ctx.registry.setCluster(1, 3), "NoChange"); // must be removed before moving
  });

  it("evaluate(): raw quorum max(tStar, ceil(2n/3)), cluster quorum ceil(2K/3), strict-majority cluster votes", async () => {
    // clusters: C0 = {0,1,2} (shared backbone), C1..C4 singletons {3},{4},{5},{6}; K = 5, n = 7
    const clusterOf = [0, 0, 0, 1, 2, 3, 4];
    for (let i = 0; i < 7; i++) {
      await send(reg(i, key("e" + i), clusterOf[i]));
      await send(ctx.registry.setAdmitted(i, true));
    }
    await send(ctx.registry.setThreshold(4)); // below ceil(2n/3) = 5: the floor wins
    let q = await ctx.registry.evaluate(B.bitmapOf([0, 1, 2, 3, 4]));
    assert.equal(q.allAdmitted, true);
    assert.equal(q.signers, 5n);
    assert.equal(q.k, 5n);
    assert.equal(q.rawQuorum, 5n);
    assert.equal(q.clusterQuorum, 4n);
    assert.equal(q.clusterVotes, 3n); // C0 counts once, then {3}, {4}
    assert.equal(q.aggPk, B.g1Bytes(B.aggregate([0, 1, 2, 3, 4].map((i) => B.publicKey(B.keyFromLabel("e" + i))))));
    // one member of a three-member cluster is a minority: that cluster casts no vote
    q = await ctx.registry.evaluate(B.bitmapOf([0, 3, 4, 5]));
    assert.equal(q.clusterVotes, 3n);
    q = await ctx.registry.evaluate(B.bitmapOf([0, 1, 3, 4, 5]));
    assert.equal(q.clusterVotes, 4n); // 2 of 3 is a strict majority
    await send(ctx.registry.setThreshold(6));
    q = await ctx.registry.evaluate(B.bitmapOf([0]));
    assert.equal(q.rawQuorum, 6n);
    // a signer that is not admitted, or not registered, voids the bitmap
    await send(ctx.registry.setAdmitted(6, false));
    q = await ctx.registry.evaluate(B.bitmapOf([0, 6]));
    assert.equal(q.allAdmitted, false);
    q = await ctx.registry.evaluate(B.bitmapOf([0, 20]));
    assert.equal(q.allAdmitted, false);
  });

  it("stake can leave only after removal plus the unbonding period", async () => {
    await send(reg(0, key("r0")));
    await send(ctx.registry.setAdmitted(0, true));
    const op = ctx.operators[0];
    await expectRevert(ctx.registry.connect(op).withdrawStake(0), "StakeLocked");
    await send(ctx.registry.setAdmitted(0, false));
    await expectRevert(ctx.registry.connect(op).withdrawStake(0), "StakeLocked");
    await H.increaseTime(7 * DAY);
    await expectRevert(ctx.registry.connect(ctx.outsider).withdrawStake(0), "NotOperator");
    const before = await H.balance(op.address);
    const rc = await send(ctx.registry.connect(op).withdrawStake(0));
    assert.equal((await H.balance(op.address)) - before + rc.gasUsed * rc.gasPrice, E(2));
  });

  it("only the minter (slasher role) can slash", async () => {
    await send(reg(0, key("r0")));
    await expectRevert(ctx.registry.slash(0, ctx.gov.address), "NotSlasher");
  });
});
