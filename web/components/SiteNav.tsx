"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import s from "./sitenav.module.css";

const GITHUB = "https://github.com/Rohith-sp/twinrun";
const TOOL = ["/upload", "/analyze", "/run", "/review"];
const LINKS = [
  { href: "/", label: "Home" },
  { href: "/use", label: "How to use" },
  { href: "/how", label: "How it works" },
  { href: "/upload", label: "Tool" },
  { href: "/dashboard", label: "Dashboard" },
] as const;

export default function SiteNav() {
  const path = usePathname();
  // The dashboard brings its own shell.
  if (path.startsWith("/dashboard")) return null;
  return (
    <header className={s.bar}>
      <nav className={s.inner} aria-label="Primary">
        <Link className={s.logo} href="/" aria-label="TwinRun home">
          <svg viewBox="0 0 40 40" aria-hidden="true">
            <rect x="3" y="6" width="14" height="28" rx="7" fill="#1a6bff" />
            <rect x="23" y="6" width="14" height="28" rx="7" fill="#0a4fd6" opacity=".55" />
          </svg>
          TwinRun
        </Link>
        <ul className={s.links}>
          {LINKS.map((l) => (
            <li key={l.label}>
              <Link href={l.href} className={s.link} aria-current={(l.href === "/" ? path === "/" : (l.href === "/upload" ? TOOL.some((r) => path.startsWith(r)) : path.startsWith(l.href))) ? "page" : undefined}>{l.label}</Link>
            </li>
          ))}
        </ul>
        <a className={`btn sm ghost ${s.gh}`} href={GITHUB}>GitHub</a>
      </nav>
    </header>
  );
}
