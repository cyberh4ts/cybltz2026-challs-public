// Public puzzle material only. Solutions and the flag stay in the server route.
export const RODS = [
	{ id: "A", diameter: 4 },
	{ id: "B", diameter: 6 },
	{ id: "C", diameter: 3 },
] as const;
export type RodId = (typeof RODS)[number]["id"];
export const STRIPS = [
	{ id: "1", ciphertext: "TTAHLWHICEOEENEOCRMGILKXEPSDTXELTCOX" },
	{ id: "2", ciphertext: "ADERWRRAAIIFVTTEFEAORTRDNTAIHRNEKECXPOXMUXARXNIX" },
	{
		id: "3",
		ciphertext: "TRNIHDSEEIARSSYAESITCITTRLTHEVOETETMPRHEAFEESACTSLOIWCUNOORG",
	},
] as const;
export type StripId = (typeof STRIPS)[number]["id"];
