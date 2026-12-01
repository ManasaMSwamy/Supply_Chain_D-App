/**
 * Stage 13: normalize wallet/provider errors into stable, user-safe messages.
 * Pure and dependency-free so it can be unit-tested directly.
 */
import type { NormalizedWalletError, WalletErrorKind } from "./walletTypes";

const DEFAULT_MESSAGES: Record<WalletErrorKind, string> = {
  no_provider: "No Ethereum wallet detected. Install MetaMask or open this page in your wallet's browser.",
  user_rejected: "Request rejected in the wallet.",
  request_pending: "A request is already pending in your wallet. Open it to continue.",
  wrong_network: "Please switch your wallet to the Sepolia network.",
  unauthorized: "This wallet is not connected to the app. Connect it and try again.",
  expired: "This request expired. Please start again.",
  unknown: "Something went wrong with the wallet. Please try again.",
};

/** Extract a numeric or string error code from common provider error shapes. */
export function extractErrorCode(error: unknown): number | string | undefined {
  if (!error || typeof error !== "object") return undefined;
  const e = error as Record<string, unknown>;
  const nested = (e.error as Record<string, unknown> | undefined) ?? undefined;
  const code = (e.code ?? nested?.code) as number | string | undefined;
  return code;
}

/** Map a thrown provider error to a stable kind + safe message. */
export function normalizeWalletError(error: unknown): NormalizedWalletError {
  const code = extractErrorCode(error);
  const kind = classifyCode(code);
  const rawMessage =
    (error as { message?: string } | undefined)?.message?.trim() || undefined;
  return {
    kind,
    code: typeof code === "number" ? code : undefined,
    message: kind === "unknown" && rawMessage ? rawMessage : DEFAULT_MESSAGES[kind],
  };
}

function classifyCode(code: number | string | undefined): WalletErrorKind {
  if (code === undefined || code === null) return "unknown";
  // MetaMask / EIP-1193 provider error codes.
  if (code === 4001 || code === "ACTION_REJECTED") return "user_rejected";
  if (code === -32002) return "request_pending";
  if (code === 4100 || code === "UNAUTHORIZED") return "unauthorized";
  if (code === 4900 || code === 4901 || code === "NETWORK") return "wrong_network";
  return "unknown";
}