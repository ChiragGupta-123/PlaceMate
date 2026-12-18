import * as React from "react";
import { DashboardView } from "@/components/features/dashboard/DashboardView";

export default function DashboardPage(): React.ReactElement {
  return (
    <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <DashboardView />
    </main>
  );
}
