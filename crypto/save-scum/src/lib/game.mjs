// Game rules. Pure functions over the decrypted save, so they can be tested
// without the server or the crypto.

export class GameError extends Error {}

export const BASE_RATE = 1;
export const OFFLINE_CAP_SECONDS = 3600;
export const FLAG_PRICE = 1_000_000_000;
// Each piece of equipment costs 15% more than the last of its kind. With these
// numbers perfect honest play over an 8-hour CTF ends near 4M coins, and even
// the best end-game rate (~5,800/s) held for all 8 hours is under 170M.
const PRICE_GROWTH = 1.15;
export const EQUIPMENT = {
	"copper-pick": { name: "Copper pick", price: 15, rate: 1 },
	"steam-drill": { name: "Steam drill", price: 200, rate: 5 },
	"mine-cart": { name: "Mine cart", price: 3_000, rate: 25 },
	dynamite: { name: "Crate of dynamite", price: 40_000, rate: 120 },
};
export const EQUIPMENT_IDS = Object.keys(EQUIPMENT);

const countOf = (owned, id) => owned[id] ?? 0;

export const rateOf = (owned) =>
	EQUIPMENT_IDS.reduce(
		(rate, id) => rate + countOf(owned, id) * EQUIPMENT[id].rate,
		BASE_RATE,
	);

export const priceOf = (id, owned) =>
	Math.ceil(EQUIPMENT[id].price * PRICE_GROWTH ** countOf(owned, id));

export const pricesFor = (owned) =>
	Object.fromEntries(EQUIPMENT_IDS.map((id) => [id, priceOf(id, owned)]));

export const newGame = (name, at) => ({ name, coins: 0, last: at, owned: {} });

export function settle(state, at) {
	const elapsed = Math.min(Math.max(at - state.last, 0), OFFLINE_CAP_SECONDS);
	const coins = Math.min(
		state.coins + elapsed * rateOf(state.owned),
		Number.MAX_SAFE_INTEGER,
	);
	return { ...state, coins, last: at };
}

export function buy(state, item) {
	const price = item === "flag" ? FLAG_PRICE : priceOf(item, state.owned);
	if (state.coins < price) throw new GameError("not enough coins");
	const coins = state.coins - price;
	if (item === "flag") return { ...state, coins };
	const owned = { ...state.owned, [item]: countOf(state.owned, item) + 1 };
	return { ...state, coins, owned };
}
