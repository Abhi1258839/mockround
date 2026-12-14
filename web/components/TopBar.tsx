"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Icon } from "@/components/ui/Icon";
import { supabaseBrowser } from "@/lib/supabase/client";

const LINKS = [
  { href: "/home", label: "Home" },
  { href: "/practice", label: "Practice" },
  { href: "/progress", label: "Progress" },
  { href: "/experiences", label: "Experiences" },
];

function useDisplayName(): string {
  const [name, setName] = useState("");
  useEffect(() => {
    supabaseBrowser()
      .auth.getSession()
      .then(({ data }) => {
        const meta = data.session?.user.user_metadata ?? {};
        setName((meta.full_name as string) || (meta.name as string) || data.session?.user.email || "");
      });
  }, []);
  return name;
}

function Avatar() {
  const router = useRouter();
  const name = useDisplayName();
  const [open, setOpen] = useState(false);
  async function signOut() {
    await supabaseBrowser().auth.signOut();
    router.replace("/login");
  }
  return (
    <div className="relative ml-auto sm:ml-0">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-label={name ? `Account: ${name}` : "Account"}
        className="flex h-11 w-11 items-center justify-center rounded-full"
      >
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-accent text-sm font-semibold text-white">
          {(name[0] ?? "").toUpperCase()}
        </span>
      </button>
      {open && (
        <div className="absolute right-0 z-30 mt-1 w-56 rounded-xl border border-line bg-card p-2 shadow-lg">
          {name && <p className="truncate px-2 py-1 text-sm text-muted">{name}</p>}
          <button
            type="button"
            onClick={signOut}
            className="flex min-h-11 w-full items-center gap-2 rounded-lg px-2 text-left text-sm hover:bg-accent-soft"
          >
            <Icon name="logout" size={16} /> Sign out
          </button>
        </div>
      )}
    </div>
  );
}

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
        <Avatar />
      </div>
    </header>
  );
}
