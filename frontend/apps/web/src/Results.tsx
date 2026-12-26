import { useState, useMemo, useEffect, useRef } from "react";
import { Navigate, Link, useLocation } from "react-router-dom";
import { ChevronLeft, ChevronRight, PenLine, Plus } from "lucide-react";
import { type Explanation, type Result, labels } from "@newslens/api-client";
import { useAnalysis } from "./state";

export function percent(value: number) {
  return value < 1 && value >= 0.9995
    ? ">99.9%"
    : new Intl.NumberFormat("en", {
        style: "percent",
        maximumFractionDigits: 1,
      }).format(value);
}
export function boundaries(text: string, e: Explanation | null) {
  if (
    e?.offset_mapping !== "verified" ||
    e.offsets !==
      "zero-based Unicode code points; exclusive end; original submitted text"
  )
    return null;
  const offsets = [0];
  for (const letter of text)
    offsets.push(offsets[offsets.length - 1] + letter.length);
  function valid(s: { start: number; end: number; text: string }) {
    return (
      Number.isInteger(s.start) &&
      Number.isInteger(s.end) &&
      s.start >= 0 &&
      s.start < s.end &&
      s.end < offsets.length &&
      text.slice(offsets[s.start], offsets[s.end]) === s.text
    );
  }
  // Index once so repeated words in a long article don't cause a quadratic scan.
  const terms = new Map<string, Map<number, number>>();
  for (const f of e.features) {
    if (!f.occurrences.length || f.occurrence_count !== f.occurrences.length)
      return null;
    const ends = new Map<number, number>();
    for (const o of f.occurrences) {
      if (!valid(o) || ends.has(o.start)) return null;
      ends.set(o.start, o.end);
    }
    terms.set(f.feature, ends);
  }
  let end = 0;
  for (const h of e.highlights) {
    const term = e.features.find((f) => f.feature === h.feature);
    if (
      !term ||
      !valid(h) ||
      h.start < end ||
      terms.get(h.feature)?.get(h.start) !== h.end ||
      term.supports_class !== h.supports_class ||
      term.contribution !== h.contribution
    )
      return null;
    end = h.end;
  }
  return offsets;
}
export default function Results() {
  const [{ report }, update] = useAnalysis();
  const location = useLocation();
  if (!report || report.id !== location.state?.reportId)
    return <Navigate to="/" replace state={{ missing: true }} />;
  return (
    <Report
      key={report.id}
      {...report}
      reset={() =>
        update({
          text: "",
          input: "article",
          report: undefined,
          example: false,
          error: undefined,
        })
      }
    />
  );
}

