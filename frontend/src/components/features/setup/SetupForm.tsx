"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2, Clock, Sparkles } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useInterview } from "@/hooks/useInterview";
import { checkHealth } from "@/lib/api";
import { DIFFICULTIES } from "@/lib/constants";
import { cn } from "@/lib/utils";
import type { Difficulty, InterviewMode } from "@/lib/types/interview";

const MODE_DETAILS: readonly {
  value: InterviewMode;
  label: string;
  advisoryLabel: string;
  summary: string;
  highlights: readonly string[];
}[] = [
  {
    value: "quick_fire",
    label: "Quick Fire",
    advisoryLabel: "30 min advisory",
    summary: "Fast warmup covering core concepts and one focused coding challenge.",
    highlights: ["Intro + core Q&A", "1 easy/medium coding prompt", "Scorecard review"],
  },
  {
    value: "standard",
    label: "Standard",
    advisoryLabel: "45 min advisory",
    summary: "Balanced loop simulating a standard software engineering technical screen.",
    highlights: ["2 technical deep-dives", "1 DSA coding task", "Complexity debate follow-up"],
  },
  {
    value: "deep_dive",
    label: "Deep Dive",
    advisoryLabel: "60 min advisory",
    summary: "Extended full-loop session for thorough algorithmic and system analysis.",
    highlights: ["3 technical probes", "Harder coding evaluation", "Multi-turn optimization debate"],
  },
];

const QUICK_COMPANIES = ["ExampleCorp", "CloudScale", "FinCore", "DevTools Inc"] as const;
const QUICK_ROLES = [
  "Backend Software Engineer",
  "Full-Stack Engineer",
  "Systems Engineer",
] as const;

interface FieldErrors {
  candidateName?: string;
  targetCompany?: string;
  targetRole?: string;
}

