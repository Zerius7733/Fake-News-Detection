import { useEffect } from "react";
import { Link, useLocation } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { useAnalysis } from "./state";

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
        {steps.map(([title, body], i) => (
          <li className="panel" key={title}>
            <strong>0{i + 1}</strong>
            <h2>{title}</h2>
            <p>{body}</p>
          </li>
        ))}
      </ol>
      <div className="panel">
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
export function Performance() {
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
          <p>{evaluatedVersion} · isot-article-v1 · isot-test-v1</p>
          {!confirmed && (
            <p>
              Historical evaluation only. The active service version has not
              been confirmed for this report.
            </p>
          )}
          <div className="stats">
            {values(r).map((v, i) => (
              <div className="panel" key={i}>
                {metrics[i]}
                <strong>{v}</strong>
              </div>
            ))}
          </div>
          <section className="panel">
            <h2>Confusion matrix</h2>
            <p>
              Rows show dataset labels. Columns show predictions. The positive
              class is “fake” (1).
            </p>
            <table className="matrix">
              <caption className="sr-only">Held-out article counts</caption>
              <thead>
                <tr>
                  {[
                    "Actual",
                    "Likely reliable",
                    "Potentially misleading",
                    "Total",
                  ].map((h) => (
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
                    <td data-label="Likely reliable">{a}</td>
                    <td data-label="Potentially misleading">{b}</td>
                    <td data-label="Total">{a + b}</td>
                  </tr>
                ))}
                <tr>
                  <th scope="row">Total</th>
                  {[0, 1].map((i) => (
                    <td
                      key={i}
                      data-label={
                        i ? "Potentially misleading" : "Likely reliable"
                      }
                    >
                      {r.matrix[0][i] + r.matrix[1][i]}
                    </td>
                  ))}
                  <td data-label="Total">{data.count}</td>
                </tr>
              </tbody>
            </table>
          </section>
          <section className="panel">
            <h2>Model comparison</h2>
            <table className="comparison">
              <caption className="sr-only">Frozen test results</caption>
              <thead>
                <tr>
                  <th scope="col">Model</th>
                  {metrics.map((h) => (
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
                    {values(row).map((v, j) => (
                      <td key={j} data-label={metrics[j]}>
                        {v}
                      </td>
                    ))}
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
    <section className="page">
      <h1 tabIndex={-1}>Chrome extension</h1>
      <p className="lead">Coming later</p>
      <div className="panel">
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
