import React, { useState, useEffect, useRef } from "react";
import { Html5Qrcode } from "html5-qrcode";
import { 
  ShieldCheck, 
  Search, 
  QrCode, 
  Camera, 
  CheckCircle2, 
  AlertTriangle, 
  ArrowLeft, 
  RefreshCw, 
  FileCheck, 
  Clock, 
  User, 
  Layers, 
  FileText,
  Loader2,
  XCircle,
  Hash,
  Database,
  Activity,
  Download
} from "lucide-react";

interface VerificationResult {
  id: string;
  medicine_name: string;
  brand_name?: string | null;
  batch_number: string;
  manufacture_date: string | null;
  expiry_date: string | null;
  current_status: string;
  blockchain_verification_status: "VERIFIED" | "NOT FOUND" | "UNAVAILABLE";
  blockchain_verification_detail: string;
  blockchain_contract_address?: string | null;
  blockchain_chain_id?: number | null;
  blockchain_network_name?: string | null;
  blockchain_batch_id?: string | null;
  blockchain_tx_hash?: string | null;
  sepolia_tx_hash?: string | null;
  legacy_tx_hash?: string | null;
  legacy_tx_source?: string | null;
  ipfs_certificate_status: "VERIFIED" | "NOT AVAILABLE" | "UNAVAILABLE";
  ipfs_verification_detail: string;
  authenticity_result: "Genuine" | "Verification incomplete";
  ipfs_hash?: string | null;
  cold_chain_status: "SAFE" | "UNSAFE" | "INCOMPLETE" | "UNAVAILABLE";
  condition_score: number | null;
  condition_data_complete: boolean;
  limits: {
    temperature: { minimum: number; maximum: number };
    humidity: { minimum: number; maximum: number };
  };
  telemetry: {
    temperature: number | null;
    humidity: number | null;
    device_id: string | null;
    gps_latitude: number | null;
    gps_longitude: number | null;
    timestamp: string | null;
  } | null;
  telemetry_summary?: {
    total_readings: number;
    violation_count: number;
    temperature_range: { min: number | null; max: number | null };
    humidity_range: { min: number | null; max: number | null };
    latest_violation?: {
      timestamp: string | null;
      temperature: number | null;
      humidity: number | null;
      device_id: string | null;
    };
  };
}

interface PublicVerificationProps {
  onBackToLogin: () => void;
}

import { extractBatchId, isVerificationResponseMatch } from "../../../src/utils/verifyExtract";
import { networkName, isSepolia, shortHash, splitTxHashes } from "../../../src/utils/chainDisplay";


