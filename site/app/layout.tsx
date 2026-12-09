import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SplitSync — Play together, stay in sync",
  description: "SplitSync is a co-op game launcher and service by LemonSPY. Explore supported game ports, account access, and the roadmap for shared saves.",
  icons: {
    icon: "/splitsync-mark.svg",
    shortcut: "/splitsync-mark.svg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
