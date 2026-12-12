import type { Metadata } from "next";
import { Archivo } from "next/font/google";
import Dashboard from "@/components/dashboard/Dashboard";

const archivo = Archivo({ variable: "--font-archivo", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "TwinRun dashboard: every step of the harness, on real runs",
  description: "Walk a COBOL→Python verification run step by step, compare translators and corpora, or run the harness with your own model key.",
};

export default function DashboardPage() {
  return <div className={archivo.variable}><Dashboard /></div>;
}
