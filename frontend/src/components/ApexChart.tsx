import { IconMaximize } from "@tabler/icons-react";
import type ApexCharts from "apexcharts";
import type { ApexOptions } from "apexcharts";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { Dialog } from "./Workspace";

interface Props {
  options: ApexOptions;
  series: ApexAxisChartSeries | ApexNonAxisChartSeries;
  type: "bar" | "line" | "area" | "donut" | "pie";
  height?: number;
}
function Plot({ options, series, type, height = 280 }: Props) {
  const node = useRef<HTMLDivElement>(null);
  const { theme } = useAuth();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let chart: ApexCharts | undefined,
      disposed = false;
    const dark = theme === "dark";
    const text = dark ? "#d4ddf1" : "#475569";
    import("apexcharts")
      .then(async ({ default: Charts }) => {
        if (disposed || !node.current) return;
        chart = new Charts(node.current, {
          ...options,
          series,
          theme: { mode: theme },
          colors:
            options.colors?.length === 4
              ? dark
                ? ["#34d399", "#ffc561", "#ff8099", "#74b7ff"]
                : ["#059669", "#c57905", "#dc3154", "#4169e1"]
              : dark
                ? ["#9894ff"]
                : options.colors,
          chart: {
            ...options.chart,
            type,
            height,
            background: "transparent",
            foreColor: text,
            fontFamily: "Inter Variable, sans-serif",
            toolbar: { show: false },
            animations: { enabled: !matchMedia("(prefers-reduced-motion:reduce)").matches, speed: 380 },
          },
          ...(type === "area" || (type === "bar" && !options.plotOptions?.bar?.horizontal)
            ? {
                xaxis: {
                  ...options.xaxis,
                  labels: { rotate: -45, formatter: (date: string) => String(date).slice(5) },
                },
              }
            : {}),
          grid: {
            padding: { left: 8, right: 8 },
            borderColor: dark ? "#34415b" : "#e7eaf3",
            strokeDashArray: 4,
          },
          tooltip: { theme },
          legend: { position: "bottom", labels: { colors: text }, ...options.legend },
          ...(type === "area"
            ? {
                fill: { type: "gradient", gradient: { opacityFrom: 0.3, opacityTo: 0.02 } },
                markers: { size: 3 },
              }
            : {}),
          ...(type === "donut"
            ? { stroke: { width: 2, colors: [dark ? "#151f34" : "#fff"] }, dataLabels: { enabled: false } }
            : {}),
        });
        await chart.render();
      })
      .catch(() => {
        if (!disposed) setFailed(true);
      });
    return () => {
      disposed = true;
      chart?.destroy();
    };
  }, [theme, type, height, JSON.stringify(options), JSON.stringify(series)]);
  return failed ? (
    <p role="alert">Chart unavailable. Open the data table below.</p>
  ) : (
    <div key={theme} aria-hidden ref={node} style={{ minHeight: height }} />
  );
}
export function ApexChart(props: Props) {
  const [expanded, set] = useState(false);
  const { series, options, type } = props;
  const donut = type === "donut" || type === "pie";
  const categories: string[] = donut ? options.labels : (options.xaxis?.categories ?? []);
  const columns = donut ? [{ name: "Days", data: series as number[] }] : (series as ApexAxisChartSeries);
  if (!categories.length || (donut && !(series as number[]).some(Boolean)))
    return <p className="p-3 text-muted">No recorded data for this view</p>;
  const content = (
    <>
      <Plot {...props} height={expanded ? Math.max(innerHeight * 0.6, props.height ?? 0) : props.height} />
      <details>
        <summary>View chart data</summary>
        <div className="table-responsive">
          <table className="table">
            <thead>
              <tr>
                <th>{donut ? "Status" : options.plotOptions?.bar?.horizontal ? "Batch" : "Date"}</th>
                {columns.map((c) => (
                  <th key={c.name}>{c.name}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {categories.map((label, i) => (
                <tr key={i}>
                  <th>{label}</th>
                  {columns.map((c) => (
                    <td key={c.name}>{String(c.data[i] ?? "—")}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  );
  return (
    <div className="plot">
      <button className="btn btn-icon btn-sm expand" title="Expand chart" onClick={() => set(true)}>
        <IconMaximize size={17} />
      </button>
      {content}
      {expanded && (
        <Dialog label="Expanded chart" kind="expanded" close={() => set(false)}>
          <div className="p-3">
            <button className="btn" onClick={() => set(false)}>
              Close chart
            </button>
            {content}
          </div>
        </Dialog>
      )}
    </div>
  );
}
