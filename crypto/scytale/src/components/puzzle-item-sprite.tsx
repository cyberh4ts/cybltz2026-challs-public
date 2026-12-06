import type { RodId, StripId } from "@/lib/challenge";

export default function PuzzleItemSprite({
	kind,
	id,
	className = "",
}: {
	kind: "rod" | "strip";
	id: RodId | StripId;
	className?: string;
}) {
	return (
		<span
			className={`item-sprite item-${kind}-${id} ${className}`}
			aria-hidden="true"
		/>
	);
}
