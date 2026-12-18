import * as React from "react";
import { LoadingState } from "@/components/ui/loading-state";

export default function InterviewLoading(): React.ReactElement {
  return (
    <div className="mx-auto flex min-h-[60vh] max-w-lg items-center justify-center px-4">
      <LoadingState
        className="w-full"
        title="Loading interview session..."
        description="Restoring conversation and workspace state."
      />
    </div>
  );
}
