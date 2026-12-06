import type { RodId, StripId } from "./challenge";

export type SceneId = "study" | "storeroom";
export const HIDING_PLACES = [
	{
		id: "picture",
		scene: "study",
		label: "Wall picture",
		kind: "rod",
		item: "B",
	},
	{
		id: "drawer",
		scene: "study",
		label: "Desk drawer",
		kind: "strip",
		item: "1",
	},
	{
		id: "chest",
		scene: "study",
		label: "Wooden chest",
		kind: "rod",
		item: "C",
	},
	{
		id: "satchel",
		scene: "storeroom",
		label: "Courier satchel",
		kind: "strip",
		item: "2",
	},
	{
		id: "barrel",
		scene: "storeroom",
		label: "Wooden barrel",
		kind: "rod",
		item: "A",
	},
	{
		id: "crate",
		scene: "storeroom",
		label: "Supply crate",
		kind: "strip",
		item: "3",
	},
] as const satisfies readonly {
	id: string;
	scene: SceneId;
	label: string;
	kind: "rod" | "strip";
	item: RodId | StripId;
}[];

export type HidingPlace = (typeof HIDING_PLACES)[number]["id"];
export type RoomState = {
	scene: SceneId;
	opened: HidingPlace[];
	foundRods: RodId[];
	foundStrips: StripId[];
	message: string;
};
export const initialRoom = (): RoomState => ({
	scene: "study",
	opened: [],
	foundRods: [],
	foundStrips: [],
	message: "Search the study. Objects may hide rods or message strips.",
});
export type RoomAction =
	| { type: "inspect" | "collect"; place: HidingPlace }
	| { type: "travel"; scene: SceneId }
	| { type: "notice"; message: string }
	| { type: "reset" };

function alreadyFound(state: RoomState, place: (typeof HIDING_PLACES)[number]) {
	return place.kind === "rod"
		? state.foundRods.includes(place.item as RodId)
		: state.foundStrips.includes(place.item as StripId);
}

export function roomReducer(state: RoomState, action: RoomAction): RoomState {
	if (action.type === "reset") return initialRoom();
	if (action.type === "notice") return { ...state, message: action.message };
	if (action.type === "travel")
		return {
			...state,
			scene: action.scene,
			message:
				action.scene === "study"
					? "Back in the study. The workbench is ready when you have a rod and strip."
					: "Search the storeroom. Check anything that opens.",
		};
	const place = HIDING_PLACES.find((p) => p.id === action.place);
	if (!place || place.scene !== state.scene) return state;
	if (action.type === "inspect") {
		const open = state.opened.includes(place.id);
		return {
			...state,
			opened: open
				? state.opened.filter((id) => id !== place.id)
				: [...state.opened, place.id],
			message: open
				? "Keep looking."
				: alreadyFound(state, place)
					? "Nothing else here."
					: `You found ${place.kind === "rod" ? "a rod" : "a message strip"}! Pick it up.`,
		};
	}
	if (!state.opened.includes(place.id) || alreadyFound(state, place))
		return state;
	const next =
		place.kind === "rod"
			? { ...state, foundRods: [...state.foundRods, place.item as RodId] }
			: {
					...state,
					foundStrips: [...state.foundStrips, place.item as StripId],
				};
	const complete =
		next.foundRods.length + next.foundStrips.length === HIDING_PLACES.length;
	return {
		...next,
		message:
			`${place.kind === "rod" ? "Rod" : "Strip"} ${place.item} collected.` +
			(complete ? " That’s everything. Take them to the study workbench." : ""),
	};
}
