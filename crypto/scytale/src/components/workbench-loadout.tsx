"use client";

import { Cylinder, ScrollText } from "lucide-react";
import {
	type PointerEvent as ReactPointerEvent,
	useRef,
	useState,
} from "react";
import PuzzleItemSprite from "@/components/puzzle-item-sprite";
import type { RodId, StripId } from "@/lib/challenge";

type BenchItem = { kind: "rod"; id: RodId } | { kind: "strip"; id: StripId };
type DragState = BenchItem & { x: number; y: number };

export default function WorkbenchLoadout({
	rods,
	strips,
	loadedRod,
	loadedStrip,
	onLoadRod,
	onLoadStrip,
}: {
	rods: RodId[];
	strips: StripId[];
	loadedRod: RodId | null;
	loadedStrip: StripId | null;
	onLoadRod: (id: RodId) => void;
	onLoadStrip: (id: StripId) => void;
}) {
	const pointer = useRef<{
		id: number;
		item: BenchItem;
		startX: number;
		startY: number;
		moved: boolean;
	} | null>(null);
	const suppressClick = useRef(false);
	const [dragging, setDragging] = useState<DragState | null>(null);
	const [announcement, setAnnouncement] = useState(
		"Choose a rod and a strip to place them on the workbench.",
	);

	const place = (item: BenchItem) => {
		if (item.kind === "rod") onLoadRod(item.id);
		else onLoadStrip(item.id);
		setAnnouncement(
			`${item.kind === "rod" ? "Rod" : "Strip"} ${item.id} placed on the workbench.`,
		);
	};
	const pointerDown = (
		event: ReactPointerEvent<HTMLButtonElement>,
		item: BenchItem,
	) => {
		if (event.button !== 0 || pointer.current) return;
		event.currentTarget.setPointerCapture(event.pointerId);
		pointer.current = {
			id: event.pointerId,
			item,
			startX: event.clientX,
			startY: event.clientY,
			moved: false,
		};
		setDragging({ ...item, x: event.clientX, y: event.clientY });
	};
	const pointerMove = (event: ReactPointerEvent<HTMLButtonElement>) => {
		const current = pointer.current;
		if (!current || current.id !== event.pointerId) return;
		if (
			Math.hypot(
				event.clientX - current.startX,
				event.clientY - current.startY,
			) > 5
		)
			current.moved = true;
		setDragging({ ...current.item, x: event.clientX, y: event.clientY });
	};
	const pointerEnd = (event: ReactPointerEvent<HTMLButtonElement>) => {
		const current = pointer.current;
		if (!current || current.id !== event.pointerId) return;
		const target = document
			.elementFromPoint(event.clientX, event.clientY)
			?.closest<HTMLElement>("[data-drop-kind]");
		if (current.moved && target?.dataset.dropKind === current.item.kind)
			place(current.item);
		else if (current.moved)
			setAnnouncement(
				`Drop the ${current.item.kind} onto the matching workbench place.`,
			);
		suppressClick.current = current.moved;
		pointer.current = null;
		setDragging(null);
		if (event.currentTarget.hasPointerCapture(event.pointerId))
			event.currentTarget.releasePointerCapture(event.pointerId);
	};
	// Each kind has exactly one place, so a plain click (or Enter/Space) places it directly.
	const click = (item: BenchItem) => {
		if (suppressClick.current) {
			suppressClick.current = false;
			return;
		}
		place(item);
	};
	const card = (item: BenchItem) => {
		const loaded =
			item.kind === "rod" ? loadedRod === item.id : loadedStrip === item.id;
		return (
			<button
				key={item.kind + item.id}
				type="button"
				className={`bench-item ${item.kind} ${loaded ? "is-loaded" : ""}`}
				aria-label={`${item.kind === "rod" ? "Rod" : "Strip"} ${item.id}. Place on the workbench.`}
				aria-pressed={loaded}
				onClick={() => click(item)}
				onPointerDown={(event) => pointerDown(event, item)}
				onPointerMove={pointerMove}
				onPointerUp={pointerEnd}
				onPointerCancel={() => {
					pointer.current = null;
					setDragging(null);
				}}
			>
				<PuzzleItemSprite kind={item.kind} id={item.id} />
				<span className="bench-item-name">
					{item.kind === "rod" ? "Rod" : "Strip"} {item.id}
				</span>
			</button>
		);
	};

	return (
		<section className="bench-loadout" aria-label="Workbench inventory">
			<div className="bench-inventory">
				<span className="bench-label">Collected pieces</span>
				<div className="bench-collections">
					<div className="bench-collection">
						<span className="collection-label">Rods</span>
						<fieldset className="bench-items">
							<legend className="sr-only">Found rods</legend>
							{rods.map((id) => card({ kind: "rod", id }))}
						</fieldset>
					</div>
					<div className="bench-collection">
						<span className="collection-label">Strips</span>
						<fieldset className="bench-items">
							<legend className="sr-only">Found strips</legend>
							{strips.map((id) => card({ kind: "strip", id }))}
						</fieldset>
					</div>
				</div>
			</div>
			<div className="bench-assembly">
				<span className="bench-label">Assembly area</span>
				<div className="bench-places">
					<div
						role="img"
						className={`bench-place strip ${loadedStrip ? "has-item" : ""}`}
						data-drop-kind="strip"
						aria-label={
							loadedStrip
								? `Strip place, holding strip ${loadedStrip}`
								: "Empty strip place"
						}
					>
						{loadedStrip ? (
							<PuzzleItemSprite kind="strip" id={loadedStrip} />
						) : (
							<ScrollText aria-hidden="true" />
						)}
						<span>{loadedStrip ? `Strip ${loadedStrip}` : "Drop strip"}</span>
					</div>
					<span className="bench-plus" aria-hidden="true">
						+
					</span>
					<div
						role="img"
						className={`bench-place rod ${loadedRod ? "has-item" : ""}`}
						data-drop-kind="rod"
						aria-label={
							loadedRod
								? `Rod place, holding rod ${loadedRod}`
								: "Empty rod place"
						}
					>
						{loadedRod ? (
							<PuzzleItemSprite kind="rod" id={loadedRod} />
						) : (
							<Cylinder aria-hidden="true" />
						)}
						<span>{loadedRod ? `Rod ${loadedRod}` : "Drop rod"}</span>
					</div>
				</div>
			</div>
			{dragging && (
				<div
					className={`drag-ghost ${dragging.kind}`}
					style={{ left: dragging.x, top: dragging.y }}
					aria-hidden="true"
				>
					<PuzzleItemSprite kind={dragging.kind} id={dragging.id} />
					<span>{dragging.id}</span>
				</div>
			)}
			<p className="bench-help">
				Click or drag one strip and one rod onto the bench. Scroll or drag the
				wrapped rod to rotate it.
			</p>
			<output className="sr-only">{announcement}</output>
		</section>
	);
}
