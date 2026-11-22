// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;

import {Ownable} from "@openzeppelin/contracts/access/Ownable.sol";

/// @title SatellitePassRegistry
/// @notice An oracle role records satellite passes (scene id, acquisition time). Gate G4 asks
///         whether a scene is known and recent: block.timestamp - acquisitionTime <= maxAge.
contract SatellitePassRegistry is Ownable {
    enum SceneStatus {
        Fresh,
        Unknown,
        Stale
    }

    address public oracle;
    uint64 public maxAge; // seconds, e.g. sized to the Sentinel-2 revisit cadence
    mapping(bytes32 => uint64) public acquisitionTime; // 0 = never registered

    event SceneRegistered(bytes32 indexed sceneId, uint64 acquisitionTime);
    event OracleSet(address oracle);
    event MaxAgeSet(uint64 maxAge);

    error NotOracle();
    error BadTime();
    error AlreadyRegistered();

    constructor(address oracle_, uint64 maxAge_) Ownable(msg.sender) {
        oracle = oracle_;
        maxAge = maxAge_;
    }

    function setOracle(address o) external onlyOwner {
        oracle = o;
        emit OracleSet(o);
    }

    function setMaxAge(uint64 s) external onlyOwner {
        maxAge = s;
        emit MaxAgeSet(s);
    }

    /// @notice Record a pass once. The acquisition time cannot lie in the future.
    function registerScene(bytes32 sceneId, uint64 t) external {
        if (msg.sender != oracle) revert NotOracle();
        if (t == 0 || t > block.timestamp) revert BadTime();
        if (acquisitionTime[sceneId] != 0) revert AlreadyRegistered();
        acquisitionTime[sceneId] = t;
        emit SceneRegistered(sceneId, t);
    }

    function status(bytes32 sceneId) external view returns (SceneStatus) {
        uint64 t = acquisitionTime[sceneId];
        if (t == 0) return SceneStatus.Unknown;
        return block.timestamp - t <= maxAge ? SceneStatus.Fresh : SceneStatus.Stale;
    }
}
