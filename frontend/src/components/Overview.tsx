import { IconActivity, IconArrowRight } from "@tabler/icons-react";
import { type ReactNode, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ApexChart } from "./ApexChart";

export function Hero({ title, rate, children }: { title: string; rate?: number | null; children: ReactNode }) {
  return (
    <section className="hero-card">
      <div className="eyebrow">
        <IconActivity size={19} /> {title}
      </div>
      <div className="hero-content">
        {rate !== undefined && (
          <div className="gauge">
            <svg viewBox="0 0 120 120" aria-hidden="true">
              <defs>
                <linearGradient id="ring">
                  <stop stopColor="#44edc3" />
                  <stop offset="1" stopColor="#5edcff" />
                </linearGradient>
              </defs>
              <circle cx="60" cy="60" r="51" stroke="#ffffff24" />
              <circle
                cx="60"
                cy="60"
                r="51"
                stroke="url(#ring)"
                pathLength="100"
                strokeDasharray="100"
                strokeDashoffset={100 - Math.max(0, Math.min(100, rate ?? 0))}
              />
            </svg>
            <b>{rate == null ? "N/A" : rate.toFixed(2) + "%"}</b>
          </div>
        )}
        <div className="hero-details">{children}</div>
      </div>
    </section>
  );
}
function Count({ value }: { value: number }) {
  const [display, set] = useState(value);
  useEffect(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const start = performance.now();
    let id = requestAnimationFrame(step);
    function step(now: number) {
      const progress = Math.min(1, Math.max(0, (now - start) / 420));
      set(Math.round(value * (1 - (1 - progress) ** 3)));
      if (progress < 1) id = requestAnimationFrame(step);
    }
    return () => cancelAnimationFrame(id);
  }, [value]);
  return (
    <>
      <strong aria-hidden>{display}</strong>
      <span className="visually-hidden">{value}</span>
    </>
  );
}
export function Tile({
  label,
  value,
  icon,
  tone,
  history,
  to,
}: {
  label: string;
  value: number;
  icon: ReactNode;
  tone: string;
  history?: number[];
  to?: string;
}) {
  return (
    <article
      className={"tile card " + tone}
      onPointerMove={(e) => {
        if (
          e.pointerType !== "mouse" ||
          !matchMedia("(hover:hover) and (prefers-reduced-motion:no-preference)").matches
        )
          return;
        const el = e.currentTarget,
          rect = el.getBoundingClientRect();
        el.style.transform =
          "perspective(900px) translateY(-3px) rotateX(" +
          (4 - (8 * (e.clientY - rect.top)) / rect.height) +
          "deg) rotateY(" +
          ((8 * (e.clientX - rect.left)) / rect.width - 4) +
          "deg)";
      }}
      onPointerLeave={(e) => (e.currentTarget.style.transform = "")}
    >
      <i>{icon}</i>
      <div>
        {to ? (
          <Link to={to}>
            {label} <IconArrowRight size={16} />
          </Link>
        ) : (
          label
        )}
        <Count value={value} />
      </div>
      {history && history.length > 1 && (
        <svg
          viewBox="0 0 100 40"
          role="img"
          aria-label={"Recent recorded days, oldest first: " + history.join(", ")}
        >
          <title>Recorded days · {history.join(" → ")}</title>
          <polyline
            fill="none"
            stroke="currentColor"
            strokeWidth="3"
            strokeLinejoin="round"
            points={history
              .map((v, i) =>
                [(100 * i) / (history.length - 1), 37 - (34 * v) / Math.max(...history, 1)].join(","),
              )
              .join(" ")}
          />
        </svg>
      )}
    </article>
  );
}
export function BatchChart({ rows }: { rows: { batch_name: string; attendance_percentage: number | null }[] }) {
  return (
    <ApexChart
      type="bar"
      height={Math.max(260, rows.length * 54 + 50)}
      options={{
        xaxis: {
          categories: rows.map((r) => r.batch_name),
          min: 0,
          max: 100,
        },
        plotOptions: { bar: { horizontal: true, borderRadius: 6, barHeight: "48%" } },
        colors: ["#635bec"],
        dataLabels: { enabled: false },
      }}
      series={[{ name: "Provisional attendance %", data: rows.map((r) => r.attendance_percentage) }]}
    />
  );
}
