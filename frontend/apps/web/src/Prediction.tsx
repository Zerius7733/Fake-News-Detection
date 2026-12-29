import type { Result } from "@newslens/api-client";

export function percent(value: number) {
  return value < 1 && value >= 0.9995
    ? ">99.9%"
    : new Intl.NumberFormat("en", {
        style: "percent",
        maximumFractionDigits: 1,
      }).format(value);
}

export function PredictionSummary({ result: r }: { result: Result }) {
  const article = r.input_type === "article";
  const scoreLabel = article
    ? "Model confidence"
    : "Uncalibrated model probability";
  const status = r.explanation?.status;
  const empty =
    status === "no_matching_features"
      ? "The model recognised no words or phrases in this input."
      : status === "no_nonzero_contributions"
        ? "The recognised terms had no effect on the score."
        : null;
  return (
    <div className={empty ? "limited" : undefined}>
      <p className="eyebrow">
        {article ? "Article · Model prediction" : "Claim · Experimental"}
      </p>
      {empty ? (
        <>
          <h2>Insufficient textual evidence</h2>
          <p className="evidence">{empty} Try a complete English article.</p>
          <div className="model-output">
            Model output <strong>{r.display_label}</strong>
          </div>
        </>
      ) : (
        <h2 className={r.prediction}>{r.display_label}</h2>
      )}
      <div className="row">
        <b>{scoreLabel}</b>
        <strong>{percent(r.score.value)}</strong>
      </div>
      <div
        className={empty ? "sr-only" : "track"}
        role="meter"
        aria-label={scoreLabel}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={100 * r.score.value}
        aria-valuetext={percent(r.score.value)}
      >
        <div style={{ width: r.score.value * 100 + "%" }} />
      </div>
      <p className="score-context">
        {empty
          ? "This percentage comes from the model’s baseline alone."
          : "The percentage refers to the predicted class."}{" "}
        {article ? (
          "Calibrated on historical ISOT articles."
        ) : (
          <span className="warning">
            Experimental. Claim performance and calibration have not been
            evaluated.
          </span>
        )}
      </p>
      <aside>
        <strong>{r.recommendation}</strong>
        <p>
          Text patterns cannot establish factual accuracy. Check independent
          sources.
        </p>
      </aside>
      <details>
        <summary>How to interpret this score</summary>
        <p>
          {empty
            ? "With no contribution from words or phrases, the result comes from the model’s baseline score and its probability mapping."
            : !r.explanation
              ? "The model returned a classification without a feature explanation."
              : "The model compares language patterns with those in its training articles. The score refers to the displayed label."}
        </p>

        <p>
          Check the original source and independent reporting before relying on
          this text.
        </p>
      </details>
    </div>
  );
}

export function ModelDetails({ result: r }: { result: Result }) {
  const e = r.explanation;
  const d = e?.details;
  return (
    <>
      <dl className="diagnostics">
        <dt>Model</dt>
        <dd>Logistic regression</dd>
        <dt>Vectorisation</dt>
        <dd>TF-IDF</dd>
        <dt>Features</dt>
        <dd>Single words and word pairs</dd>
        <dt>Calibration</dt>
        <dd>
          {r.input_type === "article"
            ? "Sigmoid on ISOT articles"
            : "Unvalidated for claims"}
        </dd>
        {d && (
          <>
            <dt>Intercept</dt>
            <dd>{d.intercept.toFixed(4)}</dd>
            <dt>Contribution units</dt>
            <dd>Pre-calibration log-odds</dd>
            <dt>Calibration changed the prediction</dt>
            <dd>{d.calibration_changed_prediction ? "Yes" : "No"}</dd>
          </>
        )}
      </dl>
      <details className="advanced">
        <summary>Advanced diagnostics</summary>
        <dl className="diagnostics">
          <dt>Model version</dt>
          <dd>{r.model_version}</dd>
          <dt>Score type</dt>
          <dd>{r.score.type}</dd>
          <dt>Explanation version</dt>
          <dd>{r.explanation_version}</dd>
          {e && d && (
            <>
              <dt>Method</dt>
              <dd>{e.method}</dd>
              <dt>Units</dt>
              <dd>{e.units}</dd>
              <dt>Intercept</dt>
              <dd>{d.intercept}</dd>
              <dt>Omitted terms</dt>
              <dd>{d.omitted_feature_contribution_sum}</dd>
              <dt>Raw score</dt>
              <dd>{d.raw_decision_score}</dd>
            </>
          )}
        </dl>
      </details>
    </>
  );
}
