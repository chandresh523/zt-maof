# ZT-MAOF on-chain layer

Contracts, an off-chain Python attestation library, tests and a gas report for the minting side of ZT-MAOF. A committee of AI verifiers signs one statement per satellite tile: class, carbon quantity, image hash, satellite pass, revisit epoch, certified radius. The minter checks the aggregate BLS signature against its verifier registry, runs five gates and mints an ERC-1155 credit into escrow. If nobody wins a dispute during the window, the credit goes to the developer.

Everything runs offline on an in-process EVM: Hardhat's EDR network with the Prague hardfork, which has the EIP-2537 BLS12-381 precompiles. The contracts are compiled by solc-js 0.8.30 from npm with `evmVersion: "prague"`. Hardhat is used only as the EVM; it never compiles and never fetches a compiler.

## Commands

```bash
npm run setup   # once, needs the npm registry and PyPI: npm install + .venv with py_ecc 8.0.0
npm test        # compile (cached) + 62 tests, about 40 s, offline
npm run gas     # gas table on stdout, writes gas_report.json, offline
npm run build   # compile only; `node scripts/build.js --force` ignores the cache
```

The Python CLI:

```bash
.venv/bin/python attest/attest.py keys --fixture test/fixtures/committee_outputs.json
.venv/bin/python attest/attest.py sign --fixture test/fixtures/committee_outputs.json \
    --chain-id 31337 --contract <CreditMinter address> --developer <developer address> --out signed.json
```

`keys` prints each verifier's public key (EIP-2537 G1 encoding) and proof of possession, ready for `registerVerifier`. `sign` simulates the committee: every agreeing verifier signs the tile's payload, and the shares are decoded, checked and added the way an aggregator would. It writes one entry per tile: the attestation struct for `submit`, the signer bitmap, the 256-byte aggregate signature, each verifier's share and the exact payload bytes. `--fixture -` reads stdin. The fixture lists the verifiers (id, name, key seed), an optional cluster map (default: every verifier its own cluster) and, per tile, `tileId` or a tile name, `classId`, `quantityTco2e`, the ids of the verifiers that agree, the scene, the epoch and the certified radius as a plain number (0.47, scaled by 1e6 on chain).

Tests call `.venv/bin/python` when it exists. Set `PYTHON=/path/to/python` to use another interpreter that has py_ecc.

## Layout

| Path | Contents |
|---|---|
| `contracts/BLS.sol` | BLS12-381 on EIP-2537: RFC 9380 hash_to_curve to G2, pairing check, G1 addition, key validation |
| `contracts/VerifierRegistry.sol` | committee keys, admission, cluster arithmetic, operator stake, slashing payout |
| `contracts/SatellitePassRegistry.sol` | satellite passes and the freshness check |
| `contracts/CreditMinter.sol` | ERC-1155 credits, gates G1-G5, fee, developer bond, escrow, juror pool, disputes, equivocation proofs |
| `contracts/test/BLSHarness.sol` | test and gas wrapper around the library; not part of a deployment |
| `attest/attest.py` | Python library and CLI on py_ecc |
| `scripts/build.js` | solc-js compile into `build/` |
| `scripts/gas.js` | gas report |
| `scripts/lib/chain.js` | in-process EVM (Hardhat EDR) driven by ethers v6 |
| `scripts/lib/bls.js` | JS signer on @noble/curves; tests use it for bulk signing, and a test checks it is byte-identical to the Python library |
| `test/` | node:test suites; `test/fixtures/committee_outputs.json` is the committee-output fixture |

## The contracts

### VerifierRegistry

Governance (a single owner) registers up to 32 verifiers with ids 0-31. A verifier has an operator address, a BLS public key in G1 (128-byte EIP-2537 encoding), a hash of its model weights, a cluster id 0-31 from the Correlated-Failure Audit, an admission flag and operator stake. `registerVerifier` is payable and credits `msg.value` as stake; `depositStake` adds more.

Registration rejects a key that is non-canonical, off the curve, outside the prime-order subgroup, the identity, or already used by another verifier. It also requires a proof of possession: the verifier's BLS signature over its own 128-byte key under a separate DST. Without it, one registered verifier could choose a key that cancels the others in the aggregate (a rogue-key attack) and sign alone for the committee.

A new verifier is not admitted. `setAdmitted(id, true)` requires the minimum operator stake and refuses to place admitted verifiers of one operator in different clusters. The registry tracks n (admitted verifiers), K (clusters with at least one admitted verifier) and the admitted size of each cluster. `evaluate(bitmap)` returns, in one call, what gate G2 needs:

