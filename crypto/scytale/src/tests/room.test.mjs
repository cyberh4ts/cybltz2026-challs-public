import assert from "node:assert/strict";
import test from "node:test";
import { HIDING_PLACES, initialRoom, roomReducer } from "../lib/room-state.ts";

test("rods and strips must be exposed in their scene and cannot be collected twice", () => {
	for (const place of HIDING_PLACES) {
		let initial = initialRoom();
		if (place.scene !== initial.scene)
			initial = roomReducer(initial, { type: "travel", scene: place.scene });
		assert.equal(
			roomReducer(initial, { type: "collect", place: place.id }).opened.length,
			0,
		);
		const open = roomReducer(initial, { type: "inspect", place: place.id });
		const found = roomReducer(open, { type: "collect", place: place.id });
		assert.equal(found.foundRods.length + found.foundStrips.length, 1);
		assert.deepEqual(
			roomReducer(found, { type: "collect", place: place.id }),
			found,
		);
		const closed = roomReducer(found, { type: "inspect", place: place.id });
		assert.deepEqual(closed.opened, []);
		assert.equal(closed.foundRods.length + closed.foundStrips.length, 1);
	}
});

test("collecting across both scenes yields three rods and three strips, then reset hides everything", () => {
	let state = initialRoom();
	for (const scene of ["study", "storeroom"]) {
		state = roomReducer(state, { type: "travel", scene });
		for (const place of HIDING_PLACES.filter((p) => p.scene === scene)) {
			state = roomReducer(state, { type: "inspect", place: place.id });
			state = roomReducer(state, { type: "collect", place: place.id });
		}
	}
	assert.deepEqual([...state.foundRods].sort(), ["A", "B", "C"]);
	assert.deepEqual([...state.foundStrips].sort(), ["1", "2", "3"]);
	assert.match(state.message, /workbench/);
	assert.deepEqual(roomReducer(state, { type: "reset" }), initialRoom());
});

test("objects in the other scene cannot be opened remotely", () => {
	const state = initialRoom();
	const remote = HIDING_PLACES.find((p) => p.scene === "storeroom");
	assert.deepEqual(
		roomReducer(state, { type: "inspect", place: remote.id }),
		state,
	);
});
