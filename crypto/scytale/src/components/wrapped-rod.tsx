"use client";
import { useEffect, useRef, useState } from "react";
import { letterPositions, normalizeAngle, TAU } from "@/lib/rod-geometry";

type Props = {
	ciphertext: string;
	diameter: number;
	rotation: number;
	instructionsId: string;
	onRotate: (angle: number) => void;
};

export default function WrappedRod({
	ciphertext,
	diameter,
	rotation,
	instructionsId,
	onRotate,
}: Props) {
	const canvasRef = useRef<HTMLCanvasElement>(null);
	const viewportRef = useRef<HTMLElement>(null);
	const drag = useRef<{ id: number; y: number; angle: number } | null>(null);
	const lastWheel = useRef(0);
	const [availableWidth, setAvailableWidth] = useState(640);
	const [unavailable, setUnavailable] = useState(false);
	const compact = availableWidth < 600;
	const pitch = compact ? 28 : 36;
	const length = (ciphertext.length / diameter + 1) * pitch;
	const canvasWidth = Math.max(availableWidth, length + (compact ? 48 : 72));
	const height = compact ? 170 : 190;

	useEffect(() => {
		const viewport = viewportRef.current;
		if (!viewport) return;
		const observer = new ResizeObserver(([entry]) =>
			setAvailableWidth(entry.contentRect.width),
		);
		observer.observe(viewport);
		return () => observer.disconnect();
	}, []);

	useEffect(() => {
		const canvas = canvasRef.current;
		const ctx = canvas?.getContext("2d");
		if (!canvas || !ctx) {
			setUnavailable(true);
			return;
		}
		const ratio = Math.min(window.devicePixelRatio || 1, 3);
		canvas.width = Math.round(canvasWidth * ratio);
		canvas.height = height * ratio;
		ctx.scale(ratio, ratio);
		ctx.clearRect(0, 0, canvasWidth, height);
		const radius = 23 + diameter * (compact ? 3.2 : 4);
		const left = (canvasWidth - length) / 2;
		const cy = height / 2;
		const perspective = compact ? 9 : 11;
		const project = (x: number, angle: number) => ({
			x: left + x + perspective * Math.cos(angle),
			y: cy + radius * Math.sin(angle),
		});
		// Shaded cylinder and end caps are the game geometry, not a flat transcript.
		ctx.save();
		ctx.filter = "blur(12px)";
		ctx.fillStyle = "#0008";
		ctx.beginPath();
		ctx.ellipse(canvasWidth / 2, cy + radius + 20, length / 2, 13, 0, 0, TAU);
		ctx.fill();
		ctx.restore();
		const wood = ctx.createLinearGradient(0, cy - radius, 0, cy + radius);
		wood.addColorStop(0, "#463025");
		wood.addColorStop(0.35, "#88603b");
		wood.addColorStop(0.6, "#624129");
		wood.addColorStop(1, "#281c17");
		ctx.fillStyle = wood;
		ctx.fillRect(left - 18, cy - radius, length + 36, radius * 2);
		for (const end of [left - 18, left + length + 18]) {
			ctx.beginPath();
			ctx.ellipse(end, cy, perspective, radius, 0, 0, TAU);
			ctx.fillStyle = end < left ? "#6c4b32" : "#35251c";
			ctx.fill();
			ctx.strokeStyle = "#9a715244";
			ctx.lineWidth = 2;
			ctx.stroke();
		}
		// Tessellate a continuous helical ribbon. Cull its rear hemisphere and draw
		// visible patches from far to near; the ribbon never leaves the cylinder.
		const patches: {
			points: { x: number; y: number }[];
			depth: number;
			shade: number;
		}[] = [];
		const turns = ciphertext.length / diameter;
		const slices = Math.ceil(turns * 128);
		for (let s = 0; s < slices; s++) {
			const t0 = (turns * s) / slices,
				t1 = (turns * (s + 1)) / slices;
			const a0 = t0 * TAU - rotation,
				a1 = t1 * TAU - rotation;
			const middle = (a0 + a1) / 2;
			const depth = Math.cos(middle);
			if (depth <= 0) continue;
			patches.push({
				points: [
					project(t0 * pitch, a0),
					project(t1 * pitch, a1),
					project(t1 * pitch + pitch * 0.97, a1),
					project(t0 * pitch + pitch * 0.97, a0),
				],
				depth,
				shade: Math.max(0, depth * 0.78 - Math.sin(middle) * 0.22),
			});
		}
		patches.sort((a, b) => a.depth - b.depth);
		for (const patch of patches) {
			const light = patch.shade;
			ctx.beginPath();
			patch.points.forEach((p, i) => {
				if (i) ctx.lineTo(p.x, p.y);
				else ctx.moveTo(p.x, p.y);
			});
			ctx.closePath();
			ctx.fillStyle = `rgb(${Math.round(104 + light * 89)},${Math.round(62 + light * 74)},${Math.round(31 + light * 52)})`;
			ctx.fill();
			// Hairline across each mesh boundary prevents antialiasing cracks.
			ctx.strokeStyle = ctx.fillStyle;
			ctx.lineWidth = 0.7;
			ctx.stroke();
			ctx.beginPath();
			ctx.moveTo(patch.points[0].x, patch.points[0].y);
			ctx.lineTo(patch.points[1].x, patch.points[1].y);
			ctx.strokeStyle = "#3c241c";
			ctx.lineWidth = 1.3;
			ctx.stroke();
		}
		const positions = letterPositions(ciphertext, diameter, rotation)
			.filter((p) => p.depth > 0.18)
			.sort((a, b) => a.depth - b.depth);
		for (const p of positions) {
			const at = project((p.turn + 0.48) * pitch, p.angle);
			ctx.save();
			ctx.translate(at.x, at.y);
			ctx.transform(
				1,
				0,
				(-perspective * Math.sin(p.angle)) / radius,
				p.depth,
				0,
				0,
			);
			ctx.fillStyle = "#25170f";
			ctx.font = `bold ${compact ? 18 : 21}px Georgia, serif`;
			ctx.textAlign = "center";
			ctx.textBaseline = "middle";
			ctx.fillText(p.letter, 0, 0);
			if (p.index === 0) {
				ctx.fillStyle = "#fff4be";
				const markerY = -radius * 0.72;
				ctx.beginPath();
				ctx.moveTo(-6, markerY - 7);
				ctx.lineTo(6, markerY - 7);
				ctx.lineTo(0, markerY);
				ctx.closePath();
				ctx.fill();
			}
			ctx.restore();
		}
	}, [
		ciphertext,
		diameter,
		rotation,
		canvasWidth,
		length,
		compact,
		pitch,
		height,
	]);

	return (
		<section
			ref={viewportRef}
			className="rod-viewport"
			// biome-ignore lint/a11y/noNoninteractiveTabindex: Keep the named horizontal scroller keyboard-focusable.
			tabIndex={0}
			aria-label="Wrapped rod. Scroll horizontally to inspect its length."
		>
			{unavailable ? (
				<p role="alert">
					Your browser could not display the rod. Try a browser with canvas
					support.
				</p>
			) : (
				<canvas
					ref={canvasRef}
					className="rod-canvas"
					style={{ width: canvasWidth, height }}
					tabIndex={0}
					role="img"
					aria-label="Interactive wrapped scytale rod"
					aria-describedby={instructionsId}
					onWheel={(event) => {
						if (
							Math.abs(event.deltaX) > Math.abs(event.deltaY) ||
							!event.deltaY
						)
							return;
						event.preventDefault();
						const now = performance.now();
						if (now - lastWheel.current < 90) return;
						lastWheel.current = now;
						event.currentTarget.focus({ preventScroll: true });
						onRotate(
							normalizeAngle(
								rotation + (Math.sign(event.deltaY) * TAU) / diameter,
							),
						);
					}}
					onKeyDown={(event) => {
						if (!["ArrowUp", "ArrowDown", "Home"].includes(event.key)) return;
						event.preventDefault();
						onRotate(
							event.key === "Home"
								? 0
								: normalizeAngle(
										rotation +
											((event.key === "ArrowUp" ? 1 : -1) * TAU) / diameter,
									),
						);
					}}
					onPointerDown={(event) => {
						if (event.button !== 0 || drag.current) return;
						event.currentTarget.focus({ preventScroll: true });
						event.currentTarget.setPointerCapture(event.pointerId);
						drag.current = {
							id: event.pointerId,
							y: event.clientY,
							angle: rotation,
						};
					}}
					onPointerMove={(event) => {
						if (!drag.current || drag.current.id !== event.pointerId) return;
						onRotate(
							normalizeAngle(
								drag.current.angle + (drag.current.y - event.clientY) * 0.014,
							),
						);
					}}
					onPointerUp={(event) => {
						if (drag.current?.id !== event.pointerId) return;
						drag.current = null;
						if (event.currentTarget.hasPointerCapture(event.pointerId))
							event.currentTarget.releasePointerCapture(event.pointerId);
					}}
					onPointerCancel={() => {
						drag.current = null;
					}}
					onLostPointerCapture={() => {
						drag.current = null;
					}}
				/>
			)}
		</section>
	);
}
