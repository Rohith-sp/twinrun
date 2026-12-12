import type { ReactNode } from "react";
import Mascot from "@/components/Mascot";
import type { Mood } from "@/lib/moods";
import s from "./flow.module.css";

/** Page heading for the tool flow. Cob = COBOL oracle; Pie = translated Python, shown only once Python exists (pie non-null). */
export default function FlowHead({ title, cob, pie = null, size = 88, children }: {
  title: string; cob: Mood; pie?: Mood | null; size?: number; children?: ReactNode;
}) {
  return (
    <div className={s.headRow}>
      <div className={s.head}>
        <h1>{title}</h1>
        {children}
      </div>
      <div className={s.pair}>
        <Mascot character="cob" mood={cob} size={size} decorative />
        {pie && <Mascot character="pie" mood={pie} size={size} decorative />}
      </div>
    </div>
  );
}
