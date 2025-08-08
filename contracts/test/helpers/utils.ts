import { ethers } from "hardhat";
import { expect } from "chai";

/**
 * @title Test Utilities
 * @notice Helper functions for interface testing
 */

/**
 * Generate random test data for testing
 */
export function generateRandomAddress(): string {
  return ethers.Wallet.createRandom().address;
}

export function generateRandomBytes32(): string {
  return ethers.hexlify(ethers.randomBytes(32));
}

export function generateRandomBlockNumber(): number {
  return Math.floor(Math.random() * 1000000) + 1;
}

/**
 * Time utilities
 */
export function getCurrentTimestamp(): number {
  return Math.floor(Date.now() / 1000);
}

export function getFutureTimestamp(secondsFromNow: number): number {
  return getCurrentTimestamp() + secondsFromNow;
}

export function getPastTimestamp(secondsAgo: number): number {
  return getCurrentTimestamp() - secondsAgo;
}

/**
 * Event testing utilities
 */
export async function expectEvent(
  tx: any,
  eventName: string,
  expectedArgs?: Record<string, any>
) {
  const receipt = await tx.wait();
  const event = receipt.events?.find((e: any) => e.event === eventName);
  
  expect(event).to.not.be.undefined;
  
  if (expectedArgs) {
    for (const [key, value] of Object.entries(expectedArgs)) {
      expect(event.args[key]).to.equal(value);
    }
  }
  
  return event;
}

/**
 * Error testing utilities  
 */
export async function expectCustomError(
  promise: Promise<any>,
  errorName: string,
  errorArgs?: any[]
) {
  try {
    await promise;
    throw new Error(`Expected error ${errorName} but transaction succeeded`);
  } catch (error: any) {
    expect(error.message).to.include(errorName);
    if (errorArgs) {
      for (const arg of errorArgs) {
        expect(error.message).to.include(arg.toString());
      }
    }
  }
}

/**
 * Gas measurement utilities
 */
export async function measureGasUsed(tx: any): Promise<number> {
  const receipt = await tx.wait();
  return receipt.gasUsed.toNumber();
}

export function expectGasUsedLessThan(gasUsed: number, limit: number) {
  expect(gasUsed).to.be.lessThan(limit, 
    `Gas used (${gasUsed}) exceeded limit (${limit})`);
}

/**
 * Struct validation utilities
 */
export function validateReportStruct(
  report: any,
  expected: {
    chainId?: number;
    blockNumber?: number;
    blockHash?: string;
    timestamp?: number;
    reporter?: string;
    verified?: boolean;
  }
) {
  if (expected.chainId !== undefined) {
    expect(report.chainId).to.equal(expected.chainId);
  }
  if (expected.blockNumber !== undefined) {
    expect(report.blockNumber).to.equal(expected.blockNumber);
  }
  if (expected.blockHash !== undefined) {
    expect(report.blockHash).to.equal(expected.blockHash);
  }
  if (expected.timestamp !== undefined) {
    expect(report.timestamp).to.equal(expected.timestamp);
  }
  if (expected.reporter !== undefined) {
    expect(report.reporter).to.equal(expected.reporter);
  }
  if (expected.verified !== undefined) {
    expect(report.verified).to.equal(expected.verified);
  }
}

/**
 * Array validation utilities
 */
export function validateArrayLength(array: any[], expectedLength: number) {
  expect(array.length).to.equal(expectedLength);
}

export function validateNonEmptyArray(array: any[]) {
  expect(array.length).to.be.greaterThan(0);
}

/**
 * Numerical validation utilities
 */
export function validatePositiveNumber(value: number) {
  expect(value).to.be.greaterThan(0);
}

export function validatePercentage(value: number) {
  expect(value).to.be.at.least(0);
  expect(value).to.be.at.most(100);
}

/**
 * Blockchain state utilities
 */
export async function advanceTime(seconds: number) {
  await ethers.provider.send("evm_increaseTime", [seconds]);
  await ethers.provider.send("evm_mine", []);
}

export async function getLatestBlockTimestamp(): Promise<number> {
  const block = await ethers.provider.getBlock("latest");
  return block.timestamp;
}

export async function getLatestBlockNumber(): Promise<number> {
  return await ethers.provider.getBlockNumber();
}

/**
 * Permission testing utilities
 */
export function checkPermissionBit(permissions: number, bit: number): boolean {
  return (permissions & (1 << bit)) !== 0;
}

export function setPermissionBit(permissions: number, bit: number): number {
  return permissions | (1 << bit);
}

export function clearPermissionBit(permissions: number, bit: number): number {
  return permissions & ~(1 << bit);
}