import http from "node:http";
import fs from "node:fs";
import path from "node:path";

const args = process.argv.slice(2);
const dirIdx = args.indexOf("--dir");
const portIdx = args.indexOf("--port");
const rootDir = path.resolve(dirIdx !== -1 ? args[dirIdx + 1] : ".");
const port = Number(portIdx !== -1 ? args[portIdx + 1] : 4173);

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".json": "application/json",
};

const server = http.createServer((req, res) => {
  const urlPath = (req.url || "/").split("?")[0];
  if (urlPath === "/" && !fs.existsSync(path.join(rootDir, "index.html"))) {
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    res.end(
      `<!DOCTYPE html><html><body style="font-family:system-ui;padding:32px;background:#F2F6F4;color:#102D2B">` +
        `<h1>RouteVana 2.0 Web Portal</h1><ul>` +
        `<li><a href="/operator_dashboard/">RouteVana Fleet (Operator Dashboard)</a></li>` +
        `<li><a href="/city_dashboard/">RouteVana City (Smart-City Dashboard)</a></li>` +
        `</ul></body></html>`
    );
    return;
  }
  const relPath = urlPath === "/" ? "index.html" : urlPath.replace(/^\/+/, "");
  let filePath = path.resolve(rootDir, relPath);
  if (filePath.startsWith(rootDir) && fs.existsSync(filePath) && fs.statSync(filePath).isDirectory()) {
    filePath = path.join(filePath, "index.html");
  }
  if (!filePath.startsWith(rootDir) || !fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
    res.writeHead(404, { "Content-Type": "text/plain" });
    res.end("Not Found");
    return;
  }
  const ext = path.extname(filePath).toLowerCase();
  res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
  fs.createReadStream(filePath).pipe(res);
});

server.listen(port, "127.0.0.1", () => {
  console.log(`Serving ${rootDir} at http://127.0.0.1:${port}`);
});
