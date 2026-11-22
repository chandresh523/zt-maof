// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;

import {Ownable} from "@openzeppelin/contracts/access/Ownable.sol";
import {ERC1155} from "@openzeppelin/contracts/token/ERC1155/ERC1155.sol";
import {ERC1155Holder} from "@openzeppelin/contracts/token/ERC1155/utils/ERC1155Holder.sol";
import {BLS} from "./BLS.sol";
import {VerifierRegistry} from "./VerifierRegistry.sol";
import {SatellitePassRegistry} from "./SatellitePassRegistry.sol";

/// @title CreditMinter
/// @notice ERC-1155 carbon credits minted from committee attestations. A submission must pass
///         G1 (aggregate BLS signature), G2 (admission, signer threshold, cluster quorum),
///         G3 (certified L2 radius), G4 (scene freshness) and G5 (per-class carbon band). The
///         credit then sits in escrow for a dispute window before it reaches the developer.
///         The contract also holds developer bonds, the juror pool and disputes, and accepts
///         equivocation proofs against verifiers.
contract CreditMinter is ERC1155, ERC1155Holder, Ownable {
    bytes public constant DST = "ZT-MAOF-V1_BLS_SIG_BLS12381G2_XMD:SHA-256_SSWU_RO_NUL_";
    uint256 public constant RADIUS_SCALE = 1e6; // fixed point for radii: 250000 = 0.25
    uint256 public constant MAX_JURORS = 64; // bounds the cost of a panel draw

    /// The signed statement; payload() binds every field plus chain id and this contract.
    struct Attestation {
        address developer; // beneficiary
        bytes32 tileId;
        uint8 classId;
        uint256 quantityTco2e; // whole tCO2e, also the ERC-1155 amount
        bytes32 imageHash; // hash of the 13-band input tensor
        bytes32 sceneId; // satellite pass
        uint64 epoch; // revisit epoch
        uint256 certifiedRadiusL2; // RADIUS_SCALE fixed point
    }

    enum Reject {
        None,
        Replay,
        UnknownScene, // G4
        StaleScene, // G4
        QuantityOutOfBand, // G5
        RadiusTooSmall, // G3
        NotAdmitted, // G2
        BelowThreshold, // G2
        TooFewClusters, // G2
        BadSignature // G1
    }

    enum Status {
        None,
        Escrowed,
        Disputed,
        Finalized,
        Burned
    }

    struct Params {
        uint128 submissionFee; // paid by every attempt, kept on rejection
        uint128 minBond; // developer bond locked per credit in escrow; slashed if a dispute is upheld
        uint128 challengeBond;
        uint128 jurorStake; // exact stake per juror seat
        uint64 minRadius; // G3 threshold, RADIUS_SCALE fixed point
        uint64 disputeWindow; // seconds
        uint64 votingPeriod; // seconds
        uint8 panelSize; // odd
    }

    struct Band {
        uint128 floor;
        uint128 ceiling; // 0 = class not mintable
    }

    struct Credit {
        address developer;
        Status status;
        uint64 windowEnd;
        uint256 amount;
        uint256 bondLocked;
        uint256 activeDispute;
    }

    struct Dispute {
        uint256 tokenId;
        address challenger;
        uint64 voteEnd;
        uint8 up;
        uint8 down;
        bool resolved;
        bool upheld;
        uint256 bond;
        address[] panel;
    }

    uint8 private constant SEATED = 1;
    uint8 private constant VOTED_UPHOLD = 2;
    uint8 private constant VOTED_REJECT = 3;

    VerifierRegistry public immutable registry;
    SatellitePassRegistry public immutable passes;

    Params public params;
    mapping(uint8 => Band) public bands;
    mapping(uint256 => Credit) public credits; // tokenId => credit
    mapping(uint256 => Dispute) internal _disputes;
    mapping(uint256 => mapping(address => uint8)) public ballot; // disputeId => juror => seat/vote
    uint256 public disputeCount;

    mapping(address => uint256) public bond;
    mapping(address => uint256) public lockedBond;

    address[] public jurors;
    mapping(address => uint256) internal _jurorIndex; // position + 1
    mapping(address => uint256) public jurorStakeOf;
    mapping(address => uint256) public activeCases;

    mapping(address => uint256) public withdrawable; // pull payments
    uint256 public treasury; // submission fees

    event CreditEscrowed(
        uint256 indexed tokenId, address indexed developer, bytes32 tileId, uint64 epoch, uint8 classId, uint256 amount, uint32 signerBitmap, uint64 windowEnd
    );
    event SubmissionRejected(uint256 indexed tokenId, address indexed developer, Reject reason);
    event CreditFinalized(uint256 indexed tokenId, address indexed developer);
    event Challenged(uint256 indexed disputeId, uint256 indexed tokenId, address challenger, address[] panel, uint64 voteEnd);
    event Voted(uint256 indexed disputeId, address indexed juror, bool uphold);
    event DisputeResolved(uint256 indexed disputeId, uint256 indexed tokenId, bool upheld, uint256 pot);
    event EquivocationProven(uint8 indexed verifierId, bytes32 tileId, uint64 epoch, address reporter, uint256 slashed);
    event BondChanged(address indexed developer, uint256 bond);
    event BandSet(uint8 indexed classId, uint128 floor, uint128 ceiling);
    event ParamsSet(Params p);

    error FeeTooLow();
    error NotDeveloper();
    error InsufficientBond();
    error Halted(uint256 k);
    error NotFinalizable();
    error NotChallengeable();
    error WrongAmount();
    error NotEnoughJurors();
    error VotingClosed();
    error NotSeated();
    error VotingOpen();
    error NoOpenDispute();
    error JurorPoolFull();
    error AlreadyJuror();
    error NotJuror();
    error JurorBusy();
    error BadParams();
    error NotEquivocation();
    error InvalidEvidence();
    error TransferFailed();

    constructor(VerifierRegistry registry_, SatellitePassRegistry passes_, Params memory p) ERC1155("") Ownable(msg.sender) {
        registry = registry_;
        passes = passes_;
        setParams(p);
    }

    // ---------------------------------------------------------------- governance

    function setParams(Params memory p) public onlyOwner {
        if (p.panelSize == 0 || p.panelSize % 2 == 0 || p.panelSize > MAX_JURORS || p.disputeWindow == 0 || p.votingPeriod == 0) {
            revert BadParams();
        }
        params = p;
        emit ParamsSet(p);
    }

    /// @notice G5 band for a class, in whole tCO2e per tile. ceiling = 0 disables the class.
    function setBand(uint8 classId, uint128 floor, uint128 ceiling) external onlyOwner {
        if (ceiling != 0 && (floor == 0 || floor > ceiling)) revert BadParams();
        bands[classId] = Band(floor, ceiling);
        emit BandSet(classId, floor, ceiling);
    }

    function withdrawTreasury(address payable to) external onlyOwner {
        uint256 amount = treasury;
        treasury = 0;
        _send(to, amount);
    }

    // ---------------------------------------------------------------- developer bond

    function depositBond() external payable {
        bond[msg.sender] += msg.value;
        emit BondChanged(msg.sender, bond[msg.sender]);
    }

    /// @notice Withdraw bond not locked by credits still in escrow or under dispute.
    function withdrawBond(uint256 amount) external {
        if (bond[msg.sender] < lockedBond[msg.sender] + amount) revert InsufficientBond();
        bond[msg.sender] -= amount;
        emit BondChanged(msg.sender, bond[msg.sender]);
        _send(payable(msg.sender), amount);
    }

    // ---------------------------------------------------------------- submission

    /// @notice Submit a committee attestation. Reverts (fee refunded) only if the fee is short,
    ///         the caller is not the attested developer, the bond cannot cover one more credit,
    ///         or minting is halted (K < 4). Otherwise the fee is kept whatever happens: a gate
    ///         failure emits SubmissionRejected and returns its reason, so every attempt pays.
    /// @param signerBitmap bit i set = verifier i signed.
    /// @param aggregateSignature sum of the signers' G2 signatures, EIP-2537 encoded (256 bytes).
    function submit(Attestation calldata a, uint32 signerBitmap, bytes calldata aggregateSignature)
        external
        payable
        returns (uint256 tokenId, Reject reason)
    {
        Params memory p = params;
        if (msg.value < p.submissionFee) revert FeeTooLow();
        if (msg.sender != a.developer) revert NotDeveloper();
        if (bond[msg.sender] < lockedBond[msg.sender] + p.minBond) revert InsufficientBond();
        uint256 k = registry.clusterCount();
        if (k < registry.MIN_CLUSTERS()) revert Halted(k);
        treasury += msg.value; // any excess over the fee is kept too

        tokenId = creditId(a.tileId, a.epoch);
        reason = _gates(a, signerBitmap, aggregateSignature, tokenId, p.minRadius);
        if (reason != Reject.None) {
            emit SubmissionRejected(tokenId, msg.sender, reason);
            return (tokenId, reason);
        }

        uint64 windowEnd = uint64(block.timestamp) + p.disputeWindow;
        credits[tokenId] = Credit(msg.sender, Status.Escrowed, windowEnd, a.quantityTco2e, p.minBond, 0);
        lockedBond[msg.sender] += p.minBond;
        _mint(address(this), tokenId, a.quantityTco2e, ""); // escrow
        emit CreditEscrowed(tokenId, msg.sender, a.tileId, a.epoch, a.classId, a.quantityTco2e, signerBitmap, windowEnd);
    }

    /// Cheap gates first, the pairing last.
    function _gates(Attestation calldata a, uint32 bitmap, bytes calldata sig, uint256 tokenId, uint256 minRadius)
        internal
        view
        returns (Reject)
    {
        if (credits[tokenId].status != Status.None) return Reject.Replay;

        SatellitePassRegistry.SceneStatus s = passes.status(a.sceneId); // G4
        if (s == SatellitePassRegistry.SceneStatus.Unknown) return Reject.UnknownScene;
        if (s == SatellitePassRegistry.SceneStatus.Stale) return Reject.StaleScene;

        Band memory b = bands[a.classId]; // G5
        if (b.ceiling == 0 || a.quantityTco2e < b.floor || a.quantityTco2e > b.ceiling) return Reject.QuantityOutOfBand;

        if (a.certifiedRadiusL2 < minRadius) return Reject.RadiusTooSmall; // G3 (L2 threats only)

        VerifierRegistry.Quorum memory q = registry.evaluate(bitmap); // G2
        if (!q.allAdmitted) return Reject.NotAdmitted;
        if (q.signers < q.rawQuorum) return Reject.BelowThreshold;
        if (q.clusterVotes < q.clusterQuorum) return Reject.TooFewClusters;

        if (!BLS.verify(q.aggPk, sig, BLS.hashToG2(payload(a), DST))) return Reject.BadSignature; // G1
        return Reject.None;
    }

    /// @notice The exact bytes every verifier signs (and the Python library reproduces).
    function payload(Attestation calldata a) public view returns (bytes memory) {
        return abi.encode(
            block.chainid,
            address(this),
            a.developer,
            a.tileId,
            a.classId,
            a.quantityTco2e,
            a.imageHash,
            a.sceneId,
            a.epoch,
            a.certifiedRadiusL2
        );
    }

    function creditId(bytes32 tileId, uint64 epoch) public pure returns (uint256) {
        return uint256(keccak256(abi.encode(tileId, epoch)));
    }

    /// @notice After the window, with no dispute open, release the credit to the developer.
    function finalize(uint256 tokenId) external {
        Credit storage c = credits[tokenId];
        if (c.status != Status.Escrowed || block.timestamp <= c.windowEnd) revert NotFinalizable();
        c.status = Status.Finalized;
        lockedBond[c.developer] -= c.bondLocked;
        emit CreditFinalized(tokenId, c.developer);
        _safeTransferFrom(address(this), c.developer, tokenId, c.amount, "");
    }

    // ---------------------------------------------------------------- jurors

    /// @notice Join the juror pool with exactly `jurorStake` (one seat per address, equal
    ///         stakes, so a uniform draw over addresses is a stake-weighted draw).
    function joinJurorPool() external payable {
        if (_jurorIndex[msg.sender] != 0) revert AlreadyJuror();
        if (msg.value != params.jurorStake) revert WrongAmount();
        if (jurors.length >= MAX_JURORS) revert JurorPoolFull();
        jurors.push(msg.sender);
        _jurorIndex[msg.sender] = jurors.length;
        jurorStakeOf[msg.sender] = msg.value;
    }

    /// @notice Leave the pool when not seated on an open dispute; the stake becomes withdrawable.
    function leaveJurorPool() external {
        uint256 idx = _jurorIndex[msg.sender];
        if (idx == 0) revert NotJuror();
        if (activeCases[msg.sender] != 0) revert JurorBusy();
        address last = jurors[jurors.length - 1];
        jurors[idx - 1] = last;
        _jurorIndex[last] = idx;
        jurors.pop();
        delete _jurorIndex[msg.sender];
        withdrawable[msg.sender] += jurorStakeOf[msg.sender];
        jurorStakeOf[msg.sender] = 0;
    }

    function jurorCount() external view returns (uint256) {
        return jurors.length;
    }

    // ---------------------------------------------------------------- disputes

    /// @notice Challenge a credit in escrow, during its window, by posting the challenge bond.
    ///         Draws a panel; the credit cannot be finalized until the dispute resolves.
    function challenge(uint256 tokenId) external payable returns (uint256 disputeId) {
        Credit storage c = credits[tokenId];
        if (c.status != Status.Escrowed || block.timestamp > c.windowEnd || msg.sender == c.developer) revert NotChallengeable();
        if (msg.value != params.challengeBond) revert WrongAmount();
        disputeId = ++disputeCount;
        Dispute storage d = _disputes[disputeId];
        d.tokenId = tokenId;
        d.challenger = msg.sender;
        d.voteEnd = uint64(block.timestamp) + params.votingPeriod;
        d.bond = msg.value;
        _drawPanel(d, disputeId, c.developer);
        c.status = Status.Disputed;
        c.activeDispute = disputeId;
        emit Challenged(disputeId, tokenId, msg.sender, d.panel, d.voteEnd);
    }

    /// Partial Fisher-Yates over the pool, excluding the developer and the challenger.
    /// PROTOTYPE RANDOMNESS: the seed is the previous block hash. The block producer can bias
    /// it and the challenger sees it before sending, so a challenger can time the draw. Use a
    /// VRF or a commit-reveal beacon in anything beyond a prototype.
    function _drawPanel(Dispute storage d, uint256 disputeId, address developer) private {
        uint256 n = jurors.length;
        address[] memory pool = new address[](n);
        uint256 m;
        for (uint256 i = 0; i < n; ++i) {
            address j = jurors[i];
            if (j != developer && j != d.challenger) pool[m++] = j;
        }
        uint256 size = params.panelSize;
        if (m < size) revert NotEnoughJurors();
        uint256 seed = uint256(keccak256(abi.encode(blockhash(block.number - 1), disputeId, d.tokenId)));
        for (uint256 i = 0; i < size; ++i) {
            uint256 r = i + uint256(keccak256(abi.encode(seed, i))) % (m - i);
            (pool[i], pool[r]) = (pool[r], pool[i]);
            d.panel.push(pool[i]);
            ballot[disputeId][pool[i]] = SEATED;
            ++activeCases[pool[i]];
        }
    }

    function vote(uint256 disputeId, bool uphold) external {
        Dispute storage d = _disputes[disputeId];
        if (d.resolved || block.timestamp > d.voteEnd) revert VotingClosed();
        if (ballot[disputeId][msg.sender] != SEATED) revert NotSeated();
        ballot[disputeId][msg.sender] = uphold ? VOTED_UPHOLD : VOTED_REJECT;
        if (uphold) ++d.up;
        else ++d.down;
        emit Voted(disputeId, msg.sender, uphold);
    }

    /// @notice Close a dispute once every panelist has voted or the voting period is over.
    ///         Upheld iff a strict majority of the whole panel voted to uphold (silence counts
    ///         against the challenger).
    ///         Upheld: credit burned; the developer bond locked for it is slashed, half to the
    ///         challenger (who also gets the challenge bond back), half to the jurors who voted
    ///         uphold. Rejected: the challenge bond goes half to the developer, half to the jurors
    ///         who voted reject; the credit returns to escrow and can be challenged again until
    ///         its window closes. Rounding dust, and a juror half nobody earned, go to the
    ///         winning party.
    function resolve(uint256 disputeId) external {
        Dispute storage d = _disputes[disputeId];
        if (d.challenger == address(0) || d.resolved) revert NoOpenDispute();
        uint256 size = d.panel.length;
        if (block.timestamp <= d.voteEnd && d.up + d.down < size) revert VotingOpen();
        d.resolved = true;
        bool upheld = 2 * uint256(d.up) > size;
        d.upheld = upheld;

        Credit storage c = credits[d.tokenId];
        c.activeDispute = 0;
        address party;
        uint256 pot;
        if (upheld) {
            c.status = Status.Burned;
            pot = c.bondLocked; // bond >= lockedBond always holds, so this much is there
            bond[c.developer] -= pot;
            lockedBond[c.developer] -= pot;
            party = d.challenger;
            withdrawable[d.challenger] += d.bond;
            _burn(address(this), d.tokenId, c.amount);
            emit BondChanged(c.developer, bond[c.developer]);
        } else {
            c.status = Status.Escrowed;
            pot = d.bond;
            party = c.developer;
        }

        uint8 winning = upheld ? VOTED_UPHOLD : VOTED_REJECT;
        uint256 winners = upheld ? d.up : d.down;
        uint256 each = winners == 0 ? 0 : (pot / 2) / winners;
        for (uint256 i = 0; i < size; ++i) {
            address j = d.panel[i];
            --activeCases[j];
            if (ballot[disputeId][j] == winning) withdrawable[j] += each;
        }
        withdrawable[party] += pot - each * winners;
        emit DisputeResolved(disputeId, d.tokenId, upheld, pot);
    }

    function dispute(uint256 disputeId)
        external
        view
        returns (uint256 tokenId, address challenger, uint64 voteEnd, uint8 up, uint8 down, bool resolved, bool upheld, address[] memory panel)
    {
        Dispute storage d = _disputes[disputeId];
        return (d.tokenId, d.challenger, d.voteEnd, d.up, d.down, d.resolved, d.upheld, d.panel);
    }

    // ---------------------------------------------------------------- equivocation

    /// @notice Slash a verifier that signed two conflicting statements about one (tileId, epoch):
    ///         a different class or a different quantity. Both are single signatures checked
    ///         against the verifier's registered key. Being fooled is not slashable; only this is.
    function proveEquivocation(uint8 verifierId, Attestation calldata a, bytes calldata sigA, Attestation calldata b, bytes calldata sigB)
        external
        returns (uint256 slashed)
    {
        if (a.tileId != b.tileId || a.epoch != b.epoch) revert NotEquivocation();
        if (a.classId == b.classId && a.quantityTco2e == b.quantityTco2e) revert NotEquivocation();
        bytes memory pk = registry.publicKey(verifierId);
        if (!BLS.verify(pk, sigA, BLS.hashToG2(payload(a), DST)) || !BLS.verify(pk, sigB, BLS.hashToG2(payload(b), DST))) {
            revert InvalidEvidence();
        }
        slashed = registry.slash(verifierId, msg.sender);
        emit EquivocationProven(verifierId, a.tileId, a.epoch, msg.sender, slashed);
    }

    // ---------------------------------------------------------------- payments

    function withdraw() external {
        uint256 amount = withdrawable[msg.sender];
        withdrawable[msg.sender] = 0;
        _send(payable(msg.sender), amount);
    }

    function _send(address payable to, uint256 amount) private {
        (bool ok,) = to.call{value: amount}("");
        if (!ok) revert TransferFailed();
    }

    function supportsInterface(bytes4 id) public view override(ERC1155, ERC1155Holder) returns (bool) {
        return super.supportsInterface(id);
    }
}
