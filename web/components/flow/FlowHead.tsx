import type { ReactNode } from "react";
import Mascot, { type MascotMood } from "@/components/Mascot";
import s from "./flow.module.css";

/** Page heading for the tool flow. Cob (COBOL) and Pie (Python) always appear together and mirror the real state. */
export default function FlowHead({ title, cob, pie = cob, size = 88, children }: {
  title: string; cob: MascotMood; pie?: MascotMood; size?: number; children?: ReactNode;
}) {
  return (
    <div className={s.headRow}>
      <div className={s.head}>
        <h1>{title}</h1>
        {children}
      </div>
      <div className={s.pair}>
        <Mascot character="cob" mood={cob} size={size} />
        <Mascot character="pie" mood={pie} size={size} />
      </div>
    </div>
  );
}
