import { Badge } from "@/components/ui/badge";

const STATUS_VARIANTS: Record<
  string,
  "default" | "secondary" | "destructive" | "success" | "warning" | "info" | "outline"
> = {
  queued: "secondary",
  running: "info",
  completed: "success",
  failed: "destructive",
  cancelled: "outline",
  draft: "secondary",
  approved: "success",
  sent: "default",
  pending: "secondary",
};

export function StatusBadge({ status }: { status: string }) {
  const variant = STATUS_VARIANTS[status] ?? "outline";
  return <Badge variant={variant}>{status}</Badge>;
}
