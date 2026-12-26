import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Search, Newspaper, Quote, FileText, LoaderCircle } from "lucide-react";
import { analyse, getModel, ApiError, type Mode } from "@newslens/api-client";
import { useAnalysis } from "./state";
const examples = {
  article:
    "The town library announced longer opening hours on Saturday. Staff said the pilot will run for six weeks. The library will review visitor numbers before deciding whether to keep the new schedule.",
  claim: "The town library will open earlier on Saturdays.",
};

export default function Home() {
  const [{ text, input, example, model, error, loading, until }, update] =
    useAnalysis();
  const navigate = useNavigate(),
    location = useLocation();
  const field = useRef<HTMLTextAreaElement>(null);
  const active = useRef<AbortController | null>(null);
  const id = useRef(0);
  const [now, clock] = useState(Date.now);
  const wait = Math.ceil((until - now) / 1000);
  const [notice, setNotice] = useState(
    location.state?.missing ? "Submit text to see an analysis" : "",
  );
  useEffect(() => {
    if (wait <= 0) return;
    const timer = setInterval(() => clock(Date.now()), 500);
    return () => clearInterval(timer);
  }, [until, wait]);
  function cancel() {
    id.current++;
    active.current?.abort();
    active.current = null;
    update({ loading: false });
  }
  async function run(refresh: boolean) {
    if (active.current || Date.now() < until) return;
    const controller = new AbortController();
    const current = ++id.current;
    active.current = controller;
    if (!refresh) setNotice("");
    update({
      loading: !refresh,
      error: undefined,
      ...(refresh ? {} : { report: undefined }),
    });
    try {
      if (refresh || !model) {
        const next = await getModel(controller.signal);
        if (id.current === current) update({ model: next });
      } else {
        const result = await analyse(text, input, model, controller.signal);
        if (id.current === current) {
          const reportId = crypto.randomUUID();
          update({ report: { id: reportId, text, result } });
          navigate("/analysis", { state: { reportId } });
        }
      }
    } catch (e) {
      if (current !== id.current) return;
      const problem =
        e instanceof ApiError
          ? e
          : new ApiError("Analysis failed. Please try again.");
      clock(Date.now());
      update({
        error: problem,
        until: Date.now() + problem.wait * 1000,
        ...(problem.refresh ? { model: undefined } : {}),
      });
      if (problem.field === "input_type")
        document
          .querySelector<HTMLButtonElement>('.modes [aria-pressed="true"]')
          ?.focus();
      else if (problem.field) field.current?.focus();
    } finally {
      if (current === id.current) {
        active.current = null;
        update({ loading: false });
      }
    }
  }
  useEffect(() => {
    if (!model && !error) void run(true);
    return () => {
      if (active.current) cancel();
    };
  }, []);
  function change(value: string, mode: Mode = input, sample = false) {
    if (model) cancel();
    setNotice("");
    update({
      text: value,
      input: mode,
      example: sample,
      report: undefined,
      ...(model ? { error: undefined } : {}),
    });
  }
  return (
    <section className="home">
      <h1 tabIndex={-1}>
        Read critically. <span>Stay informed.</span>
      </h1>
      <p className="lead">
        Understand news through explainable natural language processing.
      </p>
      <form
        className="panel"
        onSubmit={(e) => {
          e.preventDefault();
          void run(!model);
        }}
      >
        <div className="row">
          <label htmlFor="text">Claim or article text</label>
          <div
            role="group"
            aria-label="Input type"
            className="modes"
            aria-invalid={error?.field === "input_type"}
            aria-describedby={
              error?.field === "input_type" ? "feedback" : undefined
            }
          >
            {(["article", "claim"] as const).map((m) => (
              <button
                key={m}
                type="button"
                aria-pressed={m === input}
                onClick={() => {
                  if (m !== input) change(text, m, example);
                }}
              >
                {m === "article" ? (
                  <>
                    <Newspaper />
                    Article
                  </>
                ) : (
                  <>
                    <Quote />
                    Claim
                  </>
                )}
              </button>
            ))}
          </div>
        </div>
        {input === "claim" && (
          <p id="claim-warning" className="warning">
            Experimental. Short claims have not been evaluated.
          </p>
        )}
        <textarea
          ref={field}
          id="text"
          autoComplete="off"
          spellCheck={false}
          aria-invalid={error?.field === "text"}
          aria-describedby={
            "count feedback disclosure" +
            (input === "claim" ? " claim-warning" : "")
          }
          value={text}
          onChange={(e) => change(e.target.value)}
          placeholder="Paste a short claim or complete article..."
        />
        <div className="row counter">
          <span id="count">
            {Array.from(text).length.toLocaleString("en")}
            {model
              ? " / " +
                model.input_limits.max_text_characters.toLocaleString("en")
              : ""}{" "}
            characters
          </span>
          <button
            type="button"
            onClick={() => {
              if (
                !text ||
                confirm("Replace the current draft with a synthetic example?")
              ) {
                change(examples[input], input, true);
                field.current?.focus();
              }
            }}
          >
            <FileText />
            Try an example
          </button>
        </div>
        {example && <p>Synthetic example</p>}
        <div id="feedback" role="status">
          {notice}
          {error && <p className="error">{error.message}</p>}
          <span className="sr-only">
            {loading
              ? "Analysing text…"
              : !model && !error
                ? "Loading model information…"
                : ""}
          </span>
        </div>
        <button
          className="primary w-full"
          disabled={loading || (!model && !error) || wait > 0}
        >
          {!model && !error ? (
            <>
              <LoaderCircle className="animate-spin" />
              Connecting…
            </>
          ) : loading ? (
            <>
              <LoaderCircle className="animate-spin" />
              Analysing text…
            </>
          ) : wait > 0 ? (
            "Retry in " + wait + "s"
          ) : !model && error ? (
            "Retry model connection"
          ) : (
            <>
              <Search />
              Analyse text
            </>
          )}
        </button>
      </form>
      <p id="disclosure">
        Your text is sent to the NewsLens backend for analysis. The model cannot
        verify facts.
        <br />
        Evaluated on English article bodies only.
      </p>
    </section>
  );
}
