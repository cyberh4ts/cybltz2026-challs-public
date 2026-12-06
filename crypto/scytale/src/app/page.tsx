"use client";

import { Cylinder, Volume2, VolumeX } from "lucide-react";
import { useEffect, useId, useReducer, useRef, useState } from "react";
import PuzzleItemSprite from "@/components/puzzle-item-sprite";
import SearchRoom from "@/components/search-room";
import WorkbenchLoadout from "@/components/workbench-loadout";
import WrappedRod from "@/components/wrapped-rod";
import { RODS, type RodId, STRIPS, type StripId } from "@/lib/challenge";
import {
	initialPlayerPositions,
	type PlayerPosition,
} from "@/lib/player-movement";
import { initialRoom, roomReducer } from "@/lib/room-state";

type Screen = "start" | "play" | "won";

export default function Home() {
	const id = useId();
	const [screen, setScreen] = useState<Screen>("start");
	const [started, setStarted] = useState(false);
	const [view, setView] = useState<"scene" | "decode">("scene");
	const [room, dispatchRoom] = useReducer(roomReducer, undefined, initialRoom);
	const [players, setPlayers] = useState(initialPlayerPositions);
	const [stripId, setStripId] = useState<StripId | null>(null);
	const [rodId, setRodId] = useState<RodId | null>(null);
	const [rotation, setRotation] = useState(0);
	const [notes, setNotes] = useState("");
	const [notesOpen, setNotesOpen] = useState(false);
	const [answer, setAnswer] = useState("");
	const [flag, setFlag] = useState("");
	const [feedback, setFeedback] = useState("");
	const [busy, setBusy] = useState(false);
	const [copied, setCopied] = useState(false);
	const [soundOn, setSoundOn] = useState(true);
	const [resetArmed, setResetArmed] = useState(false);
	const audioRef = useRef<HTMLAudioElement>(null);
	const submission = useRef(0);
	const copyAttempt = useRef(0);
	const heading = useRef<HTMLHeadingElement>(null);
	const previousScreen = useRef(screen);
	const previousView = useRef(view);
	const strip = STRIPS.find((s) => s.id === stripId);
	const rod = RODS.find((r) => r.id === rodId);
	function loadStrip(id: StripId) {
		if (!room.foundStrips.includes(id)) return;
		setStripId(id);
		setRotation(0);
	}
	function loadRod(id: RodId) {
		if (!room.foundRods.includes(id)) return;
		setRodId(id);
		setRotation(0);
	}
	function openWorkbench() {
		if (!room.foundRods.length || !room.foundStrips.length) {
			dispatchRoom({
				type: "notice",
				message: "The workbench needs at least one rod and one message strip.",
			});
			return;
		}
		setView("decode");
	}
	function movePlayer(position: PlayerPosition) {
		setPlayers((current) => ({ ...current, [room.scene]: position }));
	}

	// The button that switched screens or views has unmounted, so move focus somewhere predictable.
	useEffect(() => {
		const changed =
			previousScreen.current !== screen || previousView.current !== view;
		previousScreen.current = screen;
		previousView.current = view;
		if (!changed) return;
		heading.current?.focus({ preventScroll: true });
	}, [screen, view]);

	useEffect(() => {
		if (!resetArmed) return;
		const timer = setTimeout(() => setResetArmed(false), 3000);
		return () => clearTimeout(timer);
	}, [resetArmed]);

	useEffect(() => {
		const audio = new Audio("/fantasy-theme.mp3");
		audio.loop = true;
		audio.preload = "metadata";
		audio.volume = 0.24;
		audioRef.current = audio;
		return () => {
			audio.pause();
			audioRef.current = null;
		};
	}, []);

	function playMusic() {
		const audio = audioRef.current;
		if (!soundOn || !audio) return;
		audio.volume = 0.24;
		void audio.play().catch(() => setSoundOn(false));
	}
	function toggleSound() {
		const audio = audioRef.current;
		const next = !soundOn;
		setSoundOn(next);
		if (!audio) return;
		if (next) void audio.play().catch(() => setSoundOn(false));
		else audio.pause();
	}

	function requestReset() {
		if (resetArmed) resetRound();
		else setResetArmed(true);
	}
	function resetRound() {
		setResetArmed(false);
		submission.current++;
		copyAttempt.current++;
		setStripId(null);
		setRodId(null);
		setRotation(0);
		setNotes("");
		setNotesOpen(false);
		setAnswer("");
		setFlag("");
		setFeedback("");
		setBusy(false);
		setCopied(false);
		setPlayers(initialPlayerPositions());
		dispatchRoom({ type: "reset" });
		setView("scene");
	}
	function start() {
		setStarted(true);
		setScreen("play");
		playMusic();
	}
	function replay() {
		resetRound();
		if (audioRef.current) audioRef.current.currentTime = 0;
		start();
	}
	function menu() {
		setResetArmed(false);
		submission.current++;
		setBusy(false);
		setFeedback("");
		audioRef.current?.pause();
		setScreen("start");
	}
	async function copyFlag() {
		const attempt = ++copyAttempt.current;
		try {
			await navigator.clipboard.writeText(flag);
			if (attempt === copyAttempt.current) setCopied(true);
		} catch {
			if (attempt === copyAttempt.current)
				setFeedback("Select the flag to copy it manually.");
		}
	}
	async function submit(event: React.FormEvent) {
		event.preventDefault();
		if (busy || !answer.trim()) return;
		const attempt = ++submission.current;
		setBusy(true);
		setFeedback("");
		try {
			const response = await fetch("/api/verify", {
				method: "POST",
				headers: { "Content-Type": "application/json" },
				body: JSON.stringify({ answer }),
			});
			const raw: unknown = await response.json();
			const data =
				raw && typeof raw === "object" ? (raw as Record<string, unknown>) : {};
			if (attempt !== submission.current) return;
			if (response.ok && typeof data.flag === "string") {
				setFlag(data.flag);
				audioRef.current?.pause();
				setScreen("won");
			} else {
				setFeedback(
					typeof data.message === "string"
						? data.message
						: "Could not check your answer. Try again.",
				);
			}
		} catch {
			if (attempt === submission.current)
				setFeedback("Connection lost. Please try again.");
		} finally {
			if (attempt === submission.current) setBusy(false);
		}
	}

	return (
		<main className="arcade">
			<div className={`game-frame screen-${screen}`}>
				{screen === "start" && (
					<section
						className="title-screen"
						aria-labelledby={`${id}-game-title`}
					>
						<h1
							id={`${id}-game-title`}
							className="big-title"
							ref={heading}
							tabIndex={-1}
						>
							SCYTALE
						</h1>
						<ol className="instructions">
							<li>
								Move through both rooms and search for three rods and three
								message strips.
							</li>
							<li>
								Take your finds to the study workbench and match each pair.
							</li>
							<li>
								Combine the location, time, and password to claim the flag.
							</li>
						</ol>
						<button
							type="button"
							className="arcade-button play-button"
							onClick={start}
						>
							{started ? "CONTINUE" : "PLAY"} <span aria-hidden="true">▶</span>
						</button>
						<p className="keyboard-note">
							Move with WASD, arrow keys, or click the floor. At the workbench,
							click or drag pieces, then scroll or drag the rod to rotate it.
						</p>
					</section>
				)}

				{screen === "play" && (
					<section
						className={`play-screen view-${view}`}
						aria-labelledby={`${id}-play-title`}
					>
						<header className="game-bar">
							<h1 id={`${id}-play-title`} ref={heading} tabIndex={-1}>
								SCYTALE
							</h1>
							<div className="menu-controls">
								<button
									type="button"
									className="small-button sound-button"
									onClick={toggleSound}
									aria-pressed={soundOn}
									aria-label={soundOn ? "Mute sound" : "Turn sound on"}
									title={soundOn ? "Mute sound" : "Turn sound on"}
								>
									{soundOn ? (
										<Volume2 aria-hidden="true" />
									) : (
										<VolumeX aria-hidden="true" />
									)}
								</button>
								<button
									type="button"
									className={`small-button reset-button${resetArmed ? " is-armed" : ""}`}
									onClick={requestReset}
									title="Hide every rod and strip, then clear your progress and notes"
								>
									{resetArmed ? "Confirm?" : "Reset"}
								</button>
								<button type="button" className="small-button" onClick={menu}>
									Menu
								</button>
							</div>
						</header>
						{view === "scene" && (
							<>
								<div className="scene-header">
									<strong>
										{room.scene === "study" ? "Study" : "Storeroom"}
									</strong>
									<span className="movement-tip">
										Move: WASD / arrows / click
									</span>
									<span>
										{room.foundRods.length + room.foundStrips.length} / 6 found
									</span>
								</div>
								<SearchRoom
									state={room}
									dispatch={dispatchRoom}
									onUseWorkbench={openWorkbench}
									player={players[room.scene]}
									onMove={movePlayer}
									soundEnabled={soundOn}
								/>
								<section
									className="rod-inventory"
									aria-label="Collected puzzle pieces"
								>
									<span>Inventory</span>
									<div className="inventory-items">
										{RODS.map((r) => (
											<div
												key={r.id}
												role="img"
												className={`inventory-slot ${!room.foundRods.includes(r.id) ? "is-empty" : ""}`}
												aria-label={
													room.foundRods.includes(r.id)
														? `Rod ${r.id}`
														: "Undiscovered rod"
												}
											>
												{room.foundRods.includes(r.id) ? (
													<>
														<PuzzleItemSprite kind="rod" id={r.id} />
														<span>{r.id}</span>
													</>
												) : (
													<span aria-hidden="true">?</span>
												)}
											</div>
										))}
										{STRIPS.map((s) => (
											<div
												key={s.id}
												role="img"
												className={`inventory-slot strip-slot ${!room.foundStrips.includes(s.id) ? "is-empty" : ""}`}
												aria-label={
													room.foundStrips.includes(s.id)
														? `Strip ${s.id}`
														: "Undiscovered strip"
												}
											>
												{room.foundStrips.includes(s.id) ? (
													<>
														<PuzzleItemSprite kind="strip" id={s.id} />
														<span>{s.id}</span>
													</>
												) : (
													<span aria-hidden="true">?</span>
												)}
											</div>
										))}
									</div>
								</section>
							</>
						)}
						{view === "decode" && (
							<>
								<div className="workbench-header">
									<button
										type="button"
										className="small-button"
										onClick={() => setView("scene")}
									>
										← Leave workbench
									</button>
									<strong>Workbench</strong>
								</div>
								<div className="workbench-scene">
									<WorkbenchLoadout
										rods={RODS.map((r) => r.id).filter((id) =>
											room.foundRods.includes(id),
										)}
										strips={STRIPS.map((s) => s.id).filter((id) =>
											room.foundStrips.includes(id),
										)}
										loadedRod={rodId}
										loadedStrip={stripId}
										onLoadRod={loadRod}
										onLoadStrip={loadStrip}
									/>
									<div className="playfield">
										{rod && strip ? (
											<WrappedRod
												key={`${strip.id}-${rod.id}`}
												instructionsId={`${id}-rod-instructions`}
												ciphertext={strip.ciphertext}
												diameter={rod.diameter}
												rotation={rotation}
												onRotate={setRotation}
											/>
										) : (
											<div className="empty-bench">
												<Cylinder aria-hidden="true" />
												<p>Place a strip and rod on the workbench.</p>
											</div>
										)}
									</div>
								</div>
								<p id={`${id}-rod-instructions`} className="sr-only">
									Scroll up or down over the rod, drag vertically, or focus it
									and use Up or Down to rotate. Home returns to its starting
									orientation. Read along the rod from the marked letter, then
									rotate forward. Shift-scroll horizontally along long rods. No
									strip can be unwrapped.
								</p>
								<div className="notebook">
									<button
										type="button"
										className="notes-toggle"
										aria-expanded={notesOpen}
										aria-controls={`${id}-scratchpad-panel`}
										onClick={() => setNotesOpen((value) => !value)}
									>
										Scratchpad{" "}
										<span aria-hidden="true">{notesOpen ? "−" : "+"}</span>
									</button>
									<div id={`${id}-scratchpad-panel`} hidden={!notesOpen}>
										<label htmlFor={`${id}-notes`} className="sr-only">
											Your notes
										</label>
										<textarea
											id={`${id}-notes`}
											value={notes}
											onChange={(e) => setNotes(e.target.value)}
											maxLength={2000}
											rows={3}
											placeholder="Record pairings and clues here…"
											aria-describedby={`${id}-notes-help`}
										/>
										<p id={`${id}-notes-help`}>
											Notes stay while you play. Reset or refreshing clears
											them.
										</p>
									</div>
								</div>
								<form className="answer-form" onSubmit={submit}>
									<label htmlFor={`${id}-answer`}>
										Final answer{" "}
										<span className="answer-order">
											Location / time / password
										</span>
									</label>
									<div className="answer-row">
										<input
											id={`${id}-answer`}
											autoComplete="off"
											spellCheck={false}
											placeholder="e.g. MARKET SQUARE / 10 PM / RED DRAGON"
											value={answer}
											maxLength={300}
											onChange={(e) => {
												setAnswer(e.target.value);
												setFeedback("");
											}}
											aria-describedby={`${id}-answer-help ${id}-answer-feedback`}
											required
										/>
										<button
											className="arcade-button check-button"
											disabled={busy || !answer.trim()}
											type="submit"
										>
											{busy ? "CHECKING…" : "CHECK"}
										</button>
									</div>
									<p id={`${id}-answer-help`} className="answer-help">
										Case, spaces, and punctuation don’t matter. Write the time
										as words or digits with AM or PM. Leave out any padding
										letters.
									</p>
									<output id={`${id}-answer-feedback`} className="feedback">
										{feedback}
									</output>
								</form>
							</>
						)}
					</section>
				)}

				{screen === "won" && (
					<section className="win-screen" aria-labelledby={`${id}-win-title`}>
						<h1
							id={`${id}-win-title`}
							className="big-title win-title"
							ref={heading}
							tabIndex={-1}
						>
							CODE
							<br />
							CRACKED!
						</h1>
						<p className="tagline">Three clues solved. The flag is yours.</p>
						<code className="flag">{flag}</code>
						<div className="win-buttons">
							<button
								type="button"
								className="arcade-button"
								onClick={copyFlag}
							>
								{copied ? "COPIED!" : "COPY FLAG"}
							</button>
							<button type="button" className="small-button" onClick={replay}>
								Play again
							</button>
						</div>
						<output className="feedback">{feedback}</output>
					</section>
				)}
			</div>
		</main>
	);
}
