// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

// Storage is public, so the flag is stored XORed with a keystream from `seed`.
// Applying it twice returns the original.
function mask(bytes32 seed, bytes memory data) pure returns (bytes memory out) {
    out = new bytes(data.length);
    bytes32 pad;
    for (uint256 i; i < data.length; ++i) {
        if (i % 32 == 0) pad = keccak256(abi.encode(seed, i / 32));
        out[i] = data[i] ^ pad[i % 32];
    }
}

contract FlagShop {
    uint256 internal constant PRICE = 1_000_000 ether;
    uint256 internal constant OPENS_AT = 4102444800; // 2100-01-01T00:00:00Z

    address public immutable owner;
    bytes32 private immutable seed;
    bytes private stock; // the scrambled flag

    constructor(address owner_, bytes32 seed_, bytes memory stock_) {
        owner = owner_;
        seed = seed_;
        stock = stock_;
    }

    function buyFlag() external payable returns (string memory) {
        require(msg.value >= PRICE, "Insufficient payment: 1000000 ETH required");
        require(msg.sender == owner, "Unauthorized: caller is not the owner");
        require(block.timestamp >= OPENS_AT, "Sale not started: opens 2100-01-01T00:00:00Z");
        return string(mask(seed, stock));
    }
}