- the aggregate public key, i.e. the G1 sum of the signers' keys;
- the signer count;
- cluster votes: the clusters in which a strict majority of admitted members signed;
- the raw quorum `max(tStar, ceil(2n/3))` and the cluster quorum `ceil(2K/3)`.

Stake leaves only after the verifier has been out of the committee for `unbondingPeriod`, so equivocation evidence that arrives late still finds the stake. Only the minter may call `slash`.

### SatellitePassRegistry

An oracle address records each pass once with `registerScene(sceneId, acquisitionTime)`; a time in the future is refused. `status(sceneId)` returns Fresh, Unknown or Stale. Fresh means `block.timestamp - acquisitionTime <= maxAge`.

### CreditMinter (ERC-1155, OpenZeppelin 5.4)

`submit(attestation, signerBitmap, aggregateSignature)` is payable.

1. It reverts, so the fee comes back, in four cases (plus malformed calldata): `msg.value < submissionFee`; the caller is not `attestation.developer`; the developer's unlocked bond is below `minBond`; minting is halted because K < 4.
2. Otherwise all of `msg.value` goes to the treasury and the gates run. A failed gate does not revert. The call emits `SubmissionRejected(tokenId, developer, reason)`, returns the reason, and keeps the fee. Every attempt pays.
3. When every gate passes, the minter mints `quantityTco2e` units of token `uint256(keccak256(abi.encode(tileId, epoch)))` to itself, locks `minBond` of the developer's bond and opens a dispute window of `disputeWindow` seconds. The pair `(tileId, epoch)` can never be submitted again, even after the credit is burned.
4. `finalize(tokenId)` sends the credit to the developer and unlocks the bond. Anyone can call it once the window has closed and no dispute is open.

The 320-byte payload that every verifier signs:

```
m = abi.encode(block.chainid, address(minter), developer, tileId, classId,
               quantityTco2e, imageHash, sceneId, epoch, certifiedRadiusL2)
types: uint256, address, address, bytes32, uint8, uint256, bytes32, bytes32, uint64, uint256
```

`certifiedRadiusL2` is fixed point with scale 1e6 (250000 = 0.25). Quantities are whole tCO2e per tile; one token is one tCO2e. `payload(attestation)` returns these bytes on chain.

## Gates

| Gate | Check | Outcome on failure |
|---|---|---|
| G1 signature | `e(-g1, sig) * e(aggPk, H(m)) == 1` through PAIRING_CHECK; `aggPk` is the G1 sum of the signers' registered keys, `H(m)` is RFC 9380 hash_to_curve to G2 | `BadSignature` |
| G2 admission and diversity | every bitmap bit names an admitted verifier; signers >= max(tStar, ceil(2n/3)); cluster votes >= ceil(2K/3) | `NotAdmitted`, `BelowThreshold`, `TooFewClusters` |
| G2 halt | K >= 4 | revert `Halted(K)` |
| G3 certified radius | `certifiedRadiusL2 >= minRadius` | `RadiusTooSmall` |
| G4 freshness | scene registered and `block.timestamp - acquisitionTime <= maxAge` | `UnknownScene`, `StaleScene` |
| G5 carbon band | `floor[class] <= quantity <= ceiling[class]`; a class with no band mints nothing | `QuantityOutOfBand` |
| replay | `(tileId, epoch)` never minted | `Replay` |

Evaluation order: replay, G4, G5, G3, G2, G1. Cheap checks first, the pairing last.

G3 covers L2 threats only. The radius is a number the committee signs: the attested prediction is certified against L2 perturbations smaller than the radius, under randomized smoothing. It says nothing about L∞ attacks such as the 8/255 budget in the paper, about patches, or about physical change on the ground. The contract cannot re-check the certificate. It only refuses radii below the floor.

## BLS details

