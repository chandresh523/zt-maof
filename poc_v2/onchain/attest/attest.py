#!/usr/bin/env python3
"""ZT-MAOF off-chain attestation library.

BLS over BLS12-381 in the minimal-pubkey-size variant (public keys in G1, signatures in G2),
byte-compatible with contracts/BLS.sol and contracts/CreditMinter.sol:

* keys:      IETF KeyGen (HKDF-SHA256) from a seed of at least 32 bytes
* encodings: EIP-2537 (Fp = 64-byte big-endian with 16 zero bytes on top; G1 = x||y;
             Fp2 = c0||c1; G2 = x||y; infinity = all zeros)
* payload:   abi.encode(chainid, minter, developer, tileId, classId, quantityTco2e,
             imageHash, sceneId, epoch, certifiedRadiusL2), ten 32-byte words
* hashing:   RFC 9380 hash_to_curve, BLS12381G2_XMD:SHA-256_SSWU_RO_, with DST_SIG
* proof of possession: the verifier signs its own 128-byte key under DST_POP

CLI:
  attest.py keys    --fixture F [--out O]
  attest.py sign    --fixture F --chain-id N --contract 0x.. --developer 0x.. --out O
  attest.py vectors --in SPEC --out O      (cross-implementation test vectors)
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import sys
from functools import reduce

from py_ecc.bls.hash_to_curve import hash_to_G2
from py_ecc.optimized_bls12_381 import (
    FQ2, FQ12, G1, Z1, Z2, add, b2, curve_order, field_modulus, final_exponentiate, is_inf,
    is_on_curve, multiply, neg, normalize, pairing,
)

DST_SIG = b"ZT-MAOF-V1_BLS_SIG_BLS12381G2_XMD:SHA-256_SSWU_RO_NUL_"
DST_POP = b"ZT-MAOF-V1_BLS_POP_BLS12381G2_XMD:SHA-256_SSWU_RO_POP_"
RADIUS_SCALE = 10**6  # certifiedRadiusL2 is fixed point on chain: 250000 = 0.25

# ------------------------------------------------------------------------------------ keys


def keygen(seed: bytes, key_info: bytes = b"") -> int:
    """IETF BLS KeyGen (draft-irtf-cfrg-bls-signature-05, sec. 2.3), HKDF-SHA256 per RFC 5869."""
    if len(seed) < 32:
        raise ValueError("seed must be at least 32 bytes")
    salt, sk = b"BLS-SIG-KEYGEN-SALT-", 0
    while sk == 0:
        salt = hashlib.sha256(salt).digest()
        prk = hmac.new(salt, seed + b"\x00", hashlib.sha256).digest()  # HKDF-Extract
        info, t, okm = key_info + (48).to_bytes(2, "big"), b"", b""
        for i in (1, 2):  # HKDF-Expand to L = 48 bytes
            t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest()
            okm += t
        sk = int.from_bytes(okm[:48], "big") % curve_order
    return sk


def key_from_label(label: str) -> int:
    """Test keys: seed = sha256(utf8(label)). Real verifiers keep their own seeds."""
    return keygen(hashlib.sha256(label.encode()).digest())


def public_key(sk: int):
    return multiply(G1, sk)


# ------------------------------------------------------------------------------- encodings


def fp_bytes(x: int) -> bytes:
    return int(x).to_bytes(64, "big")


def g1_bytes(p) -> bytes:
    if is_inf(p):
        return bytes(128)
    x, y = normalize(p)
    return fp_bytes(x.n) + fp_bytes(y.n)


def g2_bytes(p) -> bytes:
    if is_inf(p):
        return bytes(256)
    x, y = normalize(p)
    return fp_bytes(x.coeffs[0]) + fp_bytes(x.coeffs[1]) + fp_bytes(y.coeffs[0]) + fp_bytes(y.coeffs[1])


def g2_from_bytes(b: bytes):
    """Decode an EIP-2537 G2 point (e.g. a verifier's signature share) and check it is in G2."""
    if len(b) != 256:
        raise ValueError("G2 point must be 256 bytes")
    if b == bytes(256):
        return Z2
    w = [int.from_bytes(b[i : i + 64], "big") for i in range(0, 256, 64)]
    if any(v >= field_modulus for v in w):
        raise ValueError("non-canonical Fp element")
    p = (FQ2([w[0], w[1]]), FQ2([w[2], w[3]]), FQ2([1, 0]))
    if not is_on_curve(p, b2) or not is_inf(multiply(p, curve_order)):
        raise ValueError("not a point of G2")
    return p


def word(v: int) -> bytes:
    if not 0 <= v < 2**256:
        raise ValueError("value does not fit in uint256")
    return v.to_bytes(32, "big")


def b32(h: str) -> bytes:
    b = bytes.fromhex(h.removeprefix("0x"))
    if len(b) != 32:
        raise ValueError("expected 32 bytes: " + h)
    return b


def address_word(a: str) -> bytes:
    b = bytes.fromhex(a.removeprefix("0x"))
    if len(b) != 20:
        raise ValueError("expected a 20-byte address: " + a)
    return bytes(12) + b


def encode_payload(chain_id: int, minter: str, att: dict) -> bytes:
    """Identical bytes to CreditMinter.payload(att) on chain `chain_id`."""
    if not 0 <= att["classId"] < 256 or not 0 <= att["epoch"] < 2**64:
        raise ValueError("classId must fit uint8 and epoch uint64")
    return b"".join([
        word(chain_id), address_word(minter), address_word(att["developer"]), b32(att["tileId"]),
        word(att["classId"]), word(att["quantityTco2e"]), b32(att["imageHash"]), b32(att["sceneId"]),
        word(att["epoch"]), word(att["certifiedRadiusL2"]),
    ])


# ---------------------------------------------------------------------------- signatures


def hash_to_g2(msg: bytes, dst: bytes = DST_SIG):
    return hash_to_G2(msg, dst, hashlib.sha256)


def sign(sk: int, msg: bytes, dst: bytes = DST_SIG):
    return multiply(hash_to_g2(msg, dst), sk)


def aggregate(points):
    return reduce(add, points, Z2)


def aggregate_signature_bytes(shares: list[bytes]) -> bytes:
    """What an aggregator does with the shares it receives: decode, check, add, encode."""
    return g2_bytes(aggregate(g2_from_bytes(s) for s in shares))


def aggregate_keys(points):
    return reduce(add, points, Z1)


def prove_possession(sk: int):
    return sign(sk, g1_bytes(public_key(sk)), DST_POP)


def verify(pk, sig, msg: bytes, dst: bytes = DST_SIG) -> bool:
    """e(pk, H(m)) == e(G1, sig). Slow in pure Python (about a second); the chain does this."""
    if is_inf(pk) or is_inf(sig):
        return False
    return final_exponentiate(pairing(hash_to_g2(msg, dst), pk, False) * pairing(sig, neg(G1), False)) == FQ12.one()


# --------------------------------------------------------------------------------- the CLI


def h32(data: str) -> str:
    return "0x" + hashlib.sha256(data.encode()).hexdigest()


def load_committee(fx: dict):
    """Verifier keys and cluster ids from a committee-output fixture.

    `clusters` is a list of lists of verifier names; when absent every verifier is its own
    cluster (the default [[A1],[A2],...,[A7]]).
    """
    verifiers = fx["verifiers"]
    clusters = fx.get("clusters") or [[v["name"]] for v in verifiers]
    cluster_of = {name: c for c, members in enumerate(clusters) for name in members}
    out = []
    for v in verifiers:
        if v["name"] not in cluster_of:
            raise ValueError(f"verifier {v['name']} is in no cluster")
        sk = key_from_label(v["keySeed"])
        out.append({**v, "sk": sk, "pk": public_key(sk), "clusterId": cluster_of[v["name"]]})
    return out


def cmd_keys(args):
    fx = read_json(args.fixture)
    rows = []
    for v in load_committee(fx):
        rows.append({
            "id": v["id"], "name": v["name"], "clusterId": v["clusterId"],
            "weightsHash": v.get("weightsHash") or h32("weights:" + v["name"]),
            "pk": "0x" + g1_bytes(v["pk"]).hex(), "pop": "0x" + g2_bytes(prove_possession(v["sk"])).hex(),
        })
    write_json(args.out, {"dstPop": DST_POP.decode(), "verifiers": rows})


def tile_attestation(t: dict, developer: str) -> dict:
    return {
        "developer": developer,
        "tileId": t.get("tileId") or h32("EuroSAT-MS/" + t["tile"]),
        "classId": int(t["classId"]),
        "quantityTco2e": int(t["quantityTco2e"]),
        "imageHash": t.get("imageHash") or h32("tensor:" + t["tile"]),
        "sceneId": t.get("sceneId") or h32(t["scene"]),
        "epoch": int(t["epoch"]),
        "certifiedRadiusL2": round(float(t["certifiedRadiusL2"]) * RADIUS_SCALE),
    }


def cmd_sign(args):
    """Simulate the committee: each agreeing verifier signs the tile's payload (a 256-byte
    share), and the aggregator decodes, checks and adds the shares."""
    fx = read_json(args.fixture)
    committee = {v["id"]: v for v in load_committee(fx)}
    developer = args.developer or fx.get("developer")
    if not developer:
        raise SystemExit("no developer address: pass --developer or set 'developer' in the fixture")
    out = []
    for t in fx["tiles"]:
        att = tile_attestation(t, developer)
        msg = encode_payload(args.chain_id, args.contract, att)
        H = hash_to_g2(msg)  # the same point for every signer, so hash once per tile
        ids = sorted(set(int(i) for i in t["agree"]))
        shares = {i: g2_bytes(multiply(H, committee[i]["sk"])) for i in ids}
        out.append({
            "tile": t.get("tile"), "expect": t.get("expect", "mint"), "attestation": att,
            "signers": ids, "signerBitmap": sum(1 << i for i in ids), "payload": "0x" + msg.hex(),
            "signature": "0x" + aggregate_signature_bytes(list(shares.values())).hex(),
            "shares": {str(i): "0x" + b.hex() for i, b in shares.items()},
        })
    write_json(args.out, {"chainId": args.chain_id, "contract": args.contract, "dst": DST_SIG.decode(), "attestations": out})


def read_json(path):
    if path == "-":
        return json.load(sys.stdin)
    with open(path) as f:
        return json.load(f)


def cmd_vectors(args):
    """Every intermediate value for a list of cases, for the JS/Python equivalence test."""
    spec = read_json(args.inp)
    res = {"keys": [], "hashes": [], "payloads": []}
    sks = {}
    for label in spec["keyLabels"]:
        sk = key_from_label(label)
        sks[label] = sk
        res["keys"].append({"label": label, "sk": hex(sk), "pk": "0x" + g1_bytes(public_key(sk)).hex(),
                            "pop": "0x" + g2_bytes(prove_possession(sk)).hex()})
    for m in spec["messages"]:
        msg = bytes.fromhex(m.removeprefix("0x"))
        res["hashes"].append({"msg": m, "h": "0x" + g2_bytes(hash_to_g2(msg)).hex(),
                              "hPop": "0x" + g2_bytes(hash_to_g2(msg, DST_POP)).hex()})
    for p in spec["payloads"]:
        msg = encode_payload(p["chainId"], p["contract"], p["attestation"])
        H = hash_to_g2(msg)
        sigs = [multiply(H, sks[label]) for label in p["signers"]]
        agg = g2_bytes(aggregate(sigs))
        assert aggregate_signature_bytes([g2_bytes(s) for s in sigs]) == agg  # byte path == point path
        res["payloads"].append({"payload": "0x" + msg.hex(), "sigs": ["0x" + g2_bytes(s).hex() for s in sigs],
                                "aggregate": "0x" + agg.hex(),
                                "aggPk": "0x" + g1_bytes(aggregate_keys(public_key(sks[label]) for label in p["signers"])).hex()})
    if spec.get("checkPairing"):  # one slow pure-Python pairing check, signature and PoP
        label = spec["keyLabels"][0]
        sk, msg = sks[label], b"zt-maof pairing self-check"
        res["pairingSelfCheck"] = (verify(public_key(sk), sign(sk, msg), msg)
                                   and not verify(public_key(sk), sign(sk, msg + b"!"), msg))
    write_json(args.out, res)


def write_json(path, obj):
    text = json.dumps(obj, indent=1)
    if path in (None, "-"):
        print(text)
    else:
        with open(path, "w") as f:
            f.write(text + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="ZT-MAOF attestation tool")
    sub = ap.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("keys", help="public keys and proofs of possession for registration")
    k.add_argument("--fixture", required=True)
    k.add_argument("--out")
    s = sub.add_parser("sign", help="sign committee outputs into attestations")
    s.add_argument("--fixture", required=True)
    s.add_argument("--chain-id", type=int, required=True)
    s.add_argument("--contract", required=True, help="CreditMinter address")
    s.add_argument("--developer", help="beneficiary address (default: fixture's)")
    s.add_argument("--out")
    v = sub.add_parser("vectors", help="test vectors for the JS equivalence test")
    v.add_argument("--in", dest="inp", required=True, help="spec JSON, or - for stdin")
    v.add_argument("--out")
    args = ap.parse_args(argv)
    {"keys": cmd_keys, "sign": cmd_sign, "vectors": cmd_vectors}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
