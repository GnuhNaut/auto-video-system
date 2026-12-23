import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "auto-video-system — Research Dashboard",
  description: "Local-first YouTube Outlier Research, Deep Dive & Topic Backlog",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="vi">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
