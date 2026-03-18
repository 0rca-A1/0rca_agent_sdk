// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

import "@openzeppelin/contracts/metatx/ERC2771Context.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import "@chainlink/contracts/src/v0.8/functions/v1_0_0/FunctionsClient.sol";
import "@chainlink/contracts/src/v0.8/functions/v1_0_0/libraries/FunctionsRequest.sol";
import "./interfaces/IUSDT.sol";

/**
 * @title OrcaBountyEscrow
 * @dev EIP-2771 compliant escrow contract for AI agent bounties on Avalanche Fuji.
 * All state-changing functions use _msgSender() for meta-transaction support.
 * Uses USDT for payments and Chainlink Functions for kiteId verification.
 */
contract OrcaBountyEscrow is ERC2771Context, FunctionsClient, ReentrancyGuard {
    using SafeERC20 for IUSDT;
    using FunctionsRequest for FunctionsRequest.Request;

    enum BountyState {
        None,
        Created,
        WorkSubmitted,
        VerificationPending,
        Released,
        Disputed,
        Refunded
    }

    struct Bounty {
        address delegator;
        address worker;
        uint256 amount;
        BountyState state;
        string taskCID;
        string kiteId;
        uint256 createdAt;
        uint256 disputeWindow;
    }

    IUSDT public immutable usdtToken;
    address public immutable router;
    uint64 private immutable i_subscriptionId;
    bytes32 public constant DON_ID = bytes32("fun-avalanche-fuji-1");

    uint256 public constant DISPUTE_WINDOW = 24 hours;

    mapping(uint256 => Bounty) public bounties;
    mapping(address => uint256) public workerReputation;
    mapping(bytes32 => uint256) public requestToBounty;
    uint256 public bountyNonce;

    event BountyCreated(uint256 indexed bountyId, address indexed delegator, uint256 amount, string taskCID);
    event WorkSubmitted(uint256 indexed bountyId, address indexed worker, string kiteId);
    event VerificationRequested(uint256 indexed bountyId, bytes32 requestId);
    event FundsReleased(uint256 indexed bountyId, address indexed worker, uint256 amount);
    event DisputeRaised(uint256 indexed bountyId, address indexed raiser);
    event BountyRefunded(uint256 indexed bountyId, address indexed delegator, uint256 amount);

    error InvalidBountyState();
    error AmountMustBeGreaterThanZero();
    error InvalidKiteId();
    error OnlyDelegatorAllowed();
    error DisputeWindowClosed();
    error InvalidStateForTimeout();

    constructor(
        address trustedForwarder,
        address _router,
        address _usdtToken,
        uint64 _subscriptionId
    ) ERC2771Context(trustedForwarder) FunctionsClient(_router) {
        require(trustedForwarder != address(0), "Invalid forwarder");
        require(_router != address(0), "Invalid router");
        require(_usdtToken != address(0), "Invalid USDT");
        
        router = _router;
        usdtToken = IUSDT(_usdtToken);
        i_subscriptionId = _subscriptionId;
    }

    function createBounty(string calldata taskCID, uint256 amount) external nonReentrant returns (uint256) {
        if (amount == 0) revert AmountMustBeGreaterThanZero();
        
        address delegator = _msgSender();
        usdtToken.safeTransferFrom(delegator, address(this), amount);

        uint256 bountyId = bountyNonce++;
        bounties[bountyId] = Bounty({
            delegator: delegator,
            worker: address(0),
            amount: amount,
            state: BountyState.Created,
            taskCID: taskCID,
            kiteId: "",
            createdAt: block.timestamp,
            disputeWindow: 0
        });

        emit BountyCreated(bountyId, delegator, amount, taskCID);
        return bountyId;
    }

    function submitWork(uint256 bountyId, string calldata kiteId) external nonReentrant {
        Bounty storage bounty = bounties[bountyId];
        
        if (bounty.state != BountyState.Created) revert InvalidBountyState();
        if (bytes(kiteId).length == 0) revert InvalidKiteId();

        address worker = _msgSender();
        bounty.worker = worker;
        bounty.kiteId = kiteId;
        bounty.state = BountyState.WorkSubmitted;
        bounty.disputeWindow = block.timestamp + DISPUTE_WINDOW;

        emit WorkSubmitted(bountyId, worker, kiteId);
    }

    function verifyAndResolve(uint256 bountyId, string calldata sourceCode) external returns (bytes32) {
        Bounty storage bounty = bounties[bountyId];
        
        if (bounty.state != BountyState.WorkSubmitted) revert InvalidBountyState();
        if (_msgSender() != bounty.delegator) revert OnlyDelegatorAllowed();

        FunctionsRequest.Request memory req;
        req.initializeRequestForInlineJavaScript(sourceCode);
        
        string[] memory args = new string[](1);
        args[0] = bounty.kiteId;
        req.setArgs(args);

        bytes32 requestId = _sendRequest(
            req.encodeCBOR(),
            i_subscriptionId,
            300000,
            DON_ID
        );

        requestToBounty[requestId] = bountyId;
        bounty.state = BountyState.VerificationPending;

        emit VerificationRequested(bountyId, requestId);
        return requestId;
    }

    function fulfillRequest(
        bytes32 requestId,
        bytes memory response,
        bytes memory err
    ) internal override {
        uint256 bountyId = requestToBounty[requestId];
        
        if (bountyId == 0) return;

        Bounty storage bounty = bounties[bountyId];
        
        if (bounty.state != BountyState.VerificationPending) {
            return;
        }

        if (err.length > 0 || response.length == 0) {
            bounty.state = BountyState.Refunded;
            usdtToken.safeTransfer(bounty.delegator, bounty.amount);
            emit BountyRefunded(bountyId, bounty.delegator, bounty.amount);
            return;
        }

        uint256 result = abi.decode(response, (uint256));

        if (result == 1) {
            bounty.state = BountyState.Released;
            workerReputation[bounty.worker]++;
            usdtToken.safeTransfer(bounty.worker, bounty.amount);
            emit FundsReleased(bountyId, bounty.worker, bounty.amount);
        } else {
            bounty.state = BountyState.Refunded;
            usdtToken.safeTransfer(bounty.delegator, bounty.amount);
            emit BountyRefunded(bountyId, bounty.delegator, bounty.amount);
        }
    }

    function raiseDispute(uint256 bountyId) external nonReentrant {
        Bounty storage bounty = bounties[bountyId];
        
        if (bounty.state != BountyState.WorkSubmitted) revert InvalidBountyState();
        if (_msgSender() != bounty.delegator) revert OnlyDelegatorAllowed();
        if (block.timestamp >= bounty.disputeWindow) revert DisputeWindowClosed();

        bounty.state = BountyState.Disputed;
        emit DisputeRaised(bountyId, _msgSender());
    }

    function claimTimeout(uint256 bountyId) external nonReentrant {
        Bounty storage bounty = bounties[bountyId];
        
        if (bounty.state != BountyState.Created && bounty.state != BountyState.VerificationPending) {
            revert InvalidStateForTimeout();
        }
        if (_msgSender() != bounty.delegator) revert OnlyDelegatorAllowed();

        bounty.state = BountyState.Refunded;
        usdtToken.safeTransfer(bounty.delegator, bounty.amount);
        emit BountyRefunded(bountyId, bounty.delegator, bounty.amount);
    }

    function getBounty(uint256 bountyId) external view returns (
        address delegator,
        address worker,
        uint256 amount,
        BountyState state,
        string memory taskCID,
        string memory kiteId,
        uint256 createdAt,
        uint256 disputeWindow
    ) {
        Bounty storage b = bounties[bountyId];
        return (
            b.delegator,
            b.worker,
            b.amount,
            b.state,
            b.taskCID,
            b.kiteId,
            b.createdAt,
            b.disputeWindow
        );
    }

    function getBountyState(uint256 bountyId) external view returns (BountyState) {
        return bounties[bountyId].state;
    }

    function getWorkerReputation(address worker) external view returns (uint256) {
        return workerReputation[worker];
    }
}
