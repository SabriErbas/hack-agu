// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;

import {Test} from "forge-std/Test.sol";
import {Pulse} from "../src/Pulse.sol";

contract PulseTest is Test {
    Pulse pulse;
    address owner = address(0xA11CE);
    address user = address(0xB0B);

    event Pinged(address indexed from, uint256 indexed id, string message);

    function setUp() public {
        pulse = new Pulse(owner);
    }

    function test_PingCountsAndEmits() public {
        vm.expectEmit(true, true, false, true);
        emit Pinged(user, 1, "merhaba");
        vm.prank(user);
        pulse.ping("merhaba");
        assertEq(pulse.totalPings(), 1);
        assertEq(pulse.pingsOf(user), 1);
    }

    function test_RevertWhenTooLong() public {
        bytes memory long = new bytes(141);
        vm.prank(user);
        vm.expectRevert(Pulse.MessageTooLong.selector);
        pulse.ping(string(long));
    }

    function test_OnlyOwnerCanPause() public {
        vm.prank(user);
        vm.expectRevert();
        pulse.setPaused(true);

        vm.prank(owner);
        pulse.setPaused(true);
        vm.prank(user);
        vm.expectRevert(Pulse.IsPaused.selector);
        pulse.ping("x");
    }
}
