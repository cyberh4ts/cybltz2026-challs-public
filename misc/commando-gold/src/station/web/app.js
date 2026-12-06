const $ = (id) => document.getElementById(id);
const body = document.body;
const canvas = $("feed");
const ctx = canvas.getContext("2d");
const els = {
	count: $("count"),
	headline: $("headline"),
	detail: $("detail"),
	clock: $("clock"),
	start: $("start"),
	end: $("end"),
	fill: $("fill"),
	pace: $("pace"),
	flag: $("flag"),
	debug: $("debug"),
};
const DEBUG = new URLSearchParams(location.search).has("debug");
els.debug.hidden = !DEBUG;

// Sounds are synthesised, so the station needs no audio files.
const Sound = (() => {
	let ac = null;
	const context = () => {
		ac ??= new AudioContext();
		if (ac.state === "suspended") ac.resume();
		return ac;
	};
	const tone = (
		freq,
		dur,
		{ type = "sine", gain = 0.15, at = 0, glide = null } = {},
	) => {
		const c = context();
		const t = c.currentTime + at;
		const osc = c.createOscillator();
		const amp = c.createGain();
		osc.type = type;
		osc.frequency.setValueAtTime(freq, t);
		if (glide) osc.frequency.exponentialRampToValueAtTime(glide, t + dur);
		amp.gain.setValueAtTime(0, t);
		amp.gain.linearRampToValueAtTime(gain, t + 0.006);
		amp.gain.exponentialRampToValueAtTime(0.0001, t + dur);
		osc.connect(amp).connect(c.destination);
		osc.start(t);
		osc.stop(t + dur + 0.05);
	};
	const tick = () => {
		const c = context();
		const len = Math.floor(c.sampleRate * 0.02);
		const buf = c.createBuffer(1, len, c.sampleRate);
		const data = buf.getChannelData(0);
		for (let i = 0; i < len; i++)
			data[i] = (Math.random() * 2 - 1) * (1 - i / len) ** 3;
		const src = c.createBufferSource();
		const band = c.createBiquadFilter();
		const amp = c.createGain();
		band.type = "bandpass";
		band.frequency.value = 3200;
		amp.gain.value = 0.5;
		src.buffer = buf;
		src.connect(band).connect(amp).connect(c.destination);
		src.start();
	};
	return {
		unlock: context,
		hold: () => tone(520, 0.08, { gain: 0.06 }),
		count: () => tone(660, 0.11, { type: "triangle", gain: 0.16 }),
		go: () => tone(1320, 0.4, { type: "triangle", gain: 0.18 }),
		// Climbs two octaves over 90 reps, so the pitch tells you how far along you are.
		rep: (n) =>
			tone(440 * 2 ** (Math.min(n, 100) / 45), 0.09, {
				type: "triangle",
				gain: 0.14,
			}),
		tick,
		pass: () =>
			[523.25, 659.25, 783.99, 1046.5].forEach((f, i) => {
				tone(f, 0.6, { type: "triangle", gain: 0.13, at: i * 0.11 });
			}),
		fail: () => {
			tone(392, 0.22, { type: "triangle", gain: 0.15 });
			tone(261.63, 0.55, { type: "triangle", gain: 0.15, at: 0.2 });
		},
		reveal: () => tone(110, 0.9, { gain: 0.22, glide: 220 }),
		hide: () => tone(330, 0.06, { gain: 0.05 }),
	};
})();

// ---- Camera feed and skeleton ----

const BONES = [
	[11, 12],
	[11, 23],
	[12, 24],
	[23, 24],
	[23, 25],
	[25, 27],
	[24, 26],
	[26, 28],
];
const ARM_BONES = [
	[11, 13],
	[13, 15],
	[12, 14],
	[14, 16],
];
let flashUntil = 0;

function resize() {
	const dpr = window.devicePixelRatio || 1;
	canvas.width = Math.round(innerWidth * dpr);
	canvas.height = Math.round(innerHeight * dpr);
}
addEventListener("resize", resize);
resize();

