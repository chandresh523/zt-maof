// BLS library on the EIP-2537 precompiles, checked against @noble/curves.
"use strict";
const { describe, it, before } = require("node:test");
const { assert, ethers, B } = require("./helpers");
const { deploy, accounts } = require("../scripts/lib/chain");
const { expand_message_xmd } = require("@noble/curves/abstract/hash-to-curve");
const { sha256 } = require("@noble/hashes/sha2");

const { bls } = B;
const enc = (s) => new TextEncoder().encode(s);
const hex = (u8) => ethers.hexlify(u8);

/** A point on E'(Fp2) (y^2 = x^3 + 4(1+i)) that is not in G2. */
function g2OutsideSubgroup() {
  const Fp2 = bls.fields.Fp2;
  const b = Fp2.create({ c0: 4n, c1: 4n });
  for (let k = 1n; ; k++) {
    const x = Fp2.create({ c0: k, c1: 1n });
    try {
      const P = bls.G2.Point.fromAffine({ x, y: Fp2.sqrt(Fp2.add(Fp2.mul(Fp2.sqr(x), x), b)) });
      if (!P.isTorsionFree()) return P;
    } catch {}
  }
}

/** A point on E(Fp) (y^2 = x^3 + 4) that is not in G1. */
function g1OutsideSubgroup() {
  const Fp = bls.fields.Fp;
  for (let x = 1n; ; x++) {
    try {
      const P = bls.G1.Point.fromAffine({ x, y: Fp.sqrt(Fp.add(Fp.mul(Fp.sqr(x), x), 4n)) });
      if (!P.isTorsionFree()) return P;
    } catch {}
  }
}

