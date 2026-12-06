// All three clues must be combined, in location / time / password order.
// The time also accepts "9:00 PM" and 24-hour "21:00", which normalize to 900PM and 2100.
const answer = /^(?:THE)?OLDCLOCKTOWER(?:NINEPM|9PM|900PM|2100)SILVERFALCON$/;
const flag = process.env.FLAG?.trim() || "CYBLTZ2026{Scytale_R0ds!Unwrap#42}";
const flagBody = /^CYBLTZ2026\{([^{}\s]+)\}$/.exec(flag)?.[1];
if (
	!flagBody ||
	!/[A-Z]/.test(flagBody) ||
	!/[a-z]/.test(flagBody) ||
	!/[0-9]/.test(flagBody) ||
	!/[^A-Za-z0-9]/.test(flagBody)
) {
	throw new Error(
		"FLAG must use the CYBLTZ2026{...} format with uppercase and lowercase letters, numbers, and a special character.",
	);
}
const headers = { "Cache-Control": "no-store, max-age=0" };

export async function POST(request: Request) {
	if (!request.headers.get("content-type")?.includes("application/json")) {
		return Response.json(
			{ message: "Send your answer as JSON." },
			{ status: 415, headers },
		);
	}
	try {
		const reader = request.body?.getReader();
		if (!reader)
			return Response.json(
				{ message: "Enter a message first." },
				{ status: 400, headers },
			);
		const chunks: Uint8Array[] = [];
		let size = 0;
		while (true) {
			const { done, value } = await reader.read();
			if (done) break;
			size += value.byteLength;
			if (size > 2048) {
				await reader.cancel();
				return Response.json(
					{ message: "That answer is too long." },
					{ status: 413, headers },
				);
			}
			chunks.push(value);
		}
		const bytes = new Uint8Array(size);
		let offset = 0;
		for (const chunk of chunks) {
			bytes.set(chunk, offset);
			offset += chunk.length;
		}
		const body = JSON.parse(new TextDecoder().decode(bytes));
		if (typeof body?.answer !== "string" || body.answer.length > 300) {
			return Response.json(
				{ message: "Enter a message of up to 300 characters." },
				{ status: 400, headers },
			);
		}
		const normalized = body.answer.toUpperCase().replace(/[^A-Z0-9]/g, "");
		if (!answer.test(normalized)) {
			return Response.json(
				{ message: "Not quite. Check all three clues and try again." },
				{ status: 422, headers },
			);
		}
		return Response.json({ flag }, { headers });
	} catch {
		return Response.json(
			{ message: "Could not read that answer. Please try again." },
			{ status: 400, headers },
		);
	}
}
