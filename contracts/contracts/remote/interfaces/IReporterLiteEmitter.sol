// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import { IAdapter } from "../../hashi/interfaces/IAdapter.sol";

/**
 * @title IReporterLiteEmitter
 * @author ROFL Blockhash Oracle Team
 * @notice Interface for the simplified ReporterLite emitter contract on Ethereum
 * @dev This is a lightweight event emitter that allows users to request block headers
 * @dev The emitted events are monitored by off-chain ROFL components for cross-chain processing
 * @dev This interface extends IReporter to maintain compatibility with Hashi protocol
 */
interface IReporterLiteEmitter {

    /**
     * @dev Emitted when a block is dispatched to another chain.
     * @param targetChainId - The target chain's identifier associated with the dispatched block.
     * @param adapter - The adapter address associated with the dispatched block.
     * @param blockNumber - The block number associated with the dispatched block.
     * @param blockHeader - The dispatched block header as a bytes32 value.
     */
    event BlockDispatched(
        uint256 indexed targetChainId,
        IAdapter adapter,
        uint256 indexed blockNumber,
        bytes32 blockHeader
    );

    /**
     * @dev Dispatches blocks to a given adapter on the target chaib.
     * @param targetChainId - The target chain's Uint256 identifier.
     * @param adapter - The adapter instance to use.
     * @param blockNumbers - An array of Uint256 block numbers to dispatch.
     * @notice blockNumbers must include block numbers that are greater than or equal to (currentBlock - 256) due to EVM limitations.
     * @return result - The result returned by the adapter as bytes.
     */
    function dispatchBlocks(
        uint256 targetChainId,
        IAdapter adapter,
        uint256[] memory blockNumbers
    ) external payable returns (bytes32);
}