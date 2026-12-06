// Dispatch data is fetched from these staff-only endpoints:
//   GET /api/dispatch/queues            -> every queue and its parcel count
//   GET /api/dispatch/parcels?status=   -> parcels in one queue
//   GET /api/dispatch/manifests/<id>    -> the sealed manifest for one parcel
const STAFF_API = "/api/dispatch/parcels";
const QUEUE_API = "/api/dispatch/queues";

(() => {
	async function loadQueues() {
		const statusSelect = document.getElementById("status");
		if (!statusSelect) {
			return;
		}
		const response = await fetch(QUEUE_API);
		if (!response.ok) {
			return;
		}
		const queues = await response.json();
		const current = statusSelect.value;
		statusSelect.textContent = "";
		const active = document.createElement("option");
		active.value = "active";
		active.textContent = "active";
		statusSelect.appendChild(active);
		for (const queue of queues) {
			const option = document.createElement("option");
			option.value = queue.queue;
			option.textContent = `${queue.queue} (${queue.count})`;
			statusSelect.appendChild(option);
		}
		if (current) {
			statusSelect.value = current;
		}
	}

	async function loadParcels() {
		const statusSelect = document.getElementById("status");
		const tbody = document.getElementById("parcels");
		if (!statusSelect || !tbody) {
			return;
		}
		const response = await fetch(
			`${STAFF_API}?status=${encodeURIComponent(statusSelect.value)}`,
		);
		tbody.textContent = "";
		if (!response.ok) {
			const tr = document.createElement("tr");
			const td = document.createElement("td");
			td.colSpan = 4;
			td.textContent =
				response.status === 403
					? "Dispatch data requires a staff token."
					: "Could not load dispatch data.";
			tr.appendChild(td);
			tbody.appendChild(tr);
			return;
		}

		const parcels = await response.json();
		if (parcels.length === 0) {
			const tr = document.createElement("tr");
			const td = document.createElement("td");
			td.colSpan = 4;
			td.textContent = "No parcels found for this queue.";
			tr.appendChild(td);
			tbody.appendChild(tr);
			return;
		}

		for (const parcel of parcels) {
			const tr = document.createElement("tr");
			for (const value of [
				parcel.tracking,
				parcel.status,
				parcel.classification,
			]) {
				const td = document.createElement("td");
				td.textContent = value;
				tr.appendChild(td);
			}
			const manifestCell = document.createElement("td");
			if (parcel.manifest) {
				const link = document.createElement("a");
				link.href = parcel.manifest;
				link.textContent = "open";
				manifestCell.appendChild(link);
			}
			tr.appendChild(manifestCell);
			tbody.appendChild(tr);
		}
	}

	const statusSelect = document.getElementById("status");
	if (statusSelect) {
		statusSelect.addEventListener("change", loadParcels);
		loadQueues().then(loadParcels);
	}
})();
