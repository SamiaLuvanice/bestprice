// Exportação do fluxo de ofertas (spec 0087): estrutura segura e decisões do nó de código.
// Não substitui a execução no n8n, registrada em specs/0087-automacao-de-lotes-com-n8n/verification.md.
const test = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');

const raw = readFileSync(join(__dirname, '../../automation/n8n/descoberta-ofertas.workflow.json'), 'utf8');
const workflow = JSON.parse(raw);
const node = (name) => workflow.nodes.find((item) => item.name === name);
const START = '2026-12-23T17:00:00.000Z';
const START_MS = Date.parse(START);

function run(name, input, { state, now = START_MS } = {}) {
  const FixedDate = class extends Date {
    constructor(...args) { super(...(args.length ? args : [now])); }
    static now() { return now; }
  };
  const code = new Function('$input', '$', 'Date', node(name).parameters.jsCode);
  const output = code({ first: () => ({ json: input }) }, () => ({ last: () => ({ json: state }) }), FixedDate);
  return output[0].json;
}

const state = (changes = {}) => ({ janela: '2026-12-23T17:00:00Z', inicio: START, etapa: 'iniciar', falhas: 0, ...changes });
// O nó HTTP está em modo texto, então o corpo chega em `data`, ainda sem interpretar.
const asNode = ({ body, ...rest }) => (body === undefined ? rest : { ...rest, data: typeof body === 'string' ? body : JSON.stringify(body) });
const decide = (response, changes, now) => run('Avaliar resposta', asNode(response), { state: state(changes), now });
const execution = (status, extra = {}) => ({
  statusCode: 200, headers: {}, body: { execution_id: 'e', status, attempt: 1, counts: { first: 1 }, batches: [], ...extra },
});

test('a exportação chega inativa, com um só agendador e fuso explícito', () => {
  assert.equal(workflow.active, false);
  assert.equal(workflow.settings.timezone, 'America/Sao_Paulo');
  assert.equal(workflow.nodes.filter((item) => item.type.endsWith('scheduleTrigger')).length, 1);
  assert.deepEqual(workflow.pinData, {});
});

test('só o backend configurado é chamado e nenhum segredo ou banco aparece', () => {
  const allowed = ['manualTrigger', 'scheduleTrigger', 'set', 'code', 'noOp', 'if', 'httpRequest', 'switch', 'wait', 'stopAndError'];
  for (const item of workflow.nodes) assert.ok(allowed.includes(item.type.replace('n8n-nodes-base.', '')), item.type);
  const calls = workflow.nodes.filter((item) => item.type.endsWith('httpRequest'));
  assert.equal(calls.length, 2);
  for (const call of calls) {
    assert.ok(call.parameters.url.startsWith('={{ $env.BESTPRICE_API_URL }}/api/internal/discovery/v1/executions'));
    assert.equal(call.parameters.options.redirect.redirect.followRedirects, false);
    assert.deepEqual(Object.keys(call.credentials.httpBearerAuth).sort(), ['id', 'name']);
  }
  assert.doesNotMatch(raw, /https?:\/\/|postgres|authorization|cookie|token|password|secret/i);
});

test('a janela é a hora cheia em UTC, ou a informada para retomada', () => {
  const now = Date.parse('2026-12-23T17:42:10.500Z');
  assert.equal(run('Definir janela', {}, { now }).janela, '2026-12-23T17:00:00Z');
  assert.equal(run('Definir janela', { janela: ' 2026-12-23T15:00:00Z ' }, { now }).janela, '2026-12-23T15:00:00Z');
});

test('recusas definitivas param na primeira resposta', () => {
  for (const [statusCode, code] of [[401, 'unauthenticated'], [403, 'forbidden'], [409, 'run_conflict'], [422, 'invalid_field'], [404, 'not_found'], [503, 'disabled']]) {
    const result = decide({ statusCode, headers: {}, body: { code } });
    assert.deepEqual([result.acao, result.motivo], ['parar', code]);
  }
  assert.equal(decide({ statusCode: 307, headers: {}, body: '<html>' }).motivo, 'http_307');
  assert.equal(decide({ statusCode: 200, headers: {}, body: '<html>' }).motivo, 'resposta_inesperada');
  assert.equal(decide(execution('failed', { error: 'run_conflict' })).motivo, 'run_conflict');
});

test('429 respeita Retry-After e, sem ele, usa a espera crescente', () => {
  const limited = (headers) => decide({ statusCode: 429, headers, body: { code: 'rate_limited' } }, { falhas: 1 });
  assert.equal(limited({ 'retry-after': '37' }).espera, 37);
  assert.equal(limited({}).espera, 10);
});

test('falha passageira espera cada vez mais e para depois de cinco repetições', () => {
  const failures = [{ error: { message: 'ECONNREFUSED' } }, { statusCode: 502, headers: {}, body: '' }, execution('failed', { error: 'interrupted' })];
  for (const response of failures) {
    const waits = [0, 1, 2, 3, 4].map((falhas) => decide(response, { falhas }));
    assert.deepEqual(waits.map((item) => [item.etapa, item.espera, item.falhas]), [
      ['iniciar', 5, 1], ['iniciar', 10, 2], ['iniciar', 20, 3], ['iniciar', 40, 4], ['iniciar', 60, 5],
    ]);
    assert.match(decide(response, { falhas: 5 }).motivo, /^tentativas_esgotadas:/);
  }
});

test('o andamento é consultado até o tempo máximo', () => {
  const running = decide(execution('running'), { falhas: 2 });
  assert.deepEqual([running.acao, running.etapa, running.espera, running.falhas], ['continuar', 'consultar', 5, 2]);
  assert.equal(decide(execution('running'), {}, START_MS + 595_000).acao, 'continuar');
  assert.equal(decide(execution('running'), {}, START_MS + 596_000).motivo, 'tempo_maximo');
});

test('sucesso parcial não se confunde com sucesso total', () => {
  assert.equal(decide(execution('succeeded')).acao, 'total');
  const partial = decide(execution('partial', { counts: { first: 3, expired: 1 } }));
  assert.deepEqual([partial.acao, partial.resultado, partial.contagens.expired], ['parcial', 'partial', 1]);
});
