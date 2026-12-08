import Link from "next/link";
import s from "./flow.module.css";

export const STEPS = [
  { label: "Upload", href: "/upload" },
  { label: "Analyze", href: "/analyze" },
  { label: "Run", href: "/run" },
  { label: "Review", href: "/review" },
] as const;

export default function Stepper({ current }: { current: 0 | 1 | 2 | 3 }) {
  return (
    <nav aria-label="Pipeline steps" className={s.stepper}>
      <ol>
        {STEPS.map((st, i) => {
          const state = i < current ? "done" : i === current ? "current" : "todo";
          return (
            <li key={st.label} data-state={state} aria-current={state === "current" ? "step" : undefined}>
              <Link href={st.href}><span aria-hidden="true">{state === "done" ? "✓" : i + 1}</span>{st.label}</Link>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
