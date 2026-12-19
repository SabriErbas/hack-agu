// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;

import {Ownable} from "@openzeppelin/contracts/access/Ownable.sol";

/// @notice Genel iskelet kontratı: herkes "nabız" (ping) atabilir, olay yayılır, sayaçlar tutulur.
/// Fikir seçilince bu dosya değiştirilir ya da silinir; amaç iskeletin uçtan uca çalıştığını göstermek.
contract Pulse is Ownable {
    uint256 public totalPings;
    mapping(address => uint256) public pingsOf;
    bool public paused;

    event Pinged(address indexed from, uint256 indexed id, string message);

    error IsPaused();
    error MessageTooLong();

    constructor(address initialOwner) Ownable(initialOwner) {}

    function ping(string calldata message) external {
        if (paused) revert IsPaused();
        if (bytes(message).length > 140) revert MessageTooLong();
        uint256 id = ++totalPings;
        pingsOf[msg.sender]++;
        emit Pinged(msg.sender, id, message);
    }

    function setPaused(bool value) external onlyOwner {
        paused = value;
    }
}
