(() => {
	function markLoading(form, text) {
		const button = form.querySelector("button[type='submit']");
		if (button) {
			button.textContent = text;
			button.disabled = true;
		}
	}

	for (const form of document.querySelectorAll("form[method='get']")) {
		form.addEventListener("submit", () => {
			markLoading(form, "Tracking");
		});
	}
})();
