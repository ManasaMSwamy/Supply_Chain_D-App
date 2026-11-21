/**
 * Resolve the public base URL for mobile-scannable verification QR codes.
 * Configure VITE_PUBLIC_VERIFY_BASE_URL (e.g. https://app.example.com or http://192.168.x.x:3000).
 * Do not use localhost for QR codes intended to be scanned by a phone camera.
 */
export function getPublicVerifyBaseUrl(): { baseUrl: string; isConfigured: boolean; warning?: string } {
  const raw = (import.meta.env.VITE_PUBLIC_VERIFY_BASE_URL as string | undefined)?.trim();
  if (!raw) {
    const origin = typeof window !== "undefined" ? window.location.origin : "";
    const warning =
      "VITE_PUBLIC_VERIFY_BASE_URL is not configured. QR uses the current origin; set VITE_PUBLIC_VERIFY_BASE_URL for phone-scannable/production QRs (production HTTPS still required).";
    return { baseUrl: origin.replace(/\/+$/, ""), isConfigured: false, warning };
  }
  try {
    const url = new URL(raw);
    if (url.protocol !== "http:" && url.protocol !== "https:") {
      return {
        baseUrl: raw.replace(/\/+$/, ""),
        isConfigured: false,
        warning: "VITE_PUBLIC_VERIFY_BASE_URL must use http or https.",
      };
    }
    return { baseUrl: url.origin + url.pathname.replace(/\/+$/, ""), isConfigured: true };
  } catch {
    return {
      baseUrl: raw.replace(/\/+$/, ""),
      isConfigured: false,
      warning: "VITE_PUBLIC_VERIFY_BASE_URL is not a valid absolute URL.",
    };
  }
}

export function buildPublicVerifyUrl(batchIdentifier: string): { url: string; isConfigured: boolean; warning?: string } {
  const { baseUrl, isConfigured, warning } = getPublicVerifyBaseUrl();
  const id = encodeURIComponent(String(batchIdentifier ?? "").trim());
  return { url: `${baseUrl}/verify/${id}`, isConfigured, warning };
}

