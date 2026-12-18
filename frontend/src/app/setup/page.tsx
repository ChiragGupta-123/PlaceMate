import * as React from "react";
import { SetupForm } from "@/components/features/setup/SetupForm";

export default function SetupPage(): React.ReactElement {
  return (
    <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <SetupForm />
    </main>
  );
}
