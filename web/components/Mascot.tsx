"use client";

import { useEffect, useId, useRef } from "react";
import type { CSSProperties } from "react";
import styles from "./mascot.module.css";

export type MascotCharacter = "cob" | "pie";
export type MascotMood = "happy" | "thinking" | "alarm" | "sleepy" | "proud";

interface MascotProps {
  character: MascotCharacter;
  mood: MascotMood;
  size?: number;
  /** Hide from assistive tech when the mascot only mirrors adjacent text. */
  decorative?: boolean;
  className?: string;
}

const NAMES: Record<MascotCharacter, string> = {
  cob: "Cob, a punch-card mascot for the original COBOL program",
  pie: "Pie, a terminal-window mascot for the translated Python program",
};
const MOOD_TXT: Record<MascotMood, string> = {
  happy: "looking happy",
  thinking: "thinking",
  alarm: "alarmed",
  sleepy: "sleepy",
  proud: "proud",
};
const DEF = {
  cob: { ex: [77, 143], ey: 118, ew: 22, eh: 36, hx: -4, hy: -10, my: 164, dot: "#1a6bff", z: "#5b6b86", ink: "#0b1b3a" },
  pie: { ex: [76, 144], ey: 123, ew: 24, eh: 38, hx: -4, hy: -10, my: 170, dot: "#ffffff", z: "#ffffff", ink: "#08142e" },
} as const;
const MAX_X = 4;
const MAX_Y = 5;
const HL_X = 1.5;
const HL_Y = 2;

/* ---------- module-level shared engine ---------- */
interface Entry {
  kind: MascotCharacter;
  mood: MascotMood;
  root: HTMLElement;
  svg: SVGSVGElement;
  lean: HTMLElement;
  eyes: SVGGElement[];
  hls: SVGGElement[];
  ox: number;
  oy: number;
  tilt: number;
  hover: boolean;
  nextBlink: number;
  nextGlance: number;
  glanceTo: Entry | null;
  glanceUntil: number;
}

const registry = new Set<Entry>();
let pointer: { x: number; y: number } | null = null;
let raf = 0;
let reduced = false;
let ticker = 0;
let mq: MediaQueryList | null = null;

function requestFrame() {
  if (!raf) raf = window.requestAnimationFrame(frame);
}

function center(m: Entry) {
  const r = m.svg.getBoundingClientRect();
  return { x: r.left + r.width / 2, y: r.top + r.height * 0.45, w: r.width, left: r.left, top: r.top, scale: r.width / 220 };
}

function inView(m: Entry) {
  const r = m.svg.getBoundingClientRect();
  return r.width > 0 && r.bottom > 0 && r.top < window.innerHeight && r.right > 0 && r.left < window.innerWidth;
}

function frame() {
  raf = 0;
  let busy = false;
  const now = Date.now();
  registry.forEach((m) => {
    if (!m.root.isConnected) return;
    const r = center(m);
    if (!r.w) return;
    const d = DEF[m.kind];
    let tx: number | null = null;
    let ty: number | null = null;
    if (!reduced) {
      if (m.glanceTo && now < m.glanceUntil && m.glanceTo.root.isConnected) {
        const g = center(m.glanceTo);
        tx = g.x;
        ty = g.y;
      } else if (pointer) {
        tx = pointer.x;
        ty = pointer.y;
      }
    }
    let gx = 0;
    let gy = 0;
    if (m.mood === "thinking" && !reduced) {
      gx = 0.35;
      gy = -1;
    } else if (tx !== null && ty !== null) {
      const cx = r.left + d.ex[0] * r.scale + ((d.ex[1] - d.ex[0]) * r.scale) / 2;
      const cy = r.top + d.ey * r.scale;
      const dx = tx - cx;
      const dy = ty - cy;
      const dist = Math.sqrt(dx * dx + dy * dy);
      if (dist > 0.5) {
        const mag = Math.min(1, dist / 140);
        gx = (dx / dist) * mag;
        gy = (dy / dist) * mag;
      }
    }
    const wantX = gx * MAX_X;
    const wantY = gy * MAX_Y;
    m.ox += (wantX - m.ox) * 0.2;
    m.oy += (wantY - m.oy) * 0.2;
    if (Math.abs(wantX - m.ox) < 0.02 && Math.abs(wantY - m.oy) < 0.02) {
      m.ox = wantX;
      m.oy = wantY;
    } else busy = true;
    const ex = Math.max(-MAX_X, Math.min(MAX_X, m.ox));
    const ey = Math.max(-MAX_Y, Math.min(MAX_Y, m.oy));
    const ts = `translate(${ex.toFixed(2)} ${ey.toFixed(2)})`;
    const hs = `translate(${((ex / MAX_X) * HL_X).toFixed(2)} ${((ey / MAX_Y) * HL_Y).toFixed(2)})`;
    m.eyes.forEach((e) => e.setAttribute("transform", ts));
    m.hls.forEach((h) => h.setAttribute("transform", hs));

    let wantTilt = 0;
    if (m.hover && pointer && !reduced) wantTilt = Math.max(-1, Math.min(1, (pointer.x - r.x) / (r.w / 2)));
    m.tilt += (wantTilt - m.tilt) * 0.15;
    if (Math.abs(wantTilt - m.tilt) < 0.005) m.tilt = wantTilt;
    else busy = true;
    m.lean.style.transform = m.tilt
      ? `translateX(${(m.tilt * 3).toFixed(2)}px) rotate(${(m.tilt * 4).toFixed(2)}deg)`
      : "";
  });
  if (busy) requestFrame();
}

