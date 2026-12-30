const assert = require('node:assert/strict');
const { test } = require('node:test');
const { syncOpsAlert } = require('./ops-alert.cjs');
const { probeStageApi } = require('./stage-api-health.cjs');

async function runStageAlert(responses, now = Date.parse('Tue, 29 Dec 2026 19:04:00 GMT')) {
  const waits = [];
  const logs = [];
  const opened = [];
  let requests = 0;
  const health = await probeStageApi('https://stage.example.test/api/health', {
    request: async () => {
      const [status, headers] = responses[requests++];
      return new Response(null, { status, headers });
    },
    wait: async delay => {
      waits.push(delay);
      now += delay;
    },
    now: () => now,
    log: message => logs.push(message),
  });
  const decision = await syncOpsAlert({
    github: {
      rest: {
        issues: {
          listForRepo: async () => ({ data: [] }),
          getLabel: async () => {},
          create: async issue => {
            opened.push(issue);
            return { data: { number: 123 } };
          },
        },
      },
    },
    context: { repo: { owner: 'example', repo: 'stage' }, runId: 1, serverUrl: 'https://github.com' },
    core: { info: () => {}, notice: () => {} },
    health,
    readiness: { signals: { database: { status: 'ok' }, worker: { status: 'ok' } } },
    exitCode: 0,
  });
  return { health, decision, opened, waits, logs, requests };
}

test('429 transitório respeita Retry-After e 200 encerra o ciclo sem alerta', async () => {
  const result = await runStageAlert([
    [429, {
      'retry-after': '45',
      'x-render-routing': 'hibernate-rate-limited',
      'set-cookie': 'session=exemplo-secreto',
    }],
    [200],
  ]);

  assert.equal(result.health, '200');
  assert.equal(result.decision.action, 'none');
  assert.deepEqual(result.opened, []);
  assert.deepEqual(result.waits, [45_000]);
  assert.equal(result.requests, 2);
  assert.match(result.logs[0], /Tentativa 1\/4: HTTP 429, duração \d+ ms/);
  assert.match(result.logs[0], /x-render-routing=hibernate-rate-limited, retry-after=45/);
  assert.doesNotMatch(result.logs.join('\n'), /exemplo-secreto|stage\.example\.test/i);
});

test('429 persistente abre alerta depois de quatro sondagens com espera progressiva', async () => {
  const result = await runStageAlert([[429], [429], [429], [429]]);

  assert.equal(result.health, '429');
  assert.deepEqual(result.decision, { action: 'open', signature: 'api' });
  assert.equal(result.opened.length, 1);
  assert.match(result.opened[0].body, /"http_status":"429"/);
  assert.deepEqual(result.waits, [20_000, 40_000, 60_000]);
  assert.equal(result.requests, 4);
  assert.equal(result.logs.filter(line => line.includes('HTTP 429')).length, 4);
});

test('Retry-After em data HTTP é respeitado quando cabe na janela', async () => {
  for (const date of [
    'Tue, 29 Dec 2026 19:05:00 GMT',
    'Tuesday, 29-Dec-26 19:05:00 GMT',
    'Tue Dec 29 19:05:00 2026',
  ]) {
    const result = await runStageAlert([[429, { 'retry-after': date }], [200]]);
    assert.equal(result.health, '200');
    assert.deepEqual(result.waits, [60_000], date);
  }
});

test('a sonda mantém o 429 se Retry-After ultrapassar a janela restante', async () => {
  const result = await runStageAlert([
    [429, { 'retry-after': '70' }],
    [429, { 'retry-after': '60' }],
    [200],
  ]);

  assert.equal(result.health, '429');
  assert.equal(result.decision.action, 'open');
  assert.equal(result.requests, 2);
  assert.deepEqual(result.waits, [70_000]);
});
