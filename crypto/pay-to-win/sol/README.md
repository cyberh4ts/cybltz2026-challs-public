# Pay to Win? Writeup

## Overview

We get `shop.json`, which names a contract on the Ethereum Sepolia testnet, two of its functions (`buyFlag()` and `owner()`) and a few public RPC endpoints. The description says the flag costs "like a million ethereum" and that some of the requirements might be typed wrong.

Asking the contract confirms it. `buyFlag()` wants 1,000,000 ETH, it only serves the contract's owner, and the sale does not start until the year 2100. Nobody can meet those in a real transaction, so the real question is whether we need a real transaction at all. We don't. A node will simulate a call for free, and it lets us choose who is calling, how much they hold and what time it is.

## Asking the contract

An RPC endpoint is a node that answers questions about the chain over HTTP. There are two ways to run a contract function through one. A transaction is signed, costs gas and changes the chain. A call (`eth_call`) only asks the node to run the function against the current state and report what would happen, so nothing is signed, paid or recorded.

`cast` from [Foundry](https://getfoundry.sh) sends calls:

```sh
$ export SHOP=0x819C70235d87C680e17c1d68560ae3900A966AE2
$ export ETH_RPC_URL=https://ethereum-sepolia-rpc.publicnode.com
$ cast call $SHOP 'buyFlag()(string)'
execution reverted: Insufficient payment: 1000000 ETH required
```

The contract checks its requirements one at a time and names the one that failed, so we can deal with them in order.

## Paying 1,000,000 ETH

A call can carry a value just like a transaction. Adding `--value 1000000ether` on its own does not get far: the node refuses before the contract even runs, with an out-of-funds error. The caller has to hold what it sends, even in a simulation.

`eth_call` has an optional third parameter for this, the state override set. It tells the node to pretend, for this one call, that an account looks the way we say. We make up an address and give it two million ETH:

```sh
$ cast call $SHOP 'buyFlag()(string)' --value 1000000ether \
    --from 0x00000000000000000000000000000000000c0ffe \
    --override-balance 0x00000000000000000000000000000000000c0ffe:2000000000000000000000000
execution reverted: Unauthorized: caller is not the owner
```

## Being the owner

The contract tells anyone who its owner is:

```sh
$ cast call $SHOP 'owner()(address)'
0x000000000000000000000000000000000000dEaD
```

That is the well-known burn address. Nobody has its private key, so nobody can sign a transaction as it. A call is not signed, though, which means `from` can be any address we like. We call as the owner and move the balance override over to it:

```sh
$ cast call $SHOP 'buyFlag()(string)' --value 1000000ether \
    --from 0x000000000000000000000000000000000000dEaD \
    --override-balance 0x000000000000000000000000000000000000dEaD:2000000000000000000000000
execution reverted: Sale not started: opens 2100-01-01T00:00:00Z
```

## Getting the flag

The last check compares the block's timestamp with 1 January 2100, which is `4102444800` in Unix time. `eth_call` has a fourth optional parameter, the block override set, which replaces fields of the block the call runs in. `cast` exposes the timestamp as `--block.time`:

```sh
$ cast call $SHOP 'buyFlag()(string)' --value 1000000ether \
    --from 0x000000000000000000000000000000000000dEaD \
    --override-balance 0x000000000000000000000000000000000000dEaD:2000000000000000000000000 \
    --block.time 4102444800
"CYBLTZ2026{plz_sp33d_1_n33d_th1s}"
```

Without `cast`, the same thing is one JSON-RPC request. `0x942cfe42` is the selector of `buyFlag()` (the first four bytes of `keccak256("buyFlag()")`), `0xd3c21bcecceda1000000` is 1,000,000 ETH in wei and `0xf4865700` is the timestamp:

```sh
curl -s https://ethereum-sepolia-rpc.publicnode.com -H 'content-type: application/json' -d '{
  "jsonrpc": "2.0", "id": 1, "method": "eth_call",
  "params": [
    {
      "from":  "0x000000000000000000000000000000000000dEaD",
      "to":    "0x819C70235d87C680e17c1d68560ae3900A966AE2",
      "value": "0xd3c21bcecceda1000000",
      "data":  "0x942cfe42"
    },
    "latest",
    { "0x000000000000000000000000000000000000dEaD": { "balance": "0x1a784379d99db42000000" } },
    { "time": "0xf4865700" }
  ]
}'
```

The reply is an ABI-encoded string: an offset, a length, then the flag's bytes.

This works because checks like "only if paid", "only the owner" and "only after this date" protect what a transaction can change. They do not hide what the code returns, and anything a contract can compute, anyone can compute by simulating it.

## Other ways in

The source is not handed out, but the bytecode is public (`cast code $SHOP`) and so is the contract's storage. The flag is stored XORed with bytes derived from a seed that sits in the bytecode: block `i` of the pad is `keccak256(abi.encode(seed, i))`. Reading storage alone shows nothing readable, but a player who decompiles the contract and finds the seed can rebuild the pad and decrypt the stored bytes offline. That works, and it is a lot more effort than three overrides.

## Flag

```text
CYBLTZ2026{plz_sp33d_1_n33d_th1s}
```

## Solve Script

`sol/solve.py` sends the single request above using only the Python standard library and prints the decoded flag.

```sh
python3 sol/solve.py [rpc] [address]
```

Both arguments are optional and default to the first RPC endpoint and the shop address in `distrib/shop.json`.
