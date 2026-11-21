import express from 'express';
import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';
import { spawn } from 'child_process';
import { createServer as createViteServer } from 'vite';
import { createProxyMiddleware } from 'http-proxy-middleware';
import net from 'node:net';

// Robustly support both ESM (tsx dev) and CJS (esbuild production bundle) environments
const getDirname = () => {
  try {
    return path.dirname(fileURLToPath(import.meta.url));
  } catch {
    return __dirname;
  }
};

const dirname = getDirname();

async function startServer() {
  const app = express();
  const PORT = 3000;

  const isPortInUse = (port: number) => new Promise((resolve) => {
    const server = net.createServer();
    server.once('error', () => resolve(true));
    server.once('listening', () => {
      server.close();
      resolve(false);
    });
    server.listen(port, '127.0.0.1');
  });

  const backendPort = 8002;
  if (!(await isPortInUse(backendPort))) {
    console.log(`Spawning Python FastAPI backend on port ${backendPort}...`);
    const pythonProcess = spawn('python', [
      '-m',
      'uvicorn',
      'backend.main:app',
      '--host',
      '127.0.0.1',
      '--port',
      String(backendPort)
    ], {
      stdio: 'inherit'
    });

    pythonProcess.on('error', (err) => {
      console.error('Failed to start Python backend:', err);
    });

    pythonProcess.on('exit', (code) => {
      console.log(`Python backend exited with code ${code}`);
    });

    const cleanup = () => {
      console.log('Cleaning up Python backend process...');
      pythonProcess.kill('SIGTERM');
    };
    process.on('exit', cleanup);
    process.on('SIGINT', () => {
      cleanup();
      process.exit(0);
    });
    process.on('SIGTERM', () => {
      cleanup();
      process.exit(0);
    });
  } else {
    console.log(`Backend already running on port ${backendPort}, skipping spawn.`);
  }

  // Setup proxy middleware for API routes
  const apiProxy = createProxyMiddleware({
    target: `http://127.0.0.1:${backendPort}`,
    changeOrigin: true,
    ws: true,
    pathFilter: ['/api'],
    logger: console
  });

  app.use(apiProxy);

  // Vite middleware setup
  if (process.env.NODE_ENV !== 'production') {
    console.log('Starting in development mode with Vite middleware...');
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    
    // Explicitly serve and transform index.html for any /verify/* route in dev mode
    app.get('/verify/*', async (req, res, next) => {
      try {
        const url = req.originalUrl;
        let html = fs.readFileSync(path.join(process.cwd(), 'index.html'), 'utf-8');
        html = await vite.transformIndexHtml(url, html);
        res.status(200).set({ 'Content-Type': 'text/html' }).end(html);
      } catch (e) {
        next(e);
      }
    });

    app.use(vite.middlewares);
  } else {
    console.log('Starting in production mode...');
    const distPath = path.join(process.cwd(), 'dist');
    app.use(express.static(distPath));
    app.get('*', (req, res) => {
      res.sendFile(path.join(distPath, 'index.html'));
    });
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`Server running on http://0.0.0.0:${PORT}`);
  });
}

startServer().catch((err) => {
  console.error('Failed to start server:', err);
});
