(() => {
	async function loadIntegrations() {
		const tbody = document.getElementById("integrations");
		if (!tbody) {
			return;
		}
		tbody.textContent = "";
		const response = await fetch("/api/integrations");
		const rows = await response.json();
		for (const row of rows) {
			const tr = document.createElement("tr");
			for (const value of [row.name, row.signing_reference, row.status]) {
				const td = document.createElement("td");
				td.textContent = value;
				tr.appendChild(td);
			}
			tbody.appendChild(tr);
		}
	}

	const form = document.getElementById("integration-form");
	if (form) {
		form.addEventListener("submit", async (event) => {
			event.preventDefault();
			await fetch("/api/integrations", {
				method: "POST",
				headers: { "Content-Type": "application/json" },
				body: JSON.stringify({
					name: event.target.name.value,
					webhook_url: event.target.webhook_url.value,
					secret: event.target.secret.value,
				}),
			});
			event.target.reset();
			await loadIntegrations();
		});
		loadIntegrations();
	}
})();
