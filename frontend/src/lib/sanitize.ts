const INVISIBLE_OR_CONTROL_RE =
  /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F\u200B-\u200F\u202A-\u202E\u2066-\u2069\uFEFF]/g;

const HTML_ESCAPE_MAP: Record<string, string> = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

/**
 * Normalize untrusted interviewer or problem text cleanly for safe plain-text
 * rendering in React (no dangerouslySetInnerHTML).
 */
export function sanitizePlainText(input: string): string {
  return input
    .replace(/\r\n/g, "\n")
    .replace(/\r/g, "\n")
    .replace(INVISIBLE_OR_CONTROL_RE, "");
}

/**
 * Escape HTML special characters when building plain-text exports or summaries
 * from untrusted model output.
 */
export function escapeHtml(input: string): string {
  return sanitizePlainText(input).replace(
    /[&<>"']/g,
    (ch) => HTML_ESCAPE_MAP[ch] ?? ch,
  );
}
