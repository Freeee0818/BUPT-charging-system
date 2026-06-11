import { createReadStream, existsSync, statSync } from 'node:fs'
import { createServer } from 'node:http'
import { extname, join, normalize, resolve } from 'node:path'

const host = process.env.FRONTEND_HOST || '127.0.0.1'
const port = Number(process.env.FRONTEND_PORT || 5173)
const distDir = resolve(process.cwd(), 'dist')

const contentTypes = {
  '.css': 'text/css; charset=utf-8',
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
}

function sendFile(response, filePath) {
  response.writeHead(200, {
    'Content-Type': contentTypes[extname(filePath)] || 'application/octet-stream',
  })
  createReadStream(filePath).pipe(response)
}

function resolveRequestPath(urlPath) {
  const decodedPath = decodeURIComponent(urlPath.split('?')[0])
  const safePath = normalize(decodedPath).replace(/^(\.\.[/\\])+/, '')
  const candidate = join(distDir, safePath)
  if (!candidate.startsWith(distDir)) {
    return join(distDir, 'index.html')
  }
  if (existsSync(candidate) && statSync(candidate).isFile()) {
    return candidate
  }
  return join(distDir, 'index.html')
}

if (!existsSync(join(distDir, 'index.html'))) {
  console.error(`Frontend dist not found: ${distDir}`)
  console.error('Please run npm run build in charging-system-frontend first.')
  process.exit(1)
}

createServer((request, response) => {
  sendFile(response, resolveRequestPath(request.url || '/'))
}).listen(port, host, () => {
  console.log(`Frontend static server listening on http://${host}:${port}`)
})
