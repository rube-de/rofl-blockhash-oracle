// SPDX-License-Identifier: LGPL-3.0-only
pragma solidity ^0.8.0;

interface IAdapter {
    error ConflictingBlockHeader(uint256 blockNumber, bytes32 blockHash, bytes32 storedBlockHash);
    error InvalidBlockHeaderRLP();

    event HashStored(uint256 indexed id, bytes32 indexed hash);

    function getHash(uint256 domain, uint256 id) external view returns (bytes32 hash);
}