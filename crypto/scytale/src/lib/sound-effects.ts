let context: AudioContext | null = null;

function getContext() {
	if (typeof window === "undefined") return null;
	context ??= new AudioContext();
	if (context.state === "suspended") void context.resume();
	return context;
}

function noiseBuffer(audio: AudioContext, duration: number) {
	const frameCount = Math.ceil(audio.sampleRate * duration);
	const buffer = audio.createBuffer(1, frameCount, audio.sampleRate);
	const data = buffer.getChannelData(0);
	for (let index = 0; index < frameCount; index++) {
		data[index] = Math.random() * 2 - 1;
	}
	return buffer;
}

export function playWoodOpenEffect(kind: "chest" | "drawer") {
	const audio = getContext();
	if (!audio) return;

	const now = audio.currentTime;
	const duration = kind === "chest" ? 0.52 : 0.3;
	const scrape = audio.createBufferSource();
	const filter = audio.createBiquadFilter();
	const scrapeGain = audio.createGain();
	scrape.buffer = noiseBuffer(audio, duration);
	filter.type = kind === "chest" ? "lowpass" : "bandpass";
	filter.frequency.setValueAtTime(kind === "chest" ? 720 : 1150, now);
	filter.frequency.exponentialRampToValueAtTime(
		kind === "chest" ? 240 : 520,
		now + duration,
	);
	filter.Q.value = kind === "chest" ? 1.1 : 2.2;
	scrapeGain.gain.setValueAtTime(0.0001, now);
	scrapeGain.gain.exponentialRampToValueAtTime(
		kind === "chest" ? 0.1 : 0.075,
		now + 0.025,
	);
	scrapeGain.gain.exponentialRampToValueAtTime(0.0001, now + duration);
	scrape.connect(filter).connect(scrapeGain).connect(audio.destination);
	scrape.start(now);
	scrape.stop(now + duration);

	const wood = audio.createOscillator();
	const woodGain = audio.createGain();
	wood.type = "triangle";
	const knockAt = kind === "chest" ? now : now + 0.18;
	wood.frequency.setValueAtTime(kind === "chest" ? 145 : 105, knockAt);
	wood.frequency.exponentialRampToValueAtTime(
		kind === "chest" ? 62 : 72,
		knockAt + 0.12,
	);
	woodGain.gain.setValueAtTime(0.0001, knockAt);
	woodGain.gain.exponentialRampToValueAtTime(
		kind === "chest" ? 0.09 : 0.065,
		knockAt + 0.012,
	);
	woodGain.gain.exponentialRampToValueAtTime(0.0001, knockAt + 0.14);
	wood.connect(woodGain).connect(audio.destination);
	wood.start(knockAt);
	wood.stop(knockAt + 0.15);
}
