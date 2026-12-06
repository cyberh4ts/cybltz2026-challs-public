export const TAU = Math.PI * 2;
export function normalizeAngle(angle: number) {
	return ((angle % TAU) + TAU) % TAU;
}
// The strip advances one pitch per revolution. The character sequence never changes.
export function letterPositions(
	ciphertext: string,
	diameter: number,
	rotation: number,
) {
	return [...ciphertext].map((letter, index) => {
		const angle = (index / diameter) * TAU - rotation;
		return {
			letter,
			index,
			turn: index / diameter,
			angle,
			depth: Math.cos(angle),
		};
	});
}