- Minimal-pubkey-size BLS: public keys in G1, signatures in G2. Aggregation is point addition.
- Attestation DST: `ZT-MAOF-V1_BLS_SIG_BLS12381G2_XMD:SHA-256_SSWU_RO_NUL_`. Proof-of-possession DST: `ZT-MAOF-V1_BLS_POP_BLS12381G2_XMD:SHA-256_SSWU_RO_POP_`.
- hash_to_curve on chain: expand_message_xmd with SHA-256 (precompile 0x02) to 256 bytes; four 64-byte chunks reduced mod p by MODEXP (0x05); two MAP_FP2_TO_G2 calls (0x11); one G2ADD (0x0d). EIP-2537's map already clears the cofactor. Clearing is a group homomorphism, so the sum equals the RFC 9380 output. The tests confirm this against the RFC 9380 Appendix J.10.1 vectors, @noble/curves and py_ecc.
- EIP-2537 encodings: an Fp element is 64 bytes big-endian with 16 zero bytes on top; G1 = x || y (128 bytes); Fp2 = c0 || c1; G2 = x || y (256 bytes); the identity is all zeros.
- A malformed or out-of-subgroup signature makes the pairing precompile fail, and a failing precompile burns all the gas it was given. `BLS.verify` therefore forwards exactly the EIP-2537 price of a two-pair check (37,700 + 2 x 32,600 = 102,900 gas). Such a signature costs a bounded amount and ends as `BadSignature`, not a revert.
- Keys: IETF KeyGen (HKDF-SHA256) from a seed of at least 32 bytes. The output matches py_ecc's `G2Basic.KeyGen`.

## Disputes

- Jurors join the pool with exactly `jurorStake`, one seat per address, so a uniform draw over addresses is also a stake-weighted draw. The pool holds at most 64 jurors. A juror seated on an open dispute cannot leave.
- During the window anyone except the developer may `challenge(tokenId)` by posting `challengeBond`. The minter draws `panelSize` distinct jurors (an odd number), skipping the developer and the challenger. A credit under dispute cannot be finalized.
- Seated jurors vote once before `voteEnd`. `resolve` runs once all have voted or the voting period is over. The challenge is upheld iff a strict majority of the whole panel voted to uphold; silence counts against the challenger.
- Upheld: the credit is burned and the `minBond` locked for it is slashed. Half goes to the challenger, who also gets the challenge bond back. The other half is split among the jurors who voted to uphold.
- Rejected: the challenge bond is split, half to the developer, half to the jurors who voted to reject. The credit returns to escrow. It can be challenged again while the window is open; after that it can be finalized.
- Rounding dust, and any juror share that nobody earned, go to the winning party. All payouts are pull payments through `withdraw()`.

## Equivocation

`proveEquivocation(verifierId, a, sigA, b, sigB)` takes two single signatures by one verifier over two payloads for the same `(tileId, epoch)` that differ in class or in quantity. Both signatures must verify on chain against that verifier's registered key. The verifier loses its whole stake (half to the reporter, half to the registry treasury, so a self-report recovers only half), is removed from the committee and can never be admitted again. Nothing else slashes a verifier. Being fooled by an adversarial input is not a fault.

## Gas

From `npm run gas`, which also writes `gas_report.json`. Hardhat 2.28.6 EDR, Prague schedule; solc 0.8.30, via-IR, optimizer 200 runs. Seven verifiers in seven singleton clusters; tStar = 5 so that 5-, 6- and 7-signer submissions all pass every gate. Transaction rows are receipt `gasUsed` and include the 21,000 base cost and calldata. Internal rows are measured with `gasleft()` around one library call.

| Operation | Gas |
|---|---:|
| submit, 5 signers, accepted | 402,896 |
| submit, 6 signers, accepted | 413,457 |
| submit, 7 signers, accepted | 424,080 |
| submit, 6 signers, rejected at G1 (bad signature) | 312,959 |
| submit, 4 signers, rejected at G2 (below threshold) | 122,576 |
| submit, rejected at G5 (quantity outside band) | 66,512 |
| hash_to_curve to G2, 320-byte payload (internal) | 62,481 |
| pairing check, 2 pairs (internal) | 104,350 |
| pairing check on a malformed signature (internal) | 104,037 |
| one G1ADD aggregation step (internal) | 1,194 |
| finalize | 67,379 |
| challenge (panel of 5 drawn from 9) | 543,056 |
| vote | 35,371 |
| resolve, upheld 3-2 | 177,389 |
| resolve, rejected 3-2 | 156,937 |
| withdraw (pull payment) | 28,633 |
| proveEquivocation | 453,261 |
| registerVerifier (with proof-of-possession check) | 370,967 |
| setAdmitted(true) | 119,903 |

Each extra signer adds about 10.6k gas: four cold storage reads for its key and flags, plus one G1ADD. The pairing and hash_to_curve together cost about 167k and do not depend on the number of signers. A challenge is expensive because it writes the panel, the seats and the per-juror case counters to storage.

## Tests

62 tests in seven files, run by `npm test`:

- `bls.test.js` (6): RFC 9380 vectors, expand_message_xmd and hash_to_curve against noble for both DSTs, single and aggregate verification, malformed, off-curve, out-of-subgroup and identity signatures (false, no revert, bounded gas), key validation.
- `registry.test.js` (9): proof of possession (including a rogue key), invalid and reused keys, ids and clusters out of range, owner-only calls, stake and admission, K and n bookkeeping, one cluster per operator, quorum arithmetic and strict-majority cluster votes, unbonding.
- `gates.test.js` (25): a pass and a fail path for every gate: bad signature, a bitmap that names a signer whose share is missing and one that leaves out a real signer, malformed signatures, beneficiary binding (a copied attestation cannot be redirected), chain and contract binding, below tStar, 7 of 7, non-admitted and unregistered signers, the K < 4 halt, too few cluster votes with a three-member cluster, radius below and at the floor, unknown and stale scenes, oracle rules, band edges, classes without a band, short fee, missing or fully locked bond, fee kept on rejection, replay.
- `disputes.test.js` (10): finalize after a quiet window, challenge rules, panel draw excludes the parties, too few jurors, voting rules, upheld, rejected, silence, a second challenge after a rejected one, juror pool membership.
- `equivocation.test.js` (5): quantity and class equivocation slash and remove; slashing after removal; pairs that are not equivocation; signatures that do not check out.
- `python.test.js` (5): Python and JS give identical secret keys, public keys, proofs of possession, hash_to_curve points, payload bytes, single and aggregate signatures and aggregate keys; the contract accepts the Python aggregate; py_ecc's own pairing check agrees.
- `e2e.test.js` (2): reads `committee_outputs.json` (seven verifiers A1-A7, ten EuroSAT tiles), derives keys and proofs of possession with the Python library, registers the committee, has the oracle register the passes, signs every tile with the Python library, submits, checks that six tiles mint and four fail at the expected gate (`BelowThreshold`, `QuantityOutOfBand`, `RadiusTooSmall`, `StaleScene`), waits out the window and finalizes. The second case swaps in the cluster map {A1, A2, A3}, {A4}, {A5}, {A6}, {A7} with tStar = 5 from the fixture and checks the cluster gate. `E2E_LOG=1 npm test` prints the per-tile table.

## Prototype simplifications

- Governance is one owner key per contract. No timelock, no multisig, no on-chain vote.
- Juror randomness is the previous block hash. A block producer can bias it, and a challenger sees it before sending the transaction, so a challenger can wait for a favourable draw. Anything beyond a prototype needs a VRF or a commit-reveal beacon.
- Jurors are never slashed. Not voting, or voting with the minority, costs nothing beyond a missed reward; the stake is an entry ticket against Sybil seats.
- The developer bond is a flat `minBond` locked per credit in escrow. It is not scaled to the market value of the credit.
- `weightsHash` is recorded, not checked. The contract cannot tell whether a verifier ran the committed model, so re-execution faults and unregistered model hashes are not slashable here. Only equivocation is.
- An upheld dispute does not suspend the clusters that signed. Governance removes verifiers by hand.
- Bands, `maxAge`, `minRadius`, fees, bonds and windows are governance parameters. The contract does not derive them from data.
- One open dispute per credit at a time; a rejected challenge can be followed by another until the window closes.
- At most 32 verifiers and 64 jurors. ERC-1155 metadata URI is empty.
- Fixture keys come from public seeds. They are test keys and nothing more.

## Design decisions beyond the original brief

- **The developer address is in the signed payload.** The brief's payload did not bind the beneficiary. Anyone watching the mempool could then copy a valid attestation and submit it as their own. With `developer` signed and `msg.sender == developer` enforced, a copied attestation fails G1.
- **Proof of possession at registration.** Rogue-key defence for the aggregate key, as described above.
- **Strict majority inside a cluster.** A cluster counts toward `ceil(2K/3)` only when a strict majority of its admitted members signed. This is the paper's cluster vote. For singleton clusters, the default, it is the same as "the signers span the cluster".
- **Raw quorum floor.** The signer threshold is `max(tStar, ceil(2n/3))`, the raw half of the both-quorums rule, so governance cannot set tStar below two thirds of the admitted committee. With the default tStar = 6 of 7 it changes nothing.
- **Gate failures do not revert.** That is how "every attempt pays" holds: a reverted transaction would refund the fee. Reverts remain only for a short fee, a wrong caller, a missing bond and the K < 4 halt.
- **Bond locked per credit.** Each credit in escrow locks `minBond`, so the bond backing a credit cannot be withdrawn or reused for another credit while disputes are possible.
- **Identity points refused.** An aggregate key or signature equal to the identity fails G1, and identity keys cannot be registered.
