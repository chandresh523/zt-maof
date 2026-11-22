// JS mirror of attest/attest.py on @noble/curves, used for bulk signing in tests.
// The equivalence test checks that both produce identical bytes.
"use strict";
const { bls12_381: bls } = require("@noble/curves/bls12-381");
const { sha256 } = require("@noble/hashes/sha2");
const { extract, expand } = require("@noble/hashes/hkdf");
const { ethers } = require("ethers");

const DST_SIG = "ZT-MAOF-V1_BLS_SIG_BLS12381G2_XMD:SHA-256_SSWU_RO_NUL_";
const DST_POP = "ZT-MAOF-V1_BLS_POP_BLS12381G2_XMD:SHA-256_SSWU_RO_POP_";
const R = bls.fields.Fr.ORDER;
const enc = new TextEncoder();

const fp = (v) => v.toString(16).padStart(128, "0");

/** IETF BLS KeyGen (draft-irtf-cfrg-bls-signature-05, sec. 2.3), as py_ecc implements it. */
function keygen(ikm, keyInfo = new Uint8Array()) {
  if (ikm.length < 32) throw new Error("IKM must be at least 32 bytes");
  let salt = enc.encode("BLS-SIG-KEYGEN-SALT-");
  let sk = 0n;
  while (sk === 0n) {
    salt = sha256(salt);
    const prk = extract(sha256, ethers.getBytes(ethers.concat([ikm, "0x00"])), salt);
    const okm = expand(sha256, prk, ethers.getBytes(ethers.concat([keyInfo, "0x0030"])), 48);
    sk = BigInt(ethers.hexlify(okm)) % R;
  }
  return sk;
}

/** Test keys: IKM = sha256(utf8(label)). */
const keyFromLabel = (label) => keygen(sha256(enc.encode(label)));

const publicKey = (sk) => bls.G1.Point.BASE.multiply(sk);

function g1Bytes(P) {
  if (P.equals(bls.G1.Point.ZERO)) return "0x" + "00".repeat(128);
  const a = P.toAffine();
  return "0x" + fp(a.x) + fp(a.y);
}

function g2Bytes(P) {
  if (P.equals(bls.G2.Point.ZERO)) return "0x" + "00".repeat(256);
  const a = P.toAffine();
  return "0x" + fp(a.x.c0) + fp(a.x.c1) + fp(a.y.c0) + fp(a.y.c1);
}

const hashToG2 = (msg, dst = DST_SIG) => bls.G2.hashToCurve(ethers.getBytes(msg), { DST: dst });
const signHashed = (sk, H) => H.multiply(sk);
const sign = (sk, msg, dst = DST_SIG) => signHashed(sk, hashToG2(msg, dst));
const aggregate = (pts) => pts.reduce((a, b) => a.add(b));
const provePossession = (sk) => sign(sk, g1Bytes(publicKey(sk)), DST_POP);

const PAYLOAD_TYPES = ["uint256", "address", "address", "bytes32", "uint8", "uint256", "bytes32", "bytes32", "uint64", "uint256"];

/** Byte-identical to CreditMinter.payload(): abi.encode(chainid, minter, developer, tileId, ...). */
function payload(chainId, minter, a) {
  return ethers.AbiCoder.defaultAbiCoder().encode(PAYLOAD_TYPES, [
    chainId, minter, a.developer, a.tileId, a.classId, a.quantityTco2e, a.imageHash, a.sceneId, a.epoch, a.certifiedRadiusL2,
  ]);
}

const bitmapOf = (ids) => ids.reduce((m, i) => m | (1 << i), 0) >>> 0;

module.exports = {
  bls, DST_SIG, DST_POP, keygen, keyFromLabel, publicKey, g1Bytes, g2Bytes, hashToG2, sign, signHashed,
  aggregate, provePossession, payload, bitmapOf, sha256,
};