function tick() {
  if (document.hidden || reduced) return;
  const now = Date.now();
  const all = Array.from(registry);
  for (const m of all) {
    if (!m.root.isConnected) continue;
    if (now >= m.nextBlink) {
      m.nextBlink = now + 2000 + Math.random() * 4000;
      if (m.mood !== "sleepy" && m.mood !== "proud") {
        m.root.dataset.blink = "1";
        window.setTimeout(() => {
          delete m.root.dataset.blink;
        }, 130);
      }
    }
    if (now >= m.nextGlance) {
      m.nextGlance = now + 6000 + Math.random() * 8000;
      if (m.mood === "sleepy" || m.mood === "proud" || !inView(m)) continue;
      const others = all.filter(
        (o) => o !== m && o.kind !== m.kind && o.root.isConnected && o.mood !== "sleepy" && inView(o),
      );
      if (others.length) {
        const o = others[Math.floor(Math.random() * others.length)];
        const until = now + 1100 + Math.random() * 600;
        m.glanceTo = o;
        m.glanceUntil = until;
        o.glanceTo = m;
        o.glanceUntil = until;
        o.nextGlance = Math.max(o.nextGlance, now + 6000);
        requestFrame();
        window.setTimeout(requestFrame, until - now + 30);
      }
    }
  }
}

function onMove(e: PointerEvent) {
  if (e.pointerType === "touch") return; // touch: follow last tap only
  pointer = { x: e.clientX, y: e.clientY };
  requestFrame();
}
function onDown(e: PointerEvent) {
  pointer = { x: e.clientX, y: e.clientY };
  requestFrame();
}
function onMq() {
  if (!mq) return;
  reduced = mq.matches;
  registry.forEach((m) => {
    delete m.root.dataset.blink;
    m.glanceTo = null;
  });
  requestFrame();
}

function subscribe(m: Entry) {
  if (registry.size === 0) {
    window.addEventListener("pointermove", onMove, { passive: true });
    window.addEventListener("pointerdown", onDown, { passive: true });
    window.addEventListener("scroll", requestFrame, { passive: true });
    window.addEventListener("resize", requestFrame, { passive: true });
    mq = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
    reduced = !!(mq && mq.matches);
    mq?.addEventListener("change", onMq);
    ticker = window.setInterval(tick, 200);
  }
  registry.add(m);
  requestFrame();
}

function unsubscribe(m: Entry) {
  registry.delete(m);
  registry.forEach((o) => {
    if (o.glanceTo === m) o.glanceTo = null;
  });
  if (registry.size === 0) {
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerdown", onDown);
    window.removeEventListener("scroll", requestFrame);
    window.removeEventListener("resize", requestFrame);
    mq?.removeEventListener("change", onMq);
    mq = null;
    window.clearInterval(ticker);
    ticker = 0;
    if (raf) window.cancelAnimationFrame(raf);
    raf = 0;
  }
}

