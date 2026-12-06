import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { POST } from "../app/api/verify/route.ts";
import { RODS, STRIPS } from "../lib/challenge.ts";
import { letterPositions, normalizeAngle, TAU } from "../lib/rod-geometry.ts";

// Organizer-only fixtures; these are not imported into the game.
const solutions = [
	{ strip: "1", rod: "B", plaintext: "THEMEETINGPLACEISTHEOLDCLOCKTOWER" },
	{
		strip: "2",
		rod: "C",
		plaintext: "ARRIVEATNINEPMANDWAITFORTHECOURIERAFTERDARK",
	},
	{
		strip: "3",
		rod: "A",
		plaintext: "THESECRETPASSWORDISSILVERFALCONSAYITTOTHECOURIERATTHEMEETING",
	},
];
function readAround(ciphertext, diameter) {
	let message = "";
	for (let line = 0; line < diameter; line++) {
		message += letterPositions(ciphertext, diameter, (line * TAU) / diameter)
			.filter((p) => p.depth > 1 - 1e-9)
			.map((p) => p.letter)
			.join("");
	}
	return message;
}
test("three different lengths; every candidate rod wraps every strip evenly", () => {
	assert.equal(new Set(STRIPS.map((s) => s.ciphertext.length)).size, 3);
	for (const strip of STRIPS)
		for (const rod of RODS) {
			assert.equal(strip.ciphertext.length % rod.diameter, 0);
			const positions = letterPositions(strip.ciphertext, rod.diameter, 0);
			assert.equal(positions.map((p) => p.letter).join(""), strip.ciphertext);
			assert.equal(
				new Set(positions.map((p) => p.index)).size,
				strip.ciphertext.length,
			);
			assert.ok(
				positions.some((p) => p.depth < 0),
				"rear letters are hidden",
			);
			assert.equal(
				readAround(strip.ciphertext, rod.diameter).length,
				strip.ciphertext.length,
			);
		}
});
test("each strip has exactly one correct rod, and every rod is used once", () => {
	const used = [];
	for (const solution of solutions) {
		const strip = STRIPS.find((s) => s.id === solution.strip);
		const matches = RODS.filter(
			(r) =>
				readAround(strip.ciphertext, r.diameter) ===
				solution.plaintext.padEnd(strip.ciphertext.length, "X"),
		);
		assert.deepEqual(
			matches.map((r) => r.id),
			[solution.rod],
		);
		used.push(...matches.map((r) => r.id));
	}
	assert.equal(new Set(used).size, 3);
	assert.ok(Math.abs(normalizeAngle(-TAU / 6) - (5 * TAU) / 6) < 1e-9);
});
async function submit(answer) {
	return POST(
		new Request("http://localhost/api/verify", {
			method: "POST",
			headers: { "Content-Type": "application/json" },
			body: JSON.stringify({ answer }),
		}),
	);
}
test("the source flag and server fallback use the release flag", async () => {
	const sourceFlag = (
		await readFile(new URL("../flag.txt", import.meta.url), "utf8")
	).trim();
	assert.equal(sourceFlag, "CYBLTZ2026{Scytale_R0ds!Unwrap#42}");
	const flagBody = /^CYBLTZ2026\{([^{}\s]+)\}$/.exec(sourceFlag)?.[1];
	assert.ok(flagBody);
	assert.match(flagBody, /[A-Z]/);
	assert.match(flagBody, /[a-z]/);
	assert.match(flagBody, /[0-9]/);
	assert.match(flagBody, /[^A-Za-z0-9]/);
});
test("only the combined location, time and password unlock the flag", async () => {
	for (const answer of [
		"Old clock tower / nine PM / silver falcon",
		"THE OLD CLOCK TOWER, 9 p.m., SILVER FALCON",
		"old clock tower / 9:00 pm / silver falcon",
		"Old Clock Tower - 21:00 - Silver Falcon",
	]) {
		const response = await submit(answer);
		assert.equal(response.status, 200);
		assert.ok(response.headers.get("Cache-Control").includes("no-store"));
		assert.equal(
			(await response.json()).flag,
			"CYBLTZ2026{Scytale_R0ds!Unwrap#42}",
		);
	}
});
test("wrong, partial, reordered and previous answers give the same generic failure", async () => {
	const answers = [
		"OLD CLOCK TOWER",
		"NINEPM",
		"SILVERFALCON",
		"OLD CLOCK TOWER 9PM",
		"OLD CLOCK TOWER 8PM SILVER FALCON",
		"SILVER FALCON NINEPM OLD CLOCK TOWER",
		"THECOURIERARRIVESATTHENORTHGATEATMIDNIGHT",
		...solutions.map((s) => s.plaintext),
	];
	for (const answer of answers) {
		const response = await submit(answer);
		assert.equal(response.status, 422);
		assert.deepEqual(await response.json(), {
			message: "Not quite. Check all three clues and try again.",
		});
	}
});
test("malformed or oversized submissions never disclose the flag", async () => {
	for (const [body, type, status] of [
		["{", "application/json", 400],
		["null", "application/json", 400],
		[JSON.stringify({ answer: 42 }), "application/json", 400],
		[JSON.stringify({ answer: "a".repeat(301) }), "application/json", 400],
		["a".repeat(2100), "application/json", 413],
		["{}", "text/plain", 415],
	]) {
		const response = await POST(
			new Request("http://localhost/api/verify", {
				method: "POST",
				headers: { "Content-Type": type },
				body,
			}),
		);
		assert.equal(response.status, status);
		assert.equal((await response.json()).flag, undefined);
	}
});
