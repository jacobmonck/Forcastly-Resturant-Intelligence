import { AlertTriangle } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api/errors";

interface ErrorStateProps {
  error: unknown;
  onRetry?: () => void;
  /**
   * Inline (vs. full-page) presentation. Inline = compact, embedded in a
   * card body. Block = larger, used as the primary content of a page.
   */
  variant?: "inline" | "block";
}

function describe(error: unknown): { title: string; message: string } {
  if (error instanceof ApiError) {
    return { title: `${error.code}`, message: error.message };
  }
  if (error instanceof Error) {
    return { title: "Something went wrong", message: error.message };
  }
  return { title: "Something went wrong", message: "Unknown error." };
}

export function ErrorState({ error, onRetry, variant = "inline" }: ErrorStateProps) {
  const { title, message } = describe(error);
  return (
    <Alert variant="destructive" className={variant === "block" ? "max-w-xl" : undefined}>
      <AlertTriangle className="h-4 w-4" />
      <AlertTitle>{title}</AlertTitle>
      <AlertDescription className="flex flex-col gap-3">
        <span>{message}</span>
        {onRetry && (
          <Button variant="outline" size="sm" onClick={onRetry} className="w-fit">
            Try again
          </Button>
        )}
      </AlertDescription>
    </Alert>
  );
}
