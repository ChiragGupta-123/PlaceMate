"use client";

import * as React from "react";
import { Loader2, Play } from "lucide-react";
import { Button } from "@/components/ui/button";

export interface RunButtonProps {
  disabled?: boolean;
  isRunning?: boolean;
  onClick: () => void;
}

export function RunButton({
  disabled = false,
  isRunning = false,
  onClick,
}: RunButtonProps): React.ReactElement {
  return (
    <Button
      size="sm"
      disabled={disabled || isRunning}
      onClick={onClick}
      variant="default"
    >
      {isRunning ? (
        <>
          <Loader2 className="h-3.5 w-3.5 animate-spin motion-reduce:animate-none" aria-hidden="true" />
          Submitting...
        </>
      ) : (
        <>
          <Play className="h-3.5 w-3.5" aria-hidden="true" />
          Submit Code
        </>
      )}
    </Button>
  );
}
