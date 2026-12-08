import type { Metadata } from "next";
import ReviewClient from "@/components/review/ReviewClient";

export const metadata: Metadata = { title: "TwinRun review" };

export default function ReviewPage() {
  return <ReviewClient />;
}
