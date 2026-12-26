import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
import { readFileSync } from "node:fs";
function metrics() {
  try {
    const report = JSON.parse(
      readFileSync(
        new URL(
          "../../../reports/metrics/isot-test-v1/test_metrics.json",
          import.meta.url,
        ),
        "utf8",
      ),
    );
    if (
      report.run_id !== "isot-test-v1" ||
      report.dataset_version !== "isot-article-v1" ||
      report.split !== "test" ||
      report.test_records !== 3827
    )
      return null;
    const rows = ["majority", "uncalibrated", "calibrated"].map((key) => {
      const {
        accuracy,
        macro_f1,
        brier_fake,
        confusion_matrix_real_fake: matrix,
      } = report.results[key];
      if (
        ![accuracy, macro_f1, brier_fake].every(
          (v) => Number.isFinite(v) && v >= 0 && v <= 1,
        ) ||
        !Array.isArray(matrix) ||
        matrix.length !== 2 ||
        !matrix.every(
          (row) =>
            Array.isArray(row) &&
            row.length === 2 &&
            row.every((n) => Number.isSafeInteger(n) && n >= 0),
        ) ||
        matrix.flat().reduce((a, b) => a + b) !== report.test_records ||
        matrix.some(([a, b], index) => a + b !== report.class_counts[index]) ||
        Math.abs(
          (matrix[0][0] + matrix[1][1]) / report.test_records - accuracy,
        ) > 1e-10
      )
        throw Error();
      return { accuracy, f1: macro_f1, brier: brier_fake, matrix };
    });
    return { rows, count: report.test_records };
  } catch {
    return null;
  }
}
export default defineConfig({
  plugins: [react(), tailwind()],
  define: { __METRICS__: JSON.stringify(metrics()) },
});