function Report({
  text,
  result: r,
  reset,
}: {
  text: string;
  result: Result;
  reset: () => void;
}) {
  const [selected, select] = useState<{
    feature: string;
    index: number;
  } | null>(null);
  const mark = useRef<HTMLElement>(null);
  const origin = useRef<HTMLButtonElement>(null);
  const matches = useRef<HTMLDivElement>(null);
  const e = r.explanation;
  const offsets = useMemo(() => boundaries(text, e), [text, e]);
  useEffect(() => {
    if (!selected) return;
    if (!matches.current?.contains(document.activeElement))
      matches.current?.focus({ preventScroll: true });
    mark.current?.scrollIntoView({ block: "center" });
  }, [selected]);
  const article = r.input_type === "article";
  const scoreLabel = article
    ? "Model confidence"
    : "Uncalibrated model probability";
  const features = e?.features ?? [];
  const max = Math.max(...features.map((f) => Math.abs(f.contribution)));
  const picked = features.find((f) => f.feature === selected?.feature);
  const spans =
    picked && selected
      ? [
          {
            ...picked.occurrences[selected.index],
            supports_class: picked.supports_class,
          },
        ]
      : (e?.highlights ?? []);
  const d = e?.details;
  return (
    <section className="report">
      <div className="row">
        <h1 tabIndex={-1}>Analysis</h1>
        <div className="flex flex-wrap gap-3">
          <Link to="/" state={{ edit: true }}>
            <PenLine />
            Edit text
          </Link>
          <Link
            className="primary"
            to="/"
            state={{ edit: true }}
            onClick={reset}
          >
            <Plus />
            New analysis
          </Link>
        </div>
      </div>
      <div className="workspace">
        <section className="panel summary">
          <p className="eyebrow">
            {article ? "Article" : "Claim"} · {r.evaluation_status}
          </p>
          <h2 className={r.prediction}>{r.display_label}</h2>
          <p>
            The text resembles the language of articles labelled{" "}
            {r.prediction === "real" ? "reliable" : "misleading"} in the
            training dataset.
          </p>
          <div className="row">
            <b>{scoreLabel}</b>
            <strong>{percent(r.score.value)}</strong>
          </div>
          <div
            className="track"
            role="meter"
            aria-label={scoreLabel}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={100 * r.score.value}
            aria-valuetext={percent(r.score.value)}
          >
            <div style={{ width: r.score.value * 100 + "%" }} />
          </div>
          <p className={article ? "" : "warning"}>
            {article
              ? "Calibrated on historical ISOT articles."
              : "Experimental. Claim performance and calibration have not been evaluated."}{" "}
            The percentage describes the predicted class.
          </p>
          <aside>
            <strong>{r.recommendation}</strong>
            <p>
              Text patterns cannot establish factual accuracy. Check the
              original source and independent reporting.
            </p>
          </aside>
        </section>
        <section className="panel submitted">
          <h2>Submitted text</h2>
          {offsets && spans.length > 0 && (
            <p className="legend">
              <mark className="real">Likely reliable</mark>{" "}
              <mark className="fake">Potentially misleading</mark>
            </p>
          )}
          {picked && selected && (
            <div
              className="row controls"
              ref={matches}
              tabIndex={-1}
              role="group"
              aria-labelledby="match-count"
            >
              <span role="status" id="match-count">
                {picked.feature} · {selected.index + 1} of{" "}
                {picked.occurrences.length}
              </span>
              <div className="flex">
                <button
                  aria-label="Previous match"
                  disabled={!selected.index}
                  onClick={() =>
                    select({ ...selected, index: selected.index - 1 })
                  }
                >
                  <ChevronLeft />
                </button>
                <button
                  aria-label="Next match"
                  disabled={selected.index + 1 === picked.occurrences.length}
                  onClick={() =>
                    select({ ...selected, index: selected.index + 1 })
                  }
                >
                  <ChevronRight />
                </button>
                <button
                  onClick={() => {
                    select(null);
                    origin.current?.focus();
                  }}
                >
                  Clear
                </button>
              </div>
            </div>
          )}
          <div className="original" tabIndex={0}>
            {!offsets || !spans.length ? (
              text
            ) : (
              <>
                {spans.map((s, i) => (
                  <span key={s.start}>
                    {text.slice(
                      i ? offsets[spans[i - 1].end] : 0,
                      offsets[s.start],
                    )}
                    <mark
                      className={s.supports_class}
                      ref={picked ? mark : undefined}
                    >
                      {s.text}
                    </mark>
                  </span>
                ))}
                {text.slice(offsets[spans[spans.length - 1].end])}
              </>
            )}
          </div>
        </section>
        <section className="panel explanation">
          <h2>Why this prediction?</h2>
          {!e ? (
            <p>Feature explanation unavailable.</p>
          ) : e.status !== "available" ? (
            <p>
              {e.status === "no_matching_features"
                ? "No learned words or phrases matched this text."
                : "Matched features had no nonzero contribution."}
            </p>
          ) : (
            <>
              <p>
                Each word or phrase contributes once to the raw score, in
                log-odds before calibration.
              </p>
              <p className="flex flex-wrap justify-between gap-2">
                <strong className="real">− Likely reliable</strong>
                <strong className="fake">+ Potentially misleading</strong>
              </p>
              <p>
                {offsets
                  ? "Select a phrase to locate it in the text."
                  : "Exact locations are unavailable."}
              </p>
              {(["supports", "opposes"] as const).map((group) => {
                const items = features.filter(
                  (f) => f.relation_to_prediction === group,
                );
                return (
                  items.length > 0 && (
                    <div key={group}>
                      <h3>
                        {group === "supports" ? "Supports" : "Opposes"} this
                        prediction
                      </h3>
                      {items.map((f) => (
                        <button
                          className="feature"
                          key={f.feature}
                          disabled={!offsets || !f.occurrences.length}
                          aria-pressed={picked === f}
                          onClick={(event) => {
                            origin.current = event.currentTarget;
                            select({ feature: f.feature, index: 0 });
                          }}
                        >
                          <span>{f.feature}</span>
                          <span className="axis">
                            <i
                              className={f.supports_class}
                              style={{
                                width:
                                  (Math.abs(f.contribution) / max) * 50 + "%",
                              }}
                            />
                          </span>
                          <span className={f.supports_class}>
                            {f.contribution > 0 ? "+" : ""}
                            {Number(f.contribution.toPrecision(4))}
                            <span className="sr-only">
                              {" "}
                              towards {labels[f.supports_class]}
                            </span>
                          </span>
                        </button>
                      ))}
                    </div>
                  )
                );
              })}
            </>
          )}
          <details>
            <summary>Model details</summary>
            <p>
              {r.model_version} · {r.score.type} · {r.explanation_version}
            </p>
            <p>
              English body text, word unigrams and bigrams, TF-IDF and logistic
              regression with sigmoid calibration.
            </p>
            {e && d && (
              <>
                <p>
                  {e.method} · {e.units}
                </p>
                <p>
                  Intercept {d.intercept} · Omitted terms{" "}
                  {d.omitted_feature_contribution_sum} · Raw score{" "}
                  {d.raw_decision_score}
                </p>
                <p>
                  Calibration changed the prediction:{" "}
                  {d.calibration_changed_prediction ? "Yes" : "No"}
                </p>
              </>
            )}
          </details>
          <h3>Limitations</h3>
          <ul>
            {[...new Set(r.warnings)].map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </section>
      </div>
    </section>
  );
}
