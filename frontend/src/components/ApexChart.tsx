import { useEffect, useRef } from "react";
import ApexCharts, { type ApexOptions } from "apexcharts";

interface ApexChartProps {
  options: ApexOptions;
  series: ApexAxisChartSeries | ApexNonAxisChartSeries;
  type: "bar" | "line" | "area" | "donut" | "pie";
  height?: number;
}

export function ApexChart({ options, series, type, height = 280 }: ApexChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    const chart = new ApexCharts(containerRef.current, {
      ...options,
      chart: {
        type,
        height,
        toolbar: { show: false },
        fontFamily: "inherit",
        ...options.chart,
      },
      series,
    });
    chart.render();
    return () => {
      chart.destroy();
    };
  }, [JSON.stringify(options), JSON.stringify(series), type, height]);

  return <div ref={containerRef} />;
}
