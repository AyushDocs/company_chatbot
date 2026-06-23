// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import "forge-std/Script.sol";
import "../src/AuditLog.sol";

contract DeployScript is Script {
    function run() external {
        uint256 deployerPrivateKey = vm.envUint("PRIVATE_KEY");
        vm.startBroadcast(deployerPrivateKey);

        AuditLog auditLog = new AuditLog();
        console.log("AuditLog deployed at:", address(auditLog));

        vm.stopBroadcast();
    }
}
