import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Newspaper,
  Quote,
  FileText,
  LoaderCircle,
  Shield,
  AlertCircle,
} from "lucide-react";
import { analyse, getModel, ApiError, type Mode } from "@newslens/api-client";
import { useAnalysis } from "./state";
import { examples } from "./examples";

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
  const characters = Array.from(text).length;
  const words = text.match(/\S+/gu)?.length ?? 0;
  const limit = model?.input_limits.max_text_characters;
  return (
    <section className="home">
      <h1 tabIndex={-1}>
        Read <em>between the lines.</em>
      </h1>
      <p className="lead">
        Analyse news articles and discover the language patterns behind each
        prediction.
      </p>
      <form
        className="panel"
        data-mode={input}
        aria-busy={loading}
        onSubmit={(e) => {
          e.preventDefault();
          void run(!model);
        }}
      >
        <div className="row toolbar">
          <label className="sr-only" htmlFor="text">
            Claim or article text
          </label>
          <div
            role="group"
            aria-label="Input type"
            className="modes"
            data-mode={input}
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
          <button
            className="example"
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
            Load sample
          </button>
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
          onKeyDown={(event) => {
            if (
              event.key === "Enter" &&
              (event.ctrlKey || event.metaKey) &&
              !event.nativeEvent.isComposing
            ) {
              event.preventDefault();
              if (!event.repeat && model && !loading && wait <= 0)
                event.currentTarget.form?.requestSubmit();
            }
          }}
          placeholder={
            input === "article"
              ? "Paste the full text of a news article here…"
              : "Enter a statement or short claim…"
          }
        />
        <div id="feedback" role="status">
          {notice}
          {error && (
            <p className="error">
              <AlertCircle size={17} aria-hidden="true" />
              {error.message}
            </p>
          )}
          <span className="sr-only">
            {loading
              ? "Analysing text…"
              : !model && !error
                ? "Loading model information…"
                : ""}
          </span>
        </div>
        <div className="row counter">
          <div
            id="count"
            className={limit && characters > limit ? "warning" : ""}
          >
            {example && <span className="sample">Synthetic example</span>}
            <span
              title={
                limit
                  ? `Limit of ${limit.toLocaleString("en")} characters`
                  : undefined
              }
            >
              {words > 0 &&
                input === "article" &&
                `${words.toLocaleString("en")} ${words === 1 ? "word" : "words"} · `}
              {characters.toLocaleString("en")}
              {limit && (
                <span
                  className={characters < limit * 0.9 ? "sr-only" : undefined}
                >
                  {" "}
                  / {limit.toLocaleString("en")}
                </span>
              )}
              {characters === 1 ? " character" : " characters"}
            </span>
          </div>
          <button
            className="primary"
            aria-keyshortcuts="Control+Enter Meta+Enter"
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
                Analyse text
                <kbd aria-hidden="true" className="shortcut">
                  {navigator.platform.includes("Mac") ? "⌘" : "Ctrl"} ↵
                </kbd>
                <ArrowRight aria-hidden="true" />
              </>
            )}
          </button>
        </div>
      </form>
      <p id="disclosure">
        <Shield size={16} aria-hidden="true" />
        Text is sent for analysis. No history is saved.{" "}
        <button
          type="button"
          onClick={() =>
            document
              .querySelector<HTMLDialogElement>("#privacy-dialog")
              ?.showModal()
          }
        >
          Privacy details
        </button>
        <br />
        Evaluated on English articles only. Predictions cannot verify facts.
      </p>
    </section>
  );
}
