import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {
	title: "Scytale — The Courier’s Rooms",
	description:
		"Search two courier rooms for hidden rods and strips, then decipher the messages at the workbench.",
	icons: { icon: "/favicon.svg" },
};
export default function RootLayout({
	children,
}: Readonly<{ children: React.ReactNode }>) {
	return (
		<html lang="en">
			<body>{children}</body>
		</html>
	);
}
