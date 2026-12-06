// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {Test} from "forge-std/src/Test.sol";
import {FlagShop, mask} from "../contracts/FlagShop.sol";

contract FlagShopTest is Test {
    address internal constant OWNER = 0x000000000000000000000000000000000000dEaD;
    uint256 internal constant PRICE = 1_000_000 ether;
    uint256 internal constant OPENS_AT = 4102444800;
    bytes32 internal constant SEED = keccak256("test seed");
    string internal constant FLAG = "CYBLTZ2026{test_flag_that_is_longer_than_one_32_byte_block}";

    FlagShop internal shop;

    function setUp() public {
        shop = new FlagShop(OWNER, SEED, mask(SEED, bytes(FLAG)));
        vm.warp(1_800_000_000); // some time in 2027
    }

    function test_owner_getter() public view {
        assertEq(shop.owner(), OWNER);
    }

    function test_rejects_underpayment() public {
        vm.expectRevert(bytes("Insufficient payment: 1000000 ETH required"));
        shop.buyFlag();

        vm.deal(address(this), PRICE);
        vm.expectRevert(bytes("Insufficient payment: 1000000 ETH required"));
        shop.buyFlag{value: PRICE - 1}();
    }

    function test_rejects_non_owner() public {
        vm.deal(address(this), PRICE);
        vm.expectRevert(bytes("Unauthorized: caller is not the owner"));
        shop.buyFlag{value: PRICE}();
    }

    function test_rejects_before_opening() public {
        vm.deal(OWNER, PRICE);
        vm.prank(OWNER);
        vm.expectRevert(bytes("Sale not started: opens 2100-01-01T00:00:00Z"));
        shop.buyFlag{value: PRICE}();

        vm.warp(OPENS_AT - 1);
        vm.prank(OWNER);
        vm.expectRevert(bytes("Sale not started: opens 2100-01-01T00:00:00Z"));
        shop.buyFlag{value: PRICE}();
    }

    function test_returns_flag_when_all_checks_pass() public {
        vm.deal(OWNER, PRICE);
        vm.warp(OPENS_AT);
        vm.prank(OWNER);
        assertEq(shop.buyFlag{value: PRICE}(), FLAG);
    }

    // The flag must not be readable from the scrambled stock (storage and
    // constructor args) or the runtime code.
    function test_flag_is_not_stored_in_the_clear() public view {
        bytes memory flag = bytes(FLAG);
        bytes memory stock = mask(SEED, flag);
        assertEq(stock.length, flag.length);
        assertFalse(_contains(address(shop).code, bytes("CYBLTZ")), "runtime code leaks the flag prefix");

        // No 4-byte window of the flag survives in place, in any block.
        for (uint256 i; i + 4 <= flag.length; ++i) {
            bool same = true;
            for (uint256 j; j < 4; ++j) {
                if (stock[i + j] != flag[i + j]) same = false;
            }
            assertFalse(same, "stock equals the flag over a 4-byte window");
        }
    }

    function test_mask_round_trips(bytes32 seed, bytes memory data) public pure {
        assertEq(mask(seed, mask(seed, data)), data);
    }

    function _contains(bytes memory haystack, bytes memory needle) private pure returns (bool) {
        for (uint256 i; i + needle.length <= haystack.length; ++i) {
            bool hit = true;
            for (uint256 j; j < needle.length && hit; ++j) {
                hit = haystack[i + j] == needle[j];
            }
            if (hit) return true;
        }
        return false;
    }
}