/* ---------- SVG pieces ---------- */
function Eye({ kind, i }: { kind: MascotCharacter; i: 0 | 1 }) {
  const d = DEF[kind];
  const cx = d.ex[i];
  const cy = d.ey;
  return (
    <g data-eye className={`${styles.moHappy} ${styles.moThinking} ${styles.moAlarm}`}>
      <g className={styles.eyei}>
        <rect x={cx - d.ew / 2} y={cy - d.eh / 2} width={d.ew} height={d.eh} rx={8} fill={d.ink} />
        <g data-hl>
          <circle cx={cx + d.hx} cy={cy + d.hy} r={5} fill="#fff" />
        </g>
      </g>
    </g>
  );
}

function Face({ kind }: { kind: MascotCharacter }) {
  const d = DEF[kind];
  const ink = d.ink;
  const my = d.my;
  return (
    <>
      <Eye kind={kind} i={0} />
      <Eye kind={kind} i={1} />
      <g className={styles.moSleepy} fill="none" stroke={ink} strokeWidth={6} strokeLinecap="round">
        {d.ex.map((cx) => (
          <path key={cx} d={`M${cx - 10} ${d.ey}h20`} />
        ))}
      </g>
      <g className={styles.moProud} fill="none" stroke={ink} strokeWidth={6} strokeLinecap="round" strokeLinejoin="round">
        {d.ex.map((cx) => (
          <path key={cx} d={`M${cx - 10} ${d.ey + 4}q10 -16 20 0`} />
        ))}
      </g>
      <g fill="none" stroke={ink} strokeWidth={7} strokeLinecap="round" strokeLinejoin="round">
        <path className={styles.moHappy} d={`M90 ${my}q20 18 40 0`} />
        <path className={styles.moThinking} d={`M98 ${my + 4}q12 5 24 -1`} />
        <path className={styles.moAlarm} d={`M94 ${my + 6}h32`} />
        <path className={styles.moSleepy} d={`M100 ${my + 2}q10 8 20 0`} />
      </g>
      <path
        className={styles.moProud}
        d={`M86 ${my - 2}q24 30 48 0Z`}
        fill={ink}
        stroke={ink}
        strokeWidth={5}
        strokeLinejoin="round"
      />
      <g className={styles.moThinking} fill={d.dot}>
        <circle className={styles.dot} cx={160} cy={80} r={3.5} />
        <circle className={styles.dot} cx={172} cy={70} r={4.5} />
        <circle className={styles.dot} cx={186} cy={58} r={5.5} />
      </g>
      <g className={styles.moSleepy}>
        <text className={styles.z} x={166} y={92} fontFamily="Inter,system-ui,sans-serif" fontSize={30} fontWeight={700} fill={d.z}>
          z
        </text>
      </g>
      <g className={styles.moProud}>
        <path
          className={styles.spark}
          d="M180 70l4 11 11 4-11 4-4 11-4-11-11-4 11-4Z"
          fill="#ffc83d"
          stroke="#e0a21a"
          strokeWidth={2}
          strokeLinejoin="round"
        />
      </g>
    </>
  );
}

function Body({ kind, gid }: { kind: MascotCharacter; gid: string }) {
  if (kind === "cob") {
    return (
      <>
        <defs>
          <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#ffffff" />
            <stop offset="1" stopColor="#dbe6fb" />
          </linearGradient>
        </defs>
        <path d="M62 24h128a18 18 0 0 1 18 18v176a18 18 0 0 1-18 18H46a18 18 0 0 1-18-18V58Z" fill={`url(#${gid})`} stroke="#9db6e8" strokeWidth={4} strokeLinejoin="round" />
        <path d="M28 58h22a12 12 0 0 0 12-12V24Z" fill="#c4d4f3" stroke="#9db6e8" strokeWidth={4} strokeLinejoin="round" />
        <g fill="#1a6bff" opacity={0.35}>
          {[50, 68, 86, 104, 122, 140, 158].map((x) => (
            <rect key={x} x={x} y={206} width={9} height={14} rx={2} />
          ))}
        </g>
        <g fill="#ff9db0" opacity={0.7}>
          <ellipse cx={56} cy={156} rx={11} ry={7} />
          <ellipse cx={164} cy={156} rx={11} ry={7} />
        </g>
        <g fill="#9db6e8">
          <rect x={64} y={256} width={30} height={14} rx={7} />
          <rect x={126} y={256} width={30} height={14} rx={7} />
        </g>
      </>
    );
  }
  return (
    <>
      <defs>
        <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#4b8fff" />
          <stop offset="1" stopColor="#0a4fd6" />
        </linearGradient>
      </defs>
      <rect x={22} y={24} width={176} height={226} rx={26} fill={`url(#${gid})`} />
      <path d="M22 50a26 26 0 0 1 26-26h124a26 26 0 0 1 26 26v18H22Z" fill="#0a3fb8" opacity={0.55} />
      <g fill="#fff">
        <circle cx={48} cy={46} r={6} opacity={0.9} />
        <circle cx={68} cy={46} r={6} opacity={0.7} />
        <circle cx={88} cy={46} r={6} opacity={0.5} />
      </g>
      <path d="M44 214l14 8-14 8" fill="none" stroke="#a9d0ff" strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" />
      <rect x={68} y={226} width={34} height={6} rx={3} fill="#a9d0ff" />
      <g fill="#0a3fb8">
        <rect x={64} y={248} width={30} height={14} rx={7} />
        <rect x={126} y={248} width={30} height={14} rx={7} />
      </g>
    </>
  );
}

