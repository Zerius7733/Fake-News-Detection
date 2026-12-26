import { z } from "zod";

export const version = "isot-tfidf-lr-sigmoid-v1";
export const labels = {
  real: "Likely reliable",
  fake: "Potentially misleading",
} as const;
const label = z.enum(["real", "fake"]);
const mode = z.enum(["article", "claim"]);
export type Mode = z.infer<typeof mode>;
const required = z.literal("Further verification required");
const method = z.literal("linear_local_contribution");
const explanationVersion = z.literal("linear-local-v1");
const number = z.number();
const count = z.int().nonnegative();
const probability = number.min(0).max(1);
const coverage = {
  article: { status: "evaluated", type: "calibrated_probability" },
  claim: { status: "experimental", type: "uncalibrated_probability" },
} as const;
const inputCoverage = z.strictObject({
  evaluation_status: z.enum(["evaluated", "experimental"]),
  score_type: z.enum(["calibrated_probability", "uncalibrated_probability"]),
  calibration_validated: z.boolean(),
  domain: z.string(),
});
const modelSchema = z.strictObject({
  id: z.literal(version),
  version: z.literal(version),
  aliases: z.array(z.string()).refine((a) => a.includes("default")),
  accepted_input_types: z
    .array(mode)
    .refine((a) => a.includes("article") && a.includes("claim")),
  evaluated_input_types: z.tuple([z.literal("article")]),
  label_mapping: z.strictObject({ real: z.literal(0), fake: z.literal(1) }),
  display_labels: z.strictObject({
    real: z.literal(labels.real),
    fake: z.literal(labels.fake),
  }),
  input_limits: z.strictObject({
    max_text_characters: z.int().positive(),
    max_request_bytes: z.int().positive(),
  }),
  input_coverage: z
    .record(mode, inputCoverage)
    .refine((c) =>
      mode.options.every(
        (m) =>
          c[m].evaluation_status === coverage[m].status &&
          c[m].score_type === coverage[m].type &&
          c[m].calibration_validated === (m === "article"),
      ),
    ),
  explanation_method: method,
  explanation_version: explanationVersion,
  dataset_version: z.literal("isot-article-v1"),
  test_evaluation_version: z.literal("isot-test-v1"),
  recommendation: required,
});
export type Model = z.infer<typeof modelSchema>;
const catalogue = z.strictObject({
  default_model: z.literal(version),
  models: z.tuple([modelSchema]),
});
const span = z.strictObject({ start: count, end: count, text: z.string() });
const term = {
  feature: z.string(),
  contribution: number,
  supports_class: label,
};
const feature = z.strictObject({
  ...term,
  tfidf_value: number.nonnegative(),
  coefficient: number,
  relation_to_prediction: z.enum(["supports", "opposes"]),
  occurrences: z.array(span),
  occurrence_count: count.nullable(),
});
const details = z.strictObject({
  intercept: number,
  active_feature_count: count,
  nonzero_contribution_count: count,
  all_feature_contribution_sum: number,
  displayed_feature_contribution_sum: number,
  omitted_feature_contribution_sum: number,
  raw_decision_score: number,
  reconstructed_raw_score: number,
  reconstruction_absolute_error: number.nonnegative(),
  raw_prediction: label,
  calibration_changed_prediction: z.boolean(),
  sigmoid_a: number,
  sigmoid_b: number,
  calibrated_probability_fake: probability,
  sigmoid_probability_absolute_error: number.nonnegative(),
  text_truncated: z.literal(false),
  learned_model_state_unchanged: z.literal(true),
});
const explanation = z.strictObject({
  method,
  status: z.enum([
    "available",
    "no_matching_features",
    "no_nonzero_contributions",
  ]),
  reference_class: z.literal("fake"),
  units: z.literal("pre_calibration_log_odds"),
  sign_convention: z.string(),
  features: z.array(feature),
  highlights: z.array(
    span.extend({
      ...term,
      contribution_scope: z.literal(
        "document_feature_total_not_per_occurrence",
      ),
    }),
  ),
  offsets: z.string(),
  offset_mapping: z.string(),
  highlight_contribution_scope: z.string(),
  details,
});
export const response = z
  .strictObject({
    prediction: label,
    display_label: z.string(),
    score: z.strictObject({
      value: probability,
      type: inputCoverage.shape.score_type,
      class: label,
    }),
    model_version: z.literal(version),
    input_type: mode,
    evaluation_status: inputCoverage.shape.evaluation_status,
    explanation_version: explanationVersion,
    explanation: explanation.nullable(),
    recommendation: required,
    warnings: z.array(z.string()),
  })
  .refine((r) => {
    const expected = coverage[r.input_type],
      e = r.explanation;
    return (
      labels[r.prediction] === r.display_label &&
      r.score.class === r.prediction &&
      r.score.type === expected.type &&
      r.evaluation_status === expected.status &&
      (!e ||
        ((e.status === "available") === e.features.length > 0 &&
          new Set(e.features.map((f) => f.feature)).size ===
            e.features.length &&
          e.details.calibration_changed_prediction ===
            (e.details.raw_prediction !== r.prediction) &&
          e.features.every(
            (f) =>
              f.contribution !== 0 &&
              f.supports_class === (f.contribution > 0 ? "fake" : "real") &&
              (f.relation_to_prediction === "supports") ===
                (f.supports_class === r.prediction),
          )))
    );
  });