function draw(bitmap, points) {
	const cw = canvas.width;
	const ch = canvas.height;
	const scale = Math.max(cw / bitmap.width, ch / bitmap.height);
	const w = bitmap.width * scale;
	const h = bitmap.height * scale;
	const ox = (cw - w) / 2;
	const oy = (ch - h) / 2;
	ctx.drawImage(bitmap, ox, oy, w, h); // already greyscale and darkened by the station
	if (!points) return;

	const at = new Map(
		points.map(([i, x, y, v]) => [i, { x: ox + x * w, y: oy + y * h, v }]),
	);
	const unit = Math.max(2, ch / 360);
	const flashing = performance.now() < flashUntil;
	ctx.lineCap = "round";
	const stroke = (bones, width, color) => {
		ctx.strokeStyle = color;
		ctx.lineWidth = width;
		ctx.beginPath();
		for (const [a, b] of bones) {
			const p = at.get(a);
			const q = at.get(b);
			if (!p || !q || p.v < 0.3 || q.v < 0.3) continue;
			ctx.moveTo(p.x, p.y);
			ctx.lineTo(q.x, q.y);
		}
		ctx.stroke();
	};
	stroke(BONES, unit * 1.5, "rgba(255,255,255,0.55)");
	stroke(ARM_BONES, unit * 3, flashing ? "#ffffff" : "#3355ff");
	ctx.fillStyle = "#ffffff";
	for (const i of [13, 14]) {
		const p = at.get(i);
		if (!p || p.v < 0.3) continue;
		ctx.beginPath();
		ctx.arc(p.x, p.y, unit * 3.2, 0, Math.PI * 2);
		ctx.fill();
	}
}

// ---- Screen state ----

const prev = {
	state: "connecting",
	reps: 0,
	hold: 0,
	second: null,
	revealing: false,
};

const clock = (s) => {
	const t = Math.ceil(s);
	return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;
};

function setText(el, text) {
	if (el.textContent !== text) el.textContent = text;
}

function render(s) {
	// prev tracks the game state even while the camera is out: a transition that happens
	// during an outage plays no sound (not even late), and sounds after it come back work as
	// usual.
	const state = s.state;
	const noCamera = s.camera === false;
	const entered = state !== prev.state;
	const phaseLength = s.phase_length || 1; // full countdown or result screen, for the bar
	body.dataset.state = noCamera ? "nocamera" : state;
	body.classList.toggle("passed", !noCamera && state === "result" && s.passed);
	const revealing = Boolean(s.flag);
	body.classList.toggle("revealing", revealing);
	setText(els.flag, s.flag || "");

	let count = "";
	let headline = "";
	let detail = "";
	let time = "";
	let fill = 0;
	const second = Math.ceil(s.remaining);

	if (noCamera) {
		headline = "Camera unavailable";
		detail = "Close any other app that is using the camera. Retrying.";
	} else if (state === "idle") {
		count = String(s.target);
		headline = s.hold > 0 ? "Hold still" : `push-ups in ${s.duration} seconds`;
		detail =
			"Get into position side-on to the camera, whole body in view, and hold still to start. Or press Start.";
		fill = s.hold;
		if (s.hold > 0 && prev.hold === 0) Sound.hold();
	} else if (state === "countdown") {
		count = String(second);
		headline = "Get set";
		detail = `${s.target} push-ups in ${s.duration} seconds.`;
		fill = 1 - s.remaining / phaseLength;
		if (second !== prev.second || entered) Sound.count();
	} else if (state === "active") {
		const elapsed = s.duration - s.remaining;
		const due = Math.floor((elapsed / s.duration) * s.target);
		count = String(s.reps);
		headline = `of ${s.target}`;
		if (!s.tracking) detail = "Can't see you. Stay in frame.";
		else if (s.upright) detail = "Get down into position.";
		else if (s.reps >= due) detail = "On pace";
		else detail = `${due - s.reps} behind pace`;
		time = clock(s.remaining);
		fill = Math.min(1, s.reps / s.target);
		els.pace.style.left = `${(elapsed / s.duration) * 100}%`;
		// Transition sounds only on real transitions, not after a reconnect.
		const wasActive = prev.state === "active";
		if (prev.state === "countdown") Sound.go();
		if (wasActive && s.reps > prev.reps) {
			Sound.rep(s.reps);
			flashUntil = performance.now() + 140;
			els.count.classList.remove("bump");
			void els.count.offsetWidth; // restart the animation
			els.count.classList.add("bump");
		}
		if (wasActive && second <= 10 && second !== prev.second) Sound.tick();
	} else if (state === "result") {
		count = String(s.reps);
		fill = s.remaining / phaseLength;
		if (s.passed) {
			headline = "Passed";
			detail = `Check that no other team can see this screen, then cover the camera with your hand to show the flag. Available for ${clock(s.remaining)}, or press End session when you're done.`;
		} else {
			headline = "Time";
			detail = `${s.target} needed to pass. Next attempt in ${second} s.`;
		}
		if (prev.state === "active") (s.passed ? Sound.pass : Sound.fail)();
		if (revealing && !prev.revealing) Sound.reveal();
		if (!revealing && prev.revealing) Sound.hide();
	}

	setText(els.count, count);
	setText(els.headline, headline);
	setText(els.detail, detail);
	setText(els.clock, time);
	els.clock.classList.toggle("final", state === "active" && s.remaining <= 10);
	els.fill.style.width = `${Math.max(0, Math.min(1, fill)) * 100}%`;

	prev.state = state;
	prev.reps = state === "active" ? s.reps : 0;
	prev.hold = s.hold || 0;
	prev.second = second;
	prev.revealing = revealing;

	if (DEBUG) {
		els.debug.textContent = JSON.stringify(
			{
				state: s.state,
				angle: s.angle,
				upright: s.upright,
				covered: s.covered,
				...s.debug,
			},
			null,
			1,
		);
	}
}

