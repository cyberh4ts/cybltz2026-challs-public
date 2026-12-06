function hex(bytes) {
	return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

function unhex(s) {
	return Uint8Array.from(s.match(/.{2}/g), (b) => parseInt(b, 16));
}

function sha256_16(bytes) {
	return new Uint8Array(sha256.arrayBuffer(bytes)).slice(0, 16);
}

function deriveKey(user, pass) {
	return sha256_16(new TextEncoder().encode(pass + user));
}

function sessionKey(shared, clientChal, serverChal) {
	return sha256_16(new Uint8Array([...shared, ...clientChal, ...serverChal]));
}

function cfb8Encrypt(keyBytes, plaintext) {
	const aes = new aesjs.AES(keyBytes);
	const out = new Uint8Array(plaintext.length);
	let feedback = new Uint8Array(16);
	for (let i = 0; i < plaintext.length; i++) {
		const block = aes.encrypt(feedback);
		out[i] = block[0] ^ plaintext[i];
		feedback = new Uint8Array([...feedback.slice(1), out[i]]);
	}
	return out;
}

async function authenticate(username, password) {
	const shared = deriveKey(username, password);

	const challengeRes = await (
		await fetch("/api/challenge", {
			method: "POST",
			headers: { "Content-Type": "application/json" },
			body: JSON.stringify({ username }),
		})
	).json();
	if (challengeRes.error) {
		alert(challengeRes.error);
		return;
	}

	const serverChallenge = unhex(challengeRes.server_challenge);
	const clientChallenge = crypto.getRandomValues(new Uint8Array(8));
	const key = sessionKey(shared, clientChallenge, serverChallenge);
	const credential = cfb8Encrypt(key, clientChallenge);

	const authRes = await (
		await fetch("/api/auth", {
			method: "POST",
			headers: { "Content-Type": "application/json" },
			credentials: "same-origin",
			body: JSON.stringify({
				username,
				client_challenge: hex(clientChallenge),
				client_credential: hex(credential),
				server_challenge: challengeRes.server_challenge,
			}),
		})
	).json();

	if (authRes.authenticated) {
		window.location.href = "/dashboard";
	} else {
		alert(authRes.message || "Authentication failed");
	}
}

document.addEventListener("DOMContentLoaded", () => {
	const form = document.getElementById("login-form");
	if (!form) return;
	form.addEventListener("submit", (e) => {
		e.preventDefault();
		authenticate(
			document.getElementById("username").value,
			document.getElementById("password").value,
		);
	});
});