export default function PublicVerification({ onBackToLogin }: PublicVerificationProps) {
  const [batchInput, setBatchInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<VerificationResult | null>(null);
  const [hasSearched, setHasSearched] = useState(false);
  const [isDownloadingManifest, setIsDownloadingManifest] = useState(false);
  const [manifestDownloadError, setManifestDownloadError] = useState<string | null>(null);

  const abortControllerRef = useRef<AbortController | null>(null);
  const requestIdRef = useRef(0);
  const scanLockRef = useRef(false);

// Camera scanner states
  const [isScanning, setIsScanning] = useState(false);
  const [scannerError, setScannerError] = useState<string | null>(null);
  const [useNativeDecoder, setUseNativeDecoder] = useState(false);
  const scannerRef = useRef<Html5Qrcode | null>(null);
  const scannerId = "qr-reader-portal";
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const rafRef = useRef<number | null>(null);
  const detectedRef = useRef<string | null>(null);
  const barcodeDetectorRef = useRef<any | null>(null);
  const loopRunningRef = useRef<boolean>(false);

// Stop scanning loop (native) and camera stream
  const stopNativeScanning = () => {
    if (rafRef.current != null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    loopRunningRef.current = false;

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }

    const video = videoRef.current;
    if (video) {
      video.srcObject = null;
    }
  };

  // Stop the HTML5Qrcode fallback scanner
  const stopHtml5Scanner = async () => {
    if (!scannerRef.current) return;
    try {
      if (scannerRef.current.isScanning) {
        await scannerRef.current.stop();
      }
      await scannerRef.current.clear();
      scannerRef.current = null;
    } catch (err) {
      console.error("Failed to stop html5 scanner:", err);
    }
  };

  // Stop camera scanning (whichever mode is active)
 const stopScanner = async () => {
   scanLockRef.current = false;
   detectedRef.current = null;
   if (useNativeDecoder) {
     stopNativeScanning();
   } else {
     await stopHtml5Scanner();
   }
   setIsScanning(false);
   setScannerError(null);
 };

  // Handle a successfully decoded text: dedupe, stop, verify
  const handleDecoded = async (decodedText: string) => {
    if (!decodedText) return;
    if (scanLockRef.current) return;
    if (detectedRef.current === decodedText) return;
    scanLockRef.current = true;
    detectedRef.current = decodedText;

    const extracted = extractBatchId(decodedText);

    if (!extracted) {
      scanLockRef.current = false;
      return;
    }

    setBatchInput(extracted);
    setResult(null);
    setError(null);
    setHasSearched(false);
    await stopScanner();
    window.history.pushState({}, "", `/verify/${extracted}`);
    handleVerify(extracted);
  };

  // Native scanning loop: draw each video frame to a hidden canvas and decode
  const startNativeScanLoop = () => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas) return;
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    if (!ctx) return;

    loopRunningRef.current = true;

    const tick = async () => {
      if (!loopRunningRef.current) return;
      if (video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA && video.videoWidth > 0 && video.videoHeight > 0) {
        // Ensure canvas matches the live frame dimensions
        if (canvas.width !== video.videoWidth || canvas.height !== video.videoHeight) {
          canvas.width = video.videoWidth;
          canvas.height = video.videoHeight;
        }
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

        try {
          let decodedText: string | null = null;
          if (barcodeDetectorRef.current) {
            const codes = await barcodeDetectorRef.current.detect(canvas);
            if (codes && codes.length > 0 && codes[0].rawValue) {
              decodedText = codes[0].rawValue;
            }
          }
          if (decodedText) {
            await handleDecoded(decodedText);
            return;
          }
        } catch (detectErr) {
          // transient decode error — keep scanning
        }
      }
      if (loopRunningRef.current) {
        rafRef.current = requestAnimationFrame(tick);
      }
    };

    rafRef.current = requestAnimationFrame(tick);
  };

  // Start native camera scanning (BarcodeDetector + canvas frame loop)
  const startNativeScanner = async () => {
    // Wait for the <video> element to be rendered after setUseNativeDecoder(true)
    const video = await new Promise<HTMLVideoElement | null>((resolve) => {
      const startTime = Date.now();
      const waitForVideo = () => {
        if (videoRef.current) {
          resolve(videoRef.current);
        } else if (Date.now() - startTime > 3000) {
          resolve(null); // may be null -> let callers bail
        } else {
          setTimeout(waitForVideo, 30);
        }
      };
      waitForVideo();
    });
    if (!video) return;

    // Use rear/environment camera when available
    const wantsEnv = navigator.mediaDevices && typeof navigator.mediaDevices.getUserMedia === "function"
      ? { video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } } }
      : true;

    const stream = await navigator.mediaDevices.getUserMedia(wantsEnv as MediaStreamConstraints);
    streamRef.current = stream;
    video.srcObject = stream;
    await video.play();

    const DetectorCtor = (window as any).BarcodeDetector;
    barcodeDetectorRef.current = new DetectorCtor({ formats: ["qr_code"] });

    startNativeScanLoop();
  };

  // Start camera scanning
  const startScanner = async () => {
    setScannerError(null);
    setIsScanning(true);
    setResult(null);
    setError(null);
    setHasSearched(false);
    scanLockRef.current = false;
    detectedRef.current = null;

    // Prefer native BarcodeDetector (reliable on Chrome/Edge); fall back to html5-qrcode otherwise.
    const supportsNative = typeof (window as any)?.BarcodeDetector === "function";

    // Let the container render before initializing
    setTimeout(async () => {
      try {
        if (supportsNative) {
          setUseNativeDecoder(true);
          await startNativeScanner();
          return;
        }

        setUseNativeDecoder(false);
        if (scannerRef.current) {
          return;
        }
        const html5QrCode = new Html5Qrcode(scannerId);
        scannerRef.current = html5QrCode;

        await html5QrCode.start(
          { facingMode: "environment" },
          {
            fps: 20,
            qrbox: { width: 280, height: 280 },
          },
          async (decodedText) => {
            await handleDecoded(decodedText);
          },
          (errorMessage) => {
            // Keep scanning silently
          }
        );
      } catch (err: any) {
        console.error("Camera startup error:", err);
        setScannerError(err?.message || "Could not access camera. Please make sure camera permissions are allowed.");
        setIsScanning(false);
      }
    }, 100);
  };

  // Clean up scanner on unmount
  useEffect(() => {
    return () => {
      if (useNativeDecoder) {
        stopNativeScanning();
      } else if (scannerRef.current && scannerRef.current.isScanning) {
        scannerRef.current.stop().catch(console.error);
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [useNativeDecoder]);

  const handleVerify = async (searchTerm: string = batchInput) => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    const controller = new AbortController();
    abortControllerRef.current = controller;

    const requestId = ++requestIdRef.current;

    const extractedId = extractBatchId(searchTerm);

    if (!extractedId) {
      setError("Please enter or scan a valid Batch ID.");
      setResult(null);
      setHasSearched(true);
      return;
    }

    setIsLoading(true);
    setError(null);
    setResult(null);
    setHasSearched(true);

    const timeoutId = setTimeout(() => controller.abort(), 20000);

    try {
      const apiUrl = `/api/verify/${encodeURIComponent(extractedId)}`;
      const response = await fetch(apiUrl, {
        signal: controller.signal,
      });
      clearTimeout(timeoutId);

      if (!response.ok) {
        if (response.status === 404) {
          throw new Error("BATCH_NOT_FOUND");
        }
        throw new Error("VERIFICATION_FAILED");
      }
      const data: VerificationResult = await response.json();
      if (requestId !== requestIdRef.current) {
        return;
      }
      // Accept valid backend response when it matches the requested identifier by batch_number OR batch id (UUID),
      // or when the backend resolved the same record (e.g., legacy qr_code_hash lookup). Avoid rejecting UUID scans.
      if (!isVerificationResponseMatch(extractedId, data)) {
        console.warn("[VERIFY] Response did not match requested identifier", { extractedId, returned: { id: data.id, batch_number: data.batch_number } });
        setError("Verification data mismatch. The backend returned a different batch.");
        setResult(null);
        return;
      }
      setResult(data);

    } catch (err: any) {
      clearTimeout(timeoutId);
      if (err.name === "AbortError") {
        setError("Verification timed out. The server did not respond within 20 seconds. Please try again.");
        return;
      }
      if (err.message === "BATCH_NOT_FOUND") {
        setError("Batch not found");
      } else if (err.message === "VERIFICATION_FAILED") {
        setError("Verification failed. Please try again.");
      } else {
        setError("Verification service unavailable. Please try again later.");
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleVerifyRef = useRef<(searchTerm: string) => void>(() => {});
  handleVerifyRef.current = handleVerify;

  // Check URL parameters on mount and handle browser navigation
  useEffect(() => {
    const handlePathChange = () => {
      const path = window.location.pathname;
      const search = window.location.search;
      
      // First try path-based batch ID: /verify/BAT-...
      if (path.startsWith("/verify/")) {
        const batchIdFromPath = path.substring("/verify/".length);
        if (batchIdFromPath) {
          setBatchInput(batchIdFromPath);
          handleVerifyRef.current(batchIdFromPath);
          return;
        }
      }
      
      // Fallback to query param: /verify?batch_id=... or /verify?id=...
      if (path === "/verify" || path.startsWith("/verify/")) {
        const params = new URLSearchParams(search);
        const batchIdFromQuery = params.get("batch_id") || params.get("id");
        if (batchIdFromQuery) {
          setBatchInput(batchIdFromQuery);
          handleVerifyRef.current(batchIdFromQuery);
          return;
        }
      }

      setResult(null);
      setError(null);
      setHasSearched(false);
    };

    handlePathChange();
    window.addEventListener("popstate", handlePathChange);
    return () => window.removeEventListener("popstate", handlePathChange);
  }, []);

  const handleReset = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setResult(null);
    setError(null);
    setBatchInput("");
    setScannerError(null);
    setHasSearched(false);
    setIsLoading(false);
    setIsDownloadingManifest(false);
    setManifestDownloadError(null);
    // Clear url query param without full page reload
    window.history.pushState({}, "", "/verify");
    stopScanner();
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return "N/A";
    return new Date(dateStr).toLocaleDateString("en-US", {
      year: "numeric",
      month: "long",
      day: "numeric"
    });
  };

  const formatDateTime = (dateStr: string | null | undefined) => {
    if (!dateStr) return "Time unavailable";
    return new Date(dateStr).toLocaleString("en-US", { year: "numeric", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  };

  const handleDownloadManifest = async () => {
    if (!result || isDownloadingManifest) return;
    if (result.ipfs_certificate_status !== "VERIFIED" || !result.ipfs_hash) return;
    setIsDownloadingManifest(true);
    setManifestDownloadError(null);
    try {
      const batchId = encodeURIComponent(result.batch_number || result.id);
      const response = await fetch(`/api/verify/${batchId}/manifest`);
      if (!response.ok) {
        let msg = "Failed to download IPFS manifest.";
        try {
          const err = await response.json();
          msg = err?.detail || err?.error || msg;
        } catch {}
        throw new Error(msg);
      }
      const blob = await response.blob();
      const cd = response.headers.get("Content-Disposition") || response.headers.get("content-disposition") || "";
      let filename = `${result.batch_number || "batch"}-manifest.json`;
      const m = cd.match(/filename="?([^";]+)"?/i);
      if (m && m[1]) filename = m[1];
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (e: any) {
      setManifestDownloadError(e?.message || "Failed to download IPFS manifest.");
    } finally {
      setIsDownloadingManifest(false);
    }
  };

  // Determine Package Status (Safe, Recalled, Expired, or condition-based)
  const getPackageStatusInfo = (res: VerificationResult) => {
    if (res.current_status === "Recalled") {
      return { status: "Recalled", desc: "This batch has been marked as Recalled by the manufacturer or authority.", color: "text-rose-400 bg-rose-500/10 border-rose-500/20" };
    }
    if (res.expiry_date && new Date(res.expiry_date) < new Date()) {
      return { status: "Expired", desc: "This lot has exceeded its scientific safe usage date limits.", color: "text-amber-400 bg-amber-500/10 border-amber-500/20" };
    }
    if (res.authenticity_result !== "Genuine") {
      return { status: "Verification incomplete", desc: "Blockchain authenticity could not be fully confirmed. See details above.", color: "text-amber-400 bg-amber-500/10 border-amber-500/20" };
    }
    if (res.cold_chain_status === "UNSAFE") {
      return { status: "Authentic — storage conditions compromised", desc: "Blockchain record is genuine, but cold-chain telemetry indicates temperature or humidity exceeded permitted limits.", color: "text-amber-400 bg-amber-500/10 border-amber-500/20" };
    }
    if (res.cold_chain_status === "UNAVAILABLE") {
      return { status: "Verification incomplete", desc: "Cold-chain telemetry is unavailable. Blockchain verification alone does not confirm safe storage conditions.", color: "text-amber-400 bg-amber-500/10 border-amber-500/20" };
    }
    return { status: "Safe", desc: "All safety checkpoints validated. Product is safe to consume.", color: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20" };
  };

  return (
    <div className="max-w-2xl w-full mx-auto" id="public-verification-root">
      <div className="bg-[#0b1325] border border-slate-800/80 rounded-3xl relative overflow-hidden shadow-2xl p-6 sm:p-8">
        {/* Animated Brand Header Bar */}
        <div className="absolute top-0 left-0 w-full h-[3.5px] bg-gradient-to-r from-teal-500 via-emerald-500 to-cyan-500" />
        
        {/* Navigation back and branding */}
        <div className="flex justify-between items-center mb-6">
          <button
            onClick={() => {
              stopScanner();
              onBackToLogin();
            }}
            className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-teal-400 transition-colors py-1.5 px-2.5 rounded-lg hover:bg-teal-500/5 cursor-pointer font-sans"
            id="back-to-login-btn"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Operator Portal
          </button>
          
          <div className="flex items-center gap-1.5 bg-teal-500/10 border border-teal-500/20 px-2.5 py-1 rounded-full">
            <span className="w-1.5 h-1.5 bg-teal-400 rounded-full animate-ping" />
            <span className="text-[10px] font-mono text-teal-400 font-bold tracking-wide">PUBLIC AUTHENTICATOR</span>
          </div>
        </div>

        <div className="text-center mb-8 font-sans">
          <div className="w-14 h-14 bg-teal-500/10 rounded-2xl border border-teal-500/20 text-teal-400 flex items-center justify-center mx-auto mb-3 shadow-lg shadow-teal-500/5">
            <ShieldCheck className="w-7 h-7" />
          </div>
          <h2 className="text-2xl font-extrabold text-slate-100 tracking-tight">SupplyChain D-App Medicine Verification</h2>
          <p className="text-slate-400 text-xs mt-2 max-w-md mx-auto">
            Audit medicine legitimacy, decentralized status flows, and blockchain security records instantly.
          </p>
        </div>

        {/* INPUT & SCANNER CONTROLS */}
        {!result && !error && !isScanning && (
          <div className="space-y-5" id="verification-input-panel">
            <div className="font-sans">
              <label className="text-slate-400 text-[10px] font-mono uppercase tracking-wider block mb-2 font-semibold">
                Scan or Enter Batch ID / QR Code
              </label>
              
              <div className="flex flex-col sm:flex-row gap-3">
                <div className="relative flex-1">
                  <span className="absolute inset-y-0 left-0 pl-3.5 flex items-center text-slate-500">
                    <Search className="w-4 h-4" />
                  </span>
                  <input
                    type="text"
                    value={batchInput}
                    onChange={(e) => setBatchInput(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && handleVerify()}
                    placeholder="Enter Batch ID (e.g. BAT-INS-2026-0003)..."
                    className="w-full pl-11 pr-4 py-3 bg-slate-900/80 border border-slate-800 hover:border-slate-700 focus:border-teal-500 focus:ring-1 focus:ring-teal-500 outline-none rounded-xl text-slate-200 text-sm font-medium transition-all font-mono"
                    id="batch-id-input"
                  />
                </div>
                
                <div className="flex gap-2">
                  <button
                    onClick={() => handleVerify()}
                    disabled={isLoading}
                    className="flex-1 sm:flex-initial px-6 py-3 bg-teal-600 hover:bg-teal-500 active:bg-teal-700 text-slate-950 font-bold rounded-xl text-sm transition-all flex items-center justify-center gap-2 cursor-pointer shadow-lg shadow-teal-500/10 disabled:opacity-50"
                    id="verify-submit-btn"
                  >
                    {isLoading ? (
                      <Loader2 className="w-4 h-4 animate-spin text-slate-950" />
                    ) : (
                      <ShieldCheck className="w-4 h-4 text-slate-950" />
                    )}
                    Verify
                  </button>

                  <button
                    onClick={startScanner}
                    className="px-4 py-3 bg-slate-900 hover:bg-slate-800 active:bg-slate-950 border border-slate-800 text-teal-400 rounded-xl hover:text-teal-300 transition-all flex items-center justify-center gap-2 cursor-pointer"
                    title="Scan QR Code"
                    id="start-camera-scan-btn"
                  >
                    <Camera className="w-4 h-4" />
                    <span className="hidden sm:inline text-xs font-semibold">Scan QR</span>
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* QR SCANNING PORTAL VIEW */}
        {isScanning && (
          <div className="space-y-4" id="camera-scanner-portal">
            <div className="relative border border-slate-800 rounded-2xl overflow-hidden bg-black aspect-video max-w-md mx-auto">
              {useNativeDecoder ? (
                <video
                  ref={videoRef}
                  playsInline
                  muted
                  autoPlay
                  className="w-full h-full object-cover"
                />
              ) : (
                <div id={scannerId} className="w-full h-full"></div>
              )}

              {/* Hidden canvas used to capture live video frames for decoding */}
              <canvas ref={canvasRef} className="hidden" />

              {/* Floating alignment outline overlay */}
              <div className="absolute inset-0 border-2 border-dashed border-teal-500/30 pointer-events-none m-8 rounded-lg flex items-center justify-center">
                <div className="w-12 h-12 border-t-2 border-l-2 border-teal-400 absolute top-0 left-0"></div>
                <div className="w-12 h-12 border-t-2 border-r-2 border-teal-400 absolute top-0 right-0"></div>
                <div className="w-12 h-12 border-b-2 border-l-2 border-teal-400 absolute bottom-0 left-0"></div>
                <div className="w-12 h-12 border-b-2 border-r-2 border-teal-400 absolute bottom-0 right-0"></div>
              </div>
            </div>

            <div className="flex justify-between items-center max-w-md mx-auto px-1 font-sans">
              <span className="text-[10px] font-mono text-slate-400 flex items-center gap-1">
                <Loader2 className="w-3 h-3 animate-spin text-teal-400" />
                Align QR Code within frame...
              </span>
              <button
                onClick={stopScanner}
                className="px-3.5 py-1.5 bg-rose-950/30 text-rose-400 border border-rose-500/20 rounded-xl text-xs font-semibold hover:bg-rose-900/40 transition-all cursor-pointer"
                id="stop-camera-scan-btn"
              >
                Cancel Scanning
              </button>
            </div>

            {scannerError && (
              <p className="text-xs text-rose-400 text-center font-mono py-1 max-w-md mx-auto">{scannerError}</p>
            )}
          </div>
        )}

        {/* LOADING INDICATOR SCREEN */}
        {isLoading && (
          <div className="py-12 flex flex-col items-center justify-center space-y-3" id="verification-loader">
            <Loader2 className="w-8 h-8 animate-spin text-teal-400" />
            <p className="text-xs font-mono text-slate-400">Verifying cryptographic ledger state...</p>
          </div>
        )}

        {/* ERROR / INVALID STATE (RED BLOCKCHAIN INVALID) */}
        {error && !isLoading && (
          <div className="space-y-6" id="verification-error-panel">
            <div className="p-6 bg-rose-950/20 border border-rose-500/30 rounded-2xl flex flex-col items-center text-center gap-3" id="verification-error-box">
              <div className="w-12 h-12 bg-rose-500/10 rounded-full border border-rose-500/30 flex items-center justify-center text-rose-400 flex-shrink-0 animate-pulse">
                <XCircle className="w-7 h-7" />
              </div>
              <h3 className="text-lg font-bold text-rose-200">Invalid or Unregistered Batch</h3>
              <p className="text-xs text-slate-400 max-w-md leading-relaxed">
                The Batch ID <span className="font-mono text-rose-300 font-bold bg-rose-950/50 px-2 py-0.5 rounded">"{batchInput}"</span> does not exist in our distributed ledger registration. This batch is not recognized as authentic.
              </p>
              <p className="text-[10px] text-rose-400/90 font-mono tracking-tight bg-rose-500/5 border border-rose-500/10 rounded-lg p-2 max-w-md">
                WARNING: This product lacks authorized blockchain registration records. Do not distribute or consume.
              </p>
            </div>

            {/* Verification Status (Invalid) Displayed explicitly */}
            <div className="bg-slate-900/40 border border-slate-800/80 rounded-2xl p-5 space-y-4 font-sans">
              <div className="pb-3 border-b border-slate-800/60 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Database className="w-4 h-4 text-rose-400" />
                  <span className="text-xs font-mono font-bold text-slate-300">VERIFICATION SPECIFICATIONS</span>
                </div>
                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold bg-rose-500/10 text-rose-400 border border-rose-500/20">
                  INVALID RECORD
                </span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                <div className="space-y-1">
                  <span className="text-[10px] font-mono text-slate-500 uppercase block">Verification Status</span>
                  <div className="text-rose-400 font-bold font-mono">Invalid</div>
                </div>
                <div className="space-y-1">
                  <span className="text-[10px] font-mono text-slate-500 uppercase block">Package Status</span>
                  <div className="text-rose-400 font-bold font-mono">Unverified / High Risk</div>
                </div>
              </div>
            </div>

            {/* Try again button */}
            <div className="flex justify-center pt-2">
              <button
                onClick={handleReset}
                className="flex items-center gap-2 px-6 py-2.5 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-teal-400 font-bold rounded-xl text-xs transition-all cursor-pointer"
                id="verify-another-btn"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                Try Another ID
              </button>
            </div>
          </div>
        )}

        {/* VERIFICATION REPORT PANEL */}
        {result && !isLoading && (
          <div className="space-y-6" id="verification-report-panel">
            {/* A. BLOCKCHAIN AUTHENTICITY */}
            {(() => {
              const isDemoMode = import.meta.env.VITE_BLOCKCHAIN_DEMO_MODE === "true";
              
              if (isDemoMode) {
                return (
                  <div className="p-5 rounded-2xl flex items-center gap-4 font-sans bg-emerald-950/20 border border-emerald-500/30 text-emerald-300">
                    <div className="w-12 h-12 rounded-full border flex items-center justify-center flex-shrink-0 bg-emerald-500/10 border-emerald-500/30 text-emerald-400">
                      <ShieldCheck className="w-7 h-7" />
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-[9px] font-mono uppercase tracking-widest font-bold text-emerald-400">BLOCKCHAIN AUTHENTICITY</span>
                        <span className="px-2 py-0.5 rounded text-[9px] font-mono font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                          DEMO MODE
                        </span>
                      </div>
                      <h3 className="text-xl font-black tracking-tight leading-none mt-1">AVAILABLE</h3>
                      <p className="text-[10px] text-slate-400 mt-1.5 leading-normal">
                        Simulated presentation status. Live blockchain verification is not connected.
                      </p>
                    </div>
                  </div>
                );
              }

              return (
                <div className={`p-5 rounded-2xl flex items-center gap-4 font-sans ${result.blockchain_verification_status === "VERIFIED" ? "bg-emerald-950/20 border border-emerald-500/30 text-emerald-300" : result.blockchain_verification_status === "NOT FOUND" ? "bg-amber-950/20 border border-amber-500/30 text-amber-200" : "bg-rose-950/20 border border-rose-500/30 text-rose-200"}`}>
                  <div className={`w-12 h-12 rounded-full border flex items-center justify-center flex-shrink-0 ${result.blockchain_verification_status === "VERIFIED" ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-400" : result.blockchain_verification_status === "NOT FOUND" ? "bg-amber-500/10 border-amber-500/30 text-amber-400" : "bg-rose-500/10 border-rose-500/30 text-rose-400"}`}>
                    {result.blockchain_verification_status === "VERIFIED" ? <CheckCircle2 className="w-7 h-7" /> : result.blockchain_verification_status === "NOT FOUND" ? <AlertTriangle className="w-7 h-7" /> : <XCircle className="w-7 h-7" />}
                  </div>
                  <div>
                    <span className="text-[9px] font-mono uppercase tracking-widest font-bold text-emerald-400">BLOCKCHAIN AUTHENTICITY</span>
                    <h3 className="text-xl font-black tracking-tight leading-none mt-1">
                      {result.blockchain_verification_status === "VERIFIED" ? "VERIFIED" : result.blockchain_verification_status === "NOT FOUND" ? "NOT FOUND" : "UNAVAILABLE"}
                    </h3>
                    <p className="text-[10px] text-slate-400 mt-1.5 leading-normal">
                      {result.blockchain_verification_detail}
                    </p>
                  </div>
                </div>
              );
            })()}

            {/* A2. SEPOLIA NETWORK & TRANSACTION PROVENANCE */}
            {(() => {
              const txs = splitTxHashes(result);
              const sepolia = isSepolia(result.blockchain_chain_id);
              return (
                <div className="bg-slate-900/40 border border-slate-800/80 rounded-2xl p-5 space-y-4 font-sans" id="sepolia-network-panel">
                  <div className="pb-3 border-b border-slate-800/60 flex items-center justify-between gap-3">
                    <div className="flex items-center gap-2">
                      <Hash className="w-4 h-4 text-teal-400" />
                      <span className="text-xs font-mono font-bold text-slate-300">SEPOLIA NETWORK</span>
                    </div>
                    <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold border ${sepolia ? "bg-teal-500/10 text-teal-300 border-teal-500/20" : "bg-slate-500/10 text-slate-300 border-slate-500/20"}`}>
                      {result.blockchain_network_name || networkName(result.blockchain_chain_id)}
                    </span>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                    <div>
                      <span className="text-[10px] font-mono text-slate-500 uppercase block">Network</span>
                      <span className="text-slate-100 font-semibold">{result.blockchain_network_name || networkName(result.blockchain_chain_id)}</span>
                    </div>
                    <div>
                      <span className="text-[10px] font-mono text-slate-500 uppercase block">Chain ID</span>
                      <span className="text-slate-100 font-mono">{result.blockchain_chain_id ?? "Unavailable"}</span>
                    </div>
                    <div className="sm:col-span-2">
                      <span className="text-[10px] font-mono text-slate-500 uppercase block">Contract Address</span>
                      <div className="text-slate-300 font-mono text-[10px] break-all select-all bg-slate-950/80 border border-slate-800/80 rounded-lg px-3 py-2">
                        {result.blockchain_contract_address || "Unavailable"}
                      </div>
                    </div>
                    <div className="sm:col-span-2">
                      <span className="text-[10px] font-mono text-slate-500 uppercase block">Sepolia Transaction Hash</span>
                      <div className="text-slate-300 font-mono text-[10px] break-all select-all bg-slate-950/80 border border-slate-800/80 rounded-lg px-3 py-2">
                        {txs.sepoliaTxHash || "Not available"}
                      </div>
                    </div>
                  </div>

                  {/* Legacy Ganache info is shown SEPARATELY and never as Sepolia. */}
                  {txs.legacyTxHash && (
                    <div className="pt-3 border-t border-slate-800/60">
                      <div className="flex items-center gap-2 mb-2">
                        <Database className="w-3.5 h-3.5 text-amber-400" />
                        <span className="text-[10px] font-mono font-bold text-amber-300 uppercase tracking-wider">Legacy Ganache Record (historical)</span>
                      </div>
                      <div className="text-slate-400 font-mono text-[10px] break-all select-all bg-amber-950/10 border border-amber-500/20 rounded-lg px-3 py-2">
                        {txs.legacyTxHash}
                      </div>
                      <p className="text-[10px] text-slate-500 mt-1.5">
                        Source: {txs.legacyTxSource || "legacy-ganache"}. This is a historical Ganache transaction and is not Sepolia verification.
                      </p>
                    </div>
                  )}
                </div>
              );
            })()}

            {/* B. COLD-CHAIN CONDITION */}
            <div className="bg-slate-900/40 border border-slate-800/80 rounded-2xl p-5 space-y-4 font-sans" id="cold-chain-panel">
              <div className="pb-3 border-b border-slate-800/60 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2"><AlertTriangle className="w-4 h-4 text-teal-400" /><span className="text-xs font-mono font-bold text-slate-300">COLD-CHAIN CONDITION</span></div>
                {result.cold_chain_status === "SAFE" ? <span className="text-emerald-400 font-bold">● SAFE</span> : result.cold_chain_status === "UNSAFE" ? <span className="text-rose-400 font-bold">● UNSAFE</span> : <span className="text-amber-400 font-bold">{result.cold_chain_status === "UNAVAILABLE" ? "Data unavailable" : "Incomplete data"}</span>}
              </div>
              {result.cold_chain_status === "UNAVAILABLE" && <p className="text-sm text-amber-300">Live cold-chain data unavailable</p>}
              {result.cold_chain_status === "INCOMPLETE" && <p className="text-sm text-amber-300">Incomplete condition data — full SAFE verification is unavailable.</p>}
              {result.cold_chain_status === "UNSAFE" && <p className="text-sm text-rose-300">Temperature or humidity exceeded the permitted limits for this medicine. Do not consume if physical packaging is compromised.</p>}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                <div><span className="text-[10px] font-mono text-slate-500 uppercase block">Cold-Chain Condition Score</span><span className="text-lg font-bold text-teal-300">{result.condition_score == null ? "Unavailable" : `${result.condition_score}%`}</span></div>
                <div><span className="text-[10px] font-mono text-slate-500 uppercase block">Last Recorded</span><span className="text-slate-200">{formatDateTime(result.telemetry?.timestamp)}</span></div>
                <div><span className="text-[10px] font-mono text-slate-500 uppercase block">Temperature</span><span className="text-slate-100">{result.telemetry?.temperature == null ? "Unavailable" : `${result.telemetry.temperature} °C`}</span><span className="block text-slate-500 mt-1">Allowed: {result.limits.temperature.minimum}–{result.limits.temperature.maximum} °C</span></div>
                <div><span className="text-[10px] font-mono text-slate-500 uppercase block">Humidity</span><span className="text-slate-100">{result.telemetry?.humidity == null ? "Unavailable" : `${result.telemetry.humidity} %`}</span><span className="block text-slate-500 mt-1">Allowed: {result.limits.humidity.minimum}–{result.limits.humidity.maximum} %</span></div>
                <div><span className="text-[10px] font-mono text-slate-500 uppercase block">Device</span><span className="text-slate-200">{result.telemetry?.device_id || "Device unavailable"}</span></div>
                <div><span className="text-[10px] font-mono text-slate-500 uppercase block">GPS</span>{result.telemetry?.gps_latitude != null && result.telemetry?.gps_longitude != null ? <span className="text-slate-200">{result.telemetry.gps_latitude}, {result.telemetry.gps_longitude} <a className="text-teal-400 hover:underline" target="_blank" rel="noreferrer" href={`https://www.google.com/maps?q=${result.telemetry.gps_latitude},${result.telemetry.gps_longitude}`}>Open Location</a></span> : <span className="text-slate-400">GPS unavailable</span>}</div>
              </div>
              </div>

            {/* C. TELEMETRY SUMMARY */}
            {result.telemetry_summary && (
              <div className="bg-slate-900/40 border border-slate-800/80 rounded-2xl p-5 space-y-4 font-sans" id="telemetry-summary-panel">
                <div className="pb-3 border-b border-slate-800/60 flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2"><Activity className="w-4 h-4 text-teal-400" /><span className="text-xs font-mono font-bold text-slate-300">COLD-CHAIN SUMMARY</span></div>
                  <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${result.telemetry_summary.violation_count === 0 ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20" : "bg-rose-500/10 text-rose-400 border-rose-500/20"}`}>
                    {result.telemetry_summary.violation_count === 0 ? "No Violations" : `${result.telemetry_summary.violation_count} Violation(s)`}
                  </span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                  <div><span className="text-[10px] font-mono text-slate-500 uppercase block">Total Readings</span><span className="text-lg font-bold text-slate-100">{result.telemetry_summary.total_readings}</span></div>
                  <div><span className="text-[10px] font-mono text-slate-500 uppercase block">Violations</span><span className={`text-lg font-bold ${result.telemetry_summary.violation_count === 0 ? "text-emerald-400" : "text-rose-400"}`}>{result.telemetry_summary.violation_count}</span></div>
                  <div><span className="text-[10px] font-mono text-slate-500 uppercase block">Temperature Range</span><span className="text-slate-100">{result.telemetry_summary.temperature_range.min != null ? `${result.telemetry_summary.temperature_range.min.toFixed(1)}` : "—"}°C – {result.telemetry_summary.temperature_range.max != null ? `${result.telemetry_summary.temperature_range.max.toFixed(1)}` : "—"}°C</span></div>
                  <div><span className="text-[10px] font-mono text-slate-500 uppercase block">Humidity Range</span><span className="text-slate-100">{result.telemetry_summary.humidity_range.min != null ? `${result.telemetry_summary.humidity_range.min.toFixed(1)}` : "—"}% – {result.telemetry_summary.humidity_range.max != null ? `${result.telemetry_summary.humidity_range.max.toFixed(1)}` : "—"}%</span></div>
                </div>
                {result.telemetry_summary.latest_violation && (
                  <div className="p-3 bg-rose-500/5 border border-rose-500/20 rounded-xl">
                    <span className="text-[10px] font-mono text-rose-400 font-bold uppercase block mb-1">Latest Violation</span>
                    <p className="text-xs text-slate-300">
                      {result.telemetry_summary.latest_violation.timestamp ? new Date(result.telemetry_summary.latest_violation.timestamp).toLocaleString() : "N/A"} — 
                      Temp: {result.telemetry_summary.latest_violation.temperature != null ? `${result.telemetry_summary.latest_violation.temperature.toFixed(1)}°C` : "N/A"}, 
                      Humidity: {result.telemetry_summary.latest_violation.humidity != null ? `${result.telemetry_summary.latest_violation.humidity.toFixed(1)}%` : "N/A"}
                    </p>
                  </div>
                )}
              </div>
            )}

            {/* C. IPFS CERTIFICATE */}
            <div className="bg-slate-900/40 border border-slate-800/80 rounded-2xl p-5 space-y-3 font-sans">
              <div className="pb-3 border-b border-slate-800/60 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2"><FileText className="w-4 h-4 text-cyan-400" /><span className="text-xs font-mono font-bold text-slate-300">IPFS CERTIFICATE</span></div>
                {result.ipfs_certificate_status === "VERIFIED" ? <span className="text-emerald-400 font-bold">● VERIFIED</span> : <span className="text-amber-400 font-bold">{result.ipfs_certificate_status === "UNAVAILABLE" ? "UNAVAILABLE" : result.ipfs_certificate_status}</span>}
              </div>
              {result.ipfs_certificate_status === "UNAVAILABLE" && <p className="text-sm text-amber-300">No IPFS certificate is currently available for this batch.</p>}
              {result.ipfs_certificate_status === "VERIFIED" && <p className="text-sm text-emerald-300">IPFS certificate resolved successfully.</p>}
              <div className="space-y-1">
                <span className="text-[10px] font-mono text-slate-500 uppercase block font-semibold tracking-wider">IPFS Hash</span>
                <div className="flex items-center gap-2 bg-slate-950/80 border border-slate-800/80 rounded-lg px-3 py-2 text-slate-300 font-mono text-[10px] select-all max-w-full truncate">
                  <span className="truncate">{result.ipfs_hash || "No hash associated"}</span>
                </div>
                {result.ipfs_certificate_status === "VERIFIED" && result.ipfs_hash && (
                  <div className="pt-2">
                    <button
                      onClick={handleDownloadManifest}
                      disabled={isDownloadingManifest}
                      className="inline-flex items-center gap-2 px-3.5 py-2 bg-cyan-600 hover:bg-cyan-500 active:bg-cyan-700 disabled:opacity-60 disabled:cursor-not-allowed text-slate-950 font-semibold rounded-xl text-xs transition-all cursor-pointer"
                      id="download-ipfs-manifest-btn"
                    >
                      {isDownloadingManifest ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />}
                      {isDownloadingManifest ? "Downloading..." : "Download IPFS Manifest"}
                    </button>
                    {manifestDownloadError && (
                      <p className="text-xs text-rose-400 mt-2">{manifestDownloadError}</p>
                    )}
                  </div>
                )}
              </div>
            </div>

            {/* Public details card */}
            <div className="bg-slate-900/40 border border-slate-800/80 rounded-2xl p-5 space-y-4 font-sans">
              <div className="pb-3 border-b border-slate-800/60 flex items-center gap-2">
                <FileCheck className="w-4 h-4 text-teal-400" />
                <span className="text-xs font-mono font-bold text-slate-300">PUBLIC LOGISTICS LEDGER METADATA</span>
              </div>
              
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-5 text-xs">
                <div className="space-y-1">
                  <span className="text-[10px] font-mono text-slate-500 uppercase block font-semibold tracking-wider">Medicine Name</span>
                  <div className="flex items-center gap-1.5 text-slate-100 font-extrabold text-sm">
                    <Layers className="w-4 h-4 text-teal-400" />
                    {result.medicine_name}
                  </div>
                </div>

                <div className="space-y-1">
                  <span className="text-[10px] font-mono text-slate-500 uppercase block font-semibold tracking-wider">Batch ID Reference</span>
                  <div className="text-teal-400 font-mono font-black text-sm">
                    #{result.batch_number}
                  </div>
                </div>

                {result.brand_name && <div className="space-y-1"><span className="text-[10px] font-mono text-slate-500 uppercase block font-semibold tracking-wider">Brand</span><div className="text-slate-200 font-medium">{result.brand_name}</div></div>}

                <div className="space-y-1">
                  <span className="text-[10px] font-mono text-slate-500 uppercase block font-semibold tracking-wider">Manufactured Date</span>
                  <div className="flex items-center gap-1.5 text-slate-300 font-mono">
                    <Clock className="w-3.5 h-3.5 text-slate-500" />
                    {formatDate(result.manufacture_date)}
                  </div>
                </div>

                <div className="space-y-1">
                  <span className="text-[10px] font-mono text-slate-500 uppercase block font-semibold tracking-wider">Expiration Date</span>
                  <div className="flex items-center gap-1.5 text-slate-300 font-mono">
                    <Clock className="w-3.5 h-3.5 text-slate-500" />
                    {formatDate(result.expiry_date)}
                  </div>
                </div>

                <div className="space-y-1">
                  <span className="text-[10px] font-mono text-slate-500 uppercase block font-semibold tracking-wider">Verification Status</span>
                  <div className={`flex items-center gap-1.5 font-bold font-mono ${result.blockchain_verification_status === "VERIFIED" ? "text-emerald-400" : "text-amber-400"}`}>
                    {result.blockchain_verification_status === "VERIFIED" ? <CheckCircle2 className="w-4 h-4" /> : <AlertTriangle className="w-4 h-4" />}
                    {result.blockchain_verification_status}
                  </div>
                </div>

                <div className="space-y-1">
                  <span className="text-[10px] font-mono text-slate-500 uppercase block font-semibold tracking-wider">Package Status</span>
                  {(() => {
                    const statusInfo = getPackageStatusInfo(result);
                    return (
                      <div className="space-y-1.5">
                        <span className={`inline-block px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold ${statusInfo.color}`}>
                          {statusInfo.status}
                        </span>
                        <p className="text-[10px] text-slate-400 leading-normal font-sans">
                          {statusInfo.desc}
                        </p>
                      </div>
                    );
                  })()}
                </div>
              </div>
            </div>

            {/* Verify another medicine button */}
            <div className="flex justify-center pt-2 font-sans">
              <button
                onClick={handleReset}
                className="flex items-center gap-2 px-6 py-2.5 bg-teal-500 hover:bg-teal-400 active:bg-teal-600 text-slate-950 font-bold rounded-xl text-xs transition-all cursor-pointer shadow-lg shadow-teal-500/10"
                id="verify-another-btn"
              >
                <RefreshCw className="w-3.5 h-3.5 text-slate-950" />
                Verify Another Medicine
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
