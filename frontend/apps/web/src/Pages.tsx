import { useEffect, useState, useRef } from "react";
import { Link, useLocation } from "react-router-dom";
import {
  ArrowRight,
  FileText,
  WholeWord,
  BrainCircuit,
  Highlighter,
  Info,
} from "lucide-react";
import { useAnalysis } from "./state";

import { examples } from "./examples";
const icons = [FileText, WholeWord, BrainCircuit, Highlighter];
const steps = [
  [
    "Article text",
    "Paste only the English article body. Training excluded separate title, date and publisher fields. The model reads everything you paste.",
  ],
  [
    "Words and phrases",
    "TF-IDF weights individual words and word pairs using vocabulary learned from training articles.",
  ],
  [
    "Classification",
    "Logistic regression scores the text. A sigmoid fitted on a separate calibration split converts scores into probabilities.",
  ],
  [
    "Explanation",
    "Each displayed term’s weight is multiplied by its model coefficient. These effects explain the raw score before calibration.",
  ],
];
export function Methodology() {
  const [{ report, text }, update] = useAnalysis();
  const sampleFeature =
    report?.result.input_type === "article" && report.text === examples.article
      ? report.result.explanation?.features[0]
      : undefined;
  const { hash } = useLocation();
  useEffect(() => {
    if (hash === "#limitations")
      document.getElementById("limitations")?.focus();
  }, [hash]);
  return (
    <section className="page">
      <h1 tabIndex={-1}>Methodology</h1>
      <p className="lead">
        How NewsLens turns article text into an explainable prediction.
      </p>
      <ol className="steps">
        {steps.map(([title, body], i) => {
          const Icon = icons[i];
          return (
            <li key={title}>
              <strong>0{i + 1}</strong>
              <h2>
                <Icon aria-hidden="true" size={18} /> {title}
              </h2>
              <p>{body}</p>
            </li>
          );
        })}
      </ol>
      <div className="pipeline row">
        <div>
          <h2>Explore the pipeline</h2>
          <p>
            Review a synthetic article, then choose Analyse text to see the
            model’s prediction and contributing words.
          </p>
        </div>
        {report && (
          <Link to="/analysis" state={{ reportId: report.id }}>
            Return to analysis <ArrowRight />
          </Link>
        )}
        <Link
          to="/"
          state={{ edit: true }}
          onClick={(event) => {
            if (
              event.button !== 0 ||
              event.metaKey ||
              event.ctrlKey ||
              event.shiftKey ||
              event.altKey
            )
              return;
            if (
              text &&
              !confirm("Replace the current draft with a synthetic example?")
            ) {
              event.preventDefault();
              return;
            }
            update({
              text: examples.article,
              input: "article",
              example: true,
              report: undefined,
              error: undefined,
            });
          }}
        >
          Try a sample article <ArrowRight />
        </Link>
      </div>
      {sampleFeature && (
        <section className="panel worked-example">
          <h2>From the sample article</h2>
          <p>
            The model recognised “{sampleFeature.feature}” in the sample. Its
            TF-IDF weight multiplied by the learned coefficient gives its
            contribution to the raw score.
          </p>
          <p>
            <strong>
              {sampleFeature.tfidf_value.toPrecision(5)} ×{" "}
              {sampleFeature.coefficient.toPrecision(5)} ≈{" "}
              {sampleFeature.contribution.toPrecision(5)} log-odds
            </strong>
          </p>
          <p>
            This term pushes the score toward “
            {sampleFeature.supports_class === "real"
              ? "Likely reliable"
              : "Potentially misleading"}
            ”. The prediction uses all matching features.
          </p>
        </section>
      )}
      <details className="stage-guide">
        <summary>Training, calibration and inference</summary>
        <p>
          <b>Training</b> builds a vocabulary and learns a weight for each
          feature from labelled articles. TF-IDF gives less weight to terms that
          occur across many training documents.
        </p>
        <p>
          <b>Calibration</b> uses a separate split to fit a sigmoid, a curve
          that maps the raw model score to a probability.
        </p>
        <p>
          <b>Inference</b> applies the frozen vocabulary, weights and curve to
          your text. The model does not learn from your submission.
        </p>
      </details>
      <div className="prose">
        <h2>Dataset and evaluation</h2>
        <p>
          The ISOT dataset groups Reuters articles and articles from outlets
          flagged as unreliable into separate files. File membership determines
          the labels. NewsLens maps “real” (0) to Likely reliable and “fake” (1)
          to Potentially misleading. These labels do not verify individual
          statements.
        </p>
        <p>
          Lexically similar articles were grouped to reduce duplication across
          splits. The model used 26,791 training articles, 3,828 for validation
          and model selection, and 3,828 for calibration. The frozen pipeline
          was tested on 3,827 held-out articles.
        </p>
        <h2 id="limitations" tabIndex={-1}>
          Limitations
        </h2>
        <p>
          Publishing style, topics and source-specific language can influence
          predictions. Results may differ for unfamiliar sources, other
          languages or recent news. Short claims remain experimental. Check
          primary sources before relying on a claim.
        </p>
        <Link to="/performance">
          View performance <ArrowRight />
        </Link>
      </div>
    </section>
  );
}

