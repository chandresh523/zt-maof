// The Python library (py_ecc) and the JS signer (noble) must produce identical bytes, and
// the contract must accept what Python produces.
"use strict";
const { describe, it, before } = require("node:test");
const { assert, ethers, B, attestPy } = require("./helpers");
const { deploy, accounts } = require("../scripts/lib/chain");

describe("Python attestation library == JS signer == contract", () => {
  let py, spec, harness;
  const labels = ["zt-maof/fixture/A1", "zt-maof/fixture/A2", "zt-maof/fixture/A3", "zt-maof/fixture/A7"];
  const att = (over) => ({
    developer: "0x70997970C51812dc3A010C7d01b50e0d17dc79C8",
    tileId: ethers.sha256(ethers.toUtf8Bytes("EuroSAT-MS/Forest_1023")),
    classId: 1,
    quantityTco2e: 10412,
    imageHash: ethers.sha256(ethers.toUtf8Bytes("tensor:Forest_1023")),
    sceneId: ethers.sha256(ethers.toUtf8Bytes("S2A_MSIL1C_20171012T103021_N0205_R108_T32UMU")),
    epoch: 41,
    certifiedRadiusL2: 470000,
    ...over,
  });

  before(async () => {
    spec = {
      keyLabels: labels,
      messages: ["0x", ethers.hexlify(ethers.toUtf8Bytes("abc")), ethers.hexlify(ethers.randomBytes(320))],
      payloads: [
        { chainId: 31337, contract: "0x9fE46736679d2D9a65F0992F2272dE9f3c7fa6e0", attestation: att({}), signers: labels },
        {
          chainId: 1,
          contract: "0x000000000000000000000000000000000000dEaD",
          attestation: att({ classId: 255, quantityTco2e: 2 ** 53 - 1, epoch: 2 ** 40 }),
          signers: labels.slice(0, 2),
        },
      ],
      checkPairing: true,
    };
    py = JSON.parse(attestPy(["vectors", "--in", "-"], JSON.stringify(spec)));
    const [s] = await accounts(1);
    harness = await deploy("BLSHarness", s);
  });

  it("same secret keys, G1 public keys and proofs of possession", () => {
    for (const [i, label] of labels.entries()) {
      const sk = B.keyFromLabel(label);
      assert.equal(BigInt(py.keys[i].sk), sk);
      assert.equal(py.keys[i].pk, B.g1Bytes(B.publicKey(sk)));
      assert.equal(py.keys[i].pop, B.g2Bytes(B.provePossession(sk)));
    }
  });

  it("same hash_to_curve output as noble and as the contract, for both DSTs", async () => {
    for (const [i, m] of spec.messages.entries()) {
      assert.equal(py.hashes[i].h, B.g2Bytes(B.hashToG2(m)));
      assert.equal(py.hashes[i].hPop, B.g2Bytes(B.hashToG2(m, B.DST_POP)));
      assert.equal(py.hashes[i].h, await harness.hashToG2(m, ethers.toUtf8Bytes(B.DST_SIG)));
      assert.equal(py.hashes[i].hPop, await harness.hashToG2(m, ethers.toUtf8Bytes(B.DST_POP)));
    }
  });

  it("same payload bytes, single signatures, aggregate signature and aggregate key", () => {
    for (const [i, p] of spec.payloads.entries()) {
      const msg = B.payload(p.chainId, p.contract, p.attestation);
      assert.equal(py.payloads[i].payload, msg);
      const H = B.hashToG2(msg);
      const sigs = p.signers.map((l) => B.signHashed(B.keyFromLabel(l), H));
      assert.deepEqual(py.payloads[i].sigs, sigs.map(B.g2Bytes));
      assert.equal(py.payloads[i].aggregate, B.g2Bytes(B.aggregate(sigs)));
      assert.equal(py.payloads[i].aggPk, B.g1Bytes(B.aggregate(p.signers.map((l) => B.publicKey(B.keyFromLabel(l))))));
    }
  });

  it("the contract's pairing check accepts the Python aggregate and rejects it on another payload", async () => {
    const dst = ethers.toUtf8Bytes(B.DST_SIG);
    const [p0, p1] = py.payloads;
    assert.equal(await harness.verifyMessage(p0.aggPk, p0.aggregate, p0.payload, dst), true);
    assert.equal(await harness.verifyMessage(p0.aggPk, p0.aggregate, p1.payload, dst), false);
  });

  it("Python's own pairing check agrees (slow path, one message)", () => {
    assert.equal(py.pairingSelfCheck, true);
  });
});
