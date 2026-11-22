// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;

import {BLS} from "../BLS.sol";

/// Test and gas-measurement wrapper around the BLS library. Not part of the deployment.
contract BLSHarness {
    function hashToG2(bytes calldata m, bytes calldata dst) external view returns (bytes memory) {
        return BLS.hashToG2(m, dst);
    }

    function expandMsgXmd(bytes calldata m, bytes calldata dst) external pure returns (bytes memory) {
        return BLS.expandMsgXmd(m, dst);
    }

    function verify(bytes calldata pk, bytes calldata sig, bytes calldata h) external view returns (bool) {
        return BLS.verify(pk, sig, h);
    }

    function verifyMessage(bytes calldata pk, bytes calldata sig, bytes calldata m, bytes calldata dst) external view returns (bool) {
        return BLS.verify(pk, sig, BLS.hashToG2(m, dst));
    }

    function g1Add(bytes calldata a, bytes calldata b) external view returns (bytes memory) {
        return BLS.g1Add(a, b);
    }

    function isValidG1(bytes calldata p) external view returns (bool) {
        return BLS.isValidG1(p);
    }

    // Gas probes: gas consumed inside the library call, measured with gasleft().

    function hashToG2Gas(bytes calldata m, bytes calldata dst) external view returns (uint256 used) {
        uint256 g = gasleft();
        BLS.hashToG2(m, dst);
        used = g - gasleft();
    }

    function verifyGas(bytes calldata pk, bytes calldata sig, bytes calldata h) external view returns (uint256 used, bool ok) {
        bytes memory pkm = pk;
        bytes memory sigm = sig;
        bytes memory hm = h;
        uint256 g = gasleft();
        ok = BLS.verify(pkm, sigm, hm);
        used = g - gasleft();
    }

    function g1AddGas(bytes calldata a, bytes calldata b) external view returns (uint256 used) {
        bytes memory am = a;
        bytes memory bm = b;
        uint256 g = gasleft();
        BLS.g1Add(am, bm);
        used = g - gasleft();
    }
}
