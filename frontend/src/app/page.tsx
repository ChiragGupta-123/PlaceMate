import * as React from "react";
import Link from "next/link";
import {
  ArrowRight,
  Award,
  BarChart3,
  CheckCircle2,
  Code2,
  MessageSquareText,
  ShieldCheck,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { INTERVIEW_MODES } from "@/lib/constants";

const WORKFLOW_PILLARS = [
  {
    icon: MessageSquareText,
    title: "1. Adaptive Technical Q&A",
    description:
      "Discuss background, systems architecture, and core engineering concepts with real-time streamed interviewer prompts.",
  },
  {
    icon: Code2,
    title: "2. Split-Pane Coding & Console",
    description:
      "Write code in a lazy-loaded Monaco workspace with draft autosave, confirmation before each attempt, and aggregate test summaries.",
  },
  {
    icon: Award,
    title: "3. Structured Hire Scorecard",
    description:
      "Receive category scores, strengths, improvement areas, and printable/downloadable feedback with zero penalty if sandboxes fail.",
  },
] as const;

export default function LandingPage(): React.ReactElement {
  return (
    <main className="mx-auto max-w-6xl space-y-16 px-4 py-12 sm:px-6 sm:py-16">
      <section className="grid items-center gap-10 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-7">
          <Badge variant="default" className="gap-1.5 px-3 py-1 text-xs">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            PlaceMate Interview Simulator
          </Badge>

          <h1 className="text-3xl font-bold tracking-tight text-ink sm:text-5xl">
            Practice realistic technical interviews from prompt to scorecard.
          </h1>

          <p className="max-w-xl text-base leading-relaxed text-muted">
            Combine structured engineering Q&amp;A, sandboxed coding challenges,
            complexity follow-ups, and hiring rubric scorecards in one focused workspace.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link href="/setup">
              <Button size="lg">
                Start Mock Interview
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </Link>
            <Link href="/dashboard">
              <Button size="lg" variant="outline">
                <BarChart3 className="h-4 w-4" aria-hidden="true" />
                Open Dashboard
              </Button>
            </Link>
          </div>
        </div>

        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle>What Every Loop Includes</CardTitle>
            <CardDescription>
              Deterministic interview pacing across structured stages.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {[
              "Tailored intro & conceptual engineering questions",
              "Coding problem workspace with up to 4 evaluated attempts",
              "Complexity & edge-case follow-up defense",
              "Exportable hiring verdict and skill breakdown",
            ].map((item) => (
              <div key={item} className="flex items-start gap-2.5">
                <CheckCircle2
                  className="mt-0.5 h-4 w-4 shrink-0 text-status-success"
                  aria-hidden="true"
                />
                <span className="text-ink">{item}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      </section>

      <section aria-labelledby="how-it-works-heading" className="space-y-6">
        <div className="space-y-1">
          <h2
            id="how-it-works-heading"
            className="text-2xl font-bold tracking-tight text-ink"
          >
            Built for Focused Preparation
          </h2>
          <p className="text-sm text-muted">
            Clear layout hierarchy built around problem clarity and live feedback.
          </p>
        </div>

        <div className="grid gap-5 md:grid-cols-3">
          {WORKFLOW_PILLARS.map((item) => {
            const Icon = item.icon;
            return (
              <Card key={item.title}>
                <CardHeader className="pb-2">
                  <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-lg bg-brand-soft text-brand">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <CardTitle className="text-base">{item.title}</CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-sm leading-relaxed text-muted">
                    {item.description}
                  </p>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </section>

      <section aria-labelledby="modes-heading" className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2
              id="modes-heading"
              className="text-2xl font-bold tracking-tight text-ink"
            >
              Choose Your Session Depth
            </h2>
            <p className="text-sm text-muted">
              Advisory client-side pacing timers paired with turn-based assessment.
            </p>
          </div>
          <Link href="/setup">
            <Button variant="ghost" size="sm">
              Configure session
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </Link>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          {INTERVIEW_MODES.map((mode) => (
            <Card key={mode.value}>
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center justify-between text-base">
                  <span>{mode.label}</span>
                  <Badge variant="outline">{mode.durationMinutes} min</Badge>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-xs text-muted">{mode.turnsHint}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      </section>
    </main>
  );
}
