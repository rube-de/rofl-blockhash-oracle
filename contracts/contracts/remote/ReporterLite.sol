// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import { IReporterLiteEmitter } from "./interfaces/IReporterLiteEmitter.sol";
import { IAdapter } from "../hashi/interfaces/IAdapter.sol";

/**
 * @title ReporterLite
 * @author ROFL Blockhash Oracle Team
 * @notice A gas-optimized event emitter contract for requesting block headers
 * @dev This contract serves as a simple event emitter on Ethereum for header requests
 * @dev Gas target: < 1200 gas for requestHeader function
 * @dev Deduplication is handled off-chain by ROFL monitoring components
 */
contract ReporterLite is IReporterLiteEmitter {

    /// @inheritdoc IReporterLiteEmitter
    function dispatchBlocks(
        uint256 targetChainId,
        IAdapter adapter,
        uint256[] memory blockNumbers
    ) external payable returns (bytes32) {
        for (uint256 i = 0; i < blockNumbers.length; ) {
            emit BlockDispatched(targetChainId, adapter, blockNumbers[i], bytes32(0));
            unchecked {
                ++i;
            }
        }
        return bytes32(0); // No actual dispatching, just event emission
    }

}