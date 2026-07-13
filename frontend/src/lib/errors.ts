/**
 * Best-effort extraction of a human-readable message from an Axios
 * error's `response.data.detail` (FastAPI's standard error shape),
 * falling back to a caller-supplied default.
 */
export function extractErrorMessage(error: unknown, fallback: string): string {
  if (error && typeof error === "object" && "response" in error) {
    const response = (error as { response?: { data?: { detail?: unknown } } })
      .response;
    const detail = response?.data?.detail;
    if (typeof detail === "string" && detail.length > 0) {
      return detail;
    }
  }
  return fallback;
}