export function SetupForm(): React.ReactElement {
  const router = useRouter();
  const { state, startInterview, clearError } = useInterview();

  const healthQuery = useQuery({
    queryKey: ["api-health"],
    queryFn: () => checkHealth(),
    retry: 0,
  });

  const [candidateName, setCandidateName] = React.useState("");
  const [targetCompany, setTargetCompany] = React.useState("");
  const [targetRole, setTargetRole] = React.useState("");
  const [interviewMode, setInterviewMode] =
    React.useState<InterviewMode>("standard");
  const [difficulty, setDifficulty] = React.useState<Difficulty>("medium");
  const [fieldErrors, setFieldErrors] = React.useState<FieldErrors>({});

  const validate = (): FieldErrors => {
    const errs: FieldErrors = {};
    if (!candidateName.trim()) {
      errs.candidateName = "Enter your candidate name.";
    }
    if (!targetCompany.trim()) {
      errs.targetCompany = "Enter a target company.";
    }
    if (!targetRole.trim()) {
      errs.targetRole = "Enter a target role.";
    }
    return errs;
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    const errs = validate();
    setFieldErrors(errs);
    if (Object.keys(errs).length > 0 || state.isLoading) {
      return;
    }

    clearError();
    try {
      const created = await startInterview({
        candidate_name: candidateName.trim(),
        target_company: targetCompany.trim(),
        target_role: targetRole.trim(),
        interview_mode: interviewMode,
        difficulty,
      });
      router.push(`/interview/${encodeURIComponent(created.session_id)}`);
    } catch {
      // Store error state displays cleanly in the alert banner.
    }
  };

  const selectedModeInfo =
    MODE_DETAILS.find((m) => m.value === interviewMode) ?? MODE_DETAILS[1];

  const apiBadgeVariant = healthQuery.isSuccess
    ? "success"
    : healthQuery.isError
      ? "warning"
      : "secondary";
  const apiStatusText = healthQuery.isSuccess
    ? "API: online"
    : healthQuery.isError
      ? "API: offline"
      : "API: checking";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="mb-1 inline-flex items-center gap-1.5 rounded-full border border-brand/25 bg-brand-soft px-2.5 py-0.5 text-xs font-medium text-brand">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Interview Setup</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Configure Your Assessment Session
          </h1>
          <p className="text-sm text-muted">
            Choose your track, depth mode, and difficulty before entering the workspace.
          </p>
        </div>

        <Badge variant={apiBadgeVariant}>{apiStatusText}</Badge>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-8">
          <CardHeader>
            <CardTitle>Session Parameters</CardTitle>
            <CardDescription>
              Fields below personalize prompts and scoring criteria on the backend.
            </CardDescription>
          </CardHeader>

          <CardContent>
            <form
              noValidate
              onSubmit={(e) => {
                void handleSubmit(e);
              }}
              className="space-y-6"
            >
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <label
                    htmlFor="setup-candidate-name"
                    className="block text-sm font-medium text-ink"
                  >
                    Candidate Name
                  </label>
                  <input
                    id="setup-candidate-name"
                    maxLength={120}
                    value={candidateName}
                    aria-invalid={Boolean(fieldErrors.candidateName)}
                    aria-describedby={
                      fieldErrors.candidateName ? "err-candidate-name" : undefined
                    }
                    onChange={(e) => {
                      setCandidateName(e.target.value);
                      if (fieldErrors.candidateName) {
                        setFieldErrors((prev) => ({
                          ...prev,
                          candidateName: undefined,
                        }));
                      }
                    }}
                    placeholder="Ada Lovelace"
                    className="w-full rounded-lg border border-border bg-canvas px-3 py-2 text-sm text-ink placeholder:text-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-ring"
                  />
                  {fieldErrors.candidateName ? (
                    <p
                      id="err-candidate-name"
                      className="text-xs font-medium text-status-danger"
                    >
                      {fieldErrors.candidateName}
                    </p>
                  ) : null}
                </div>

                <div className="space-y-1.5">
                  <label
                    htmlFor="setup-target-company"
                    className="block text-sm font-medium text-ink"
                  >
                    Target Company
                  </label>
                  <input
                    id="setup-target-company"
                    maxLength={120}
                    value={targetCompany}
                    aria-invalid={Boolean(fieldErrors.targetCompany)}
                    aria-describedby={
                      fieldErrors.targetCompany ? "err-target-company" : undefined
                    }
                    onChange={(e) => {
                      setTargetCompany(e.target.value);
                      if (fieldErrors.targetCompany) {
                        setFieldErrors((prev) => ({
                          ...prev,
                          targetCompany: undefined,
                        }));
                      }
                    }}
                    placeholder="ExampleCorp"
                    className="w-full rounded-lg border border-border bg-canvas px-3 py-2 text-sm text-ink placeholder:text-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-ring"
                  />
                  <div className="flex flex-wrap gap-1.5 pt-0.5">
                    {QUICK_COMPANIES.map((co) => (
                      <button
                        key={co}
                        type="button"
                        onClick={() => {
                          setTargetCompany(co);
                          setFieldErrors((prev) => ({
                            ...prev,
                            targetCompany: undefined,
                          }));
                        }}
                        className="rounded-md border border-border-subtle bg-subtle px-2 py-0.5 text-[11px] text-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        {co}
                      </button>
                    ))}
                  </div>
                  {fieldErrors.targetCompany ? (
                    <p
                      id="err-target-company"
                      className="text-xs font-medium text-status-danger"
                    >
                      {fieldErrors.targetCompany}
                    </p>
                  ) : null}
                </div>
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="setup-target-role"
                  className="block text-sm font-medium text-ink"
                >
                  Target Role
                </label>
                <input
                  id="setup-target-role"
                  maxLength={120}
                  value={targetRole}
                  aria-invalid={Boolean(fieldErrors.targetRole)}
                  aria-describedby={
                    fieldErrors.targetRole ? "err-target-role" : undefined
                  }
                  onChange={(e) => {
                    setTargetRole(e.target.value);
                    if (fieldErrors.targetRole) {
                      setFieldErrors((prev) => ({
                        ...prev,
                        targetRole: undefined,
                      }));
                    }
                  }}
                  placeholder="Backend Software Engineer"
                  className="w-full rounded-lg border border-border bg-canvas px-3 py-2 text-sm text-ink placeholder:text-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-ring"
                />
                <div className="flex flex-wrap gap-1.5 pt-0.5">
                  {QUICK_ROLES.map((role) => (
                    <button
                      key={role}
                      type="button"
                      onClick={() => {
                        setTargetRole(role);
                        setFieldErrors((prev) => ({
                          ...prev,
                          targetRole: undefined,
                        }));
                      }}
                      className="rounded-md border border-border-subtle bg-subtle px-2 py-0.5 text-[11px] text-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    >
                      {role}
                    </button>
                  ))}
                </div>
                {fieldErrors.targetRole ? (
                  <p
                    id="err-target-role"
                    className="text-xs font-medium text-status-danger"
                  >
                    {fieldErrors.targetRole}
                  </p>
                ) : null}
              </div>

              <fieldset className="space-y-2.5">
                <legend className="text-sm font-medium text-ink">
                  Interview Mode
                </legend>
                <div className="grid gap-3 sm:grid-cols-3">
                  {MODE_DETAILS.map((mode) => {
                    const selected = interviewMode === mode.value;
                    return (
                      <button
                        key={mode.value}
                        type="button"
                        aria-pressed={selected}
                        onClick={() => setInterviewMode(mode.value)}
                        className={cn(
                          "flex flex-col items-start gap-1 rounded-lg border p-3.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                          selected
                            ? "border-brand bg-brand-soft text-ink"
                            : "border-border bg-canvas text-ink hover:bg-subtle",
                        )}
                      >
                        <span className="text-sm font-semibold">{mode.label}</span>
                        <span className="inline-flex items-center gap-1 text-xs font-medium text-brand">
                          <Clock className="h-3 w-3" aria-hidden="true" />
                          {mode.advisoryLabel}
                        </span>
                        <span className="text-xs leading-snug text-muted">
                          {mode.summary}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </fieldset>

              <fieldset className="space-y-2">
                <legend className="text-sm font-medium text-ink">
                  Difficulty
                </legend>
                <div className="grid grid-cols-3 gap-2.5">
                  {DIFFICULTIES.map((item) => {
                    const selected = difficulty === item.value;
                    return (
                      <button
                        key={item.value}
                        type="button"
                        aria-pressed={selected}
                        onClick={() => setDifficulty(item.value)}
                        className={cn(
                          "rounded-lg border px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                          selected
                            ? "border-brand bg-brand-soft text-ink"
                            : "border-border bg-canvas text-ink hover:bg-subtle",
                        )}
                      >
                        {item.label}
                      </button>
                    );
                  })}
                </div>
              </fieldset>

              {state.error ? (
                <Alert variant="danger">
                  <AlertTitle>Unable to start session</AlertTitle>
                  <AlertDescription>{state.error}</AlertDescription>
                </Alert>
              ) : null}

              <Button
                type="submit"
                size="lg"
                disabled={state.isLoading}
                className="w-full"
              >
                {state.isLoading ? (
                  "Starting Interview..."
                ) : (
                  <>
                    Start Mock Interview
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </>
                )}
              </Button>
            </form>
          </CardContent>
        </Card>

        <aside className="space-y-4 lg:col-span-4">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm">
                Selected: {selectedModeInfo.label} ({selectedModeInfo.advisoryLabel})
              </CardTitle>
              <CardDescription>{selectedModeInfo.summary}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              <ul className="space-y-2 text-xs text-ink">
                {selectedModeInfo.highlights.map((item) => (
                  <li key={item} className="flex items-start gap-2">
                    <CheckCircle2
                      className="mt-0.5 h-3.5 w-3.5 shrink-0 text-status-success"
                      aria-hidden="true"
                    />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
              <p className="border-t border-border-subtle pt-2.5 text-[11px] leading-relaxed text-muted">
                The session timer is a client-side advisory countdown saved locally; the
                backend evaluates progress by interview turns rather than hard timeouts.
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Coding Submission Policy</CardTitle>
            </CardHeader>
            <CardContent className="text-xs leading-relaxed text-muted">
              You have up to 4 evaluated code submissions per problem. Each submission
              runs in an isolated backend sandbox without exposing private test inputs.
            </CardContent>
          </Card>
        </aside>
      </div>
    </div>
  );
}
