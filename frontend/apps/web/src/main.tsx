import { createRoot } from "react-dom/client";
import { useLayoutEffect, useRef, useState } from "react";
import {
  BrowserRouter,
  Link,
  Routes,
  Route,
  useLocation,
} from "react-router-dom";
import { Menu, X } from "lucide-react";
import { Provider } from "./state";
import Home from "./Home";
import Results from "./Results";
import { Methodology, Performance, Extension } from "./Pages";
import "@fontsource-variable/inter";
import "@fontsource-variable/newsreader";
import "@fontsource-variable/newsreader/wght-italic.css";
import "./styles.css";

const links = {
  "/": "Analyse",
  "/methodology": "Methodology",
  "/performance": "Model performance",
  "/extension": "Extension",
};
function App() {
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    if (!open) return;
    function dismiss(event: KeyboardEvent) {
      if (event.key !== "Escape" || dialog.current?.open) return;
      setOpen(false);
      toggle.current?.focus();
    }
    document.addEventListener("keydown", dismiss);
    return () => document.removeEventListener("keydown", dismiss);
  }, [open]);
  useLayoutEffect(() => {
    setOpen(false);
    document.title =
      ((location.pathname === "/analysis"
        ? "Analysis"
        : links[location.pathname as keyof typeof links]) ?? "Page not found") +
      " | NewsLens";
    window.scrollTo(0, 0);
    if (!location.hash) document.querySelector<HTMLElement>("h1")?.focus();
    if (location.state?.edit) document.querySelector("textarea")?.focus();
  }, [location]);
  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header>
        <div className="wrap flex items-center justify-between">
          <Link className="brand" to="/">
            <img src="/news.svg" width="32" height="32" alt="" />
            NewsLens
          </Link>
          <button
            ref={toggle}
            className="menu"
            aria-controls="nav"
            aria-expanded={open}
            aria-label="Toggle navigation"
            onClick={() => setOpen(!open)}
          >
            {open ? <X /> : <Menu />}
          </button>
          <nav id="nav" className={open ? "open" : ""}>
            {Object.entries(links).map(([path, name]) => {
              const current =
                location.pathname === path ||
                (path === "/" && location.pathname === "/analysis");
              return (
                <Link
                  key={path}
                  to={path}
                  aria-current={current ? "page" : undefined}
                  className={current ? "current" : ""}
                >
                  {name}
                </Link>
              );
            })}
          </nav>
        </div>
      </header>
      <main id="main" tabIndex={-1} className="wrap">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/analysis" element={<Results />} />
          <Route path="/methodology" element={<Methodology />} />
          <Route path="/performance" element={<Performance />} />
          <Route path="/extension" element={<Extension />} />
          <Route
            path="*"
            element={
              <section className="page">
                <h1 tabIndex={-1}>Page not found</h1>
                <Link to="/">Return to Analyse</Link>
              </section>
            }
          />
        </Routes>
      </main>
      <footer>
        <div className="wrap flex flex-wrap items-center justify-between gap-3">
          <span>
            <strong>NewsLens</strong> · NTU FYP
          </span>
          <div className="flex gap-5">
            <Link to="/methodology#limitations">Limitations</Link>
            <button onClick={() => dialog.current?.showModal()}>Privacy</button>
          </div>
        </div>
      </footer>
      <dialog
        id="privacy-dialog"
        ref={dialog}
        aria-labelledby="privacy"
        className="panel"
      >
        <h2 id="privacy">Privacy</h2>
        <p>
          When you analyse text, the site sends it to the NewsLens backend. The
          app keeps your draft and result in memory until you start a new
          analysis, refresh or leave the site. The backend does not save an
          article history. Avoid submitting sensitive information.
        </p>
        <button className="primary" onClick={() => dialog.current?.close()}>
          Close
        </button>
      </dialog>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <Provider>
      <App />
    </Provider>
  </BrowserRouter>,
);
