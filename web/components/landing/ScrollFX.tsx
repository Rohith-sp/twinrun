"use client";

import { useEffect } from "react";

/*
 * Landing-page scroll effects.
 * - Content is visible by default; the `js` class on <html> opts into motion.
 * - Native CSS scroll-driven animations do the scrubbed work (progress bar, hero
 *   parallax, step line, pane convergence). Without them, this component feeds
 *   CSS variables / data attributes so the same effects still play.
 * - Reduced motion: no `js` class, so nothing is hidden or moved.
 */
export default function ScrollFX() {
  useEffect(() => {
    const root = document.documentElement;
    const navbar = document.querySelector<HTMLElement>("[data-navbar]");

    // Nav state runs regardless of motion preference (it is a state, not motion).
    let lastTop: boolean | null = null;
    const syncNav = () => {
      const top = window.scrollY < 8;
      if (top !== lastTop && navbar) {
        lastTop = top;
        if (top) navbar.dataset.top = ""; else delete navbar.dataset.top;
      }
    };
    syncNav();

    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce || !("IntersectionObserver" in window)) {
      window.addEventListener("scroll", syncNav, { passive: true });
      return () => window.removeEventListener("scroll", syncNav);
    }

    root.classList.add("js");
    const native = typeof CSS !== "undefined" && CSS.supports("animation-timeline: view()");

    // One-shot reveals and the mismatch pulse.
    const io = new IntersectionObserver(
      (es) => es.forEach((e) => {
        if (!e.isIntersecting) return;
        (e.target as HTMLElement).dataset.in = "";
        io.unobserve(e.target);
      }),
      { threshold: 0.15, rootMargin: "0px 0px -40px 0px" },
    );
    document.querySelectorAll("[data-reveal]").forEach((el) => io.observe(el));
    if (!native) document.querySelectorAll("[data-steps], [data-converge]").forEach((el) => io.observe(el));

    const pulse = new IntersectionObserver(
      (es) => es.forEach((e) => {
        if (!e.isIntersecting) return;
        (e.target as HTMLElement).dataset.hit = "";
        pulse.unobserve(e.target);
      }),
      { threshold: 1, rootMargin: "0px 0px -20% 0px" },
    );
    document.querySelectorAll("[data-pulse]").forEach((el) => pulse.observe(el));

    // Fallback for scrubbed effects: write vars on the elements that use them.
    const bar = document.querySelector<HTMLElement>("[data-progress]");
    const hero = document.querySelector<HTMLElement>("[data-hero]");
    let raf = 0;
    const tick = () => {
      raf = 0;
      syncNav();
      if (native) return;
      const y = window.scrollY;
      const max = root.scrollHeight - window.innerHeight;
      bar?.style.setProperty("--sp", String(max > 0 ? Math.min(1, y / max) : 0));
      hero?.style.setProperty("--hp", String(Math.min(1, y / 600)));
    };
    const onScroll = () => { if (!raf) raf = requestAnimationFrame(tick); };
    tick();
    window.addEventListener("scroll", onScroll, { passive: true });

    return () => {
      io.disconnect();
      pulse.disconnect();
      window.removeEventListener("scroll", onScroll);
      if (raf) cancelAnimationFrame(raf);
      root.classList.remove("js");
    };
  }, []);
  return null;
}
