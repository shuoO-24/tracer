import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "tracer — Live Flight Cascade Risk",
  description: "Real-time airport congestion and cascade-risk dashboard",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