export type Result = z.infer<typeof response>;
export type Explanation = z.infer<typeof explanation>;

export class ApiError extends Error {
  constructor(
    message: string,
    readonly refresh = false,
    readonly field: "text" | "input_type" | false = false,
    readonly wait = 0,
  ) {
    super(message);
  }
}
export function prepare(
  text: string,
  input_type: Mode,
  limits: Model["input_limits"],
) {
  if (
    /^[\p{White_Space}\u001c-\u001f]*$/u.test(text) ||
    /[\uD800-\uDFFF]/u.test(text)
  )
    throw new ApiError(
      "Enter valid text containing at least one non-space character.",
      false,
      "text",
    );
  if (Array.from(text).length > limits.max_text_characters)
    throw new ApiError(
      "Shorten the text to " +
        limits.max_text_characters.toLocaleString("en") +
        " characters.",
      false,
      "text",
    );
  const body = JSON.stringify({
    text,
    input_type,
    model: "default",
    include_explanation: true,
  });
  if (new TextEncoder().encode(body).length > limits.max_request_bytes)
    throw new ApiError(
      "The encoded request exceeds " +
        limits.max_request_bytes +
        " bytes. Shorten your text.",
      false,
      "text",
    );
  return body;
}
const errorSchema = z.strictObject({
  error: z.strictObject({
    code: z.string(),
    message: z.string(),
    field: z.string().nullish(),
  }),
});
export function failure(data: unknown, retry: string | null) {
  const parsed = errorSchema.safeParse(data);
  const err = parsed.data?.error;
  const wait =
    retry && /^\d+$/.test(retry) && Number.isSafeInteger(Number(retry) * 1000)
      ? Number(retry)
      : 3;
  switch (err?.code) {
    case "text_too_long":
      return new ApiError(
        "Text exceeds the server character limit. Shorten your text.",
        false,
        "text",
      );
    case "request_too_large":
      return new ApiError(
        "The encoded request is too large. Shorten your text.",
        false,
        "text",
      );
    case "invalid_input":
      if (err.field === "input_type")
        return new ApiError("Choose Article or Claim.", false, "input_type");
      if (err.field === "text")
        return new ApiError(
          "Check your text for empty or invalid characters.",
          false,
          "text",
        );
      return new ApiError("Check your text and input type.");
    case "unknown_model":
      return new ApiError("Model information has changed.", true);
    case "invalid_json":
    case "unsupported_media_type":
    case "invalid_request":
      return new ApiError(
        "The service could not read this request. Reloading clears your draft. Copy it first.",
      );
    case "not_found":
    case "method_not_allowed":
      return new ApiError(
        "Analysis endpoint unavailable. Check the API address.",
        true,
      );
    case "rate_limited":
      return new ApiError("Too many attempts.", false, false, wait);
    case "service_busy":
      return new ApiError(
        "The service is processing another request.",
        false,
        false,
        wait,
      );
    case "model_unavailable":
      return new ApiError("The model is unavailable.", true);
    case "inference_timeout":
      return new ApiError(
        "Analysis timed out. The previous request may still be running. Try again later.",
      );
    default:
      return new ApiError("Analysis could not be completed. Please try again.");
  }
}
async function request<T>(
  path: string,
  schema: z.ZodType<T>,
  signal: AbortSignal,
  body?: string,
) {
  const base = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";
  if (
    !URL.canParse(base) ||
    !/^https?:$/.test(new URL(base).protocol) ||
    new URL(base).origin !== base.replace(/\/$/, "")
  )
    throw new ApiError("Check the configured API address.", true);
  const timeout = AbortSignal.timeout(body ? 35000 : 10000);
  try {
    const res = await fetch(new URL(path, base), {
      signal: AbortSignal.any([signal, timeout]),
      redirect: "error",
      credentials: "omit",
      ...(body
        ? {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body,
          }
        : {}),
    });
    const data: unknown = await res.json().catch((error) => {
      if (timeout.aborted || signal.aborted) throw error;
      return null;
    });
    if (!res.ok) throw failure(data, res.headers.get("Retry-After"));
    const parsed = schema.safeParse(data);
    if (!parsed.success)
      throw new ApiError(
        "Unexpected service response. Refresh model information.",
        true,
      );
    return parsed.data;
  } catch (error) {
    if (error instanceof ApiError || signal.aborted) throw error;
    if (timeout.aborted && !body)
      throw new ApiError(
        "Loading model information timed out. Please retry.",
        true,
      );
    if (timeout.aborted)
      throw failure(
        { error: { code: "inference_timeout", message: "" } },
        null,
      );
    throw new ApiError(
      "Cannot reach the analysis service. Check your connection and try again.",
    );
  }
}
export async function getModel(signal: AbortSignal) {
  return (await request("/v1/models", catalogue, signal)).models[0];
}
export function analyse(
  text: string,
  input: Mode,
  model: Model,
  signal: AbortSignal,
) {
  return request(
    "/v1/analyze",
    response.refine((r) => r.input_type === input),
    signal,
    prepare(text, input, model.input_limits),
  );
}
