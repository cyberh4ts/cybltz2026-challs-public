import assert from "node:assert/strict";
import { test } from "node:test";
import {
	buy,
	FLAG_PRICE,
	GameError,
	OFFLINE_CAP_SECONDS,
	priceOf,
	settle,
} from "./game.mjs";

const state = (fields) => ({
	name: "t",
	coins: 0,
	last: 1000,
	owned: {},
	...fields,
});

test("prices grow 15% per piece already owned, rounded up", () => {
	assert.equal(priceOf("copper-pick", {}), 15);
	assert.equal(priceOf("copper-pick", { "copper-pick": 1 }), 18);
	assert.equal(
		priceOf("copper-pick", { "copper-pick": 10 }),
		Math.ceil(15 * 1.15 ** 10),
	);
});

test("earnings stop after the offline cap and never go negative", () => {
	const owned = { "steam-drill": 2 }; // 1 + 2 * 5 = 11 coins a second
	assert.equal(settle(state({ owned }), 1010).coins, 110);
	assert.equal(
		settle(state({ owned }), 1000 + 10 * OFFLINE_CAP_SECONDS).coins,
		11 * OFFLINE_CAP_SECONDS,
	);
	assert.equal(settle(state({ owned }), 500).coins, 0);
});

test("buying charges the current price and adds one more", () => {
	const after = buy(
		state({ coins: 100, owned: { "copper-pick": 1 } }),
		"copper-pick",
	);
	assert.deepEqual([after.coins, after.owned], [82, { "copper-pick": 2 }]);
	assert.throws(() => buy(state({ coins: FLAG_PRICE - 1 }), "flag"), GameError);
});
