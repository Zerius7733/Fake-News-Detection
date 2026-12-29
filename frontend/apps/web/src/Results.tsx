import { useState, useMemo, useEffect, useLayoutEffect, useRef } from "react";
import { Navigate, Link, useLocation } from "react-router-dom";
import {
  ChevronLeft,
  ChevronRight,
  PenLine,
  Plus,
  ArrowLeft,
  Maximize2,
  Info,
} from "lucide-react";
import { type Explanation, type Result, labels } from "@newslens/api-client";
import { useAnalysis } from "./state";

import { ReportLinks } from "./ReportLinks";
import { PredictionSummary, ModelDetails } from "./Prediction";
export { percent } from "./Prediction";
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
  const [showUnits, setShowUnits] = useState({
    supports: false,
    opposes: false,
  });
  const [filter, setFilter] = useState("all");
  const [expanded, expand] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const lastPosition = useRef(0);
  const restoreFocus = useRef(false);
  const [clipped, setClipped] = useState(false);
  const reader = useRef<HTMLDivElement>(null);
  const mark = useRef<HTMLElement>(null);
  const origin = useRef<HTMLButtonElement>(null);
  const matches = useRef<HTMLDivElement>(null);
  const e = r.explanation;
  const offsets = useMemo(() => boundaries(text, e), [text, e]);
  useLayoutEffect(() => {
    const pane = reader.current;
    if (!pane || expanded) return;
    const measure = () => setClipped(pane.scrollHeight > pane.clientHeight + 1);
    const observer = new ResizeObserver(measure);
    observer.observe(pane);
    measure();
    return () => observer.disconnect();
  }, [expanded, filter, selected]);
  function closeReader() {
    if (expanded && !selected)
      lastPosition.current = reader.current?.scrollTop ?? 0;
    restoreFocus.current = true;
    dialog.current?.close();
    expand(false);
    select(null);
  }
  useLayoutEffect(() => {
    const pane = reader.current;
    if (expanded && pane) {
      if (!dialog.current?.open) dialog.current?.showModal();
      if (!selected)
        pane.scrollTo({ top: lastPosition.current, behavior: "instant" });
    } else if (restoreFocus.current) {
      restoreFocus.current = false;
      const trigger = origin.current ?? opener.current;
      trigger?.focus({ preventScroll: true });
      if (origin.current) trigger?.scrollIntoView({ block: "center" });
      origin.current = null;
    }
  }, [expanded, selected]);
  useEffect(() => {
    if (!selected) return;
    if (!matches.current?.contains(document.activeElement))
      matches.current?.focus({ preventScroll: true });
    const pane = reader.current;
    if (!pane || !mark.current) return;
    // Move the text inside its own pane without scrolling the match controls away.
    const hit = mark.current.getBoundingClientRect();
    const box = pane.getBoundingClientRect();
    pane.scrollTop += hit.top - box.top - (box.height - hit.height) / 2;
    const controls = matches.current?.getBoundingClientRect();
    if (
      !expanded &&
      controls &&
      (controls.top < 60 || box.bottom > window.innerHeight)
    )
      matches.current?.scrollIntoView({ block: "start" });
  }, [selected, expanded]);
  function preview(feature?: string) {
    if (selected) return;
    for (const node of reader.current?.querySelectorAll("mark") ?? []) {
      node.classList.toggle(
        "preview",
        !!feature && node.dataset.feature === feature,
      );
    }
  }
  const article = r.input_type === "article";
  const features = e?.features ?? [];
  const max = Math.max(...features.map((f) => Math.abs(f.contribution)));
  const picked = features.find((f) => f.feature === selected?.feature);
  const highlighted = e?.highlights ?? [];
  const spans =
    picked && selected
      ? [
          {
            ...picked.occurrences[selected.index],
            feature: picked.feature,
            supports_class: picked.supports_class,
          },
        ]
      : highlighted.filter(
          (h) => filter === "all" || h.supports_class === filter,
        );
  const canFilter = !!offsets && highlighted.length > 0;

  const readerContent = (
    <>
      {" "}
      <div className="row">
        {expanded && !selected && (
          <button className="reader-back" onClick={closeReader}>
            <ArrowLeft />
            Back
          </button>
        )}
        <h2
          id="submitted-title"
          className={expanded && selected ? "sr-only" : ""}
        >
          {article ? "Submitted article" : "Submitted claim"}
        </h2>
        {canFilter && !selected && (
          <>
            <div
              className="highlight-tabs"
              role="group"
              aria-label="Highlights"
            >
              {Object.entries({
                all: "All",
                real: "Reliable",
                fake: "Misleading",
                off: "Off",
              }).map(([value, label]) => (
                <button
                  key={value}
                  aria-pressed={filter === value}
                  onClick={() => setFilter(value)}
                >
                  {label}
                </button>
              ))}
            </div>
            <label className="filter">
              Highlights
              <select
                value={filter}
                onChange={(event) => setFilter(event.target.value)}
              >
                <option value="all">All</option>
                <option value="real">Toward reliable</option>
                <option value="fake">Toward misleading</option>
                <option value="off">Off</option>
              </select>
            </label>
          </>
        )}
      </div>
      {canFilter && !selected && filter !== "off" && (
        <div className="legend">
          <p id="highlight-guide">
            Highlights show what influenced the model’s score. Verify claims
            with independent sources.
          </p>
          <div className="flex flex-wrap gap-2">
            {filter !== "fake" && (
              <mark className="real">Score toward “Likely reliable”</mark>
            )}
            {filter !== "real" && (
              <mark className="fake">
                Score toward “Potentially misleading”
              </mark>
            )}
          </div>
        </div>
      )}
      {canFilter && !selected && !spans.length && filter !== "off" && (
        <p className="filter-note" role="status">
          No highlights in this direction.
        </p>
      )}
      {picked && selected && (
        <div className="selection">
          <button className="reader-back" onClick={closeReader}>
            <ArrowLeft />
            Back to explanation
          </button>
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
                aria-disabled={!selected.index}
                onClick={() =>
                  selected.index > 0 &&
                  select({ ...selected, index: selected.index - 1 })
                }
              >
                <ChevronLeft />
              </button>
              <button
                aria-label="Next match"
                aria-disabled={selected.index + 1 === picked.occurrences.length}
                onClick={() =>
                  selected.index + 1 < picked.occurrences.length &&
                  select({ ...selected, index: selected.index + 1 })
                }
              >
                <ChevronRight />
              </button>
            </div>
          </div>
        </div>
      )}
      <div
        className="original"
        ref={reader}
        tabIndex={0}
        aria-describedby={
          selected
            ? "match-count"
            : offsets && spans.length
              ? "highlight-guide"
              : undefined
        }
      >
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
                  data-feature={s.feature}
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
    </>
  );
  return (
    <section className="report">
      <div className="row report-heading">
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
            onClick={(event) => {
              if (
                event.button !== 0 ||
                event.metaKey ||
                event.ctrlKey ||
                event.altKey ||
                event.shiftKey
              )
                return;
              if (
                !confirm(
                  "Start a new analysis? This will clear your current text and result.",
                )
              ) {
                event.preventDefault();
                return;
              }
              reset();
            }}
          >
            <Plus />
            New analysis
          </Link>
        </div>
      </div>
      <div className={article ? "workspace" : "workspace claim-workspace"}>
        <ReportLinks article={article} />
        <section className="panel summary" tabIndex={-1} id="report-summary">
          <PredictionSummary result={r} />
        </section>
        <section
          className="panel submitted"
          id="report-submitted"
          tabIndex={-1}
          aria-labelledby="submitted-title"
        >
          {expanded ? (
            <dialog
              ref={dialog}
              className="reading-mode"
              aria-labelledby="submitted-title"
              onCancel={(event) => {
                event.preventDefault();
                closeReader();
              }}
            >
              {readerContent}
            </dialog>
          ) : (
            readerContent
          )}
          {clipped && (
            <button
              ref={opener}
              className="expand-reader"
              onClick={() => expand(true)}
            >
              <Maximize2 />
              Read full {article ? "article" : "claim"}
            </button>
          )}
        </section>
        <section
          className="panel explanation"
          id="report-explanation"
          tabIndex={-1}
          aria-labelledby="explanation-title"
        >
          <h2 id="explanation-title">What influenced the model?</h2>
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
              <p className="directions">
                <strong className="real">− Likely reliable</strong>
                <strong className="fake">+ Potentially misleading</strong>
              </p>
              <p>
                Even common words can affect the score.{" "}
                {offsets
                  ? "Select a phrase to find it."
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
                      <div className="axis-heading">
                        <span>Phrase</span>
                        <span>0</span>
                        <button
                          aria-expanded={showUnits[group]}
                          aria-controls={"units-help-" + group}
                          onClick={() =>
                            setShowUnits({
                              ...showUnits,
                              [group]: !showUnits[group],
                            })
                          }
                        >
                          Log-odds <Info size={14} />
                        </button>
                      </div>
                      <p
                        className="units-help"
                        id={"units-help-" + group}
                        hidden={!showUnits[group]}
                      >
                        Log-odds measure how much a phrase shifts the raw score
                        before calibration. Negative values point toward “Likely
                        reliable” and positive values toward “Potentially
                        misleading”. Longer bars indicate a stronger effect.
                      </p>
                      {items.map((f) => (
                        <button
                          className="feature"
                          key={f.feature}
                          disabled={!offsets || !f.occurrences.length}
                          aria-pressed={picked === f}
                          onMouseEnter={() => preview(f.feature)}
                          onMouseLeave={() => preview()}
                          onFocus={() => preview(f.feature)}
                          onBlur={() => preview()}
                          onClick={(event) => {
                            preview();
                            origin.current = event.currentTarget;
                            if (
                              window.matchMedia("(max-width: 1023px)").matches
                            )
                              expand(true);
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
              <details className="math-help">
                <summary>How contributions are calculated</summary>
                <p>
                  TF-IDF weights a word or word pair by its use in this text and
                  its rarity in training. The model multiplies that weight by a
                  learned coefficient. Repeated matches share one contribution
                  for the whole text.
                </p>
                <p>
                  The intercept and all contributions form the raw score. The
                  model maps that score to a probability using a sigmoid fitted
                  to historical articles. A contribution is not a percentage of
                  the probability.
                </p>
              </details>
            </>
          )}
          <details id="report-details" tabIndex={-1}>
            <summary>Model details</summary>
            <ModelDetails result={r} />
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
