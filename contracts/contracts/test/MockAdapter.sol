// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import { IAdapter } from "../../contracts/hashi/interfaces/IAdapter.sol";

/**
 * @title MockAdapter
 * @notice Mock implementation of IAdapter for testing purposes
 */
contract MockAdapter is IAdapter {
    mapping(uint256 => mapping(uint256 => bytes32)) private hashes;

    /**
     * @inheritdoc IAdapter
     */
    function getHash(uint256 domain, uint256 id) external view returns (bytes32 hash) {
        return hashes[domain][id];
    }

    /**
     * @notice Sets a hash for testing purposes
     * @param domain The domain identifier
     * @param id The ID identifier  
     * @param hash The hash to store
     */
    function setHash(uint256 domain, uint256 id, bytes32 hash) external {
        hashes[domain][id] = hash;
        emit HashStored(id, hash);
    }
}