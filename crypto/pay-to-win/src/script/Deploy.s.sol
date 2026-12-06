// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Script, console} from "forge-std/src/Script.sol";
import {FlagShop, mask} from "../contracts/FlagShop.sol";

// The flag is scrambled locally so it never appears on-chain in the clear.
//
//   FLAG='CYBLTZ2026{...}' [SEED=0x...] forge script script/Deploy.s.sol \
//     --rpc-url <sepolia rpc> --private-key <key> --broadcast
contract Deploy is Script {
    // Burn address: nobody holds its key.
    address internal constant OWNER = 0x000000000000000000000000000000000000dEaD;

    function run() external returns (FlagShop shop) {
        bytes memory flag = bytes(vm.envString("FLAG"));
        bytes32 seed = vm.envOr("SEED", bytes32(vm.randomUint()));

        vm.broadcast();
        shop = new FlagShop(OWNER, seed, mask(seed, flag));

        console.log("FlagShop:", address(shop));
    }
}
