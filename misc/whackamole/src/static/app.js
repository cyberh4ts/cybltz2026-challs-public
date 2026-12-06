(() => {
	const $ = (id) => document.getElementById(id);
	function roundLabel(i, total) {
		if (i === total - 1) return "boss level";
		const t = i / (total - 1);
		return t < 0.34 ? "warm-up" : t < 0.67 ? "getting tricky" : "sneaky";
	}

	// Only a passing run gets a score back from the server.
	function verdict(score, total) {
		if (score === total) return "Every mole whacked. You have a sharp eye.";
		if (score === total - 1)
			return "One mole slipped away, but you got the rest.";
		return "A couple of moles slipped away, but you whacked enough.";
	}

	// Sound effects, synthesised with Web Audio so there are no files to download.
	const sfx = (() => {
		let ctx = null;
		let on = true;
		try {
			on = localStorage.getItem("wam-sound") !== "off";
		} catch {}

		function audio() {
			const Ctx = window.AudioContext || window.webkitAudioContext;
			if (!ctx && Ctx) ctx = new Ctx();
			if (ctx && ctx.state === "suspended") ctx.resume();
			return ctx;
		}

		function tone(
			freq,
			{ dur = 0.12, type = "sine", vol = 0.2, at = 0, to = 0 } = {},
		) {
			if (!on) return;
			const c = audio();
			if (!c) return;
			const t = c.currentTime + at;
			const osc = c.createOscillator();
			const gain = c.createGain();
			osc.type = type;
			osc.frequency.setValueAtTime(freq, t);
			if (to) osc.frequency.exponentialRampToValueAtTime(to, t + dur);
			gain.gain.setValueAtTime(0.0001, t);
			gain.gain.exponentialRampToValueAtTime(vol, t + 0.01);
			gain.gain.exponentialRampToValueAtTime(0.0001, t + dur);
			osc.connect(gain).connect(c.destination);
			osc.start(t);
			osc.stop(t + dur + 0.05);
		}

		return {
			bonk() {
				tone(300, { dur: 0.16, type: "triangle", vol: 0.32, to: 110 });
				tone(1400, { dur: 0.03, type: "square", vol: 0.03 });
			},
			pop() {
				tone(480, { dur: 0.09, vol: 0.16, to: 900 });
			},
			lock() {
				tone(523, { dur: 0.14, vol: 0.14 });
				tone(784, { dur: 0.22, vol: 0.14, at: 0.09 });
			},
			tick(n) {
				tone(392 + n * 35, { dur: 0.07, type: "triangle", vol: 0.12 });
			},
			win() {
				[523, 659, 784].forEach((f, i) => {
					tone(f, { dur: 0.18, type: "triangle", vol: 0.18, at: i * 0.11 });
				});
				tone(1047, { dur: 0.6, type: "triangle", vol: 0.2, at: 0.33 });
			},
			lose() {
				[330, 311, 294].forEach((f, i) => {
					tone(f, { dur: 0.28, type: "triangle", vol: 0.18, at: i * 0.3 });
				});
				tone(277, { dur: 0.8, type: "triangle", vol: 0.18, at: 0.9, to: 200 });
			},
			get on() {
				return on;
			},
			toggle() {
				on = !on;
				try {
					localStorage.setItem("wam-sound", on ? "on" : "off");
				} catch {}
				if (on) this.pop();
			},
		};
	})();

	let config = null;
	let picks = [];
	let index = 0;
	let none = false;
	let run = 0; // bumped per submit so a stale score count-up can't touch a newer result

	function show(id) {
		for (const s of document.querySelectorAll(".screen"))
			s.hidden = s.id !== id;
		window.scrollTo(0, 0);
	}

	async function load() {
		const res = await fetch("api/puzzles");
		config = await res.json();
		// Warm the cache so later rounds open instantly.
		for (const p of config.puzzles) new Image().src = p.src;
		$("dots").innerHTML = config.puzzles.map(() => "<i></i>").join("");
	}

	const isPoint = () => config.puzzles[index].mode === "point";

	// Point rounds store a list of [x, y] clicks; grid rounds store a list of cell indexes.
	const pickedCount = () => picks[index].length;

	function setHint() {
		const need = config.puzzles[index].picks;
		const have = pickedCount();
		let text;
		$("none").setAttribute("aria-pressed", String(none));
		if (none) {
			text = `Nothing erased? Lock it in, or tap ${isPoint() ? "the photo" : "a square"} if you change your mind.`;
		} else if (isPoint() && need === 1) {
			text = have
				? "Happy with that spot? Lock it in, or tap somewhere else."
				: "Tap the spot where something vanished.";
		} else if (isPoint()) {
			if (have === 0)
				text = `This one needs ${need} spots. Tap ${need === 2 ? "both" : `all ${need}`}.`;
			else if (have < need)
				text = `${have} of ${need} spots placed. Tap another one.`;
			else
				text =
					"Happy with those? Lock them in, or tap again to move the oldest one.";
		} else if (need === 1) {
			text = have
				? "Happy with that? Lock it in, or tap another square."
				: "Tap the square where something vanished.";
		} else if (have === 0) {
			text = `This one needs ${need} squares. Tap ${need === 2 ? "both" : `all ${need}`}.`;
		} else if (have < need) {
			text = `${have} of ${need} picked. Tap another square.`;
		} else {
			text = "Happy with those? Lock them in, or tap a square to swap it out.";
		}
		$("hint").textContent = text;
		$("lock").disabled = !none && have !== need;
	}

	function markCells() {
		if (isPoint()) {
			const grid = $("grid");
			const markers = [...grid.querySelectorAll(".marker")];
			for (let k = markers.length; k < picks[index].length; k++) {
				const m = document.createElement("div");
				m.className = "marker";
				grid.appendChild(m);
				markers.push(m);
			}
			markers.forEach((m, k) => {
				const pt = picks[index][k];
				m.hidden = !pt;
				if (pt) {
					m.style.left = `${pt[0] * 100}%`;
					m.style.top = `${pt[1] * 100}%`;
				}
			});
			return;
		}
		const cells = $("grid").children;
		for (let k = 0; k < cells.length; k++) {
			const on = picks[index].includes(k);
			cells[k].classList.toggle("picked", on);
			cells[k].setAttribute("aria-pressed", String(on));
		}
	}

	function pick(i, cell) {
		const need = config.puzzles[index].picks;
		const chosen = picks[index];
		none = false;
		const at = chosen.indexOf(i);
		if (at >= 0) {
			if (need > 1) chosen.splice(at, 1);
		} else {
			chosen.push(i);
			if (chosen.length > need) chosen.shift();
		}
		markCells();
		sfx.bonk();
		cell.classList.remove("bonk");
		void cell.offsetWidth;
		cell.classList.add("bonk");
		setHint();
	}

	function placePoint(e) {
		const box = $("grid").getBoundingClientRect();
		const clamp = (v) => Math.min(1, Math.max(0, v));
		const chosen = picks[index];
		chosen.push([
			clamp((e.clientX - box.left) / box.width),
			clamp((e.clientY - box.top) / box.height),
		]);
		if (chosen.length > config.puzzles[index].picks) chosen.shift();
		none = false;
		markCells();
		sfx.bonk();
		const marker = $("grid").querySelectorAll(".marker")[chosen.length - 1];
		marker.classList.remove("bonk");
		void marker.offsetWidth;
		marker.classList.add("bonk");
		setHint();
	}

	function buildGrid({ cols, rows, mode }) {
		const grid = $("grid");
		grid.replaceChildren();
		grid.classList.toggle("point", mode === "point");
		grid.onclick = mode === "point" ? placePoint : null;
		if (mode === "point") return;
		grid.style.gridTemplateColumns = `repeat(${cols}, 1fr)`;
		grid.style.gridTemplateRows = `repeat(${rows}, 1fr)`;
		for (let i = 0; i < cols * rows; i++) {
			const cell = document.createElement("button");
			cell.type = "button";
			cell.className = "cell";
			cell.setAttribute(
				"aria-label",
				`Row ${Math.floor(i / cols) + 1}, column ${(i % cols) + 1}`,
			);
			cell.setAttribute("aria-pressed", "false");
			cell.addEventListener("click", () => pick(i, cell));
			grid.appendChild(cell);
		}
	}

	function startRound() {
		const total = config.puzzles.length;
		$("round-label").textContent =
			`Photo ${index + 1} of ${total}, ${roundLabel(index, total)}`;
		[...$("dots").children].forEach((d, k) => {
			d.className = k < index ? "done" : k === index ? "now" : "";
		});
		picks[index] = [];
		none = false;
		buildGrid(config.puzzles[index]);
		$("lock").textContent =
			index === total - 1 ? "Lock it in and see score" : "Lock it in";
		setHint();
		const frame = $("frame");
		const img = $("photo");
		frame.classList.remove("ready");
		img.onload = () => frame.classList.add("ready");
		img.src = config.puzzles[index].src;
		img.alt = `Photo ${index + 1}`;
		if (img.complete && img.naturalWidth) frame.classList.add("ready");
		show("round");
	}

	async function submit() {
		show("result");
		const result = $("result");
		result.removeAttribute("data-low");
		$("error").hidden = true;
		$("verdict").textContent = "Counting your whacks...";
		$("flag").hidden = true;
		$("flag-text").textContent = "";
		$("need").hidden = true;
		$("copy").textContent = "Copy flag";
		$("score").textContent = "0";
		$("total").textContent = config.puzzles.length;
		$("score-line").hidden = false;
		$("again").textContent = "Play again";
		try {
			const res = await fetch("api/submit", {
				method: "POST",
				headers: { "Content-Type": "application/json" },
				body: JSON.stringify({
					picks: config.puzzles.map((_, k) => picks[k] || []),
				}),
			});
			if (!res.ok) throw new Error(res.status);
			const { score, total, pass, flag } = await res.json();
			$("total").textContent = total;
			if (flag) {
				$("verdict").textContent = verdict(score, total);
				countUp(score, () => {
					sfx.win();
					$("flag-text").textContent = flag;
					$("flag").hidden = false;
				});
			} else {
				// No score below the pass mark, so there is nothing to count up.
				result.dataset.low = "";
				$("score-line").hidden = true;
				$("verdict").textContent =
					"The moles won this round. Not enough whacks landed.";
				$("need").textContent =
					`Get ${pass} of ${total} right to earn the flag. Have another go!`;
				$("need").hidden = false;
				sfx.lose();
			}
			restartMole(result);
		} catch {
			$("verdict").textContent = "";
			$("error").hidden = false;
			$("again").textContent = "Try again";
			$("again").dataset.retry = "1";
		}
	}

	function countUp(score, done) {
		const mine = ++run;
		let n = 0;
		$("score").textContent = "0";
		const tick = () => {
			if (mine !== run) return;
			if (n >= score) return done();
			$("score").textContent = String(++n);
			sfx.tick(n);
			setTimeout(tick, 260);
		};
		setTimeout(tick, 400);
	}

	function restartMole(scope) {
		const mole = scope.querySelector(".mole");
		mole.style.animation = "none";
		void mole.offsetWidth;
		mole.style.animation = "";
	}

	$("start").addEventListener("click", () => {
		sfx.pop();
		run++;
		picks = [];
		index = 0;
		startRound();
	});

	$("lock").addEventListener("click", () => {
		if (!none && pickedCount() !== config.puzzles[index].picks) return;
		sfx.lock();
		index++;
		if (index < config.puzzles.length) startRound();
		else submit();
	});

	$("none").addEventListener("click", () => {
		none = !none;
		sfx.pop();
		if (none) picks[index] = [];
		markCells();
		setHint();
	});

	$("copy").addEventListener("click", async () => {
		sfx.pop();
		try {
			await navigator.clipboard.writeText($("flag-text").textContent);
			$("copy").textContent = "Copied";
		} catch {
			getSelection().selectAllChildren($("flag-text"));
			$("copy").textContent = "Press Ctrl+C to copy";
		}
	});

	$("again").addEventListener("click", (e) => {
		if (e.currentTarget.dataset.retry) {
			delete e.currentTarget.dataset.retry;
			return submit();
		}
		sfx.pop();
		run++;
		picks = [];
		index = 0;
		startRound();
	});

	const sound = $("sound");
	const showSound = () => {
		sound.setAttribute("aria-pressed", String(sfx.on));
		sound.title = sfx.on ? "Sound on" : "Sound off";
	};
	sound.addEventListener("click", () => {
		sfx.toggle();
		showSound();
	});
	showSound();

	$("start").disabled = true;
	load()
		.then(() => {
			$("start").disabled = false;
		})
		.catch(() => {
			$("start").textContent = "Server unreachable, reload to retry";
		});
})();
