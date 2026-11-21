/**
 * QR payload extraction for public verification (mobile camera / in-app scan).
 * Supports: full /verify/<id> URLs (http/https), ?batch_id= / ?id=, JSON payloads,
 * UUIDs, batch numbers, and path fragments. Preserves existing backend verification behavior.
 */
export function extractBatchId(text: string): string {
  if (!text) return "";
  const trimmed = String(text).trim();
  if (!trimmed) return "";

  // JSON QR (backend generate_qr / legacy stored payloads)
  try {
    const obj = JSON.parse(trimmed) as Record<string, unknown>;
    const candidate =
      obj.batch_id ?? obj.batchId ?? obj.batch_number ?? obj.batch ?? obj.id ?? "";
    if (typeof candidate === "string" && candidate.trim()) return candidate.trim();
  } catch {
    // not JSON
  }

  // Absolute/relative URL forms
  try {
    const url = trimmed.startsWith("http://") || trimmed.startsWith("https://")
      ? new URL(trimmed)
      : trimmed.startsWith("/")
        ? new URL(trimmed, "https://verify.local")
        : null;
    if (url) {
      const parts = url.pathname.split("/").filter(Boolean);
      const verifyIndex = parts.findIndex((p) => p.toLowerCase() === "verify");
      if (verifyIndex !== -1 && parts[verifyIndex + 1]) {
        return decodeURIComponent(parts[verifyIndex + 1]);
      }
      const q = url.searchParams.get("batch_id") || url.searchParams.get("id");
      if (q) return q.trim();
    }
  } catch {
    // ignore
  }

  const verifyMatch = trimmed.match(/\/verify\/([^/?#\s]+)/i);
  if (verifyMatch?.[1]) {
    try { return decodeURIComponent(verifyMatch[1]); } catch { return verifyMatch[1]; }
  }

  const batchMatch = trimmed.match(/Batch ID[:=]?\s*([A-Za-z0-9_-]+)/i);
  if (batchMatch?.[1]) return batchMatch[1];

  const queryMatch = trimmed.match(/[?&](?:batch_id|id)=([^&\s]+)/i);
  if (queryMatch?.[1]) {
    try { return decodeURIComponent(queryMatch[1]); } catch { return queryMatch[1]; }
  }

  return trimmed;
}

/** True when the scanned/requested identifier is consistent with the verified batch response. */
export function isVerificationResponseMatch(extractedId: string, data: { id?: string; batch_number?: string } | null | undefined): boolean {
  if (!data) return false;
  const ex = String(extractedId ?? "").trim();
  if (!ex) return true;
  const id = String(data.id ?? "").trim();
  const bn = String(data.batch_number ?? "").trim();
  if (!id && !bn) return true;
  const exNorm = ex.toLowerCase();
  return exNorm === id.toLowerCase() || exNorm === bn.toLowerCase();
}
