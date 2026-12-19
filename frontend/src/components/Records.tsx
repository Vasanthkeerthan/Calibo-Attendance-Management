import { useEffect, useMemo, useState } from "react";
export function useDebounced(value: string) {
  const [result, set] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => set(value), 180);
    return () => clearTimeout(timer);
  }, [value]);
  return result;
}
export function useRecords<T>(items: T[], name: string, fields?: (row: T) => string, cap?: number) {
  const [search, set] = useState("");
  const [index, go] = useState(0);
  const query = useDebounced(search.trim().toLowerCase());
  const matches = useMemo(
    () => (query && fields ? items.filter((row) => fields(row).toLowerCase().includes(query)) : items),
    [items, query, fields],
  );
  const size = 15,
    total = matches.length,
    page = Math.max(0, Math.min(index, Math.ceil(total / size) - 1)),
    start = page * size;
  useEffect(() => go(0), [query, total]);
  return {
    matches,
    query,
    rows: matches.slice(start, start + size),
    controls: (
      <div className="record-tools">
        {fields && (
          <input
            type="search"
            className="form-control"
            aria-label={"Search " + name}
            placeholder={"Search " + name + "…"}
            value={search}
            onChange={(e) => set(e.target.value)}
          />
        )}
        <span role="status">
          {total ? start + 1 + "–" + Math.min(total, start + size) + " of " + total : "No matching " + name}
        </span>
        {items.length === cap && (
          <small>Showing up to {cap} received rows. Narrow the filters for older entries.</small>
        )}
        {total > size && (
          <>
            <button className="btn btn-sm" disabled={!page} onClick={() => go(page - 1)}>
              Previous
            </button>
            <button className="btn btn-sm" disabled={start + size >= total} onClick={() => go(page + 1)}>
              Next
            </button>
          </>
        )}
      </div>
    ),
  };
}
export function Summary({ items, label }: { items: { status: string }[]; label: string }) {
  return (
    <div className="summary-strip">
      {[
        ["Total " + label, items.length],
        ...Array.from(new Set(items.map((i) => i.status)), (status) => [
          status,
          items.filter((i) => i.status === status).length,
        ]),
      ].map(([name, count]) => (
        <div className="card" key={name}>
          {name}
          <strong>{count}</strong>
        </div>
      ))}
    </div>
  );
}
