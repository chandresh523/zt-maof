// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;

/// @title BLS12-381 signatures on the EIP-2537 precompiles (Prague)
/// @notice Minimal-pubkey-size BLS: public keys in G1 (128 bytes), signatures in G2 (256 bytes).
///         Encodings follow EIP-2537. An Fp element is 64 bytes big-endian whose top 16 bytes are
///         zero; G1 = x || y; Fp2 = c0 || c1; G2 = x || y; the point at infinity is all zeros.
///         Messages go to G2 with RFC 9380 hash_to_curve, suite BLS12381G2_XMD:SHA-256_SSWU_RO_.
library BLS {
    address private constant MODEXP = address(0x05);
    address private constant G1ADD = address(0x0b);
    address private constant G1MSM = address(0x0c);
    address private constant G2ADD = address(0x0d);
    address private constant PAIRING_CHECK = address(0x0f);
    address private constant MAP_FP2_TO_G2 = address(0x11);

    /// EIP-2537 price of a two-pair PAIRING_CHECK. The signature is caller-supplied, and a failing
    /// precompile burns all gas it was given, so verify() forwards exactly this much.
    uint256 internal constant PAIRING_GAS_2 = 37_700 + 2 * 32_600;

    // Base field modulus p as the two words of its 64-byte EIP-2537 encoding.
    uint256 private constant P_HI = 0x1a0111ea397fe69a4b1ba7b6434bacd7;
    uint256 private constant P_LO = 0x64774b84f38512bf6730d2a0f6b0f6241eabfffeb153ffffb9feffffffffaaab;

    // -G1, the negated G1 generator, as four words.
    uint256 private constant NEG_G1_X_HI = 0x17f1d3a73197d7942695638c4fa9ac0f;
    uint256 private constant NEG_G1_X_LO = 0xc3688c4f9774b905a14e3a3f171bac586c55e83ff97a1aeffb3af00adb22c6bb;
    uint256 private constant NEG_G1_Y_HI = 0x114d1d6855d545a8aa7d76c8cf2e21f2;
    uint256 private constant NEG_G1_Y_LO = 0x67816aef1db507c96655b9d5caac42364e6f38ba0ecb751bad54dcd6b939c2ca;

    /// @notice RFC 9380 hash_to_curve to G2. EIP-2537's MAP_FP2_TO_G2 already clears the cofactor.
    ///         Cofactor clearing is a group homomorphism, so map(u0) + map(u1) equals the RFC's
    ///         clear_cofactor(map_to_curve(u0) + map_to_curve(u1)).
    function hashToG2(bytes memory message, bytes memory dst) internal view returns (bytes memory) {
        bytes memory u = expandMsgXmd(message, dst); // 256 bytes = four 64-byte chunks
        bytes memory q0 = _call(MAP_FP2_TO_G2, abi.encodePacked(_modP(u, 0), _modP(u, 1)), 256);
        bytes memory q1 = _call(MAP_FP2_TO_G2, abi.encodePacked(_modP(u, 2), _modP(u, 3)), 256);
        return _call(G2ADD, abi.encodePacked(q0, q1), 256);
    }

    /// @notice RFC 9380 expand_message_xmd with SHA-256 and len_in_bytes = 256 (ell = 8): the
    ///         length hash_to_field needs for two Fp2 elements at L = 64.
    function expandMsgXmd(bytes memory message, bytes memory dst) internal pure returns (bytes memory out) {
        require(dst.length <= 255, "BLS: DST too long");
        bytes memory dstPrime = abi.encodePacked(dst, uint8(dst.length));
        // msg_prime = Z_pad(64 zero bytes) || msg || I2OSP(256, 2) || I2OSP(0, 1) || DST_prime
        bytes32 b0 = sha256(abi.encodePacked(new bytes(64), message, uint16(256), uint8(0), dstPrime));
        bytes32 bi = sha256(abi.encodePacked(b0, uint8(1), dstPrime));
        out = new bytes(256);
        assembly ("memory-safe") { mstore(add(out, 0x20), bi) }
        for (uint256 i = 2; i <= 8; ++i) {
            bi = sha256(abi.encodePacked(b0 ^ bi, uint8(i), dstPrime));
            assembly ("memory-safe") { mstore(add(out, mul(0x20, i)), bi) } // out[32(i-1) : 32i]
        }
    }

    /// @notice e(-G1, sig) * e(pk, h) == 1, i.e. e(pk, H(m)) == e(G1, sig).
    ///         Returns false (never reverts) for a malformed, off-curve or out-of-subgroup
    ///         signature, an identity key or an identity signature.
    function verify(bytes memory pk, bytes memory sig, bytes memory h) internal view returns (bool) {
        if (pk.length != 128 || sig.length != 256 || h.length != 256 || isZero(pk) || isZero(sig)) return false;
        bytes memory input = abi.encodePacked(NEG_G1_X_HI, NEG_G1_X_LO, NEG_G1_Y_HI, NEG_G1_Y_LO, sig, pk, h);
        (bool ok, bytes memory out) = PAIRING_CHECK.staticcall{gas: PAIRING_GAS_2}(input);
        return ok && out.length == 32 && uint256(bytes32(out)) == 1;
    }

    /// @notice a + b in G1. Both inputs must be valid curve points (registered keys are).
    function g1Add(bytes memory a, bytes memory b) internal view returns (bytes memory) {
        return _call(G1ADD, abi.encodePacked(a, b), 128);
    }

    /// @notice True iff `p` is a canonical, non-identity G1 point in the r-order subgroup.
    ///         G1MSM runs EIP-2537's encoding, curve and subgroup checks and fails otherwise;
    ///         with scalar 1 it returns the point itself.
    function isValidG1(bytes memory p) internal view returns (bool) {
        if (p.length != 128 || isZero(p)) return false;
        (bool ok, bytes memory out) = G1MSM.staticcall(abi.encodePacked(p, uint256(1)));
        return ok && out.length == 128 && keccak256(out) == keccak256(p);
    }

    function isZero(bytes memory b) internal pure returns (bool) {
        for (uint256 i = 0; i < b.length; i += 32) {
            bytes32 w;
            assembly ("memory-safe") { w := mload(add(add(b, 0x20), i)) }
            if (w != 0) return false;
        }
        return true;
    }

    /// OS2IP(u[64i : 64i + 64]) mod p through MODEXP (base^1 mod p); 64-byte Fp encoding out.
    function _modP(bytes memory u, uint256 i) private view returns (bytes memory) {
        bytes32 hi;
        bytes32 lo;
        assembly ("memory-safe") {
            hi := mload(add(u, add(0x20, mul(i, 0x40))))
            lo := mload(add(u, add(0x40, mul(i, 0x40))))
        }
        // MODEXP input: len(B)=64 | len(E)=1 | len(M)=64 | B | E=0x01 | M=p
        return _call(MODEXP, abi.encodePacked(uint256(64), uint256(1), uint256(64), hi, lo, uint8(1), P_HI, P_LO), 64);
    }

    function _call(address precompile, bytes memory input, uint256 outLen) private view returns (bytes memory out) {
        bool ok;
        (ok, out) = precompile.staticcall(input);
        require(ok && out.length == outLen, "BLS: precompile failed");
    }
}
