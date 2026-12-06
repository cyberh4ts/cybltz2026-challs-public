import assert from "node:assert/strict";
import test from "node:test";
import {
	initialPlayerPositions,
	PLAYER_BOUNDS,
	placePlayer,
	stepPlayer,
} from "../lib/player-movement.ts";

test("each room starts with a visible player facing into the room", () => {
	const players = initialPlayerPositions();
	assert.deepEqual(players.study, { x: 45, y: 82, facing: "right" });
	assert.deepEqual(players.storeroom, { x: 80, y: 82, facing: "left" });
});

test("keyboard steps move the player and update horizontal facing", () => {
	const start = initialPlayerPositions().study;
	assert.deepEqual(stepPlayer(start, 4, 0), { x: 49, y: 82, facing: "right" });
	assert.deepEqual(stepPlayer(start, -4, -3), { x: 41, y: 79, facing: "left" });
});

test("floor movement remains inside the playable area", () => {
	const start = initialPlayerPositions().study;
	assert.deepEqual(placePlayer(-200, -100, start), {
		x: PLAYER_BOUNDS.minX,
		y: PLAYER_BOUNDS.minY,
		facing: "left",
	});
	assert.deepEqual(placePlayer(200, 100, start), {
		x: PLAYER_BOUNDS.maxX,
		y: PLAYER_BOUNDS.maxY,
		facing: "right",
	});
});
