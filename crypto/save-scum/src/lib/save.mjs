// Save encryption. AES-256-CTR with no MAC: that missing integrity check is the
// challenge's vulnerability, so don't "fix" it here.

import { createCipheriv, createDecipheriv, randomBytes } from "node:crypto";
import { z } from "zod";
import { EQUIPMENT_IDS } from "./game.mjs";

export class CorruptSave extends Error {
	constructor() {
		super("corrupted save");
	}
}

// Regenerated on every start, so saves don't survive a restart. The game starts
// a fresh one when the stored save no longer decrypts.
const KEY = randomBytes(32);
const NONCE_BYTES = 16;

const GameState = z.strictObject({
	name: z.string().min(1).max(32),
	coins: z.int().nonnegative(),
	last: z.int().nonnegative(),
	owned: z.partialRecord(
		z.enum(EQUIPMENT_IDS),
		z.int().nonnegative().max(1000),
	),
});

export function seal(state) {
	const nonce = randomBytes(NONCE_BYTES);
	const cipher = createCipheriv("aes-256-ctr", KEY, nonce);
	const body = Buffer.concat([
		cipher.update(JSON.stringify(state), "utf8"),
		cipher.final(),
	]);
	return Buffer.concat([nonce, body]).toString("base64");
}

export function unseal(save) {
	const raw = Buffer.from(save, "base64");
	if (raw.length <= NONCE_BYTES) throw new CorruptSave();
	const decipher = createDecipheriv(
		"aes-256-ctr",
		KEY,
		raw.subarray(0, NONCE_BYTES),
	);
	const plain = Buffer.concat([
		decipher.update(raw.subarray(NONCE_BYTES)),
		decipher.final(),
	]);
	try {
		return GameState.parse(JSON.parse(plain.toString("utf8")));
	} catch {
		throw new CorruptSave();
	}
}