type Row = { accuracy: number; f1: number; brier: number; matrix: number[][] };
declare const __METRICS__: { count: number; rows: Row[] } | null;
const evaluatedVersion = "isot-tfidf-lr-sigmoid-v1";
const values = (r: Row) => [
  (100 * r.accuracy).toFixed(2) + "%",
  r.f1.toFixed(4),
  r.brier.toFixed(6),
];
const metrics = ["Accuracy", "Macro F1", "Brier score"];
const metricHelp = [
  "The percentage of held-out articles where the prediction matched the dataset label.",
  "The average of the two classes’ F1 scores. Each F1 score balances precision and recall.",
  "The mean squared difference between the predicted probability of the fake class and its dataset label (0 or 1). Lower is better.",
];
function rowPercent(value: number, total: number) {
  return total ? ((100 * value) / total).toFixed(1) + "%" : "—";
}
function difference(before: Row, after: Row, index: number) {
  const changes = [
    (after.accuracy - before.accuracy) * 100,
    after.f1 - before.f1,
    after.brier - before.brier,
  ];
  const n = changes[index];
  return (
    (n > 0 ? "+" : "") +
    n.toFixed([2, 4, 6][index]) +
    (index === 0 ? " percentage points" : "")
  );
}
const predictions = ["Likely reliable", "Potentially misleading"];
function describeCell(row: number[], actual: number, predicted: number) {
  const count = row[predicted].toLocaleString("en");
  const total = (row[0] + row[1]).toLocaleString("en");
  const label = actual ? "fake" : "real";
  return `${count} of ${total} articles labelled “${label}” were classified as “${predictions[predicted]}”.`;
}

