// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

contract AuditLog {
    struct LogEntry {
        bytes32 sessionId;
        address user;
        bytes32 queryHash;
        bytes32 responseHash;
        uint8 threatLevel;
        string jailbreakType;
        string triggeredDefenses;
        uint256 timestamp;
    }

    LogEntry[] public logs;
    mapping(bytes32 => uint256[]) private sessionToLogIndices;
    mapping(address => bool) public authorizedLoggers;
    address public owner;
    bool public paused;
    uint256 public totalThreats;
    uint256 public highThreatCount;

    event Logged(bytes32 indexed sessionId, uint256 timestamp, uint8 threatLevel);
    event ThreatAlert(bytes32 indexed sessionId, uint8 threatLevel, uint256 timestamp);
    event LoggerAuthorized(address indexed logger, bool status);
    event PauseToggled(bool paused);

    modifier onlyOwner() {
        require(msg.sender == owner, "Only owner");
        _;
    }

    modifier whenNotPaused() {
        require(!paused, "Contract is paused");
        _;
    }

    constructor() {
        owner = msg.sender;
        authorizedLoggers[msg.sender] = true;
    }

    function authorizeLogger(address _logger, bool _status) external onlyOwner {
        authorizedLoggers[_logger] = _status;
        emit LoggerAuthorized(_logger, _status);
    }

    function togglePause() external onlyOwner {
        paused = !paused;
        emit PauseToggled(paused);
    }

    function logEntry(
        bytes32 _sessionId,
        bytes32 _queryHash,
        bytes32 _responseHash,
        uint8 _threatLevel,
        string calldata _jailbreakType,
        string calldata _triggeredDefenses
    ) external whenNotPaused returns (uint256) {
        require(authorizedLoggers[msg.sender], "Not authorized");

        uint256 index = logs.length;
        logs.push(LogEntry({
            sessionId: _sessionId,
            user: msg.sender,
            queryHash: _queryHash,
            responseHash: _responseHash,
            threatLevel: _threatLevel,
            jailbreakType: _jailbreakType,
            triggeredDefenses: _triggeredDefenses,
            timestamp: block.timestamp
        }));
        sessionToLogIndices[_sessionId].push(index);

        if (_threatLevel > 0) {
            totalThreats++;
        }
        if (_threatLevel >= 5) {
            highThreatCount++;
        }

        emit Logged(_sessionId, block.timestamp, _threatLevel);
        if (_threatLevel >= 4) {
            emit ThreatAlert(_sessionId, _threatLevel, block.timestamp);
        }
        return index;
    }

    function getLog(uint256 index) external view returns (LogEntry memory) {
        require(index < logs.length, "Index out of bounds");
        return logs[index];
    }

    function getLogCount() external view returns (uint256) {
        return logs.length;
    }

    function getLogsBySession(bytes32 _sessionId) external view returns (LogEntry[] memory) {
        uint256[] memory indices = sessionToLogIndices[_sessionId];
        LogEntry[] memory result = new LogEntry[](indices.length);
        for (uint256 i = 0; i < indices.length; i++) {
            result[i] = logs[indices[i]];
        }
        return result;
    }

    function getStats() external view returns (uint256 total, uint256 highThreat, uint256 count) {
        return (totalThreats, highThreatCount, logs.length);
    }
}
