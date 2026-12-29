import { test, expect } from "@playwright/test";
import Ajv from "ajv/dist/2020";
import spec from "../../../docs/openapi.json";
const ajv = new Ajv({ strict: false });
function schema(name: string) {
  return ajv.compile({
    components: spec.components,
    $ref: "#/components/schemas/" + name,
  });
}
const requestValid = schema("AnalyzeRequest"),
  resultValid = schema("AnalyzeResponse");
test("editor modes and keyboard inspection of evaluation counts", async ({
  page,
}) => {
  await page.goto("/");
  const editor = page.getByRole("textbox", { name: "Claim or article text" });
  await expect(editor).toHaveAttribute(
    "placeholder",
    "Paste the full text of a news article here…",
  );
  await editor.fill("Example draft");
  await page.getByRole("button", { name: "Claim", exact: true }).click();
  await expect(editor).toHaveValue("Example draft");
  await expect(editor).toHaveAttribute(
    "placeholder",
    "Enter a statement or short claim…",
  );
  await expect(
    page.getByText("Experimental. Short claims have not been evaluated."),
  ).toBeVisible();
  await page.goto("/performance");
  const count = page.getByRole("button", {
    name: "13 labelled real, predicted Potentially misleading",
  });
  await count.press("Enter");
  await expect(count).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("#matrix-help")).toHaveText(
    "13 of 2,119 articles labelled “real” were classified as “Potentially misleading”.",
  );
  await count.press("Space");
  await expect(count).toHaveAttribute("aria-pressed", "false");
  await page.getByRole("button", { name: "Row %" }).click();
  await expect(
    page.locator(".matrix tbody tr").first().locator("td"),
  ).toHaveText(["99.4%", "0.6%", "100.0%"]);
  await page.getByRole("button", { name: "Counts" }).click();
  await page.setViewportSize({ width: 320, height: 640 });
  await page.locator(".matrix button").last().click();
  await expect(page.locator("#matrix-help")).toBeInViewport({ ratio: 1 });
  await page
    .getByRole("combobox", { name: "Metric" })
    .selectOption("Brier score");
  await expect(page.locator(".comparison thead th")).toHaveText([
    "Model",
    "Brier score",
  ]);
  await expect(
    page.locator(".comparison tbody tr").last().locator("td"),
  ).toHaveText("0.006260");
});
test("mobile section shortcuts and filters preserve the article and match navigation", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto("/methodology");
  await page.getByText("Try a sample article").click();
  const field = page.getByRole("textbox");
  await expect(field).toHaveValue(/town library/);
  const article = "📰 " + ((await field.inputValue()) + " ").repeat(16);
  await field.fill(article);
  await page.getByRole("button", { name: "Analyse text" }).click();
  const sections = page.getByRole("group", { name: "Report sections" });
  await expect(sections).toBeInViewport();
  await sections.getByText("Article").click();
  const filter = page.getByRole("combobox", { name: "Highlights" });
  for (const direction of ["real", "fake", "off"]) {
    await filter.selectOption(direction);
    await expect(page.locator(".original")).toHaveJSProperty(
      "textContent",
      article,
    );
    await expect(
      page.locator(
        direction === "off"
          ? ".original mark"
          : ".original mark:not(." + direction + ")",
      ),
    ).toHaveCount(0);
  }
  await expect(page.locator(".legend")).toHaveCount(0);
  const expand = page.getByRole("button", { name: "Read full article" });
  await expand.click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  const pane = dialog.locator(".original");
  await pane.evaluate((el) => {
    el.scrollTop = 300;
  });
  await page.keyboard.press("Escape");
  await expect(expand).toBeFocused();
  await expand.click();
  await expect(pane).toHaveJSProperty("scrollTop", 300);
  await dialog.getByRole("button", { name: "Back", exact: true }).click();
  await sections.getByText("Explanation").click();
  await expect(sections.getByText("Explanation")).toHaveAttribute(
    "aria-current",
    "location",
  );
  const first = page.locator(".feature").first();
  await expect(first).toBeInViewport();
  await first.press("Enter");
  await expect(dialog).toBeVisible();
  await expect(page.locator(".controls")).toBeInViewport();
  await expect(page.locator(".original mark")).toBeInViewport();
  await page.getByRole("button", { name: "Back to explanation" }).click();
  await expect(first).toBeFocused();
  await expect(filter).toHaveValue("off");
  await sections.getByText("Details").click();
  await expect(sections.getByText("Details")).toHaveAttribute(
    "aria-current",
    "location",
  );
  await expect(page.locator("#report-details")).toHaveJSProperty("open", true);
  await page.setViewportSize({ width: 1024, height: 640 });
  await first.click();
  await expect(page.locator(".submitted")).toBeInViewport({ ratio: 1 });
  await expect(page.locator(".original mark")).toBeInViewport();
});
test("real article and claim, edit, navigation and refresh", async ({
  page,
}, info) => {
  await page.goto("/");
  const submit = page.getByRole("button", { name: "Analyse text" });
  await expect(submit).toBeEnabled();
  if (info.project.name === "chromium")
    await page.screenshot({ path: "test-results/home.png" });
  await submit.click();
  await expect(page.getByRole("textbox")).toHaveAttribute(
    "aria-invalid",
    "true",
  );
  await page.getByText("Load sample").click();
  for (const mode of ["article", "claim"]) {
    if (mode === "claim")
      await page.getByRole("button", { name: "Claim", exact: true }).click();
    const text =
      "  📰 The library announced longer opening hours on Saturday. The library shared the news. <script>test</script>  ";
    await page.getByRole("textbox").fill(text);
    const pending = page.waitForResponse(
      (r) => r.url().endsWith("/v1/analyze") && r.request().method() === "POST",
    );
    await submit.click();
    const res = await pending;
    expect(res.status()).toBe(200);
    expect(res.request().postDataJSON()).toMatchObject({
      text,
      input_type: mode,
    });
    const body = await res.json();
    expect(requestValid(res.request().postDataJSON())).toBe(true);
    expect(resultValid(body)).toBe(true);
    await expect(page.locator(".summary")).toContainText(body.display_label);
    await expect(page.locator(".summary")).toContainText(body.recommendation);
    await expect(page.locator(".summary")).toContainText(
      mode === "claim" ? "Uncalibrated model probability" : "Model confidence",
    );
    const formatted =
      body.score.value >= 0.9995 && body.score.value < 1
        ? ">99.9%"
        : new Intl.NumberFormat("en", {
            style: "percent",
            maximumFractionDigits: 1,
          }).format(body.score.value);
    await expect(page.locator(".summary")).toContainText(formatted);
    await expect(page.getByRole("meter")).toHaveAttribute(
      "aria-valuetext",
      formatted,
    );
    await expect(page.locator("h1")).toBeFocused();
    for (const warning of body.warnings)
      await expect(page.locator(".explanation")).toContainText(warning);
    await expect(page.locator(".original")).toHaveJSProperty(
      "textContent",
      text,
    );
    if (body.explanation.highlights.length) {
      await expect(page.locator(".original")).toHaveAccessibleDescription(
        /Highlights show what influenced the model’s score/,
      );
      await expect(page.locator(".legend mark")).toHaveText([
        "Score toward “Likely reliable”",
        "Score toward “Potentially misleading”",
      ]);
    }
    await expect(page.locator(".feature")).toHaveCount(
      body.explanation.features.length,
    );
    for (const f of body.explanation.features) {
      const row = page
        .locator(".feature")
        .filter({ has: page.getByText(f.feature, { exact: true }) });
      await expect(row.locator("i")).toHaveClass(f.supports_class);
      await expect(row.locator("..").locator("h3")).toHaveText(
        f.relation_to_prediction === "supports"
          ? "Supports this prediction"
          : "Opposes this prediction",
      );
    }
    if (info.project.name === "chromium")
      await page.screenshot({
        path: "test-results/" + mode + ".png",
        animations: "disabled",
        fullPage: true,
      });
    const repeated = body.explanation.features.find(
      (f: { occurrence_count: number }) => f.occurrence_count > 1,
    );
    const feature = page
      .locator(".feature")
      .filter({ has: page.getByText(repeated.feature, { exact: true }) });
    await feature.press("Enter");
    await expect(page.locator(".original mark")).toHaveCount(1);
    await expect(page.locator(".controls")).toBeFocused();
    await page.getByRole("button", { name: "Next match" }).click();
    await expect(page.locator("#match-count")).toContainText("2 of");
    const next = page.getByRole("button", { name: "Next match" });
    for (let i = 2; i < repeated.occurrence_count; i++)
      await next.press("Enter");
    await next.focus();
    await next.press("Enter");
    await expect(next).toBeFocused();
    await expect(next).toHaveAttribute("aria-disabled", "true");
    await page.getByRole("button", { name: "Back to explanation" }).click();
    await expect(feature).toBeFocused();
    await expect(page.locator(".original mark")).toHaveCount(
      body.explanation.highlights.length,
    );
    if (mode === "article") {
      await page.getByText("Edit text").click();
      await expect(page.getByRole("textbox")).toHaveValue(text);
      await page.setViewportSize({ width: 375, height: 812 });
    }
  }
  await page.reload();
  await expect(page.getByRole("textbox")).toHaveValue("");
  await expect(page.getByRole("status")).toContainText("Submit text");
});
test("cancel a pending submission, retain edits and handle retry", async ({
  page,
}, info) => {
  await page.goto("/");
  const field = page.getByRole("textbox");
  await expect(
    page.getByRole("button", { name: "Analyse text" }),
  ).toBeEnabled();
  await field.fill("Synthetic example");
  await expect(field).toHaveValue("Synthetic example");
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/v1/analyze", async (route) => {
    await gate;
    await route.fulfill({
      status: 503,
      json: { error: { code: "service_busy", message: "Busy" } },
      headers: { "Retry-After": "1" },
    });
  });
  const submit = page.getByRole("button", { name: "Analyse text" });
  await submit.click();
  await expect(
    page.getByText("Analysing text…", { exact: true }).first(),
  ).toBeAttached();
  if (info.project.name === "chromium")
    await page.screenshot({ path: "test-results/loading.png" });
  await field.fill("Revised synthetic text");
  release();
  await submit.click();
  await expect(page.getByRole("status")).toContainText("another request");
  await expect(field).toHaveValue("Revised synthetic text");
  await expect(submit).toBeEnabled();
  await page.unroute("**/v1/analyze");
  await submit.click();
  await expect(page.locator(".original")).toHaveText("Revised synthetic text");
  const reset = page.getByRole("link", { name: "New analysis" });
  page.once("dialog", (d) => d.dismiss());
  await reset.click();
  await expect(page.locator(".original")).toHaveText("Revised synthetic text");
  page.once("dialog", (d) => d.accept());
  await reset.click();
  await expect(field).toHaveValue("");
});
test("layout, static pages, recovery and offline service", async ({
  page,
}, info) => {
  await page.route("**/v1/models", (route) => route.abort());
  await page.goto("/");
  await expect(page.getByText("Retry model connection")).toBeVisible();
  await page.unroute("**/v1/models");
  await page.getByText("Retry model connection").click();
  await expect(
    page.getByRole("button", { name: "Analyse text", exact: true }),
  ).toBeEnabled();
  for (const width of [320, 375, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 850 });
    for (const path of [
      "/",
      "/performance",
      "/methodology",
      "/extension",
      "/unknown",
    ]) {
      await page.goto(path);
      await expect(page.locator("h1")).toBeVisible();
      if (path === "/performance") {
        await expect(page.locator("table")).toHaveCount(2);
        await expect(
          page.locator(".matrix tbody tr").first().locator("td"),
        ).toHaveText(["2106", "13", "2119"]);
        await expect(page.locator(".stats strong")).toHaveText([
          "99.16%",
          "0.9915",
          "0.006260",
        ]);
        if (width === 320 && info.project.name === "chromium")
          await page.screenshot({
            path: "test-results/performance.png",
            animations: "disabled",
            fullPage: true,
          });
      }
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(width);
      if (width === 375 && path === "/" && info.project.name === "chromium")
        await page.screenshot({
          path: "test-results/mobile.png",
          fullPage: true,
        });
    }
  }
});
test("stale history entries never show a later submission", async ({
  page,
}) => {
  await page.goto("/");
  const submit = page.getByRole("button", { name: "Analyse text" });
  await expect(submit).toBeEnabled();
  await page.getByText("Load sample").click();
  await submit.click();
  await page.getByRole("link", { name: "Edit text" }).click();
  await page.setViewportSize({ width: 375, height: 812 });
  await page.getByRole("textbox").fill("📰");
  await submit.click();
  await expect(
    page.getByText("No learned words or phrases matched this text."),
  ).toBeVisible();
  const summary = page.locator(".summary");
  await expect(
    summary.getByText("Insufficient textual evidence"),
  ).toBeInViewport();
  await expect(summary.getByRole("meter")).toHaveCount(1);
  await expect(summary.locator(".score-context")).toContainText(
    "baseline alone",
  );
  await expect(page.locator(".feature, .legend, .track")).toHaveCount(0);
  const sections = page.getByRole("group", { name: "Report sections" });
  for (const name of ["Article", "Explanation", "Summary"]) {
    const button = sections.getByText(name, { exact: true });
    await button.click();
    await expect(
      page.locator(
        "#report-" + (name === "Article" ? "submitted" : name.toLowerCase()),
      ),
    ).toBeInViewport();
    await expect(button).toHaveAttribute("aria-current", "location");
  }
  await summary.locator("summary").click();
  await expect(summary).not.toContainText("resembles");
  await expect(summary).toContainText("baseline score");
  await expect(summary).toContainText("Further verification required");
  await page.goBack();
  await expect(page.getByRole("textbox")).toHaveValue("📰");
  await page.goBack();
  await expect(page.getByRole("status")).toContainText("Submit text");
  await expect(page.locator(".summary")).toHaveCount(0);
  await page.goForward();
  await page.goForward();
  await expect(page.locator(".original")).toHaveText("📰");
});
test("mobile keyboard navigation, dialog, and malformed result recovery", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 680 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  const menu = page.getByRole("button", { name: "Toggle navigation" });
  await menu.press("Enter");
  await expect(menu).toHaveAttribute("aria-expanded", "true");
  await page.keyboard.press("Tab");
  await page.keyboard.press("Escape");
  await expect(menu).toHaveAttribute("aria-expanded", "false");
  await expect(menu).toBeFocused();
  await page.getByRole("button", { name: "Privacy", exact: true }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.route("**/v1/analyze", (route) =>
    route.fulfill({ json: { score: null } }),
  );
  await page.getByText("Load sample").click();
  await expect(
    page.getByRole("button", { name: "Analyse text" }),
  ).toBeEnabled();
  await page.getByRole("textbox").press("Control+Enter");
  await expect(page.getByRole("status")).toContainText(
    "Unexpected service response",
  );
  await page.getByText("Retry model connection").click();
  await expect(
    page.getByRole("button", { name: "Analyse text" }),
  ).toBeEnabled();
  await expect(page.getByRole("textbox")).toHaveValue(/town library/);
  await expect(page.locator(".summary")).toHaveCount(0);
});
test("partial response preserves the prediction and safe text without highlights", async ({
  page,
}) => {
  await page.route("**/v1/analyze", async (route) => {
    const real = await route.fetch({
      postData: {
        ...route.request().postDataJSON(),
        include_explanation: false,
      },
    });
    await route.fulfill({ response: real });
  });
  await page.goto("/");
  const submit = page.getByRole("button", { name: "Analyse text" });
  await expect(submit).toBeEnabled();
  const text = "<b>Example text</b> " + "word".repeat(300);
  await page.getByRole("textbox").fill(text);
  await submit.click();
  await expect(page.locator(".summary")).toContainText(
    "Further verification required",
  );
  await expect(page.locator(".explanation")).toContainText(
    "Feature explanation unavailable",
  );
  await expect(page.locator(".original")).toHaveJSProperty("textContent", text);
  await expect(page.locator(".original b, .original mark")).toHaveCount(0);
  await page.setViewportSize({ width: 320, height: 640 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(320);
});
