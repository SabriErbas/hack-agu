// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;

import {Script, console} from "forge-std/Script.sol";
import {Pulse} from "../src/Pulse.sol";

contract Deploy is Script {
    function run() external {
        uint256 pk = vm.envUint("PRIVATE_KEY");
        vm.startBroadcast(pk);
        Pulse pulse = new Pulse(vm.addr(pk));
        vm.stopBroadcast();
        console.log("Pulse deployed at:", address(pulse));
    }
}