describe("BLS library (EIP-2537, RFC 9380)", () => {
  let h;
  const msgs = ["0x", ethers.hexlify(enc("abc")), ethers.hexlify(new Uint8Array(320).fill(0xa5)), ethers.hexlify(ethers.randomBytes(1000))];

  before(async () => {
    const [s] = await accounts(1);
    h = await deploy("BLSHarness", s);
  });

  it("expand_message_xmd(SHA-256, 256 bytes) matches noble", async () => {
    for (const m of msgs) {
      for (const dst of [B.DST_SIG, B.DST_POP]) {
        const want = hex(expand_message_xmd(ethers.getBytes(m), enc(dst), 256, sha256));
        assert.equal(await h.expandMsgXmd(m, ethers.toUtf8Bytes(dst)), want);
      }
    }
  });

  it("hash_to_curve reproduces the RFC 9380 test vectors (Appendix J.10.1, BLS12381G2_XMD:SHA-256_SSWU_RO_)", async () => {
    const dst = ethers.toUtf8Bytes("QUUX-V01-CS02-with-BLS12381G2_XMD:SHA-256_SSWU_RO_");
    const vectors = {
      "": [
        "0141ebfbdca40eb85b87142e130ab689c673cf60f1a3e98d69335266f30d9b8d4ac44c1038e9dcdd5393faf5c41fb78a",
        "05cb8437535e20ecffaef7752baddf98034139c38452458baeefab379ba13dff5bf5dd71b72418717047f5b0f37da03d",
        "0503921d7f6a12805e72940b963c0cf3471c7b2a524950ca195d11062ee75ec076daf2d4bc358c4b190c0c98064fdd92",
        "12424ac32561493f3fe3c260708a12b7c620e7be00099a974e259ddc7d1f6395c3c811cdd19f1e8dbf3e9ecfdcbab8d6",
      ],
      abc: [
        "02c2d18e033b960562aae3cab37a27ce00d80ccd5ba4b7fe0e7a210245129dbec7780ccc7954725f4168aff2787776e6",
        "139cddbccdc5e91b9623efd38c49f81a6f83f175e80b06fc374de9eb4b41dfe4ca3a230ed250fbe3a2acf73a41177fd8",
        "1787327b68159716a37440985269cf584bcb1e621d3a7202be6ea05c4cfe244aeb197642555a0645fb87bf7466b2ba48",
        "00aa65dae3c8d732d10ecd2c50f8a1baf3001578f71c694e03866e9f3d49ac1e1ce70dd94a733534f106d4cec0eddd16",
      ],
    };
    for (const [msg, [xc0, xc1, yc0, yc1]] of Object.entries(vectors)) {
      const want = "0x" + [xc0, xc1, yc0, yc1].map((v) => v.padStart(128, "0")).join("");
      assert.equal(await h.hashToG2(ethers.hexlify(enc(msg)), dst), want, `msg "${msg}"`);
    }
  });

  it("hash_to_curve to G2 matches noble's RFC 9380 implementation for both DSTs", async () => {
    for (const m of msgs) {
      for (const dst of [B.DST_SIG, B.DST_POP]) {
        assert.equal(await h.hashToG2(m, ethers.toUtf8Bytes(dst)), B.g2Bytes(B.hashToG2(m, dst)));
      }
    }
  });

  it("verifies single and aggregate signatures and rejects a wrong message or key", async () => {
    const sks = [1, 2, 3].map((i) => B.keyFromLabel(`bls-test-${i}`));
    const pks = sks.map(B.publicKey);
    const m = msgs[2];
    const dst = ethers.toUtf8Bytes(B.DST_SIG);
    const sigs = sks.map((sk) => B.sign(sk, m));
    assert.equal(await h.verifyMessage(B.g1Bytes(pks[0]), B.g2Bytes(sigs[0]), m, dst), true);
    const aggPk = await h.g1Add(await h.g1Add(B.g1Bytes(pks[0]), B.g1Bytes(pks[1])), B.g1Bytes(pks[2]));
    assert.equal(aggPk, B.g1Bytes(B.aggregate(pks)));
    assert.equal(await h.verifyMessage(aggPk, B.g2Bytes(B.aggregate(sigs)), m, dst), true);
    assert.equal(await h.verifyMessage(aggPk, B.g2Bytes(B.aggregate(sigs.slice(0, 2))), m, dst), false, "missing share");
    assert.equal(await h.verifyMessage(B.g1Bytes(pks[1]), B.g2Bytes(sigs[0]), m, dst), false, "wrong key");
    assert.equal(await h.verifyMessage(B.g1Bytes(pks[0]), B.g2Bytes(sigs[0]), msgs[1], dst), false, "wrong message");
    assert.equal(await h.verifyMessage(B.g1Bytes(pks[0]), B.g2Bytes(sigs[0]), m, ethers.toUtf8Bytes(B.DST_POP)), false, "wrong DST");
  });

  it("returns false, without reverting and with bounded gas, for bad signature encodings", async () => {
    const sk = B.keyFromLabel("bls-test-1");
    const pk = B.g1Bytes(B.publicKey(sk));
    const H = B.hashToG2(msgs[1]);
    const good = B.g2Bytes(B.signHashed(sk, H));
    const flipped = good.slice(0, -2) + (good.endsWith("00") ? "01" : "00"); // y off the curve
    const nonCanonical = "0x01" + good.slice(4); // a nonzero byte in the 16-byte padding
    const cases = {
      identity: "0x" + "00".repeat(256),
      offCurve: flipped,
      nonCanonical,
      outsideSubgroup: B.g2Bytes(g2OutsideSubgroup()),
      short: good.slice(0, -2),
    };
    assert.equal(await h.verify(pk, good, B.g2Bytes(H)), true);
    for (const [name, sig] of Object.entries(cases)) {
      assert.equal(await h.verify(pk, sig, B.g2Bytes(H)), false, name);
      const [used, ok] = await h.verifyGas(pk, sig, B.g2Bytes(H));
      assert.equal(ok, false, name);
      assert.ok(used < 120_000n, `${name}: a failed check burned ${used} gas`);
    }
    // identity public key with identity signature would satisfy the pairing equation
    assert.equal(await h.verify("0x" + "00".repeat(128), cases.identity, B.g2Bytes(H)), false);
  });

  it("isValidG1 accepts real keys and rejects identity, off-curve and out-of-subgroup points", async () => {
    const pk = B.g1Bytes(B.publicKey(B.keyFromLabel("bls-test-1")));
    assert.equal(await h.isValidG1(pk), true);
    assert.equal(await h.isValidG1("0x" + "00".repeat(128)), false);
    assert.equal(await h.isValidG1(pk.slice(0, -2) + (pk.endsWith("00") ? "01" : "00")), false);
    const outside = g1OutsideSubgroup();
    assert.equal(outside.isTorsionFree(), false);
    assert.equal(await h.isValidG1(B.g1Bytes(outside)), false);
    assert.equal(await h.isValidG1(pk.slice(0, -2)), false);
  });
});
