// Escrow, finalize, the juror pool and the dispute paths (none, upheld, rejected).
"use strict";
const { describe, it, before, beforeEach, afterEach } = require("node:test");
const H = require("./helpers");
const { assert, E, expectRevert, send, mintEscrowed, challenge, submit } = H;

describe("escrow and disputes", () => {
  let ctx, snap, P;
  before(async () => {
    ctx = await H.deploySystem();
    P = ctx.o.params;
  });
  beforeEach(async () => (snap = await H.snapshot()));
  afterEach(async () => H.revert(snap));

  const status = async (id) => H.STATUS[Number((await ctx.minter.credits(id)).status)];
  const pastWindow = () => H.increaseTime(P.disputeWindow + 1);
  const withdrawable = (s) => ctx.minter.withdrawable(s.address);

  it("no dispute: finalize waits for the window, then anyone can release the credit to the developer", async () => {
    const { att, tokenId } = await mintEscrowed(ctx);
    await expectRevert(ctx.minter.finalize(tokenId), "NotFinalizable");
    await pastWindow();
    await send(ctx.minter.connect(ctx.outsider).finalize(tokenId));
    assert.equal(await ctx.minter.balanceOf(ctx.developer.address, tokenId), att.quantityTco2e);
    assert.equal(await ctx.minter.balanceOf(ctx.minterAddr, tokenId), 0n);
    assert.equal(await status(tokenId), "Finalized");
    assert.equal(await ctx.minter.lockedBond(ctx.developer.address), 0n);
    await expectRevert(ctx.minter.finalize(tokenId), "NotFinalizable");
    await expectRevert(ctx.minter.connect(ctx.challenger).challenge(tokenId, { value: P.challengeBond }), "NotChallengeable");
    assert.equal((await submit(ctx, att, [0, 1, 2, 3, 4, 5])).reason, "Replay");
    await send(ctx.minter.connect(ctx.developer).withdrawBond(ctx.o.developerBond)); // bond fully unlocked
    assert.equal(await ctx.minter.bond(ctx.developer.address), 0n);
  });

  it("challenge needs the exact bond, an open window, and someone other than the developer", async () => {
    const { tokenId } = await mintEscrowed(ctx);
    await expectRevert(ctx.minter.connect(ctx.challenger).challenge(tokenId, { value: P.challengeBond - 1n }), "WrongAmount");
    await expectRevert(ctx.minter.connect(ctx.developer).challenge(tokenId, { value: P.challengeBond }), "NotChallengeable");
    await expectRevert(ctx.minter.connect(ctx.challenger).challenge(12345n, { value: P.challengeBond }), "NotChallengeable");
    await pastWindow();
    await expectRevert(ctx.minter.connect(ctx.challenger).challenge(tokenId, { value: P.challengeBond }), "NotChallengeable");
  });

  it("draws a panel of distinct pool jurors that excludes the developer and the challenger", async () => {
    await send(ctx.minter.connect(ctx.developer).joinJurorPool({ value: P.jurorStake }));
    await send(ctx.minter.connect(ctx.challenger).joinJurorPool({ value: P.jurorStake }));
    for (let round = 0; round < 4; round++) {
      const { tokenId } = await mintEscrowed(ctx, [0, 1, 2, 3, 4, 5, 6]);
      const { panel } = await challenge(ctx, tokenId);
      const addrs = panel.map((p) => p.address);
      assert.equal(addrs.length, P.panelSize);
      assert.equal(new Set(addrs).size, P.panelSize);
      for (const a of addrs) assert.ok(ctx.jurorAccts.some((j) => j.address === a), "panelist from the pool, not a party");
    }
  });

  it("refuses a challenge when too few eligible jurors remain", async () => {
    await send(ctx.minter.setParams({ ...P, panelSize: 9 }));
    await send(ctx.minter.connect(ctx.challenger).joinJurorPool({ value: P.jurorStake }));
    const { tokenId } = await mintEscrowed(ctx);
    // 10 in the pool, the challenger is one of them: 9 eligible, enough
    await challenge(ctx, tokenId);
    const second = await mintEscrowed(ctx);
    await send(ctx.minter.setParams({ ...P, panelSize: 11 })); // 9 eligible < 11
    await expectRevert(ctx.minter.connect(ctx.challenger).challenge(second.tokenId, { value: P.challengeBond }), "NotEnoughJurors");
  });

  it("only seated jurors vote, once, before the deadline; seated jurors cannot leave the pool", async () => {
    const { tokenId } = await mintEscrowed(ctx);
    const { disputeId, panel } = await challenge(ctx, tokenId);
    const offPanel = ctx.jurorAccts.find((j) => !panel.some((p) => p.address === j.address));
    await expectRevert(ctx.minter.connect(offPanel).vote(disputeId, true), "NotSeated");
    await send(ctx.minter.connect(panel[0]).vote(disputeId, true));
    await expectRevert(ctx.minter.connect(panel[0]).vote(disputeId, false), "NotSeated");
    await expectRevert(ctx.minter.connect(panel[1]).leaveJurorPool(), "JurorBusy");
    await send(ctx.minter.connect(offPanel).leaveJurorPool());
    assert.equal(await withdrawable(offPanel), P.jurorStake);
    await expectRevert(ctx.minter.resolve(disputeId), "VotingOpen");
    await H.increaseTime(P.votingPeriod + 1);
    await expectRevert(ctx.minter.connect(panel[1]).vote(disputeId, true), "VotingClosed");
    await expectRevert(ctx.minter.finalize(tokenId), "NotFinalizable"); // disputed, even with the window over
  });

  it("upheld: credit burned, locked bond slashed, half to the challenger (plus its bond back), half to upholding jurors", async () => {
    const { att, tokenId } = await mintEscrowed(ctx);
    const { disputeId, panel } = await challenge(ctx, tokenId);
    await expectRevert(ctx.minter.connect(ctx.outsider).challenge(tokenId, { value: P.challengeBond }), "NotChallengeable"); // one open dispute at a time
    const votes = [true, true, true, false, false];
    for (let i = 0; i < panel.length; i++) await send(ctx.minter.connect(panel[i]).vote(disputeId, votes[i]));
    await send(ctx.minter.connect(ctx.outsider).resolve(disputeId)); // all voted: no need to wait
    assert.equal(await status(tokenId), "Burned");
    assert.equal(await ctx.minter.balanceOf(ctx.minterAddr, tokenId), 0n);
    assert.equal(await ctx.minter.bond(ctx.developer.address), ctx.o.developerBond - P.minBond);
    assert.equal(await ctx.minter.lockedBond(ctx.developer.address), 0n);
    const each = P.minBond / 2n / 3n;
    for (let i = 0; i < 5; i++) assert.equal(await withdrawable(panel[i]), votes[i] ? each : 0n);
    assert.equal(await withdrawable(ctx.challenger), P.challengeBond + P.minBond - 3n * each);
    const d = await ctx.minter.dispute(disputeId);
    assert.equal(d.upheld, true);
    await expectRevert(ctx.minter.resolve(disputeId), "NoOpenDispute");
    await expectRevert(ctx.minter.finalize(tokenId), "NotFinalizable");
    assert.equal((await submit(ctx, att, [0, 1, 2, 3, 4, 5])).reason, "Replay"); // a burned (tile, epoch) stays used
    // pull payment
    const before = await H.balance(ctx.challenger.address);
    const rc = await send(ctx.minter.connect(ctx.challenger).withdraw());
    assert.equal((await H.balance(ctx.challenger.address)) - before + rc.gasUsed * rc.gasPrice, P.challengeBond + P.minBond - 3n * each);
    // jurors are free again
    await send(ctx.minter.connect(panel[0]).leaveJurorPool());
  });

  it("rejected: the challenge bond goes half to the developer, half to rejecting jurors; the credit then finalizes", async () => {
    const { att, tokenId } = await mintEscrowed(ctx);
    const { disputeId, panel } = await challenge(ctx, tokenId);
    const votes = [false, false, false, false, true];
    for (let i = 0; i < panel.length; i++) await send(ctx.minter.connect(panel[i]).vote(disputeId, votes[i]));
    await send(ctx.minter.resolve(disputeId));
    assert.equal(await status(tokenId), "Escrowed");
    const each = P.challengeBond / 2n / 4n;
    for (let i = 0; i < 5; i++) assert.equal(await withdrawable(panel[i]), votes[i] ? 0n : each);
    assert.equal(await withdrawable(ctx.developer), P.challengeBond - 4n * each);
    assert.equal(await withdrawable(ctx.challenger), 0n);
    assert.equal(await ctx.minter.bond(ctx.developer.address), ctx.o.developerBond);
    await expectRevert(ctx.minter.finalize(tokenId), "NotFinalizable"); // window still open
    await pastWindow();
    await send(ctx.minter.finalize(tokenId));
    assert.equal(await ctx.minter.balanceOf(ctx.developer.address, tokenId), att.quantityTco2e);
  });

  it("silence counts against the challenger: no votes means rejected after the voting period", async () => {
    const { tokenId } = await mintEscrowed(ctx);
    const { disputeId, panel } = await challenge(ctx, tokenId);
    await send(ctx.minter.connect(panel[0]).vote(disputeId, true)); // 1 of 5 is not a majority
    await send(ctx.minter.connect(panel[1]).vote(disputeId, true));
    await H.increaseTime(P.votingPeriod + 1);
    await send(ctx.minter.resolve(disputeId));
    assert.equal((await ctx.minter.dispute(disputeId)).upheld, false);
    assert.equal(await withdrawable(ctx.developer), P.challengeBond); // no rejecting juror to share with
  });

  it("a rejected credit can be challenged again inside its window; once the window is over it finalizes at once", async () => {
    const { tokenId } = await mintEscrowed(ctx);
    const first = await challenge(ctx, tokenId);
    for (const j of first.panel) await send(ctx.minter.connect(j).vote(first.disputeId, false));
    await send(ctx.minter.resolve(first.disputeId));
    const second = await challenge(ctx, tokenId, ctx.outsider);
    assert.equal(second.disputeId, first.disputeId + 1n);
    await pastWindow();
    await expectRevert(ctx.minter.finalize(tokenId), "NotFinalizable");
    await H.increaseTime(P.votingPeriod);
    await send(ctx.minter.resolve(second.disputeId));
    await send(ctx.minter.finalize(tokenId));
    assert.equal(await status(tokenId), "Finalized");
  });

  it("juror pool: exact stake, one seat per address, stake returned on leaving", async () => {
    await expectRevert(ctx.minter.connect(ctx.outsider).joinJurorPool({ value: P.jurorStake + 1n }), "WrongAmount");
    await expectRevert(ctx.minter.connect(ctx.jurorAccts[0]).joinJurorPool({ value: P.jurorStake }), "AlreadyJuror");
    await expectRevert(ctx.minter.connect(ctx.outsider).leaveJurorPool(), "NotJuror");
    const n = await ctx.minter.jurorCount();
    await send(ctx.minter.connect(ctx.jurorAccts[3]).leaveJurorPool());
    assert.equal(await ctx.minter.jurorCount(), n - 1n);
    assert.equal(await withdrawable(ctx.jurorAccts[3]), P.jurorStake);
    await send(ctx.minter.connect(ctx.jurorAccts[3]).joinJurorPool({ value: P.jurorStake })); // can rejoin
    assert.equal(await ctx.minter.jurorCount(), n);
  });
});
