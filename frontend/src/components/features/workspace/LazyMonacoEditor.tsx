"use client";

import dynamic from "next/dynamic";
import { LoadingState } from "@/components/ui/loading-state";
import type { MonacoEditorPaneProps } from "@/components/features/workspace/MonacoEditorPane";

export const LazyMonacoEditor = dynamic<MonacoEditorPaneProps>(
  () =>
    import("@/components/features/workspace/MonacoEditorPane").then(
      (mod) => mod.MonacoEditorPane,
    ),
  {
    ssr: false,
    loading: () => (
      <LoadingState
        className="min-h-[340px]"
        title="Loading code editor..."
        description="Code workspace chunk loads lazily on demand."
      />
    ),
  },
);