// ---- Connection ----

const decoder = new TextDecoder();
let socket = null;
let latestFrame = 0;
let lastMessage = 0;

// Nothing on screen may outlive the connection, least of all the flag.
function showDisconnected() {
	body.dataset.state = "connecting";
	body.classList.remove("revealing", "passed");
	setText(els.flag, "");
	setText(els.count, "");
	setText(els.headline, "Connecting to the station");
	setText(els.detail, "");
	setText(els.clock, "");
	els.fill.style.width = "0%";
	latestFrame++; // drop any frame still decoding
	ctx.clearRect(0, 0, canvas.width, canvas.height);
	prev.state = "connecting";
	prev.revealing = false;
}

function connect() {
	socket = new WebSocket(`ws://${location.host}/ws`);
	socket.binaryType = "arraybuffer";
	socket.onmessage = (event) => {
		lastMessage = performance.now();
		const buf = event.data;
		const n = new DataView(buf).getUint32(0);
		const s = JSON.parse(decoder.decode(new Uint8Array(buf, 4, n)));
		render(s);
		if (buf.byteLength > 4 + n) {
			const frame = ++latestFrame;
			createImageBitmap(
				new Blob([new Uint8Array(buf, 4 + n)], { type: "image/jpeg" }),
			)
				.then((bitmap) => {
					if (frame === latestFrame) draw(bitmap, s.points);
					bitmap.close();
				})
				.catch(() => {}); // a bad frame is skipped; the next one replaces it
		} else if (s.camera === false) {
			latestFrame++; // drop any frame still decoding
			ctx.clearRect(0, 0, canvas.width, canvas.height);
		}
	};
	socket.onopen = () => {
		lastMessage = performance.now();
	};
	socket.onclose = () => {
		showDisconnected();
		setTimeout(connect, 1000);
	};
}

// The server sends at least once a second; silence means it is stuck, so start over.
setInterval(() => {
	if (
		socket?.readyState === WebSocket.OPEN &&
		performance.now() - lastMessage > 4000
	) {
		showDisconnected();
		socket.close();
	}
}, 1000);

const send = (type) => {
	if (socket?.readyState === WebSocket.OPEN)
		socket.send(JSON.stringify({ type }));
};
els.start.addEventListener("click", () => {
	Sound.unlock();
	send("start");
});
els.end.addEventListener("click", () => send("end"));
addEventListener("pointerdown", () => Sound.unlock(), { once: true });
addEventListener("contextmenu", (event) => event.preventDefault());

connect();
