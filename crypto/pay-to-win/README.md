# Pay to Win?

A shop contract on the Ethereum Sepolia testnet sells the flag through `buyFlag()`, behind three conditions nobody can meet in a real transaction: pay 1,000,000 ETH, be the owner (a burn address), and call after 1 January 2100. Players never send a transaction. They ask a public node to simulate the call with `eth_call`, choosing the caller, overriding that caller's balance and overriding the block timestamp, and the node returns the flag.

## Challenge Description

- Category: Crypto
- Difficulty: Medium
- Author: @commit2main
- Files: `distrib/shop.json` (the network, the shop address, the two-function ABI and four free public RPC endpoints)

> yo im kinda broke so i'll sell you the flag for this challenge for like a million ethereum or something. i might have accidentally typed some of the requirements wrong as well though :/
>
> NOTE: you DO NOT need a wallet or any cryptocurrency balance to solve this challenge.

Players do not get the Solidity source, and the contract is not verified on Etherscan. Each failed check reverts with a message naming the requirement, so the intended path needs no reversing.

## How It Works

`src/contracts/FlagShop.sol` is one contract with no admin functions. `buyFlag()` checks three things in order and reverts with a message naming the first one that fails:

1. `msg.value >= 1_000_000 ether` ("Insufficient payment: 1000000 ETH required")
2. `msg.sender == owner`, where the owner is the burn address `0x000000000000000000000000000000000000dEaD` ("Unauthorized: caller is not the owner")
3. `block.timestamp >= 4102444800`, i.e. 2100-01-01T00:00:00Z ("Sale not started: opens 2100-01-01T00:00:00Z")

If all three pass it returns the flag. Contract storage is public, so the flag is stored XORed with a keystream derived from a seed held in the bytecode (block `i` of the pad is `keccak256(abi.encode(seed, i))`), and `buyFlag()` unmasks it on the way out.

No real transaction can meet these checks, but `eth_call` only simulates a call: it is not signed, so `from` can be any address, and the optional state and block override sets let the caller fake its balance and the block timestamp.

## Intended Solve

1. Call `buyFlag()` with `eth_call` and read the revert messages one at a time.
2. Send 1,000,000 ETH with the call and use a state override to give the caller enough balance to cover it.
3. Call `owner()`, then call from that burn address, since a call needs no signature.
4. Use a block override to set the timestamp to `4102444800` (1 January 2100). The node returns the flag as an ABI-encoded string.

`sol/solve.py` does this in a single JSON-RPC request. Decompiling the bytecode, recovering the seed and unmasking the stored bytes offline also works, but is far more effort.

Full writeup: [sol/README.md](sol/README.md).

## Layout

- `src/contracts/FlagShop.sol`: the shop, and the `mask` function that keeps the flag scrambled in storage
- `src/script/Deploy.s.sol`: scrambles the flag locally and deploys the shop
- `src/test/FlagShop.t.sol`: Foundry tests for the three checks and for plaintext leaks
- `sol/solve.py`: the solver (Python standard library only, one request)

## Deployment

The shop is one contract with no admin functions. Once deployed it needs no service, no upkeep and no funds.

| Item               | Value                                                                                 |
| ------------------ | ------------------------------------------------------------------------------------- |
| Network            | Ethereum Sepolia (chain ID `11155111`)                                                |
| Shop               | `0x819C70235d87C680e17c1d68560ae3900A966AE2`                                          |
| Owner              | `0x000000000000000000000000000000000000dEaD` (burn address)                           |
| Deployer           | `0x61aFb419c5b3023434D59CC341361E63aFf26A69` (throwaway key, nonce 1)                 |
| Deploy transaction | `0x9407ceff456b1c602bc3906447f6c33048aad1a030cfa73e3b7c969d6d1ec472` (block 12117650) |

Building needs [Foundry](https://getfoundry.sh) 1.9 or newer:

```sh
cd src
forge soldeer install   # restores forge-std into dependencies/
forge test
```

Deploying needs a Sepolia account holding a little test ETH (the deploy used 2,350,086 gas on Sepolia, which cost well under 0.000001 test ETH):

```sh
cd src
FLAG='<flag from challenge.yml>' forge script script/Deploy.s.sol \
  --rpc-url https://ethereum-sepolia-rpc.publicnode.com \
  --private-key "$DEPLOYER_KEY" --broadcast
```

The script scrambles the flag before broadcasting, so only the scrambled bytes appear in the deploy transaction. The flag is never in calldata, storage or bytecode in the clear.

### Checking Before the Event

`sol/solve.py` reads the address from the handout, sends no transactions and prints the flag. It uses the first RPC in the handout unless given another, so this checks all four:

```sh
for rpc in $(jq -r '.rpc[]' distrib/shop.json); do python sol/solve.py "$rpc"; done
```

Each line of output should be the flag. Run it shortly before the finals: public endpoints change their limits and features without notice, and a testnet can be retired.

## Flag Configuration

The flag is fixed at deploy time. To change it, deploy a new shop with the new `FLAG`, then update the address in `distrib/shop.json`, `sol/README.md` and the table above, and the flag in `challenge.yml` and `sol/README.md`. `sol/solve.py <rpc> <address>` checks a new shop before the handout is updated. A contract's address comes from the deployer's address and nonce, so every deploy from the same key lands on a different address. An earlier shop holding a retired flag is still on Sepolia at `0x916Bfb9Ca92E61efb5FBD82cEe568d92D4DB8053`; nothing points to it.
