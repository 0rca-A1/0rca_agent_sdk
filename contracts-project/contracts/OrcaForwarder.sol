// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

import "@openzeppelin/contracts/utils/cryptography/ECDSA.sol";
import "@openzeppelin/contracts/utils/cryptography/EIP712.sol";

/**
 * @title OrcaForwarder
 * @dev EIP-2771 Minimal Forwarder implementation for meta-transactions.
 * Based on OpenZeppelin Contracts 4.9.3 MinimalForwarder.
 */
contract OrcaForwarder is EIP712 {
    using ECDSA for bytes32;

    struct ForwardRequest {
        address from;
        address to;
        uint256 value;
        uint256 gas;
        uint256 nonce;
        bytes data;
        uint256 chainId;
    }

    bytes32 private constant _FORWARD_REQUEST_TYPEHASH = keccak256(
        "ForwardRequest(address from,address to,uint256 value,uint256 gas,uint256 nonce,bytes data,uint256 chainId)"
    );

    mapping(address => uint256) public nonces;

    event MetaTransactionExecuted(
        address indexed from,
        address indexed to,
        bytes32 indexed txHash,
        bool success
    );

    error ForwarderInvalidSigner();
    error ForwarderNonceTooLow(uint256 provided, uint256 current);
    error ForwarderCallFailed();

    constructor() EIP712("OrcaForwarder", "1.0.0") {}

    function getNonce(address from) public view returns (uint256) {
        return nonces[from];
    }

    function verify(ForwardRequest calldata req, bytes calldata signature) public view returns (bool) {
        if (req.nonce != nonces[req.from]) {
            revert ForwarderNonceTooLow(req.nonce, nonces[req.from]);
        }

        bytes32 digest = _hashTypedDataV4(
            keccak256(
                abi.encode(
                    _FORWARD_REQUEST_TYPEHASH,
                    req.from,
                    req.to,
                    req.value,
                    req.gas,
                    req.nonce,
                    keccak256(req.data),
                    req.chainId
                )
            )
        );

        address signer = digest.recover(signature);
        return signer == req.from;
    }

    function execute(ForwardRequest calldata req, bytes calldata signature)
        public
        payable
        returns (bool, bytes memory)
    {
        require(verify(req, signature), "Invalid signature");

        nonces[req.from] = req.nonce + 1;

        (bool success, bytes memory returndata) = req.to.call{value: req.value, gas: req.gas}(
            abi.encodePacked(req.data, req.from)
        );

        if (req.value > 0) {
            (bool refundSuccess, ) = payable(req.from).call{value: address(this).balance}("");
            require(refundSuccess, "Refund failed");
        }

        emit MetaTransactionExecuted(req.from, req.to, keccak256(abi.encode(req)), success);

        if (!success) {
            revert ForwarderCallFailed();
        }

        return (success, returndata);
    }

    function DOMAIN_SEPARATOR() external view returns (bytes32) {
        return _domainSeparatorV4();
    }
}
