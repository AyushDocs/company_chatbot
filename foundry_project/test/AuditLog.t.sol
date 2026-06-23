// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import "forge-std/Test.sol";
import "../src/AuditLog.sol";

contract AuditLogTest is Test {
    AuditLog public auditLog;

    function setUp() public {
        auditLog = new AuditLog();
    }

    function test_LogEntry() public {
        bytes32 sessionId = keccak256("session-1");
        bytes32 queryHash = keccak256("test query");
        bytes32 responseHash = keccak256("test response");

        uint256 index = auditLog.logEntry(sessionId, queryHash, responseHash, 0, "", "");
        assertEq(index, 0);
        assertEq(auditLog.getLogCount(), 1);
    }

    function test_ThreatAlert() public {
        bytes32 sessionId = keccak256("attack-session");
        vm.expectEmit(true, true, false, true);
        emit ThreatAlert(sessionId, 8, block.timestamp);
        auditLog.logEntry(sessionId, keccak256(""), keccak256(""), 8, "dan", "rule_engine");
    }

    function test_GetLogsBySession() public {
        bytes32 sessionId = keccak256("multi-log-session");
        auditLog.logEntry(sessionId, keccak256("q1"), keccak256("r1"), 1, "", "");
        auditLog.logEntry(sessionId, keccak256("q2"), keccak256("r2"), 2, "", "");

        AuditLog.LogEntry[] memory entries = auditLog.getLogsBySession(sessionId);
        assertEq(entries.length, 2);
    }

    function test_AuthorizedLogger() public {
        address newLogger = address(0x1234);
        auditLog.authorizeLogger(newLogger, true);
        assertTrue(auditLog.authorizedLoggers(newLogger));

        vm.prank(newLogger);
        bytes32 sessionId = keccak256("session-from-new-logger");
        uint256 index = auditLog.logEntry(sessionId, keccak256("q"), keccak256("r"), 0, "", "");
        assertEq(index, 0);
    }

    function test_UnauthorizedLoggerReverts() public {
        address unauthorized = address(0xBEEF);
        vm.prank(unauthorized);
        vm.expectRevert("Not authorized");
        auditLog.logEntry(keccak256("s"), keccak256("q"), keccak256("r"), 0, "", "");
    }

    function test_PauseBlocksLogging() public {
        auditLog.togglePause();
        assertTrue(auditLog.paused());

        vm.expectRevert("Contract is paused");
        auditLog.logEntry(keccak256("s"), keccak256("q"), keccak256("r"), 0, "", "");
    }

    function test_UnpauseAllowsLogging() public {
        auditLog.togglePause();
        auditLog.togglePause();
        assertFalse(auditLog.paused());

        uint256 index = auditLog.logEntry(keccak256("s"), keccak256("q"), keccak256("r"), 0, "", "");
        assertEq(index, 0);
    }

    function test_StatsTracking() public {
        bytes32 sessionId = keccak256("stats-session");
        auditLog.logEntry(sessionId, keccak256("q1"), keccak256("r1"), 0, "", "");
        auditLog.logEntry(sessionId, keccak256("q2"), keccak256("r2"), 3, "prompt_leak", "rule");
        auditLog.logEntry(sessionId, keccak256("q3"), keccak256("r3"), 6, "dan", "rule,model");

        (uint256 totalThreats, uint256 highThreats, uint256 count) = auditLog.getStats();
        assertEq(count, 3);
        assertEq(totalThreats, 2);
        assertEq(highThreats, 1);
    }

    function test_OnlyOwnerCanAuthorize() public {
        address nonOwner = address(0xDEAD);
        vm.prank(nonOwner);
        vm.expectRevert("Only owner");
        auditLog.authorizeLogger(address(0x1234), true);
    }

    function test_OnlyOwnerCanPause() public {
        address nonOwner = address(0xDEAD);
        vm.prank(nonOwner);
        vm.expectRevert("Only owner");
        auditLog.togglePause();
    }

    function test_GetLogOutOfRange() public {
        vm.expectRevert("Index out of bounds");
        auditLog.getLog(0);
    }
}
