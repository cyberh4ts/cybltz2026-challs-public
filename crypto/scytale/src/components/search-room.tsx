"use client";

import { useRef } from "react";
import PuzzleItemSprite from "@/components/puzzle-item-sprite";
import {
	type PlayerPosition,
	placePlayer,
	stepPlayer,
} from "@/lib/player-movement";
import {
	HIDING_PLACES,
	type HidingPlace,
	type RoomAction,
	type RoomState,
	type SceneId,
} from "@/lib/room-state";
import { playWoodOpenEffect } from "@/lib/sound-effects";

// Percentages of one panel in the two-state scene sprite sheet.
const regions: Record<
	HidingPlace,
	{
		x: number;
		y: number;
		w: number;
		h: number;
		pickupX: number;
		pickupY: number;
	}
> = {
	picture: { x: 8.5, y: 16, w: 29.5, h: 22.5, pickupX: 30.3, pickupY: 27 },
	drawer: { x: 53, y: 56, w: 35.5, h: 17, pickupX: 71.5, pickupY: 60 },
	chest: { x: 8, y: 48, w: 31, h: 36, pickupX: 23, pickupY: 66 },
	satchel: { x: 8, y: 14, w: 20, h: 37, pickupX: 18, pickupY: 37 },
	barrel: { x: 29, y: 43, w: 25, h: 40, pickupX: 41.5, pickupY: 50 },
	crate: { x: 59, y: 40, w: 28, h: 44, pickupX: 73, pickupY: 59 },
};

// Every wooden container creaks when opened; the picture and satchel stay quiet.
const woodSounds: Partial<Record<HidingPlace, "chest" | "drawer">> = {
	chest: "chest",
	crate: "chest",
	barrel: "chest",
	drawer: "drawer",
};

const sceneDetails: Record<SceneId, { image: string; label: string }> = {
	study: {
		image: "/courier-room.png",
		label: "Courier’s study with a wall picture, desk, and wooden chest.",
	},
	storeroom: {
		image: "/courier-storeroom.png",
		label: "Courier’s storeroom with a satchel, barrel, crate, and doorway.",
	},
};

export default function SearchRoom({
	state,
	dispatch,
	onUseWorkbench,
	player,
	onMove,
	soundEnabled,
}: {
	state: RoomState;
	dispatch: (action: RoomAction) => void;
	onUseWorkbench: () => void;
	player: PlayerPosition;
	onMove: (position: PlayerPosition) => void;
	soundEnabled: boolean;
}) {
	const objectButtons = useRef<
		Partial<Record<HidingPlace, HTMLButtonElement | null>>
	>({});
	const scene = sceneDetails[state.scene];
	const places = HIDING_PLACES.filter((place) => place.scene === state.scene);
	function approach(box: (typeof regions)[HidingPlace]) {
		const centerX = box.x + box.w / 2;
		onMove(
			placePlayer(
				centerX + (centerX > 50 ? -16 : 16),
				box.y + box.h + 8,
				player,
			),
		);
	}
	function handleKeyDown(event: React.KeyboardEvent<HTMLButtonElement>) {
		const movement: Record<string, [number, number]> = {
			ArrowLeft: [-4, 0],
			a: [-4, 0],
			A: [-4, 0],
			ArrowRight: [4, 0],
			d: [4, 0],
			D: [4, 0],
			ArrowUp: [0, -3],
			w: [0, -3],
			W: [0, -3],
			ArrowDown: [0, 3],
			s: [0, 3],
			S: [0, 3],
		};
		const delta = movement[event.key];
		if (!delta) return;
		event.preventDefault();
		onMove(stepPlayer(player, delta[0], delta[1]));
	}
	function handleFloorPointer(event: React.PointerEvent<HTMLButtonElement>) {
		if (event.button !== 0 || event.target !== event.currentTarget) return;
		const bounds = event.currentTarget.getBoundingClientRect();
		onMove(
			placePlayer(
				((event.clientX - bounds.left) / bounds.width) * 100,
				((event.clientY - bounds.top) / bounds.height) * 100,
				player,
			),
		);
		event.currentTarget.focus({ preventScroll: true });
	}
	return (
		<>
			<div className="search-room">
				<button
					type="button"
					className="room-movement-surface"
					aria-label={`${state.scene === "study" ? "Courier’s study" : "Courier’s storeroom"}. Move with arrow keys or W A S D, or click the floor.`}
					onKeyDown={handleKeyDown}
					onPointerDown={handleFloorPointer}
				>
					<img
						className="room-backdrop"
						src={scene.image}
						alt={scene.label}
						draggable={false}
					/>
					<span
						className={`scene-player facing-${player.facing}`}
						style={{ left: `${player.x}%`, top: `${player.y}%` }}
						aria-hidden="true"
					>
						<span className="player-shadow" />
						<span className="player-body" />
					</span>
				</button>
				{places.map((place) => {
					const box = regions[place.id];
					const open = state.opened.includes(place.id);
					const collected =
						place.kind === "rod"
							? state.foundRods.includes(place.item)
							: state.foundStrips.includes(place.item);
					return (
						<div key={place.id}>
							<button
								ref={(el) => {
									objectButtons.current[place.id] = el;
								}}
								type="button"
								className={`room-object ${open ? "is-open" : ""}`}
								style={{
									left: `${box.x}%`,
									top: `${box.y}%`,
									width: `${box.w}%`,
									height: `${box.h}%`,
								}}
								aria-label={place.label}
								aria-expanded={open}
								onClick={() => {
									approach(box);
									const sound = woodSounds[place.id];
									if (!open && soundEnabled && sound) playWoodOpenEffect(sound);
									dispatch({ type: "inspect", place: place.id });
								}}
							>
								{!open && (
									<img
										src={scene.image}
										alt=""
										draggable={false}
										style={{
											width: `${20000 / box.w}%`,
											left: `${(-100 * box.x) / box.w}%`,
											top: `${(-100 * box.y) / box.h}%`,
										}}
									/>
								)}
								<span className="object-label">
									{open ? "Close" : "Inspect"} {place.label.toLowerCase()}
								</span>
							</button>
							{open && !collected && (
								<button
									type="button"
									className="rod-pickup"
									aria-label={
										place.kind === "rod"
											? `Pick up rod ${place.item}`
											: `Take strip ${place.item}`
									}
									style={{ left: `${box.pickupX}%`, top: `${box.pickupY}%` }}
									onClick={() => {
										approach(box);
										dispatch({ type: "collect", place: place.id });
										objectButtons.current[place.id]?.focus({
											preventScroll: true,
										});
									}}
								>
									<PuzzleItemSprite kind={place.kind} id={place.item} />
								</button>
							)}
						</div>
					);
				})}
				{state.scene === "study" && (
					<button
						type="button"
						className="scene-action workbench-action"
						onClick={() => {
							onMove(placePlayer(73, 77, player));
							onUseWorkbench();
						}}
					>
						<span>Use workbench</span>
					</button>
				)}
				<button
					type="button"
					className={`scene-action travel-action ${state.scene}`}
					onClick={() =>
						dispatch({
							type: "travel",
							scene: state.scene === "study" ? "storeroom" : "study",
						})
					}
				>
					<span>{state.scene === "study" ? "Storeroom" : "Study"}</span>
					<b aria-hidden="true">{state.scene === "study" ? "◀" : "▶"}</b>
				</button>
			</div>
			<output className="room-message">{state.message}</output>
		</>
	);
}
