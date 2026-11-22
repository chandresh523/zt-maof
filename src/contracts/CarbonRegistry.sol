// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title CarbonRegistry
 * @notice PoC "Zero-Trust Multi-Agent Oracle" registry, v2: verifiers sign a
 *         consensus payload OFF-CHAIN, and a single {mint} call submits the
 *         payload plus a bundle of verifier signatures. Credits mint only if
 *         >= 2/3 of the registered committee produced a *valid, distinct*
 *         signature over the *identical* payload - gating minting on a
 *         verifiable multi-signature attestation instead of one node's word,
 *         per the council gap analysis's core prescription.
 *
 * @dev CHANGE FROM v1: the previous revision of this contract used an
 *      on-chain per-verifier tally (`submitConsensus`, one tx per vote) as a
 *      deliberate PoC simplification for small committees. This revision
 *      implements the multi-signature design the framework's Methodology
 *      always specified: verifiers sign off-chain (no gas cost per vote), and
 *      one transaction verifies the whole bundle via `ecrecover` - a step
 *      closer to the target t-of-n threshold-BLS aggregate signature (BLS
 *      aggregation itself needs a precompile/library this PoC does not add;
 *      plain ECDSA multi-sig is the achievable intermediate step and is
 *      exercised for real by this contract).
 *
 * @dev Mapping to `consensus_log.json` (see run_simulation.py header):
 *      - `agent_specs` / each `agent_votes[i]` -> one verifier's signature
 *        over the payload, collected off-chain and passed into {mint}.
 *      - `metadata.quorum_threshold` (0.6666...) -> QUORUM_NUM/QUORUM_DEN = 2/3
 *        via {requiredSignatures} over `verifierCount`.
 *      - `consensus_label_name` + `claimed_class_tco2e_base` -> collapsed
 *        off-chain into the single `claimedTco2e` argument every signer
 *        signs over.
 *      - the "verifiable robustness attestation" primitive ->
 *        `robustnessAttestationHash`, a commitment to whatever off-chain
 *        certificate (ensemble-agreement proof, randomized-smoothing bound,
 *        zkML proof) backs the payload. This PoC checks that every signer
 *        signed the *same* hash, not the underlying proof itself - wiring a
 *        zk verifier contract for that remains the natural next step.
 *
 * @dev RESIDUAL THREAT MODEL (unchanged from v1): this contract enforces
 *      *quorum*, not *independence*. If a correlated failure (e.g. a
 *      transferable adversarial perturbation fooling most verifiers at once)
 *      causes >= 2/3 of verifiers to honestly sign the same wrong payload,
 *      this mints exactly as it would for genuine consensus - the
 *      `CORRELATED_FAILURE` outcome class in the simulation's `failure_mode`
 *      field. That is a known, explicitly-unsolved limitation of
 *      quorum-based minting (signature-based or tally-based alike), not a
 *      bug introduced by this design.
 */
