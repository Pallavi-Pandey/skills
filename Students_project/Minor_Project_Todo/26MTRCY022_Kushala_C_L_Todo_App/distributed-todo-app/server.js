const http = require('node:http');
const path = require('node:path');
const fs = require('node:fs/promises');
const { randomUUID } = require('node:crypto');

const PORT = Number(process.env.PORT) || 3000;
const PUBLIC_DIR = path.join(__dirname, 'public');
const DEFAULT_DATA_FILE = path.join(__dirname, 'data', 'tasks.json');
const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml'
};

async function readInitialTasks(dataFile) {
  await fs.mkdir(path.dirname(dataFile), { recursive: true });
  try {
    const raw = await fs.readFile(dataFile, 'utf8');
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch (error) {
    if (error.code === 'ENOENT') {
      await fs.writeFile(dataFile, '[]\n', 'utf8');
      return [];
    }
    throw new Error(`Unable to read task data: ${error.message}`);
  }
}

function sendJson(response, statusCode, data) {
  response.writeHead(statusCode, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
  response.end(data === undefined ? '' : JSON.stringify(data));
}

async function readJsonBody(request) {
  const chunks = [];
  let size = 0;
  for await (const chunk of request) {
    size += chunk.length;
    if (size > 10 * 1024) {
      const error = new Error('Request body is too large.');
      error.statusCode = 413;
      throw error;
    }
    chunks.push(chunk);
  }
  try {
    return JSON.parse(Buffer.concat(chunks).toString('utf8') || '{}');
  } catch {
    const error = new Error('Request body must contain valid JSON.');
    error.statusCode = 400;
    throw error;
  }
}

function createServer(options = {}) {
  const dataFile = options.dataFile || DEFAULT_DATA_FILE;
  let tasks = [];
  let writeQueue = Promise.resolve();

  const ready = readInitialTasks(dataFile).then((initialTasks) => {
    tasks = initialTasks;
  });

  // Queue writes so overlapping requests cannot overwrite a newer snapshot.
  function saveTasks() {
    const snapshot = JSON.stringify(tasks, null, 2) + '\n';
    writeQueue = writeQueue.then(async () => {
      const temporaryFile = `${dataFile}.tmp`;
      await fs.writeFile(temporaryFile, snapshot, 'utf8');
      await fs.rename(temporaryFile, dataFile);
    });
    return writeQueue;
  }

  async function serveStatic(urlPath, response) {
    const requestedPath = urlPath === '/' ? '/index.html' : decodeURIComponent(urlPath);
    const safeRelativePath = path.normalize(requestedPath).replace(/^([/\\])+/, '');
    const filePath = path.resolve(PUBLIC_DIR, safeRelativePath);
    if (!filePath.startsWith(PUBLIC_DIR + path.sep)) {
      response.writeHead(403, { 'Content-Type': 'text/plain; charset=utf-8' });
      response.end('Forbidden');
      return;
    }
    try {
      const content = await fs.readFile(filePath);
      response.writeHead(200, {
        'Content-Type': MIME_TYPES[path.extname(filePath)] || 'application/octet-stream',
        'Cache-Control': 'no-cache'
      });
      response.end(content);
    } catch (error) {
      if (error.code === 'ENOENT' || error.code === 'EISDIR') {
        response.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
        response.end('Not found');
      } else {
        throw error;
      }
    }
  }

  const server = http.createServer(async (request, response) => {
    try {
      await ready;
      const requestUrl = new URL(request.url, `http://${request.headers.host || 'localhost'}`);
      const pathname = requestUrl.pathname;

      if (pathname === '/api/health' && request.method === 'GET') {
        return sendJson(response, 200, { status: 'ok', service: 'todo-api', timestamp: new Date().toISOString() });
      }
      if (pathname === '/api/tasks' && request.method === 'GET') {
        return sendJson(response, 200, tasks);
      }
      if (pathname === '/api/tasks' && request.method === 'POST') {
        const body = await readJsonBody(request);
        const title = typeof body.title === 'string' ? body.title.trim() : '';
        if (!title) return sendJson(response, 400, { error: 'Task title is required.' });
        if (title.length > 120) return sendJson(response, 400, { error: 'Task title must be 120 characters or fewer.' });

        const task = { id: randomUUID(), title, completed: false, createdAt: new Date().toISOString() };
        tasks.unshift(task);
        await saveTasks();
        return sendJson(response, 201, task);
      }

      const taskRoute = pathname.match(/^\/api\/tasks\/([^/]+)$/);
      if (taskRoute && request.method === 'PATCH') {
        const body = await readJsonBody(request);
        if (typeof body.completed !== 'boolean') {
          return sendJson(response, 400, { error: 'The completed field must be true or false.' });
        }
        const task = tasks.find((item) => item.id === taskRoute[1]);
        if (!task) return sendJson(response, 404, { error: 'Task not found.' });
        task.completed = body.completed;
        await saveTasks();
        return sendJson(response, 200, task);
      }
      if (taskRoute && request.method === 'DELETE') {
        const taskIndex = tasks.findIndex((item) => item.id === taskRoute[1]);
        if (taskIndex === -1) return sendJson(response, 404, { error: 'Task not found.' });
        tasks.splice(taskIndex, 1);
        await saveTasks();
        response.writeHead(204);
        return response.end();
      }

      if (pathname.startsWith('/api/')) {
        return sendJson(response, 404, { error: 'API endpoint not found.' });
      }
      if (request.method !== 'GET' && request.method !== 'HEAD') {
        response.writeHead(405, { Allow: 'GET, HEAD' });
        return response.end();
      }
      return serveStatic(pathname, response);
    } catch (error) {
      console.error(error);
      const statusCode = error.statusCode || 500;
      const message = statusCode === 500 ? 'An unexpected server error occurred.' : error.message;
      if (!response.headersSent) sendJson(response, statusCode, { error: message });
      else response.destroy();
    }
  });

  return { server, ready };
}

async function startServer() {
  const { server, ready } = createServer();
  await ready;
  server.listen(PORT, () => {
    console.log(`Distributed To-Do App is running at http://localhost:${PORT}`);
    console.log(`API health check: http://localhost:${PORT}/api/health`);
  });
}

if (require.main === module) {
  startServer().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
}

module.exports = { createServer };
