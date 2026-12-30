const assert = require('node:assert/strict');
const test = require('node:test');
const config = require('../../automation/stage-ops-scheduler/wrangler.json');

test('o horário do worker dispara um ciclo de Stage por develop', async (t) => {
  const { default: worker } = await import('../../automation/stage-ops-scheduler/worker.mjs');
  const dispatch = t.mock.method(globalThis, 'fetch', async () => new Response(null, { status: 204 }));

  await worker.scheduled({ cron: '17,47 * * * *' }, { GITHUB_ACTIONS_TOKEN: 'token-de-teste' });

  assert.equal(dispatch.mock.callCount(), 1);
  const [url, request] = dispatch.mock.calls[0].arguments;
  assert.equal(url, 'https://api.github.com/repos/SamiaLuvanice/bestprice/actions/workflows/stage-monitoring-worker.yml/dispatches');
  assert.equal(request.method, 'POST');
  assert.equal(request.headers.Authorization, 'Bearer token-de-teste');
  assert.deepEqual(JSON.parse(request.body), { ref: 'develop', inputs: { source: 'cloudflare' } });
});

test('o cron implantado dispara também a checagem operacional', async (t) => {
  const { default: worker } = await import('../../automation/stage-ops-scheduler/worker.mjs');
  const dispatch = t.mock.method(globalThis, 'fetch', async () => new Response('{}', { status: 200 }));
  assert.deepEqual(config.triggers.crons, ['17,47 * * * *', '2,32 * * * *']);

  await worker.scheduled({ cron: config.triggers.crons[1] }, { GITHUB_ACTIONS_TOKEN: 'token-de-teste' });

  assert.equal(dispatch.mock.callCount(), 1);
  const [url, request] = dispatch.mock.calls[0].arguments;
  assert.equal(url, 'https://api.github.com/repos/SamiaLuvanice/bestprice/actions/workflows/stage-operational-alerts.yml/dispatches');
  assert.deepEqual(JSON.parse(request.body), { ref: 'develop', inputs: { source: 'cloudflare' } });
});

test('cron inesperado ou credencial ausente não dispara requisição', async (t) => {
  const { default: worker } = await import('../../automation/stage-ops-scheduler/worker.mjs');
  const dispatch = t.mock.method(globalThis, 'fetch');

  await assert.rejects(worker.scheduled({ cron: '*/5 * * * *' }, {}), /sem workflow/);
  await assert.rejects(worker.scheduled({ cron: '17,47 * * * *' }, {}), /[Cc]redencial.*ausente/);
  assert.equal(dispatch.mock.callCount(), 0);
});

test('rejeição HTTP é registrada pelo código, sem corpo nem novo POST', async (t) => {
  const { default: worker } = await import('../../automation/stage-ops-scheduler/worker.mjs');
  const dispatch = t.mock.method(globalThis, 'fetch', async () => new Response('detalhe sensível', { status: 403 }));

  await assert.rejects(
    worker.scheduled({ cron: '17,47 * * * *' }, { GITHUB_ACTIONS_TOKEN: 'token-de-teste' }),
    { message: 'GitHub recusou o disparo de stage-monitoring-worker.yml (HTTP 403).' },
  );
  assert.equal(dispatch.mock.callCount(), 1);
});

test('redirecionamento é recusado sem enviar o token ao destino indicado', async (t) => {
  const { default: worker } = await import('../../automation/stage-ops-scheduler/worker.mjs');
  const dispatch = t.mock.method(globalThis, 'fetch', async (_url, request) => {
    assert.equal(request.redirect, 'manual');
    return new Response(null, { status: 302, headers: { Location: 'https://example.invalid/dispatch' } });
  });

  await assert.rejects(
    worker.scheduled({ cron: '17,47 * * * *' }, { GITHUB_ACTIONS_TOKEN: 'token-de-teste' }),
    { message: 'GitHub recusou o disparo de stage-monitoring-worker.yml (HTTP 302).' },
  );
  assert.equal(dispatch.mock.callCount(), 1);
});

test('falha de rede expõe mensagem fixa e encerra sem repetir o disparo', async (t) => {
  const { default: worker } = await import('../../automation/stage-ops-scheduler/worker.mjs');
  const dispatch = t.mock.method(globalThis, 'fetch', async () => {
    throw new Error('detalhe sensível');
  });

  await assert.rejects(
    worker.scheduled({ cron: '2,32 * * * *' }, { GITHUB_ACTIONS_TOKEN: 'token-de-teste' }),
    { message: 'GitHub indisponível ao disparar stage-operational-alerts.yml.' },
  );
  assert.equal(dispatch.mock.callCount(), 1);
});
