// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;

import {Ownable} from "@openzeppelin/contracts/access/Ownable.sol";
import {BLS} from "./BLS.sol";

/// @title VerifierRegistry
/// @notice The verifier committee as governance sees it: one BLS key (G1) per verifier, the hash
///         of its model weights, its cluster from the Correlated-Failure Audit, an admission flag
///         and operator stake. Turns a signer bitmap into the quorum facts gate G2 checks.
///         Governance is a single owner here (prototype).
contract VerifierRegistry is Ownable {
    uint256 public constant MAX_VERIFIERS = 32; // ids 0..31, one bit each in the signer bitmap
    uint256 public constant MIN_CLUSTERS = 4; // minting halts while K < 4
    /// Proof-of-possession DST. A verifier signs its own 128-byte key; this blocks rogue-key
    /// attacks on the aggregate key (sum of signer keys).
    bytes public constant POP_DST = "ZT-MAOF-V1_BLS_POP_BLS12381G2_XMD:SHA-256_SSWU_RO_POP_";

    struct Verifier {
        address operator;
        uint8 clusterId; // 0..31
        bool registered;
        bool admitted;
        bool slashed;
        uint64 releasedAt; // last de-admission; starts the stake unbonding clock
        uint256 stake;
        bytes32 weightsHash;
        // EIP-2537 G1 key in three slots: the high 16 bytes of x and of y share one slot.
        uint128 pkXHi;
        uint128 pkYHi;
        bytes32 pkXLo;
        bytes32 pkYLo;
    }

    /// What gate G2 needs to know about a signer bitmap.
    struct Quorum {
        bytes aggPk; // sum of the signers' keys; empty unless every signer is admitted
        uint256 signers; // popcount of the bitmap
        uint256 clusterVotes; // clusters in which a strict majority of admitted members signed
        uint256 k; // K: clusters with at least one admitted verifier
        uint256 rawQuorum; // max(tStar, ceil(2n/3)), n = admitted verifiers
        uint256 clusterQuorum; // ceil(2K/3)
        bool allAdmitted;
    }

    mapping(uint8 => Verifier) internal _v;
    mapping(bytes32 => bool) public keyUsed; // keccak256(pk); one key, one verifier
    uint8[32] public clusterSize; // admitted verifiers per cluster
    uint8 public clusterCount; // K
    uint8 public admittedCount; // n
    uint8 public tStar; // plain signer threshold
    address public slasher; // the credit minter; may slash on proven equivocation
    uint256 public minOperatorStake;
    uint64 public unbondingPeriod;
    uint256 public treasury; // governance's share of slashed stake
    mapping(address => uint256) public withdrawable;

    event VerifierRegistered(uint8 indexed id, address operator, uint8 clusterId, bytes32 weightsHash);
    event AdmissionChanged(uint8 indexed id, bool admitted, uint8 k, uint8 n);
    event StakeDeposited(uint8 indexed id, uint256 amount);
    event VerifierSlashed(uint8 indexed id, address reporter, uint256 amount);
    event ThresholdSet(uint8 tStar);

    error BadId();
    error BadThreshold();
    error AlreadyRegistered();
    error NotRegistered();
    error InvalidKey();
    error KeyInUse();
    error InvalidProofOfPossession();
    error StakeTooLow();
    error IsSlashed();
    error OperatorSplitAcrossClusters();
    error NoChange();
    error NotSlasher();
    error NotOperator();
    error StakeLocked();
    error TransferFailed();

    constructor(uint8 tStar_, uint256 minOperatorStake_, uint64 unbondingPeriod_) Ownable(msg.sender) {
        setThreshold(tStar_);
        minOperatorStake = minOperatorStake_;
        unbondingPeriod = unbondingPeriod_;
    }

    // ---------------------------------------------------------------- governance

    function setThreshold(uint8 t) public onlyOwner {
        if (t == 0 || t > MAX_VERIFIERS) revert BadThreshold();
        tStar = t;
        emit ThresholdSet(t);
    }

    function setSlasher(address s) external onlyOwner {
        slasher = s;
    }

    function setStakeRules(uint256 minStake, uint64 unbonding) external onlyOwner {
        minOperatorStake = minStake;
        unbondingPeriod = unbonding;
    }

    /// @notice Register verifier `id`. `pk` is its EIP-2537 G1 key; `pop` is its BLS signature
    ///         (G2) over `pk` under POP_DST. msg.value, if any, is credited as operator stake.
    ///         A new verifier starts not admitted.
    function registerVerifier(uint8 id, address operator, bytes calldata pk, bytes calldata pop, bytes32 weightsHash, uint8 clusterId)
        external
        payable
        onlyOwner
    {
        if (id >= MAX_VERIFIERS || clusterId >= MAX_VERIFIERS || operator == address(0)) revert BadId();
        Verifier storage v = _v[id];
        if (v.registered) revert AlreadyRegistered();
        if (!BLS.isValidG1(pk)) revert InvalidKey();
        bytes32 kh = keccak256(pk);
        if (keyUsed[kh]) revert KeyInUse();
        if (!BLS.verify(pk, pop, BLS.hashToG2(pk, POP_DST))) revert InvalidProofOfPossession();
        keyUsed[kh] = true;
        (bytes32 xHi, bytes32 xLo, bytes32 yHi, bytes32 yLo) = abi.decode(pk, (bytes32, bytes32, bytes32, bytes32));
        v.operator = operator;
        v.clusterId = clusterId;
        v.registered = true;
        v.weightsHash = weightsHash;
        v.pkXHi = uint128(uint256(xHi)); // the top 16 bytes are zero (checked by isValidG1)
        v.pkYHi = uint128(uint256(yHi));
        v.pkXLo = xLo;
        v.pkYLo = yLo;
        v.stake = msg.value;
        emit VerifierRegistered(id, operator, clusterId, weightsHash);
        if (msg.value > 0) emit StakeDeposited(id, msg.value);
    }

    /// @notice Admit or remove a verifier (outcome of the audit). Admission needs enough stake,
    ///         and all admitted verifiers of one operator must sit in one cluster (independent
    ///         failure is not independent control).
    function setAdmitted(uint8 id, bool admit) external onlyOwner {
        Verifier storage v = _v[id];
        if (!v.registered) revert NotRegistered();
        if (v.admitted == admit) revert NoChange();
        if (admit) {
            if (v.slashed) revert IsSlashed();
            if (v.stake < minOperatorStake) revert StakeTooLow();
            for (uint8 j = 0; j < MAX_VERIFIERS; ++j) {
                Verifier storage w = _v[j];
                if (w.admitted && w.operator == v.operator && w.clusterId != v.clusterId) revert OperatorSplitAcrossClusters();
            }
            _admit(v);
        } else {
            _deadmit(v);
        }
        emit AdmissionChanged(id, admit, clusterCount, admittedCount);
    }

    /// @notice Move a non-admitted verifier to another cluster (after a new audit epoch).
    function setCluster(uint8 id, uint8 clusterId) external onlyOwner {
        Verifier storage v = _v[id];
        if (!v.registered) revert NotRegistered();
        if (v.admitted) revert NoChange(); // de-admit first so the cluster counts stay exact
        if (clusterId >= MAX_VERIFIERS) revert BadId();
        v.clusterId = clusterId;
    }

    function withdrawTreasury(address payable to) external onlyOwner {
        uint256 amount = treasury;
        treasury = 0;
        _send(to, amount);
    }

    // ---------------------------------------------------------------- operators

    function depositStake(uint8 id) external payable {
        Verifier storage v = _v[id];
        if (!v.registered) revert NotRegistered();
        if (v.slashed) revert IsSlashed();
        v.stake += msg.value;
        emit StakeDeposited(id, msg.value);
    }

    /// @notice An operator takes its stake back once the verifier has been out of the committee
    ///         for `unbondingPeriod`, so equivocation evidence can still arrive after removal.
    function withdrawStake(uint8 id) external {
        Verifier storage v = _v[id];
        if (msg.sender != v.operator) revert NotOperator();
        if (v.admitted || block.timestamp < uint256(v.releasedAt) + unbondingPeriod) revert StakeLocked();
        uint256 amount = v.stake;
        v.stake = 0;
        _send(payable(msg.sender), amount);
    }

    function withdraw() external {
        uint256 amount = withdrawable[msg.sender];
        withdrawable[msg.sender] = 0;
        _send(payable(msg.sender), amount);
    }

    // ---------------------------------------------------------------- slashing

    /// @notice Called by the minter after it has checked an equivocation proof. The whole stake
    ///         goes: half to the reporter, half to the treasury (a self-report recovers only half).
    ///         The verifier is removed and can never be re-admitted.
    function slash(uint8 id, address reporter) external returns (uint256 amount) {
        if (msg.sender != slasher) revert NotSlasher();
        Verifier storage v = _v[id];
        if (!v.registered) revert NotRegistered();
        if (v.slashed) revert IsSlashed();
        v.slashed = true;
        if (v.admitted) {
            _deadmit(v);
            emit AdmissionChanged(id, false, clusterCount, admittedCount);
        }
        amount = v.stake;
        v.stake = 0;
        uint256 reward = amount / 2;
        withdrawable[reporter] += reward;
        treasury += amount - reward;
        emit VerifierSlashed(id, reporter, amount);
    }

    // ---------------------------------------------------------------- views

    /// @notice Quorum facts for a signer bitmap (bit i = verifier id i). Stops early, with
    ///         allAdmitted = false, at the first signer that is not admitted.
    function evaluate(uint32 bitmap) external view returns (Quorum memory q) {
        uint256 n = admittedCount;
        q.k = clusterCount;
        q.clusterQuorum = (2 * q.k + 2) / 3;
        uint256 twoThirdsN = (2 * n + 2) / 3;
        q.rawQuorum = tStar > twoThirdsN ? tStar : twoThirdsN;
        uint256[32] memory signersIn;
        for (uint256 id = 0; id < MAX_VERIFIERS; ++id) {
            if ((uint256(bitmap) >> id) & 1 == 0) continue;
            Verifier storage v = _v[uint8(id)];
            if (!v.admitted) return q; // allAdmitted stays false
            bytes memory pk = abi.encodePacked(uint256(v.pkXHi), v.pkXLo, uint256(v.pkYHi), v.pkYLo);
            q.aggPk = q.signers == 0 ? pk : BLS.g1Add(q.aggPk, pk);
            ++q.signers;
            ++signersIn[v.clusterId];
        }
        q.allAdmitted = true;
        uint8[32] memory size = clusterSize;
        for (uint256 c = 0; c < MAX_VERIFIERS; ++c) {
            if (signersIn[c] != 0 && 2 * signersIn[c] > size[c]) ++q.clusterVotes;
        }
    }

    function publicKey(uint8 id) public view returns (bytes memory) {
        Verifier storage v = _v[id];
        if (!v.registered) revert NotRegistered();
        return abi.encodePacked(uint256(v.pkXHi), v.pkXLo, uint256(v.pkYHi), v.pkYLo);
    }

    function verifier(uint8 id)
        external
        view
        returns (address operator, uint8 clusterId, bool registered, bool admitted, bool slashed, uint256 stake, bytes32 weightsHash)
    {
        Verifier storage v = _v[id];
        return (v.operator, v.clusterId, v.registered, v.admitted, v.slashed, v.stake, v.weightsHash);
    }

    // ---------------------------------------------------------------- internal

    function _admit(Verifier storage v) private {
        v.admitted = true;
        ++admittedCount;
        if (clusterSize[v.clusterId]++ == 0) ++clusterCount;
    }

    function _deadmit(Verifier storage v) private {
        v.admitted = false;
        v.releasedAt = uint64(block.timestamp);
        --admittedCount;
        if (--clusterSize[v.clusterId] == 0) --clusterCount;
    }

    function _send(address payable to, uint256 amount) private {
        (bool ok,) = to.call{value: amount}("");
        if (!ok) revert TransferFailed();
    }
}
