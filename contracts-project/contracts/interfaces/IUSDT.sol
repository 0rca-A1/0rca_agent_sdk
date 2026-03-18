// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

import "@openzeppelin/contracts/token/ERC20/IERC20.sol";

/**
 * @title IUSDT
 * @dev Interface for Tether USDT on Avalanche Fuji.
 * Note: USDT on Fuji does not return bool on transfer/transferFrom.
 */
interface IUSDT is IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
    function approve(address spender, uint256 amount) external returns (bool);
}
