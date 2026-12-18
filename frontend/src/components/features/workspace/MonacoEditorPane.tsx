"use client";

import * as React from "react";
import Editor, { type OnMount } from "@monaco-editor/react";
import { LoadingState } from "@/components/ui/loading-state";
import { useUiStore } from "@/store/uiStore";

const MONACO_LANGUAGE_MAP: Record<string, string> = {
  python: "python",
  javascript: "javascript",
  typescript: "typescript",
  java: "java",
  cpp: "cpp",
};

export interface MonacoEditorPaneProps {
  value: string;
  language: string;
  readOnly?: boolean;
  onChange: (nextCode: string) => void;
  onRequestSubmit?: () => void;
}

export function MonacoEditorPane({
  value,
  language,
  readOnly = false,
  onChange,
  onRequestSubmit,
}: MonacoEditorPaneProps): React.ReactElement {
  const resolvedTheme = useUiStore((s) => s.resolvedTheme);
  const submitRef = React.useRef(onRequestSubmit);
  const [fallbackActive, setFallbackActive] = React.useState(false);

  React.useEffect(() => {
    submitRef.current = onRequestSubmit;
  }, [onRequestSubmit]);

  const handleMount: OnMount = (editorInstance, monacoInstance) => {
    editorInstance.addCommand(
      monacoInstance.KeyMod.CtrlCmd | monacoInstance.KeyCode.Enter,
      () => {
        submitRef.current?.();
      },
    );
  };

  const handleWrapperKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      submitRef.current?.();
    }
  };

  if (fallbackActive) {
    return (
      <div onKeyDown={handleWrapperKeyDown} className="h-full">
        <textarea
          aria-label="Code editor"
          spellCheck={false}
          readOnly={readOnly}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="h-full min-h-[280px] w-full resize-none rounded-lg border border-border bg-canvas p-3.5 font-mono text-sm leading-6 text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-ring"
        />
      </div>
    );
  }

  return (
    <div
      onKeyDown={handleWrapperKeyDown}
      className="relative h-full min-h-[280px] overflow-hidden rounded-lg border border-border bg-canvas"
    >
      <div className="flex justify-end border-b border-border-subtle bg-subtle px-2.5 py-1 text-[11px] text-muted">
        <button
          type="button"
          onClick={() => setFallbackActive(true)}
          className="rounded px-1.5 py-0.5 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          Switch to plain editor
        </button>
      </div>
      <Editor
        height="340px"
        language={MONACO_LANGUAGE_MAP[language] ?? "plaintext"}
        theme={resolvedTheme === "dark" ? "vs-dark" : "light"}
        value={value}
        onChange={(next) => onChange(next ?? "")}
        onMount={handleMount}
        loading={
          <LoadingState
            className="h-[340px] border-0"
            title="Loading code editor..."
            description="Preparing syntax highlighting."
          />
        }
        options={{
          readOnly,
          minimap: { enabled: false },
          fontSize: 14,
          lineNumbers: "on",
          tabSize: 4,
          insertSpaces: true,
          scrollBeyondLastLine: false,
          automaticLayout: true,
          wordWrap: "on",
        }}
      />
    </div>
  );
}
