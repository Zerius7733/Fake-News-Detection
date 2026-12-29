import { useEffect, useState } from "react";

const sections = ["summary", "submitted", "explanation", "details"];
function target(name: string) {
  return document.getElementById("report-" + name);
}

export function ReportLinks({ article }: { article: boolean }) {
  const [active, setActive] = useState("summary");
  useEffect(() => {
    function track() {
      if (!window.matchMedia("(max-width: 1023px)").matches) return;
      const atEnd =
        window.scrollY > 0 &&
        window.scrollY + window.innerHeight >=
          document.documentElement.scrollHeight - 2;
      let current = "summary";
      for (const name of sections) {
        const el = target(name);
        if (!el) continue;
        const top = el.getBoundingClientRect().top;
        // A short report may run out of scroll space before the target reaches the sticky bar.
        if (atEnd && el === document.activeElement && top >= 0) {
          current = name;
          break;
        }
        if (
          top <= 90 ||
          (atEnd &&
            (name === "explanation" ||
              (el instanceof HTMLDetailsElement && el.open)))
        )
          current = name;
      }
      setActive(current);
    }
    track();
    const observer = new ResizeObserver(track);
    for (const name of sections) {
      const el = target(name);
      if (el) observer.observe(el);
    }
    window.addEventListener("scroll", track, { passive: true });
    window.addEventListener("resize", track);
    return () => {
      observer.disconnect();
      window.removeEventListener("scroll", track);
      window.removeEventListener("resize", track);
    };
  }, []);
  function jump(name: string) {
    const el = target(name);
    if (!el) return;
    if (el instanceof HTMLDetailsElement) el.open = true;
    el.focus({ preventScroll: true });
    el.scrollIntoView({ block: "start" });
    setActive(name);
  }
  const labels = [
    "Summary",
    article ? "Article" : "Claim",
    "Explanation",
    "Details",
  ];
  return (
    <div role="group" aria-label="Report sections" className="section-links">
      {sections.map((name, i) => (
        <button
          key={name}
          aria-controls={"report-" + name}
          aria-current={active === name ? "location" : undefined}
          onClick={() => jump(name)}
        >
          {labels[i]}
        </button>
      ))}
    </div>
  );
}
