// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

interface ISessionRegistry {
    function startSession(bytes32 sessionId, address[] calldata selectedStudents, bytes32 nonce)
        external
        returns (bytes32 challenge);

    function submitResponse(bytes32 sessionId, address student, bytes calldata signature) external;

    function closeSession(bytes32 sessionId, string calldata modelCID, string calldata logCID) external;
}

contract AttendanceSessionRegistry is ISessionRegistry {
    enum SessionStatus { NonExistent, Active, Closed }

    struct StudentResponse {
        bool responded;
        bytes signature;
        uint256 respondedAt;
    }

    struct Session {
        SessionStatus status;
        bytes32 nonce;
        address[] selectedStudents;
        string modelCID;
        string logCID;
        uint256 startedAt;
        uint256 closedAt;
    }

    struct SessionView {
        SessionStatus status;
        bytes32 nonce;
        uint256 selectedCount;
        uint256 respondedCount;
        string modelCID;
        string logCID;
        uint256 startedAt;
        uint256 closedAt;
    }

    address public immutable coordinator;

    mapping(bytes32 => Session) private _sessions;
    mapping(bytes32 => mapping(address => bool)) private _isSelected;
    mapping(bytes32 => mapping(address => StudentResponse)) private _responses;
    mapping(bytes32 => uint256) private _respondedCount;

    event SessionStarted(bytes32 indexed sessionId, bytes32 nonce, address[] selectedStudents, uint256 startedAt);
    event ResponseSubmitted(bytes32 indexed sessionId, address indexed student, uint256 respondedAt);
    event SessionClosed(bytes32 indexed sessionId, string modelCID, string logCID, uint256 closedAt);

    error OnlyCoordinator();
    error SessionAlreadyExists();
    error SessionNotFound();
    error SessionNotActive();
    error EmptySelection();
    error DuplicateStudent();
    error StudentNotSelected();
    error AlreadyResponded();
    error EmptySignature();
    error BadSignatureLength();
    error InvalidSignature();

    constructor(address _coordinator) {
        require(_coordinator != address(0), "Coordinator address required");
        coordinator = _coordinator;
    }

    modifier onlyCoordinator() {
        if (msg.sender != coordinator) revert OnlyCoordinator();
        _;
    }

    modifier onlyActiveSession(bytes32 sessionId) {
        if (_sessions[sessionId].status != SessionStatus.Active) revert SessionNotActive();
        _;
    }

    function startSession(bytes32 sessionId, address[] calldata selectedStudents, bytes32 nonce)
        external
        override
        onlyCoordinator
        returns (bytes32 challenge)
    {
        if (_sessions[sessionId].status != SessionStatus.NonExistent) revert SessionAlreadyExists();
        if (selectedStudents.length == 0) revert EmptySelection();

        Session storage session = _sessions[sessionId];
        session.status = SessionStatus.Active;
        session.nonce = nonce;
        session.startedAt = block.timestamp;

        for (uint256 i = 0; i < selectedStudents.length; i++) {
            address student = selectedStudents[i];
            if (student == address(0) || _isSelected[sessionId][student]) revert DuplicateStudent();
            _isSelected[sessionId][student] = true;
            session.selectedStudents.push(student);
        }

        emit SessionStarted(sessionId, nonce, selectedStudents, block.timestamp);
        return challengeFor(sessionId, selectedStudents[0]);
    }

    /// @notice Per-student challenge: binding the address makes a signature usable
    /// by exactly one student, so it cannot be replayed or front-run by anyone else.
    function challengeFor(bytes32 sessionId, address student) public view returns (bytes32) {
        return keccak256(abi.encodePacked(sessionId, _sessions[sessionId].nonce, student));
    }

    function _recover(bytes32 challenge, bytes calldata signature) private pure returns (address) {
        if (signature.length != 65) revert BadSignatureLength();
        bytes32 r;
        bytes32 s;
        uint8 v;
        assembly {
            r := calldataload(signature.offset)
            s := calldataload(add(signature.offset, 32))
            v := byte(0, calldataload(add(signature.offset, 64)))
        }
        if (v < 27) v += 27;
        // reject the malleable upper half of the curve order
        if (uint256(s) > 0x7FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF5D576E7357A4501DDFE92F46681B20A0) revert InvalidSignature();
        bytes32 digest = keccak256(abi.encodePacked("\x19Ethereum Signed Message:\n32", challenge));
        return ecrecover(digest, v, r, s);
    }

    /// @dev The signature is verified ON-CHAIN against the student's own challenge, so
    /// the caller no longer has to be trusted: a forged or replayed blob simply reverts.
    function submitResponse(bytes32 sessionId, address student, bytes calldata signature)
        external
        override
        onlyActiveSession(sessionId)
    {
        if (!_isSelected[sessionId][student]) revert StudentNotSelected();
        if (_responses[sessionId][student].responded) revert AlreadyResponded();
        if (signature.length == 0) revert EmptySignature();
        if (_recover(challengeFor(sessionId, student), signature) != student) revert InvalidSignature();

        _responses[sessionId][student] = StudentResponse({
            responded: true,
            signature: signature,
            respondedAt: block.timestamp
        });
        _respondedCount[sessionId] += 1;

        emit ResponseSubmitted(sessionId, student, block.timestamp);
    }

    function closeSession(bytes32 sessionId, string calldata modelCID, string calldata logCID)
        external
        override
        onlyCoordinator
        onlyActiveSession(sessionId)
    {
        Session storage session = _sessions[sessionId];
        session.status = SessionStatus.Closed;
        session.modelCID = modelCID;
        session.logCID = logCID;
        session.closedAt = block.timestamp;

        emit SessionClosed(sessionId, modelCID, logCID, block.timestamp);
    }

    function getSession(bytes32 sessionId) external view returns (SessionView memory) {
        Session storage session = _sessions[sessionId];
        if (session.status == SessionStatus.NonExistent) revert SessionNotFound();

        return SessionView({
            status: session.status,
            nonce: session.nonce,
            selectedCount: session.selectedStudents.length,
            respondedCount: _respondedCount[sessionId],
            modelCID: session.modelCID,
            logCID: session.logCID,
            startedAt: session.startedAt,
            closedAt: session.closedAt
        });
    }

    function getSelectedStudents(bytes32 sessionId) external view returns (address[] memory) {
        if (_sessions[sessionId].status == SessionStatus.NonExistent) revert SessionNotFound();
        return _sessions[sessionId].selectedStudents;
    }

    function getResponse(bytes32 sessionId, address student) external view returns (StudentResponse memory) {
        if (_sessions[sessionId].status == SessionStatus.NonExistent) revert SessionNotFound();
        return _responses[sessionId][student];
    }

    function isSelected(bytes32 sessionId, address student) external view returns (bool) {
        return _isSelected[sessionId][student];
    }
}
