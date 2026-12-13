export function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    Present: "bg-green-lt text-green",
    Late: "bg-yellow-lt text-yellow",
    Absent: "bg-red-lt text-red",
    "On Leave": "bg-blue-lt text-blue",
    Pending: "bg-yellow-lt text-yellow",
    Approved: "bg-green-lt text-green",
    Rejected: "bg-red-lt text-red",
    Cancelled: "bg-secondary-lt text-secondary",
    Active: "bg-green-lt text-green",
    Completed: "bg-blue-lt text-blue",
    Inactive: "bg-secondary-lt text-secondary",
    Holiday: "bg-secondary-lt text-secondary",
    "Pending Leave": "bg-azure-lt text-azure",
    Unmarked: "bg-light text-muted",
  };
  return <span className={`badge ${map[status] || "bg-secondary-lt"}`}>{status}</span>;
}
