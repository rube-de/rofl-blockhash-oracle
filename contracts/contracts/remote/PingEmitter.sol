// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import { IReporterLiteEmitter } from "./interfaces/IReporterLiteEmitter.sol";
import { IAdapter } from "../hashi/interfaces/IAdapter.sol";

/**
 * @title PingEmitter
 * @author ROFL Blockhash Oracle Team
 * @notice Gas-optimized ping emitter that triggers block dispatch to target chain
 * @dev Emits ping events and calls ReporterLite to dispatch current block
 * @dev Gas target: ~45,000-95,000 gas for ping function (depends on external call overhead)
 * @dev Uses immutable variables for gas optimization
 */
contract PingEmitter {

    /**
     * @dev Emitted when a ping is sent to the target chain
     * @param sender The address that initiated the ping
     * @param pingId The unique ping identifier (incremental counter)
     * @param blockNumber The block number when the ping was sent
     */
    event Ping(
        address indexed sender,
        uint256 indexed pingId,
        uint256 indexed blockNumber
    );

    /// @dev Custom errors for gas-efficient error handling
    error InvalidReporter();
    error InvalidAdapter(); 
    error InvalidTargetChainId();

    /// @dev Immutable variables for gas optimization
    IReporterLiteEmitter public immutable reporter;
    IAdapter public immutable adapter;
    uint256 public immutable targetChainId;

    /// @dev State variables for ping tracking
    uint256 public pingCounter;
    uint256 public lastPingBlock;
    uint256 public lastPingTimestamp;

    /**
     * @notice Initializes the PingEmitter contract
     * @param _reporter Address of the ReporterLite contract
     * @param _adapter Address of the adapter contract for target chain
     * @param _targetChainId Chain ID of the target network
     * @dev Validates all constructor parameters to ensure non-zero addresses and valid chain ID
     */
    constructor(
        address _reporter,
        address _adapter,
        uint256 _targetChainId
    ) {
        if (_reporter == address(0)) revert InvalidReporter();
        if (_adapter == address(0)) revert InvalidAdapter();
        if (_targetChainId == 0) revert InvalidTargetChainId();

        reporter = IReporterLiteEmitter(_reporter);
        adapter = IAdapter(_adapter);
        targetChainId = _targetChainId;
    }

    /**
     * @notice Sends a ping to the target chain via block dispatch
     * @dev Increments ping counter, emits Ping event, and dispatches current block
     * @dev Updates last ping tracking variables
     * @return pingId The unique identifier for this ping
     */
    function ping() external returns (uint256 pingId) {
        uint256 currentBlock = block.number;
        
        // Increment ping counter using unchecked arithmetic for gas optimization
        unchecked {
            pingId = ++pingCounter;
        }
        
        // Update tracking variables in single storage write operations
        lastPingBlock = currentBlock;
        lastPingTimestamp = block.timestamp;
        
        // Emit ping event with indexed parameters for efficient filtering
        emit Ping(msg.sender, pingId, currentBlock);
        
        // Create single-element array inline to avoid function call overhead
        uint256[] memory blocks = new uint256[](1);
        blocks[0] = currentBlock;
        
        // Dispatch current block to target chain via ReporterLite
        reporter.dispatchBlocks(targetChainId, adapter, blocks);
    }

}