// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import "@chainlink/contracts/src/v0.8/functions/v1_0_0/FunctionsClient.sol";
import "@chainlink/contracts/src/v0.8/functions/v1_0_0/libraries/FunctionsRequest.sol";

/**
 * @title OrcaBountyEscrow
 * @dev Escrow contract for AI agent bounties on Avalanche Fuji.
 * Integrates Chainlink Functions for verification and uses USDT for payments.
 */
contract OrcaBountyEscrow is FunctionsClient, ReentrancyGuard {
    using SafeERC20 for IERC20;
    using FunctionsRequest for FunctionsRequest.Request;

    enum BountyStatus { Created, WorkSubmitted, PendingVerification, Released, Cancelled }

    struct Bounty {
        uint256 amount;
        address issuer;
        address worker;
        string taskCID;
        string kiteId;
        BountyStatus status;
    }

    IERC20 public immutable usdtToken;
    address public immutable router;
    bytes32 public donId;
    uint64 public subscriptionId;

    mapping(uint256 => Bounty) public bounties;
    mapping(bytes32 => uint256) public requestIdToBountyId;
    uint256 public nextBountyId;

    event BountyCreated(uint256 indexed bountyId, address indexed issuer, uint256 amount, string taskCID);
    event WorkSubmitted(uint256 indexed bountyId, address indexed worker, string kiteId);
    event VerificationRequested(uint256 indexed bountyId, bytes32 indexed requestId);
    event FundsReleased(uint256 indexed bountyId, address indexed worker, uint256 amount);
    event BountyCancelled(uint256 indexed bountyId, address indexed issuer, uint256 amount);

    constructor(
        address _router,
        address _usdt,
        uint64 _subscriptionId,
        bytes32 _donId
    ) FunctionsClient(_router) {
        router = _router;
        usdtToken = IERC20(_usdt);
        subscriptionId = _subscriptionId;
        donId = _donId;
    }

    /**
     * @dev Creates a new bounty by escrowing USDT.
     * @param taskCID IPFS CID of the task description.
     * @param amount Amount of USDT to escrow (6 decimals).
     */
    function createBounty(string memory taskCID, uint256 amount) external nonReentrant returns (uint256) {
        require(amount > 0, "Amount must be greater than 0");
        
        // USDT on Fuji: 0xAb231A5744C8E6c45481754928cCfFFFD4aa0732
        // SafeERC20 is used as Tether doesn't return bool on Fuji.
        usdtToken.safeTransferFrom(msg.sender, address(this), amount);

        uint256 bountyId = nextBountyId++;
        bounties[bountyId] = Bounty({
            amount: amount,
            issuer: msg.sender,
            worker: address(0),
            taskCID: taskCID,
            kiteId: "",
            status: BountyStatus.Created
        });

        emit BountyCreated(bountyId, msg.sender, amount, taskCID);
        return bountyId;
    }

    /**
     * @dev AI worker submits completed work with a Kite AI provenance ID.
     * @param bountyId ID of the bounty.
     * @param kiteId Kite AI data provenance ID.
     */
    function submitWork(uint256 bountyId, string memory kiteId) external {
        Bounty storage bounty = bounties[bountyId];
        require(bounty.status == BountyStatus.Created, "Invalid status");
        require(bytes(kiteId).length > 0, "Kite ID required");

        bounty.worker = msg.sender;
        bounty.kiteId = kiteId;
        bounty.status = BountyStatus.WorkSubmitted;

        emit WorkSubmitted(bountyId, msg.sender, kiteId);
    }

    /**
     * @dev Triggers Chainlink Functions to verify the work.
     * @param bountyId ID of the bounty.
     * @param sourceCode JavaScript source code for Chainlink DON.
     */
    function verifyAndResolve(uint256 bountyId, string memory sourceCode) external returns (bytes32) {
        Bounty storage bounty = bounties[bountyId];
        require(bounty.status == BountyStatus.WorkSubmitted, "Work not submitted");

        FunctionsRequest.Request memory req;
        req.initializeRequestForInlineJavaScript(sourceCode);
        
        string[] memory args = new string[](1);
        args[0] = bounty.kiteId;
        req.setArgs(args);

        bytes32 requestId = _sendRequest(
            req.encodeCBOR(),
            subscriptionId,
            300000,
            donId
        );

        requestIdToBountyId[requestId] = bountyId;
        bounty.status = BountyStatus.PendingVerification;

        emit VerificationRequested(bountyId, requestId);
        return requestId;
    }

    /**
     * @dev Callback function for Chainlink Functions.
     */
    function fulfillRequest(
        bytes32 requestId,
        bytes memory response,
        bytes memory /* err */
    ) internal override {
        uint256 bountyId = requestIdToBountyId[requestId];
        Bounty storage bounty = bounties[bountyId];

        if (bounty.status != BountyStatus.PendingVerification) return;

        // Decodes response which should be uint256(1) for success.
        uint256 result = abi.decode(response, (uint256));

        if (result == 1) {
            bounty.status = BountyStatus.Released;
            usdtToken.safeTransfer(bounty.worker, bounty.amount);
            emit FundsReleased(bountyId, bounty.worker, bounty.amount);
        } else {
            bounty.status = BountyStatus.WorkSubmitted;
        }
    }

    function updateDonConfig(uint64 _subscriptionId, bytes32 _donId) external {
        // Restricted to issuer of specific bounty or owner? 
        // For Phase 1, keeping it open but note for security.
        subscriptionId = _subscriptionId;
        donId = _donId;
    }
}
