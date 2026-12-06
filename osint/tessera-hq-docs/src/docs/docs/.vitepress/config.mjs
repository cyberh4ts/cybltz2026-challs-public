import { defineConfig } from "vitepress";

export default defineConfig({
	title: "Tessera",
	description: "Zero-trust identity for the agentic era",
	cleanUrls: true,
	appearance: "force-dark",
	themeConfig: {
		logo: { text: "◆" },
		nav: [{ text: "Docs", link: "/quickstart" }],
		sidebar: [
			{
				text: "Get started",
				items: [
					{ text: "Quickstart", link: "/quickstart" },
					{ text: "Concepts", link: "/concepts" },
				],
			},
			{
				text: "Reference",
				items: [
					{ text: "CLI", link: "/cli" },
					{ text: "FAQ", link: "/faq" },
					{ text: "Changelog", link: "/changelog" },
				],
			},
		],
		editLink: {
			pattern: "https://git.cafe/tessera-hq/docs/blob/main/docs/:path",
			text: "Edit this page on GitCafe",
		},
		footer: { copyright: "© 2026 Tessera Labs" },
	},
});
