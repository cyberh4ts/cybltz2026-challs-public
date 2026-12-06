import type { SceneId } from "./room-state";

export type PlayerPosition = {
	x: number;
	y: number;
	facing: "left" | "right";
};

export type PlayerPositions = Record<SceneId, PlayerPosition>;

export const PLAYER_BOUNDS = {
	minX: 15,
	maxX: 85,
	minY: 62,
	maxY: 86,
} as const;

export function initialPlayerPositions(): PlayerPositions {
	return {
		study: { x: 45, y: 82, facing: "right" },
		storeroom: { x: 80, y: 82, facing: "left" },
	};
}

function clamp(value: number, min: number, max: number) {
	return Math.min(max, Math.max(min, value));
}

export function placePlayer(
	x: number,
	y: number,
	previous: PlayerPosition,
): PlayerPosition {
	const nextX = clamp(x, PLAYER_BOUNDS.minX, PLAYER_BOUNDS.maxX);
	return {
		x: nextX,
		y: clamp(y, PLAYER_BOUNDS.minY, PLAYER_BOUNDS.maxY),
		facing:
			nextX < previous.x
				? "left"
				: nextX > previous.x
					? "right"
					: previous.facing,
	};
}

export function stepPlayer(
	position: PlayerPosition,
	dx: number,
	dy: number,
): PlayerPosition {
	return placePlayer(position.x + dx, position.y + dy, position);
}
