"use client";

import * as React from "react";
import { Send } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { MAX_EXECUTION_ATTEMPTS } from "@/lib/constants";

export interface SubmitConfirmDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  executionAttempts: number;
  language: string;
  isSubmitting: boolean;
  onConfirm: () => Promise<void> | void;
}

export function SubmitConfirmDialog({
  open,
  onOpenChange,
  executionAttempts,
  language,
  isSubmitting,
  onConfirm,
}: SubmitConfirmDialogProps): React.ReactElement {
  const nextAttempt = Math.min(executionAttempts + 1, MAX_EXECUTION_ATTEMPTS);

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      labelledBy="submit-confirm-title"
      describedBy="submit-confirm-desc"
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle id="submit-confirm-title">
            Submit Code for Evaluation?
          </DialogTitle>
          <DialogDescription id="submit-confirm-desc">
            You are about to submit your <strong>{language}</strong> solution as{" "}
            <strong>
              attempt {nextAttempt} of {MAX_EXECUTION_ATTEMPTS}
            </strong>
            . Each submission executes the full sandbox suite and advances the
            interview workflow.
          </DialogDescription>
        </DialogHeader>

        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={isSubmitting}
          >
            Cancel
          </Button>
          <Button
            variant="default"
            disabled={isSubmitting}
            onClick={() => {
              onOpenChange(false);
              void onConfirm();
            }}
          >
            <Send className="h-3.5 w-3.5" aria-hidden="true" />
            {isSubmitting
              ? "Submitting..."
              : `Confirm Submit (${nextAttempt}/${MAX_EXECUTION_ATTEMPTS})`}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
