// Doors are scattered like a printed calendar's. 24 is the double door.
const ORDER = [
	12, 3, 19, 7, 21, 1, 16, 9, 24, 5, 14, 8, 2, 11, 6, 18, 20, 23, 15, 4, 22, 10,
	17, 13,
];
const WIDE = [6, 13, 19];

let calendarStatus = "";

// secret = z XOR W(d*t), read as big-endian bytes.
function decryptDoor(keyHex, zHex) {
	let hex = (BigInt(`0x${zHex}`) ^ BigInt(`0x${keyHex}`)).toString(16);
	if (hex.length % 2) hex = `0${hex}`;
	const bytes = Uint8Array.from(hex.match(/../g), (pair) =>
		Number.parseInt(pair, 16),
	);
	const [title, icon, ...body] = new TextDecoder().decode(bytes).split("\n");
	return { title, icon, body: body.join("\n") };
}

async function openDoor(day, button, z) {
	const res = await fetch(`/api/key/${day}`);
	const { key, message } = await res.json();
	if (!res.ok) {
		document.getElementById("status").textContent = message;
		return;
	}
	document.getElementById("status").textContent = calendarStatus;
	const content = decryptDoor(key, z);
	button.dataset.icon = content.icon;
	button.classList.add("open");
	showNote(day, content, key);
}

function showNote(day, content, key) {
	const fields = {
		"note-day": `${day} December`,
		"note-icon": content.icon,
		"note-title": content.title,
		"note-body": content.body,
		"note-key": key,
	};
	for (const [id, text] of Object.entries(fields)) {
		document.getElementById(id).textContent = text;
	}
	document.getElementById("note").showModal();
}

async function init() {
	const res = await fetch("/api/calendar");
	const data = await res.json();

	calendarStatus = `It's ${data.today_label}. Doors 1 to ${data.unlocked} are open.`;
	document.getElementById("status").textContent = calendarStatus;
	document.getElementById("t").textContent = data.puzzle.t;
	document.getElementById("n").textContent = data.puzzle.n;

	const board = document.getElementById("board");
	for (const day of ORDER) {
		const button = document.createElement("button");
		button.className = "door";
		if (WIDE.includes(day)) button.classList.add("wide");
		if (day === 24) button.classList.add("big");
		else button.dataset.face = day % 5;
		const leaf = document.createElement("span");
		leaf.textContent = day;
		button.append(leaf);
		const { z } = data.doors[day - 1];
		button.addEventListener("click", () => openDoor(day, button, z));
		board.append(button);
	}
}

init().catch(() => {
	document.getElementById("status").textContent =
		"Couldn't load the calendar. Refresh to try again.";
});
