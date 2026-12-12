import Mascot from "@/components/Mascot";
import styles from "@/app/landing.module.css";

/* Illustration supports the mechanism; it never supplies a passing verdict. */
export default function HeroStage({ head, actions }: { head: React.ReactNode; actions: React.ReactNode }) {
  return (
    <div className={styles.stage} data-hero="">
      <div className={styles.cob}>
        <div className={styles.floatL}><Mascot character="cob" mood="thinking" size={152} /></div>
      </div>
      <div className={styles.center}>
        {head}
        <p className={styles.pill} aria-label="Illustrative rounding difference">
          <span className={styles.exampleLabel}>Rounding example</span>
          <code>COBOL ROUNDED: 0.13</code>
          <span className={styles.vs}>vs</span>
          <code>Python round: 0.12</code>
        </p>
        {actions}
      </div>
      <div className={styles.pie}>
        <div className={styles.floatR}><Mascot character="pie" mood="thinking" size={152} /></div>
      </div>
    </div>
  );
}
