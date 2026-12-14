"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { MOCK_USER } from "@/lib/mock/dashboard";

const LINKS = [
  { href: "/home", label: "Home" },
  { href: "/practice", label: "Practice" },
  { href: "/progress", label: "Progress" },
  { href: "/experiences", label: "Experiences" },
];

export function TopBar() {
  const pathname = usePathname();
  return (
    <header className="sticky top-0 z-20 border-b border-line bg-card/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 px-4 py-1 sm:flex-nowrap sm:px-6 sm:py-2">
        <Link href="/home" className="font-heading text-lg font-bold tracking-tight">
          MockRound
        </Link>
        <nav aria-label="Main" className="order-last -mx-2 flex w-full justify-between sm:order-none sm:mx-0 sm:ml-8 sm:mr-auto sm:w-auto sm:justify-start sm:gap-1">
          {LINKS.map((l) => {
            const active = pathname.startsWith(l.href);
            return (
              <Link
                key={l.href}
                href={l.href}
                aria-current={active ? "page" : undefined}
                className={`flex min-h-11 items-center rounded-lg px-2.5 text-sm whitespace-nowrap sm:px-3 ${
                  active ? "bg-accent-soft font-semibold text-accent" : "text-muted hover:text-ink"
                }`}
              >
                {l.label}
              </Link>
            );
          })}
        </nav>
        <span
          aria-label={`Signed in as ${MOCK_USER.name}`}
          className="ml-auto flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-accent text-sm font-semibold text-white sm:ml-0"
        >
          {MOCK_USER.initial}
        </span>
      </div>
    </header>
  );
}
