import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "DevFlow",
  description: "Runs of the local DevFlow agent",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen antialiased">
        <header className="border-b">
          <nav className="mx-auto flex h-14 max-w-5xl items-center gap-6 px-4 text-sm">
            <Link href="/" className="text-lg font-bold">
              DevFlow
            </Link>
            <Link href="/" className="text-muted-foreground hover:text-foreground">
              Runs
            </Link>
            <Link href="/runs/new" className="text-muted-foreground hover:text-foreground">
              New run
            </Link>
          </nav>
        </header>
        <main className="mx-auto max-w-5xl px-4 py-8">{children}</main>
      </body>
    </html>
  );
}
