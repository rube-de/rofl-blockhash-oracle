// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import { IReporter } from "../../hashi/interfaces/IReporter.sol";

/**
 * @title IReporterLiteEmitter
 * @author ROFL Blockhash Oracle Team
 * @notice Interface for the simplified ReporterLite emitter contract on Ethereum
 * @dev This is a lightweight event emitter that allows users to request block headers
 * @dev The emitted events are monitored by off-chain ROFL components for cross-chain processing
 * @dev This interface is specifically for the Ethereum-side event emitter, not the full oracle
 */
interface IReporterLiteEmitter is IReporter{


    // ========== Custom Errors ==========

    /**
     * @notice Thrown when an invalid block number is requested
     * @param blockNumber The invalid block number that was requested
     */
    error InvalidBlockNumber(uint256 blockNumber);

    /**
     * @notice Thrown when a duplicate request is attempted
     * @param blockNumber The block number that was already requested
     * @param nonce The nonce that indicates a duplicate request
     */
    error DuplicateRequest(uint256 blockNumber, bytes32 nonce);

    /**
     * @notice Thrown when the target adapter address is invalid
     * @param targetAdapter The invalid adapter address
     */
    error InvalidTargetAdapter(address targetAdapter);

    /**
     * @notice Thrown when the target chain ID is invalid
     * @param targetChainId The invalid chain ID
     */
    error InvalidTargetChainId(uint256 targetChainId);

    // ========== Functions ==========

    /**
     * @notice Request a block header to be relayed to a target adapter on another chain
     * @dev Emits a BlockDispatched event that is monitored by ROFL off-chain components
     * @dev The function should prevent duplicate requests for the same block and target
     * @dev Gas target: < 1,200 gas
     * @param targetAdapter Address of the RoflAdapter on the target chain
     * @param targetChainId Chain ID where the target adapter resides
     * @param blockNumber The block number to request (must be finalized)
     * @param nonce Unique identifier to prevent duplicate processing
     */
    function requestHeader(
        address targetAdapter,
        uint256 targetChainId,
        uint256 blockNumber,
        bytes32 nonce
    ) external;
}