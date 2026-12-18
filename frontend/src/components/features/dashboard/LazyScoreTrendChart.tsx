"use client";

import dynamic from "next/dynamic";
import { Skeleton } from "@/components/ui/skeleton";
import type { StoredSessionSummary } from "@/lib/types/storage";

export const LazyScoreTrendChart = dynamic<{
  sessions: StoredSessionSummary[];
}>(
  () =>
    import("@/components/features/dashboard/ScoreTrendChart").then(
      (mod) => mod.ScoreTrendChart,
    ),
  {
    loading: () => <Skeleton className="h-56 w-full rounded-xl" />,
  },
);
