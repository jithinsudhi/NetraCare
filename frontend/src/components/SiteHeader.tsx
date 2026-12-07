"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { useSession } from "./SessionProvider";
import { Logo } from "./Logo";

const links = [
  { href: "/", label: "Home" },
  { href: "/about", label: "About us" },
  { href: "/contact", label: "Contact us" },
] as const;

export function SiteHeader() {
  const pathname = usePathname();
  const router = useRouter();
  const { session, logout } = useSession();
  const [open, setOpen] = useState(false);

  const navClass = (href: string) =>
    `rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
      pathname === href ? "bg-accent-soft text-accent" : "text-muted hover:text-ink"
    }`;

  function doLogout() {
    logout();
    setOpen(false);
    router.push("/");
  }

  const account = session ? (
    <>
      <Link href="/portal" className="btn btn-primary" onClick={() => setOpen(false)}>My portal</Link>
      <button className="btn" onClick={doLogout}>Log out</button>
    </>
  ) : (
    <Link href="/login" className="btn btn-primary" onClick={() => setOpen(false)}>Book / Log in</Link>
  );

  return (
    <header className="sticky top-0 z-20 border-b border-line bg-surface/90 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center gap-4 px-4 py-3">
        <Link href="/" className="flex items-center gap-2 font-semibold" onClick={() => setOpen(false)}>
          <Logo /> NetraCare
        </Link>
        <nav className="ml-6 hidden gap-1 md:flex" aria-label="Main">
          {links.map((l) => <Link key={l.href} href={l.href} className={navClass(l.href)}>{l.label}</Link>)}
        </nav>
        <div className="ml-auto hidden items-center gap-2 md:flex">
          {session && (
            <span className="text-sm text-muted">
              {session.role[0].toUpperCase() + session.role.slice(1)} · {session.name}
            </span>
          )}
          {account}
        </div>
        <button
          className="btn ml-auto px-3 md:hidden"
          aria-expanded={open}
          aria-controls="mobile-nav"
          onClick={() => setOpen((o) => !o)}
        >
          {open ? "Close" : "Menu"}
        </button>
      </div>
      {open && (
        <div id="mobile-nav" className="grid gap-1 border-t border-line px-4 py-3 md:hidden">
          {links.map((l) => (
            <Link key={l.href} href={l.href} className={navClass(l.href)} onClick={() => setOpen(false)}>{l.label}</Link>
          ))}
          {session && <p className="px-3 pt-2 text-sm text-muted">Signed in as {session.name} ({session.role})</p>}
          <div className="flex gap-2 pt-2">{account}</div>
        </div>
      )}
    </header>
  );
}
