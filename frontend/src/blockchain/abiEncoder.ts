/**
 * Stage 14: dependency-free ABI calldata encoding for the SupplyChain contract.
 *
 * Only the three confirmed methods are supported. Selectors are computed with a
 * compact Keccak-256 implementation (Ethereum variant, 0x01 padding) so no
 * heavyweight crypto dependency is required.
 *
 * Solidity signatures (must stay in sync with contracts/SupplyChain.sol):
 *   registerMedicine(string,string,string)
 *   storeBatch(string,string,string,uint256,string,string)
 *   transferOwnership(string,address)
 */

export type ChainMethod = "registerMedicine" | "storeBatch" | "transferOwnership";

export const METHOD_SIGNATURES: Record<ChainMethod, string> = {
  registerMedicine: "registerMedicine(string,string,string)",
  storeBatch: "storeBatch(string,string,string,uint256,string,string)",
  transferOwnership: "transferOwnership(string,address)",
};

export class AbiEncodingError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "AbiEncodingError";
    Object.setPrototypeOf(this, AbiEncodingError.prototype);
  }
}

// ---------------------------------------------------------------------------
// Keccak-256 (Ethereum variant)
// ---------------------------------------------------------------------------
const MASK = (1n << 64n) - 1n;

const RC: bigint[] = [
  0x0000000000000001n, 0x0000000000008082n, 0x800000000000808an, 0x8000000080008000n,
  0x000000000000808bn, 0x0000000080000001n, 0x8000000080008081n, 0x8000000000008009n,
  0x000000000000008an, 0x0000000000000088n, 0x0000000080008009n, 0x000000008000000an,
  0x000000008000808bn, 0x800000000000008bn, 0x8000000000008089n, 0x8000000000008003n,
  0x8000000000008002n, 0x8000000000000080n, 0x000000000000800an, 0x800000008000000an,
  0x8000000080008081n, 0x8000000000008080n, 0x0000000080000001n, 0x8000000080008008n,
];

const ROTC: number[] = [1, 3, 6, 10, 15, 21, 28, 36, 45, 55, 2, 14, 27, 41, 56, 8, 25, 43, 62, 18, 39, 61, 20, 44];
const PILN: number[] = [10, 7, 11, 17, 18, 3, 5, 16, 8, 21, 24, 4, 15, 23, 19, 13, 12, 2, 20, 14, 22, 9, 6, 1];

function rotl(v: bigint, n: number): bigint {
  if (n === 0) return v & MASK;
  return ((v << BigInt(n)) | (v >> BigInt(64 - n))) & MASK;
}

function keccakF(st: bigint[]): void {
  const bc: bigint[] = new Array(5);
  for (let round = 0; round < 24; round++) {
    // Theta
    for (let i = 0; i < 5; i++) {
      bc[i] = st[i] ^ st[i + 5] ^ st[i + 10] ^ st[i + 15] ^ st[i + 20];
    }
    for (let i = 0; i < 5; i++) {
      const t = bc[(i + 4) % 5] ^ rotl(bc[(i + 1) % 5], 1);
      for (let j = 0; j < 25; j += 5) st[j + i] = (st[j + i] ^ t) & MASK;
    }

    // Rho + Pi
    let t = st[1];
    for (let i = 0; i < 24; i++) {
      const j = PILN[i];
      const bc0 = st[j];
      st[j] = rotl(t, ROTC[i]);
      t = bc0;
    }

    // Chi
    for (let j = 0; j < 25; j += 5) {
      for (let i = 0; i < 5; i++) bc[i] = st[j + i];
      for (let i = 0; i < 5; i++) {
        st[j + i] = (st[j + i] ^ (~bc[(i + 1) % 5] & bc[(i + 2) % 5])) & MASK;
      }
    }

    // Iota
    st[0] = (st[0] ^ RC[round]) & MASK;
  }
}

function keccak256(input: Uint8Array): Uint8Array {
  const rate = 136; // 1088-bit rate for 256-bit output
  const state: bigint[] = new Array(25).fill(0n);

  const padded = new Uint8Array(Math.ceil((input.length + 1) / rate) * rate);
  padded.set(input);
  padded[input.length] ^= 0x01;
  padded[padded.length - 1] ^= 0x80;

  for (let off = 0; off < padded.length; off += rate) {
    for (let i = 0; i < rate / 8; i++) {
      let lane = 0n;
      for (let b = 0; b < 8; b++) {
        lane |= BigInt(padded[off + i * 8 + b]) << BigInt(8 * b);
      }
      state[i] = (state[i] ^ lane) & MASK;
    }
    keccakF(state);
  }

  const out = new Uint8Array(32);
  for (let i = 0; i < 4; i++) {
    let lane = state[i];
    for (let b = 0; b < 8; b++) {
      out[i * 8 + b] = Number(lane & 0xffn);
      lane >>= 8n;
    }
  }
  return out;
}

function utf8(text: string): Uint8Array {
  return new TextEncoder().encode(text);
}

