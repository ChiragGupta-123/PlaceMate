import * as React from "react";
import { Skeleton } from "@/components/ui/skeleton";

export default function SetupLoading(): React.ReactElement {
  return (
    <main className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6" aria-busy="true">
      <Skeleton className="h-10 w-72" />
      <div className="grid gap-6 lg:grid-cols-12">
        <Skeleton className="h-[460px] w-full rounded-xl lg:col-span-8" />
        <Skeleton className="h-64 w-full rounded-xl lg:col-span-4" />
      </div>
    </main>
  );
}
