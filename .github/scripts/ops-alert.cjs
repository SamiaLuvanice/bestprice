// Spec 0067: transforma os sinais de prontidão de stage em uma Issue de alerta.
// Abre na primeira falha, comenta só quando o conjunto de sinais em falha muda e fecha na recuperação.
const LABEL = 'ops-alert';
const HEALTHY = new Set(['ok', 'paused']);
const TITLE = 'Alerta operacional: stage';
const MARKER = /<!-- ops-alert-signature: ([^>]*) -->/g;
const RUNBOOK = 'docs/apps/infraestrutura.md#prontidão-e-alertas-operacionais--spec-0067';

// health: código HTTP do GET /api/health público ou '' sem resposta.
// readiness: JSON impresso pela checagem (ou null se ilegível); exitCode: código de saída dela.
function failingSignals({ health, readiness, exitCode }) {
  const failing = {};
  if (String(health) !== '200') failing.api = { status: 'failed', http_status: String(health || 'sem resposta') };
  if (!readiness || typeof readiness.signals !== 'object' || Number(exitCode) === 2) {
    failing.readiness_check = { status: 'failed', exit_code: Number(exitCode) };
  } else {
    for (const [name, signal] of Object.entries(readiness.signals)) {
      // 'paused' só vem da checagem anterior à spec 0101, que Stage executa até a próxima promoção.
      if (!HEALTHY.has(signal.status)) failing[name] = signal;
    }
  }
  return failing;
}

const signatureOf = failing => Object.keys(failing).sort().join(',');

function lastSignature(issue, comments) {
  let signature = null;
  for (const text of [issue.body || '', ...comments.map(comment => comment.body || '')]) {
    for (const match of text.matchAll(MARKER)) signature = match[1];
  }
  return signature;
}

// Decisão pura: { action: 'none' | 'open' | 'comment' | 'close' }.
function decideAlert({ openIssue, previousSignature, failing }) {
  const signature = signatureOf(failing);
  if (!openIssue) return { action: signature ? 'open' : 'none', signature };
  if (!signature) return { action: 'close', signature };
  return { action: signature === previousSignature ? 'none' : 'comment', signature };
}

function describe(failing, { runUrl, repoUrl }) {
  const rows = Object.entries(failing)
    .map(([name, signal]) => `| \`${name}\` | \`${JSON.stringify(signal).replace(/\|/g, '\\|')}\` |`);
  return [
    `Sinais com falha em ${new Date().toISOString()}:`,
    '',
    '| Sinal | Detalhe |',
    '|---|---|',
    ...rows,
    '',
    `Instruções de resposta: [runbook](${repoUrl}/blob/develop/${RUNBOOK}).`,
    `Execução: ${runUrl}`,
    '',
    `<!-- ops-alert-signature: ${signatureOf(failing)} -->`,
  ].join('\n');
}

async function ensureLabel(github, repo) {
  try {
    await github.rest.issues.getLabel({ ...repo, name: LABEL });
  } catch (error) {
    if (error.status !== 404) throw error;
    await github.rest.issues.createLabel({
      ...repo, name: LABEL, color: 'b60205', description: 'Alerta operacional automático (spec 0067)',
    });
  }
}

async function syncOpsAlert({ github, context, core, health, readiness, exitCode }) {
  const repo = { owner: context.repo.owner, repo: context.repo.repo };
  const repoUrl = `${context.serverUrl}/${repo.owner}/${repo.repo}`;
  const runUrl = `${repoUrl}/actions/runs/${context.runId}`;
  const failing = failingSignals({ health, readiness, exitCode });
  const open = await github.rest.issues.listForRepo({ ...repo, labels: LABEL, state: 'open', per_page: 1 });
  const openIssue = open.data[0] || null;
  const comments = openIssue
    ? await github.paginate(github.rest.issues.listComments, { ...repo, issue_number: openIssue.number, per_page: 100 })
    : [];
  const decision = decideAlert({ openIssue, previousSignature: openIssue && lastSignature(openIssue, comments), failing });

  if (decision.action === 'open') {
    await ensureLabel(github, repo);
    const created = await github.rest.issues.create({
      ...repo, title: TITLE, labels: [LABEL], body: describe(failing, { runUrl, repoUrl }),
    });
    core.notice(`Alerta aberto: #${created.data.number}`);
  } else if (decision.action === 'comment') {
    await github.rest.issues.createComment({
      ...repo, issue_number: openIssue.number, body: `Os sinais com falha mudaram.\n\n${describe(failing, { runUrl, repoUrl })}`,
    });
  } else if (decision.action === 'close') {
    await github.rest.issues.createComment({
      ...repo, issue_number: openIssue.number,
      body: `Recuperado: todos os sinais saudáveis em ${new Date().toISOString()}.\nExecução: ${runUrl}`,
    });
    await github.rest.issues.update({ ...repo, issue_number: openIssue.number, state: 'closed', state_reason: 'completed' });
  }
  core.info(`Sinais com falha: ${decision.signature || 'nenhum'}; ação: ${decision.action}`);
  return decision;
}

module.exports = { failingSignals, decideAlert, lastSignature, describe, syncOpsAlert, LABEL, TITLE };
