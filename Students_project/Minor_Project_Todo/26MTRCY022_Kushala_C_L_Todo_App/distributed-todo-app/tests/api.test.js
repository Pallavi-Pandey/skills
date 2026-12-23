const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { createServer } = require('../server');

test('task API supports CRUD, validation, and persistence', async (t) => {
  const temporaryDirectory = await fs.mkdtemp(path.join(os.tmpdir(), 'daylist-test-'));
  const dataFile = path.join(temporaryDirectory, 'tasks.json');
  const app = createServer({ dataFile });
  await app.ready;
  let server = app.server.listen(0);
  await new Promise((resolve) => server.once('listening', resolve));
  let baseUrl = `http://127.0.0.1:${server.address().port}`;

  t.after(async () => {
    await new Promise((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
    await fs.rm(temporaryDirectory, { recursive: true, force: true });
  });

  const homeResponse = await fetch(`${baseUrl}/`);
  assert.equal(homeResponse.status, 200);
  assert.match(await homeResponse.text(), /Daylist/);

  const healthResponse = await fetch(`${baseUrl}/api/health`);
  assert.equal(healthResponse.status, 200);
  assert.equal((await healthResponse.json()).status, 'ok');

  const initialResponse = await fetch(`${baseUrl}/api/tasks`);
  assert.deepEqual(await initialResponse.json(), []);

  const invalidResponse = await fetch(`${baseUrl}/api/tasks`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title: '   ' })
  });
  assert.equal(invalidResponse.status, 400);
  assert.equal((await invalidResponse.json()).error, 'Task title is required.');

  const createResponse = await fetch(`${baseUrl}/api/tasks`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title: 'Prepare assignment report' })
  });
  assert.equal(createResponse.status, 201);
  const createdTask = await createResponse.json();
  assert.equal(createdTask.title, 'Prepare assignment report');
  assert.equal(createdTask.completed, false);
  assert.deepEqual(JSON.parse(await fs.readFile(dataFile, 'utf8')), [createdTask]);

  // Restart the server and confirm that the saved task is still available.
  await new Promise((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
  const restartedApp = createServer({ dataFile });
  await restartedApp.ready;
  server = restartedApp.server.listen(0);
  await new Promise((resolve) => server.once('listening', resolve));
  baseUrl = `http://127.0.0.1:${server.address().port}`;
  const afterRestartResponse = await fetch(`${baseUrl}/api/tasks`);
  assert.deepEqual(await afterRestartResponse.json(), [createdTask]);

  const updateResponse = await fetch(`${baseUrl}/api/tasks/${createdTask.id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ completed: true })
  });
  assert.equal(updateResponse.status, 200);
  assert.equal((await updateResponse.json()).completed, true);

  const deleteResponse = await fetch(`${baseUrl}/api/tasks/${createdTask.id}`, { method: 'DELETE' });
  assert.equal(deleteResponse.status, 204);
  const afterDeleteResponse = await fetch(`${baseUrl}/api/tasks`);
  assert.deepEqual(await afterDeleteResponse.json(), []);

  const storedTasks = JSON.parse(await fs.readFile(dataFile, 'utf8'));
  assert.deepEqual(storedTasks, []);
});
