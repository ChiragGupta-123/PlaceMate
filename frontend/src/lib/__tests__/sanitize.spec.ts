import { describe, expect, it } from "vitest";
import { escapeHtml, sanitizePlainText } from "@/lib/sanitize";

describe("sanitize utilities", () => {
  it("strips control and invisible bidi characters while preserving newlines", () => {
    const dirty = "Line1\r\nLine\u200b2\u202e\x00\tOK";
    expect(sanitizePlainText(dirty)).toBe("Line1\nLine2\tOK");
  });

  it("escapes HTML tags and quotes from untrusted model output", () => {
    const raw = '<script>alert("xss")</script> & it\'s bad';
    expect(escapeHtml(raw)).toBe(
      "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt; &amp; it&#39;s bad",
    );
  });
});
