// Minimal static file server for the built PharmaTrack SPA.
// Serves ./dist with SPA history fallback so client-side routing
// (window.history.replaceState + window.location.pathname) works in E2E.
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DIST_DIR = path.resolve(__dirname, "..", "..", "dist");
const PORT = Number(process.env.E2E_PORT || 4173);
const HOST = "127.0.0.1";

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".gif": "image/gif",
  ".ico": "image/x-icon",
  ".woff": "font/woff",
  ".woff2": "font/woff2",
  ".map": "application/json; charset=utf-8",
  ".wasm": "application/wasm",
};

if (!fs.existsSync(path.join(DIST_DIR, "index.html"))) {
  console.error(
    `[serve-dist] Missing ${path.join(DIST_DIR, "index.html")}. Run "npx vite build" first.`
  );
  process.exit(1);
}

function sendFile(res, filePath) {
  const ext = path.extname(filePath).toLowerCase();
  const type = MIME[ext] || "application/octet-stream";
  fs.readFile(filePath, (err, data) => {
    if (err) {
      res.writeHead(404, { "Content-Type": "text/plain" });
      res.end("Not found");
      return;
    }
    res.writeHead(200, { "Content-Type": type, "Cache-Control": "no-store" });
    res.end(data);
  });
}

const server = http.createServer((req, res) => {
  const urlPath = decodeURIComponent((req.url || "/").split("?")[0]);
  // Never serve API from here; the E2E suite intercepts /api via Playwright routing.
  const safeRel = path.normalize(urlPath).replace(/^(\.\.[/\\])+/, "");
  let filePath = path.join(DIST_DIR, safeRel);

  if (!filePath.startsWith(DIST_DIR)) {
    res.writeHead(403);
    res.end("Forbidden");
    return;
  }

  fs.stat(filePath, (err, stat) => {
    if (!err && stat.isFile()) {
      sendFile(res, filePath);
      return;
    }
    // SPA fallback: unknown routes -> index.html
    sendFile(res, path.join(DIST_DIR, "index.html"));
  });
});

server.listen(PORT, HOST, () => {
  console.log(`[serve-dist] http://${HOST}:${PORT} -> ${DIST_DIR}`);
});