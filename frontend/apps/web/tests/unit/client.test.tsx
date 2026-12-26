import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import Home from "../../src/Home";
import { Provider } from "../../src/state";
import { prepare, failure, response } from "@newslens/api-client";
import { percent, boundaries } from "../../src/Results";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
describe("validation", () => {
  const limits = { max_text_characters: 3, max_request_bytes: 1000 };
  it.each([" ", "\u0085", "\u001c", "\uD800", "abcd"])(
    "rejects invalid text %j",
    (text) => expect(() => prepare(text, "article", limits)).toThrow(),
  );
  it("counts code points and checks exact encoded JSON size", () => {
    const text = " 📰\n";
    const body = prepare(text, "claim", limits);
    const size = new TextEncoder().encode(body).length;
    expect(JSON.parse(body).text).toBe(text);
    expect(prepare(text, "claim", { ...limits, max_request_bytes: size })).toBe(
      body,
    );
    expect(() =>
      prepare(text, "claim", { ...limits, max_request_bytes: size - 1 }),
    ).toThrow();
  });
  it("rejects incomplete results and avoids false certainty", () => {
    expect(
      response.safeParse({ prediction: "fake", score: null }).success,
    ).toBe(false);
    expect(percent(0.99999)).toBe(">99.9%");
    expect(percent(0)).toBe("0%");
  });
  it("checks Unicode boundaries and rejects overlapping spans", () => {
    const span = {
      start: 1,
      end: 2,
      text: "a",
      feature: "a",
      supports_class: "fake",
    };
    const e = {
      offset_mapping: "verified",
      offsets:
        "zero-based Unicode code points; exclusive end; original submitted text",
      features: [{ ...span, occurrence_count: 1, occurrences: [span] }],
      highlights: [span],
    };
    const check = () =>
      boundaries("📰a", e as unknown as Parameters<typeof boundaries>[1]);
    expect(check()).toEqual([0, 2, 3]);
    e.offset_mapping = "unavailable";
    expect(check()).toBeNull();
    e.offset_mapping = "verified";
    span.start = 1.5;
    expect(check()).toBeNull();
    span.start = 1;
    e.highlights.push(span);
    expect(check()).toBeNull();
    e.highlights = [];
    span.text = "b";
    expect(check()).toBeNull();
  });
  it("associates validation with the specified field only", () => {
    for (const field of ["input_type", "text", null]) {
      expect(
        failure({ error: { code: "invalid_input", message: "", field } }, null)
          .field,
      ).toBe(field ?? false);
    }
  });
  it("ignores unsafe retry delays", () => {
    expect(
      failure({ error: { code: "rate_limited", message: "" } }, "9".repeat(500))
        .wait,
    ).toBe(3);
  });
  it.each([
    "invalid_request",
    "invalid_json",
    "unsupported_media_type",
    "not_found",
    "method_not_allowed",
    "request_too_large",
    "text_too_long",
    "invalid_input",
    "unknown_model",
    "service_busy",
    "model_unavailable",
    "rate_limited",
    "inference_timeout",
    "internal_error",
  ])("sanitises %s", (code) => {
    const error = failure({ error: { code, message: "private" } }, "12");
    expect(error.message).not.toContain("private");
    expect(error.wait).toBe(
      ["service_busy", "rate_limited"].includes(code) ? 12 : 0,
    );
  });
});
it("retains editable examples during a network outage and retries explicitly", async () => {
  const request = vi.fn().mockRejectedValue(new Error());
  vi.stubGlobal("fetch", request);
  render(
    <MemoryRouter>
      <Provider>
        <Home />
      </Provider>
    </MemoryRouter>,
  );
  fireEvent.click(await screen.findByText("Retry model connection"));
  await screen.findByText("Retry model connection");
  fireEvent.click(screen.getByText("Try an example"));
  const field = screen.getByRole("textbox") as HTMLTextAreaElement;
  const value = field.value;
  fireEvent.click(screen.getByText("Claim"));
  expect(field.value).toBe(value);
  expect(value).toContain("library");
  expect(request).toHaveBeenCalledTimes(2);
});