function toHex(bytes: Uint8Array): string {
  let s = "";
  for (const b of bytes) s += b.toString(16).padStart(2, "0");
  return s;
}

/** 4-byte function selector for a canonical signature. */
export function functionSelector(signature: string): string {
  return toHex(keccak256(utf8(signature)).slice(0, 4));
}

// ---------------------------------------------------------------------------
// Argument validation / normalization
// ---------------------------------------------------------------------------
function normalizeAddress(value: unknown): string {
  if (typeof value !== "string" || !/^0x[0-9a-fA-F]{40}$/.test(value)) {
    throw new AbiEncodingError("Invalid Ethereum address");
  }
  return "0x" + value.slice(2).toLowerCase();
}

function normalizeUint(value: unknown): bigint {
  if (typeof value === "boolean") throw new AbiEncodingError("quantity must be an integer");
  if (typeof value === "number") {
    if (!Number.isInteger(value) || value < 0) throw new AbiEncodingError("quantity must be a non-negative integer");
    return BigInt(value);
  }
  if (typeof value === "string" && /^[0-9]+$/.test(value)) return BigInt(value);
  if (typeof value === "bigint" && value >= 0n) return value;
  throw new AbiEncodingError("quantity must be a non-negative integer");
}

function normalizeString(value: unknown, field: string): string {
  if (typeof value !== "string") throw new AbiEncodingError(`${field} must be a string`);
  return value;
}

/** Validate + normalize args for a method; returns typed values. */
export function validateArgs(method: ChainMethod, args: unknown[]): unknown[] {
  if (!METHOD_SIGNATURES[method]) throw new AbiEncodingError(`Unsupported method: ${method}`);
  if (!Array.isArray(args)) throw new AbiEncodingError("args must be an array");

  switch (method) {
    case "registerMedicine": {
      if (args.length !== 3) throw new AbiEncodingError("registerMedicine expects (code, name, description)");
      const code = normalizeString(args[0], "code");
      if (!code.trim()) throw new AbiEncodingError("Medicine code cannot be empty");
      return [code, normalizeString(args[1], "name"), normalizeString(args[2], "description")];
    }
    case "storeBatch": {
      if (args.length !== 6) throw new AbiEncodingError("storeBatch expects (id, batchNumber, medicineCode, quantity, qrCodeValue, ipfsHash)");
      const id = normalizeString(args[0], "id");
      if (!id.trim()) throw new AbiEncodingError("Batch id cannot be empty");
      return [
        id,
        normalizeString(args[1], "batchNumber"),
        normalizeString(args[2], "medicineCode"),
        normalizeUint(args[3]),
        normalizeString(args[4], "qrCodeValue"),
        normalizeString(args[5], "ipfsHash"),
      ];
    }
    case "transferOwnership": {
      if (args.length !== 2) throw new AbiEncodingError("transferOwnership expects (batchId, newOwnerAddress)");
      const id = normalizeString(args[0], "batchId");
      if (!id.trim()) throw new AbiEncodingError("Batch id cannot be empty");
      return [id, normalizeAddress(args[1])];
    }
  }
}

// ---------------------------------------------------------------------------
// ABI encoding
// ---------------------------------------------------------------------------
function pad32(hex: string): string {
  return hex.padStart(64, "0");
}

function encodeUint(value: bigint): string {
  return pad32(value.toString(16));
}

function encodeAddress(addr: string): string {
  return pad32(addr.slice(2));
}

function encodeString(value: string): { head: string; tail: string } {
  const bytes = utf8(value);
  const lenHex = pad32(bytes.length.toString(16));
  let dataHex = "";
  for (const b of bytes) dataHex += b.toString(16).padStart(2, "0");
  const paddedLen = Math.ceil(dataHex.length / 64) * 64;
  dataHex = dataHex.padEnd(paddedLen, "0");
  return { head: "", tail: lenHex + dataHex };
}

/**
 * Encode a method call into ``0x``-prefixed calldata.
 * Throws AbiEncodingError on invalid arguments.
 */
export function encodeCall(method: ChainMethod, args: unknown[]): string {
  const normalized = validateArgs(method, args);
  const signature = METHOD_SIGNATURES[method];
  const selector = functionSelector(signature);

  const types = signature.slice(signature.indexOf("(") + 1, signature.lastIndexOf(")")).split(",");
  const headParts: string[] = [];
  const tailParts: string[] = [];
  let tailLen = 0;

  for (let i = 0; i < types.length; i++) {
    const type = types[i].trim();
    const value = normalized[i];
    if (type === "string") {
      const { tail } = encodeString(value as string);
      headParts.push(pad32((types.length * 32 + tailLen).toString(16)));
      tailParts.push(tail);
      tailLen += tail.length / 2;
    } else if (type === "uint256") {
      headParts.push(encodeUint(value as bigint));
    } else if (type === "address") {
      headParts.push(encodeAddress(value as string));
    } else {
      throw new AbiEncodingError(`Unsupported argument type: ${type}`);
    }
  }

  return "0x" + selector + headParts.join("") + tailParts.join("");
}