export function Performance() {
  const [rates, setRates] = useState(false);
  const [help, setHelp] = useState<number | null>(null);
  const [metric, setMetric] = useState("all");
  const feedback = useRef<HTMLParagraphElement>(null);
  const [cell, setCell] = useState<{
    actual: number;
    predicted: number;
  } | null>(null);
  useEffect(() => {
    if (cell) feedback.current?.scrollIntoView({ block: "nearest" });
  }, [cell]);
  const [{ model }] = useAnalysis();
  const confirmed = model?.version === evaluatedVersion;
  const names = [
    "Majority",
    "Uncalibrated LR",
    confirmed ? "Sigmoid LR (served)" : "Sigmoid LR (evaluated)",
  ];
  const data = __METRICS__,
    r = data?.rows[2];
  return (
    <section className="page">
      <h1 tabIndex={-1}>Model performance</h1>
      {!data || !r ? (
        <p>Evaluation data unavailable</p>
      ) : (
        <>
          <p className="lead">
            Historical ISOT test split · {data.count.toLocaleString("en")}{" "}
            held-out English articles
          </p>
          <details className="versions">
            <summary>Evaluation details</summary>
            <p>Model · {evaluatedVersion}</p>
            <p>Dataset · isot-article-v1</p>
            <p>Run · isot-test-v1</p>
          </details>
          {!confirmed && (
            <p>
              Historical evaluation only. The active service version has not
              been confirmed for this report.
            </p>
          )}
          <div className="stats panel">
            {values(r).map((v, i) => (
              <div key={i}>
                <button
                  className="metric-name"
                  aria-expanded={help === i}
                  aria-controls="metric-help"
                  onClick={() => setHelp(help === i ? null : i)}
                >
                  {metrics[i]} <Info aria-hidden="true" />
                </button>
                <strong>{v}</strong>
              </div>
            ))}
          </div>
          <p id="metric-help" hidden={help === null} aria-live="polite">
            {help !== null && metricHelp[help]}
          </p>
          <section className="panel">
            <div className="row">
              <h2>Confusion matrix</h2>
              <div className="segments" role="group" aria-label="Matrix units">
                <button aria-pressed={!rates} onClick={() => setRates(false)}>
                  Counts
                </button>
                <button aria-pressed={rates} onClick={() => setRates(true)}>
                  Row %
                </button>
              </div>
            </div>
            <p>
              Rows show dataset labels. Columns show predictions. The positive
              class is “fake” (1).{" "}
              {rates &&
                "Percentages use the corresponding row total, including the overall total row."}
            </p>
            <table className="matrix" aria-describedby="matrix-help">
              <caption className="sr-only">
                Held-out article {rates ? "row percentages" : "counts"}
              </caption>
              <thead>
                <tr>
                  <td />
                  <th scope="colgroup" colSpan={2}>
                    Predicted label
                  </th>
                  <td />
                </tr>
                <tr>
                  {["Actual", ...predictions, "Total"].map((h) => (
                    <th scope="col" key={h}>
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {r.matrix.map(([a, b], i) => (
                  <tr key={i}>
                    <th scope="row">{i ? "Fake" : "Real"}</th>
                    {[a, b].map((value, j) => (
                      <td key={j} data-label={predictions[j]}>
                        <button
                          className={i === j ? "agreement" : "disagreement"}
                          style={
                            {
                              "--share": (value / (a + b)) * 100 + "%",
                            } as React.CSSProperties
                          }
                          aria-label={`${rates ? rowPercent(value, a + b) : value} labelled ${i ? "fake" : "real"}, predicted ${predictions[j]}`}
                          aria-pressed={
                            cell?.actual === i && cell.predicted === j
                          }
                          onClick={() =>
                            setCell(
                              cell?.actual === i && cell.predicted === j
                                ? null
                                : { actual: i, predicted: j },
                            )
                          }
                        >
                          {rates ? rowPercent(value, a + b) : value}
                        </button>
                      </td>
                    ))}
                    <td data-label="Total">
                      {rates ? rowPercent(a + b, a + b) : a + b}
                    </td>
                  </tr>
                ))}
                <tr>
                  <th scope="row">Total</th>
                  {[0, 1].map((i) => (
                    <td key={i} data-label={predictions[i]}>
                      {rates
                        ? rowPercent(
                            r.matrix[0][i] + r.matrix[1][i],
                            data.count,
                          )
                        : r.matrix[0][i] + r.matrix[1][i]}
                    </td>
                  ))}
                  <td data-label="Total">{rates ? "100%" : data.count}</td>
                </tr>
              </tbody>
            </table>
            <p ref={feedback} id="matrix-help" aria-live="polite">
              {cell
                ? describeCell(
                    r.matrix[cell.actual],
                    cell.actual,
                    cell.predicted,
                  )
                : "Select a cell to see how it relates to the dataset labels."}
            </p>
          </section>
          <section className="panel">
            <div className="row">
              <h2>Model comparison</h2>
              <label className="filter">
                Metric
                <select
                  value={metric}
                  onChange={(event) => setMetric(event.target.value)}
                >
                  <option value="all">All metrics</option>
                  {metrics.map((name) => (
                    <option key={name}>{name}</option>
                  ))}
                </select>
              </label>
            </div>
            {metric !== "all" && (
              <p aria-live="polite">
                {metric === "Brier score"
                  ? "Lower is better."
                  : "Higher is better."}{" "}
                {metric} changed from{" "}
                {values(data.rows[1])[metrics.indexOf(metric)]} to{" "}
                {values(r)[metrics.indexOf(metric)]} after calibration (
                {difference(data.rows[1], r, metrics.indexOf(metric))}).
              </p>
            )}
            <table className="comparison">
              <caption className="sr-only">Frozen test results</caption>
              <thead>
                <tr>
                  <th scope="col">Model</th>
                  {metrics
                    .filter((name) => metric === "all" || name === metric)
                    .map((h) => (
                      <th scope="col" key={h}>
                        {h}
                      </th>
                    ))}
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row, i) => (
                  <tr key={i}>
                    <th scope="row">{names[i]}</th>
                    {values(row).map(
                      (v, j) =>
                        (metric === "all" || metrics[j] === metric) && (
                          <td key={j} data-label={metrics[j]}>
                            <span aria-hidden="true" className="metric-bar">
                              <i
                                style={{
                                  width:
                                    [row.accuracy, row.f1, row.brier][j] * 100 +
                                    "%",
                                }}
                              />
                            </span>
                            {v}
                          </td>
                        ),
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
            <p>
              Macro F1 weights both classes equally. Lower Brier scores mean
              smaller probability errors. Sigmoid calibration improved this
              measure for logistic regression (LR), yet high-confidence errors
              still occurred. Historical results may not generalise to new
              sources.
            </p>
          </section>
        </>
      )}
      <h2>Short claims — Not evaluated / experimental</h2>
    </section>
  );
}
export function Extension() {
  return (
    <section className="page extension">
      <h1 tabIndex={-1}>Chrome extension</h1>
      <p className="lead">Coming later</p>
      <div className="prose">
        <h2>Analyse while reading</h2>
        <p>
          The planned side panel will let you preview an article or selected
          text, choose the input type and decide when to send it for analysis.
        </p>
        <p>
          Access will be limited to the active page you choose and the NewsLens
          backend. For now, paste text directly on the website.
        </p>
        <Link to="/">
          Analyse text <ArrowRight />
        </Link>
      </div>
    </section>
  );
}
