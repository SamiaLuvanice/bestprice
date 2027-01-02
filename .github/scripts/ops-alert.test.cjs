const { test } = require('node:test');
const assert = require('node:assert/strict');
const { failingSignals, decideAlert, lastSignature, describe, syncOpsAlert, LABEL } = require('./ops-alert.cjs');

const healthy = { status: 'ok', signals: { database: { status: 'ok' }, worker: { status: 'ok' } } };
const workerDown = { status: 'alert', signals: { database: { status: 'ok' }, worker: { status: 'failed', age_seconds: 9000 } } };

test('sinais saudáveis não geram falha', () => {
  assert.deepEqual(failingSignals({ health: '200', readiness: healthy, exitCode: 0 }), {});
});

test('atraso pausado é informativo, não falha', () => {
  const paused = { status: 'ok', signals: { check_delay: { status: 'paused', overdue_products: 2 } } };
  assert.deepEqual(failingSignals({ health: '200', readiness: paused, exitCode: 0 }), {});
});

test('API fora do ar e worker parado aparecem como falha', () => {
  const failing = failingSignals({ health: '503', readiness: workerDown, exitCode: 1 });
  assert.deepEqual(Object.keys(failing).sort(), ['api', 'worker']);
  assert.equal(failing.api.http_status, '503');
  assert.equal(failingSignals({ health: '', readiness: healthy, exitCode: 0 }).api.http_status, 'sem resposta');
});

test('checagem ilegível ou com configuração inválida é falha', () => {
  assert.deepEqual(Object.keys(failingSignals({ health: '200', readiness: null, exitCode: 1 })), ['readiness_check']);
  assert.deepEqual(Object.keys(failingSignals({ health: '200', readiness: healthy, exitCode: 2 })), ['readiness_check']);
});

test('matriz de decisões: abrir, manter, comentar, fechar', () => {
  const issue = { number: 7 };
  assert.equal(decideAlert({ openIssue: null, failing: {} }).action, 'none');
  assert.equal(decideAlert({ openIssue: null, failing: { worker: {} } }).action, 'open');
  assert.equal(decideAlert({ openIssue: issue, previousSignature: 'worker', failing: { worker: {} } }).action, 'none');
  assert.equal(decideAlert({ openIssue: issue, previousSignature: 'worker', failing: { api: {}, worker: {} } }).action, 'comment');
  assert.equal(decideAlert({ openIssue: issue, previousSignature: 'worker', failing: {} }).action, 'close');
});

test('a assinatura mais recente vem do último comentário com marcador', () => {
  const body = describe({ worker: { status: 'failed' } }, { runUrl: 'r', repoUrl: 'u' });
  assert.match(body, /<!-- ops-alert-signature: worker -->/);
  assert.match(body, /runbook/);
  const comments = [{ body: 'sem marcador' }, { body: '<!-- ops-alert-signature: api,worker -->' }, { body: 'nota manual' }];
  assert.equal(lastSignature({ body }, comments), 'api,worker');
  assert.equal(lastSignature({ body }, []), 'worker');
});

function fakeGithub({ openIssues = [], comments = [], labelExists = true } = {}) {
  const calls = [];
  const record = name => async args => { calls.push([name, args]); return { data: { number: 42 } }; };
  return {
    calls,
    paginate: async () => comments,
    rest: {
      issues: {
        listComments: () => {},
        listForRepo: async args => { calls.push(['listForRepo', args]); return { data: openIssues }; },
        getLabel: async () => {
          if (!labelExists) throw Object.assign(new Error('Not Found'), { status: 404 });
          return { data: {} };
        },
        createLabel: record('createLabel'),
        create: record('create'),
        createComment: record('createComment'),
        update: record('update'),
      },
    },
  };
}

const context = { repo: { owner: 'o', repo: 'r' }, serverUrl: 'https://github.com', runId: 1 };
const core = { notice() {}, info() {} };
const names = github => github.calls.map(([name]) => name).filter(name => name !== 'listForRepo');

test('primeira falha cria o rótulo e abre a Issue', async () => {
  const github = fakeGithub({ labelExists: false });
  await syncOpsAlert({ github, context, core, health: '200', readiness: workerDown, exitCode: 1 });
  assert.deepEqual(names(github), ['createLabel', 'create']);
  const created = github.calls.find(([name]) => name === 'create')[1];
  assert.deepEqual(created.labels, [LABEL]);
  assert.match(created.body, /ops-alert-signature: worker/);
});

test('falha inalterada não comenta; falha nova comenta; recuperação comenta e fecha', async () => {
  const issue = { number: 7, body: '<!-- ops-alert-signature: worker -->' };

  const same = fakeGithub({ openIssues: [issue] });
  await syncOpsAlert({ github: same, context, core, health: '200', readiness: workerDown, exitCode: 1 });
  assert.deepEqual(names(same), []);

  const changed = fakeGithub({ openIssues: [issue] });
  await syncOpsAlert({ github: changed, context, core, health: '', readiness: workerDown, exitCode: 1 });
  assert.deepEqual(names(changed), ['createComment']);

  const recovered = fakeGithub({ openIssues: [issue], comments: [{ body: '<!-- ops-alert-signature: api,worker -->' }] });
  await syncOpsAlert({ github: recovered, context, core, health: '200', readiness: healthy, exitCode: 0 });
  assert.deepEqual(names(recovered), ['createComment', 'update']);
  assert.equal(recovered.calls.find(([name]) => name === 'update')[1].state, 'closed');
});

// 0101: o relatório passa a ter só banco e migrações.
const reduced = (database, migrations) => ({ status: 'x', signals: { database: { status: database }, ...(migrations && { migrations: { status: migrations } }) } });

test('0101: o novo relatório abre a Issue por migração ou banco e fecha na recuperação', async () => {
  for (const [readiness, signature] of [[reduced('ok', 'failed'), 'migrations'], [reduced('failed'), 'database']]) {
    const github = fakeGithub();
    await syncOpsAlert({ github, context, core, health: '200', readiness, exitCode: 1 });
    assert.deepEqual(names(github), ['create']);
    const { body } = github.calls.find(([name]) => name === 'create')[1];
    assert.match(body, new RegExp(`ops-alert-signature: ${signature} -->`));

    const recovered = fakeGithub({ openIssues: [{ number: 7, body }] });
    await syncOpsAlert({ github: recovered, context, core, health: '200', readiness: reduced('ok', 'ok'), exitCode: 0 });
    assert.deepEqual(names(recovered), ['createComment', 'update']);
  }
});

test('0101: Issue aberta só por sinais retirados é fechada pelo novo relatório', async () => {
  const github = fakeGithub({ openIssues: [{ number: 7, body: '<!-- ops-alert-signature: check_delay,integration,worker -->' }] });
  await syncOpsAlert({ github, context, core, health: '200', readiness: reduced('ok', 'ok'), exitCode: 0 });
  assert.deepEqual(names(github), ['createComment', 'update']);
  assert.equal(github.calls.find(([name]) => name === 'update')[1].state, 'closed');
});

test('tudo saudável sem Issue aberta não faz nada', async () => {
  const github = fakeGithub();
  const decision = await syncOpsAlert({ github, context, core, health: '200', readiness: healthy, exitCode: 0 });
  assert.equal(decision.action, 'none');
  assert.deepEqual(names(github), []);
});
