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
        bytes32 challenge;
        address[] selectedStudents;      
        string modelCID;                
        string logCID;                   
        uint256 startedAt;
        uint256 closedAt;
    }

    struct SessionView {
        SessionStatus status;
        bytes32 challenge;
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


    event SessionStarted(bytes32 indexed sessionId, bytes32 challenge, address[] selectedStudents, uint256 startedAt);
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

    /* ------------------------- ۱. ایجاد جلسه + انتشار Challenge ------------------------- */

    /// @dev Challenge = hash(sessionID || nonce) — دقیقاً طبق فرمول سند پروژه
    function startSession(bytes32 sessionId, address[] calldata selectedStudents, bytes32 nonce)
        external
        override
        onlyCoordinator
        returns (bytes32 challenge)
    {
        if (_sessions[sessionId].status != SessionStatus.NonExistent) revert SessionAlreadyExists();
        if (selectedStudents.length == 0) revert EmptySelection();

        challenge = keccak256(abi.encodePacked(sessionId, nonce));

        Session storage session = _sessions[sessionId];
        session.status = SessionStatus.Active;
        session.challenge = challenge;
        session.startedAt = block.timestamp;

        for (uint256 i = 0; i < selectedStudents.length; i++) {
            address student = selectedStudents[i];
            if (student == address(0) || _isSelected[sessionId][student]) revert DuplicateStudent();
            _isSelected[sessionId][student] = true;
            session.selectedStudents.push(student);
        }

        emit SessionStarted(sessionId, challenge, selectedStudents, block.timestamp);
    }

    /* ------------------------- ۲. ثبت پاسخ دانشجو (چالش امضاشده) ------------------------- */

    /**
     * @dev امضا توسط Coordinator relay می‌شود (طبق معماری سند، دانشجو امضا را می‌سازد
     *      و از طریق Client/Coordinator به قرارداد می‌رسد)، بنابراین آدرس دانشجو
     *      به‌صورت صریح پاس داده می‌شود؛ اعتبارسنجی رمزنگاری امضا در Coordinator
     *      انجام می‌شود (طبق سند: «Coordinator امضا را Verify می‌کند») و اینجا فقط
     *      ثبت رویداد روی زنجیره صورت می‌گیرد.
     */
    function submitResponse(bytes32 sessionId, address student, bytes calldata signature)
        external
        override
        onlyActiveSession(sessionId)
    {
        if (!_isSelected[sessionId][student]) revert StudentNotSelected();
        if (_responses[sessionId][student].responded) revert AlreadyResponded();
        if (signature.length == 0) revert EmptySignature();

        _responses[sessionId][student] = StudentResponse({
            responded: true,
            signature: signature,
            respondedAt: block.timestamp
        });
        _respondedCount[sessionId] += 1;

        emit ResponseSubmitted(sessionId, student, block.timestamp);
    }

    /* -------------------------------- ۳. پایان جلسه -------------------------------- */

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

    /* -------------------------------- توابع خواندنی -------------------------------- */

    function getSession(bytes32 sessionId) external view returns (SessionView memory) {
        Session storage session = _sessions[sessionId];
        if (session.status == SessionStatus.NonExistent) revert SessionNotFound();

        return SessionView({
            status: session.status,
            challenge: session.challenge,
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