contract CarbonRegistry {
    // ---- Verifier committee registry ----

    /// @notice Registry admin (production: a DAO/multisig, not an EOA).
    address public admin;

    /// @notice True if `addr` is a currently-registered verifier whose
    ///         signature counts toward quorum.
    mapping(address => bool) public isVerifier;

    /// @notice Count of currently-registered verifiers; on-chain analog of
    ///         `metadata.num_agents` in the simulation log.
    uint256 public verifierCount;

    /// @notice Quorum fraction as a ratio (avoids fixed-point math); 2/3
    ///         mirrors `metadata.quorum_threshold` (0.6666...) in the sim log.
    uint256 public constant QUORUM_NUM = 2;
    uint256 public constant QUORUM_DEN = 3;

    // ---- Minimal internal ERC20-like ledger (no OZ dependency by design) ----

    string public constant name = "PoC Verified Carbon Credit";
    string public constant symbol = "vCO2e";
    uint8 public constant decimals = 18;
    uint256 public totalSupply;
    mapping(address => uint256) public balanceOf;

    event Transfer(address indexed from, address indexed to, uint256 value);

    // ---- Per-claim bookkeeping ----

    /// @dev claimId => already minted (prevents replaying the same signature
    ///      bundle, or a subset of it, to mint twice).
    mapping(bytes32 => bool) public finalized;

    // ---- Events ----

    event VerifierRegistered(address indexed verifier, uint256 newVerifierCount);
    event VerifierRemoved(address indexed verifier, uint256 newVerifierCount);

    /// @notice One per valid, distinct signer counted toward quorum for this mint.
    event SignatureAccepted(bytes32 indexed claimId, address indexed signer);

    /// @notice Once per claim, when a valid multi-signature bundle reaches
    ///         quorum and credits mint - analog of
    ///         `quorum_reached && !consensus_fooled` in the sim.
    event CreditsMinted(
        bytes32 indexed claimId,
        address indexed beneficiary,
        uint256 amountTco2e,
        bytes32 payloadHash,
        uint256 signaturesAccepted,
        uint256 requiredSignatures
    );

    modifier onlyAdmin() {
        require(msg.sender == admin, "CarbonRegistry: not admin");
        _;
    }

    /// @param initialVerifiers Optional starter committee (e.g. the agent
    ///        addresses corresponding to `metadata.agent_specs` in the simulation).
    constructor(address[] memory initialVerifiers) {
        admin = msg.sender;
        for (uint256 i = 0; i < initialVerifiers.length; i++) {
            _registerVerifier(initialVerifiers[i]);
        }
    }

    /// @notice Register a new verifier (admin-gated; production = DAO vote/staking).
    function registerVerifier(address verifier) external onlyAdmin {
        _registerVerifier(verifier);
    }

    function _registerVerifier(address verifier) internal {
        require(verifier != address(0), "CarbonRegistry: zero address");
        require(!isVerifier[verifier], "CarbonRegistry: already registered");
        isVerifier[verifier] = true;
        verifierCount += 1;
        emit VerifierRegistered(verifier, verifierCount);
    }

    /// @notice De-register a verifier. Does not retroactively invalidate a
    ///         signature it already produced on an un-finalized claim (PoC
    ///         simplification - production would bind a signature to a
    ///         registry epoch/nonce).
    function removeVerifier(address verifier) external onlyAdmin {
        require(isVerifier[verifier], "CarbonRegistry: not registered");
        isVerifier[verifier] = false;
        verifierCount -= 1;
        emit VerifierRemoved(verifier, verifierCount);
    }

    /// @notice Signatures needed for quorum at the *current* committee size,
    ///         i.e. ceil(verifierCount * 2 / 3) - mirrors `metadata.quorum_threshold`.
    function requiredSignatures() public view returns (uint256) {
        return (verifierCount * QUORUM_NUM + QUORUM_DEN - 1) / QUORUM_DEN;
    }

    /// @notice The exact payload every verifier signs off-chain, domain-separated
    ///         by this contract's address and the chain id (anti cross-contract /
    ///         cross-chain replay).
    function payloadHash(
        bytes32 claimId,
        address beneficiary,
        uint256 claimedTco2e,
        bytes32 robustnessAttestationHash
    ) public view returns (bytes32) {
        return keccak256(
            abi.encode(address(this), block.chainid, claimId, beneficiary, claimedTco2e, robustnessAttestationHash)
        );
    }

    /**
     * @notice Mint credits once a bundle of verifier signatures over one
     *         payload reaches quorum. Callable by anyone holding the bundle
     *         (a relayer, a verifier, or the beneficiary) - the security
     *         property lives in the signatures, not in who submits the tx.
     * @param claimId Unique id for this attestation round, e.g.
     *        keccak256(tileId, monitoringEpoch).
     * @param beneficiary Recipient of minted credits.
     * @param claimedTco2e Quantity of tCO2e attested (on-chain collapse of
     *        `consensus_label_name` + `claimed_class_tco2e_base`).
     * @param robustnessAttestationHash Commitment to the off-chain robustness
     *        evidence backing this payload.
     * @param signatures Array of 65-byte (r,s,v) ECDSA signatures, each over
     *        {payloadHash} for these exact arguments, each from a distinct
     *        currently-registered verifier. Order does not matter; duplicates
     *        and non-verifier signatures are skipped, not reverted on, so a
     *        relayer can safely submit an over-inclusive bundle.
     */
    function mint(
        bytes32 claimId,
        address beneficiary,
        uint256 claimedTco2e,
        bytes32 robustnessAttestationHash,
        bytes[] calldata signatures
    ) external {
        require(beneficiary != address(0), "CarbonRegistry: zero beneficiary");
        require(claimedTco2e > 0, "CarbonRegistry: zero quantity");
        require(!finalized[claimId], "CarbonRegistry: claim already finalized");

        bytes32 hash = payloadHash(claimId, beneficiary, claimedTco2e, robustnessAttestationHash);
        bytes32 ethHash = _toEthSignedMessageHash(hash);

        uint256 accepted = 0;
        address[] memory seen = new address[](signatures.length);

        for (uint256 i = 0; i < signatures.length; i++) {
            address signer = _recoverSigner(ethHash, signatures[i]);
            if (signer == address(0) || !isVerifier[signer]) continue;

            bool duplicate = false;
            for (uint256 j = 0; j < accepted; j++) {
                if (seen[j] == signer) {
                    duplicate = true;
                    break;
                }
            }
            if (duplicate) continue;

            seen[accepted] = signer;
            accepted += 1;
            emit SignatureAccepted(claimId, signer);
        }

        uint256 needed = requiredSignatures();
        require(accepted >= needed, "CarbonRegistry: quorum not met");

        finalized[claimId] = true;
        _mint(beneficiary, claimedTco2e);
        emit CreditsMinted(claimId, beneficiary, claimedTco2e, hash, accepted, needed);
    }

    /// @dev EIP-191 "personal_sign" prefix, matching what most wallets/off-chain
    ///      signing libraries (e.g. eth_sign / ethers.js signMessage) apply.
    function _toEthSignedMessageHash(bytes32 hash) internal pure returns (bytes32) {
        return keccak256(abi.encodePacked("\x19Ethereum Signed Message:\n32", hash));
    }

    /// @dev Recovers the signer via the `ecrecover` precompile (a Solidity
    ///      builtin - no external ECDSA library needed). Returns address(0)
    ///      on a malformed signature instead of reverting, so {mint} can
    ///      simply skip bad entries in an over-inclusive bundle.
    function _recoverSigner(bytes32 ethHash, bytes calldata signature) internal pure returns (address) {
        if (signature.length != 65) return address(0);
        bytes32 r = bytes32(signature[0:32]);
        bytes32 s = bytes32(signature[32:64]);
        uint8 v = uint8(signature[64]);
        if (v < 27) v += 27;
        if (v != 27 && v != 28) return address(0);
        // reject non-canonical (upper-range) s to avoid ECDSA signature malleability
        if (uint256(s) > 0x7FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF5D576E7357A4501DDFE92F46681B20A0) {
            return address(0);
        }
        return ecrecover(ethHash, v, r, s);
    }

    /// @dev No transfer hooks/allowances - credit issuance, not trading, is in scope.
    function _mint(address to, uint256 amount) internal {
        totalSupply += amount;
        balanceOf[to] += amount;
        emit Transfer(address(0), to, amount);
    }

    /// @notice Bare-minimum ERC20-like transfer so minted credits are movable.
    function transfer(address to, uint256 amount) external returns (bool) {
        require(to != address(0), "CarbonRegistry: zero address");
        require(balanceOf[msg.sender] >= amount, "CarbonRegistry: insufficient balance");
        balanceOf[msg.sender] -= amount;
        balanceOf[to] += amount;
        emit Transfer(msg.sender, to, amount);
        return true;
    }
}