/* ---------- component ---------- */
export default function Mascot({ character, mood, size = 160, className, decorative }: MascotProps) {
  const gid = `tm${useId().replace(/[^a-zA-Z0-9]/g, "")}`;
  const rootRef = useRef<HTMLSpanElement>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const leanRef = useRef<HTMLSpanElement>(null);
  const bobRef = useRef<HTMLSpanElement>(null);
  const entryRef = useRef<Entry | null>(null);

  useEffect(() => {
    const root = rootRef.current;
    const svg = svgRef.current;
    const lean = leanRef.current;
    if (!root || !svg || !lean) return;
    const now = Date.now();
    const m: Entry = {
      kind: character,
      mood: "happy",
      root,
      svg,
      lean,
      eyes: Array.from(svg.querySelectorAll<SVGGElement>("[data-eye]")),
      hls: Array.from(svg.querySelectorAll<SVGGElement>("[data-hl]")),
      ox: 0,
      oy: 0,
      tilt: 0,
      hover: false,
      nextBlink: now + 2000 + Math.random() * 4000,
      nextGlance: now + 4000 + Math.random() * 6000,
      glanceTo: null,
      glanceUntil: 0,
    };
    if (bobRef.current) bobRef.current.style.animationDelay = `-${(Math.random() * 3.6).toFixed(2)}s`;
    entryRef.current = m;
    subscribe(m);
    return () => {
      unsubscribe(m);
      entryRef.current = null;
    };
  }, [character]);

  useEffect(() => {
    const m = entryRef.current;
    if (m) {
      m.mood = mood;
      requestFrame();
    }
  }, [mood, character]);

  const hop = () => {
    const root = rootRef.current;
    if (!root || reduced) return;
    delete root.dataset.hop;
    void root.getBoundingClientRect(); // restart animation
    root.dataset.hop = "1";
  };

  const label = `${NAMES[character]}, ${MOOD_TXT[mood]}`;
  const style: CSSProperties = { width: size };

  return (
    <span
      ref={rootRef}
      className={className ? `${styles.root} ${className}` : styles.root}
      style={style}
      role={decorative ? undefined : "img"}
      aria-label={decorative ? undefined : label}
      aria-hidden={decorative ? true : undefined}
      data-m={mood}
      onPointerEnter={(e) => {
        const m = entryRef.current;
        if (m && e.pointerType !== "touch") {
          m.hover = true;
          requestFrame();
        }
      }}
      onPointerLeave={() => {
        const m = entryRef.current;
        if (m) {
          m.hover = false;
          requestFrame();
        }
      }}
      onClick={hop}
      onAnimationEnd={(e) => {
        if (e.target === e.currentTarget.firstElementChild) delete e.currentTarget.dataset.hop;
      }}
    >
      <span className={styles.hopl}>
        <span ref={leanRef} className={styles.lean}>
          <span ref={bobRef} className={styles.bob}>
            <svg ref={svgRef} className={styles.svg} viewBox="0 0 220 280" aria-hidden="true" focusable="false">
              <Body kind={character} gid={gid} />
              <Face kind={character} />
            </svg>
          </span>
        </span>
      </span>
    </span>
  );
}
