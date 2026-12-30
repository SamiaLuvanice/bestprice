const { appendFileSync } = require('node:fs');
const { setTimeout: sleep } = require('node:timers/promises');

const MAX_ATTEMPTS = 4;
const REQUEST_TIMEOUT_MS = 60_000;
const RETRY_INTERVAL_MS = 20_000;
const MAX_RETRY_WAIT_MS = 120_000;
const HTTP_DATES = [
  /^[a-z]{3}, \d{2} [a-z]{3} \d{4} \d{2}:\d{2}:\d{2} GMT$/i,
  /^[a-z]+, \d{2}-[a-z]{3}-\d{2} \d{2}:\d{2}:\d{2} GMT$/i,
  /^[a-z]{3} [a-z]{3} (?: \d|\d{2}) \d{2}:\d{2}:\d{2} \d{4}$/i,
];

async function requestHealth(url) {
  const response = await fetch(url, {
    redirect: 'manual',
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  await response.body?.cancel().catch(() => {});
  return response;
}

function parseRetryAfter(value, now) {
  if (!value) return { delay: 0, header: '-' };
  if (/^\d+$/.test(value)) {
    const seconds = Number(value);
    return { delay: seconds * 1000, header: Number.isSafeInteger(seconds) ? String(seconds) : 'acima-do-limite' };
  }
  // O formato asctime não inclui fuso no cabeçalho; datas HTTP são UTC.
  const utcValue = / GMT$/i.test(value) ? value : `${value} GMT`;
  const date = HTTP_DATES.some(format => format.test(value)) ? Date.parse(utcValue) : NaN;
  if (!Number.isFinite(date)) return { delay: 0, header: 'inválido' };
  return { delay: Math.max(0, date - now), header: new Date(date).toUTCString() };
}

async function probeStageApi(url, {
  request = requestHealth,
  wait = sleep,
  log = console.log,
  now = Date.now,
} = {}) {
  let status = '';
  let waitRemaining = MAX_RETRY_WAIT_MS;
  for (let attempt = 1; attempt <= MAX_ATTEMPTS; attempt += 1) {
    const startedAt = performance.now();
    const response = await request(url).catch(() => null);
    const duration = Math.round(performance.now() - startedAt);
    status = response ? String(response.status) : '';
    const routing = response?.headers.get('x-render-routing');
    const renderRouting = /^[a-z0-9_-]{1,64}$/i.test(routing ?? '') ? routing : '-';
    const retryAfter = parseRetryAfter(response?.headers.get('retry-after'), now());
    log(`Tentativa ${attempt}/${MAX_ATTEMPTS}: ${status ? `HTTP ${status}` : 'sem resposta'}, duração ${duration} ms, x-render-routing=${renderRouting}, retry-after=${retryAfter.header}`);
    if (status === '200' || attempt === MAX_ATTEMPTS) break;

    const backoff = RETRY_INTERVAL_MS * (status === '429' ? attempt : 1);
    const delay = Math.max(backoff, retryAfter.delay);
    if (delay > waitRemaining) {
      log('Sonda encerrada porque a próxima espera ultrapassa a janela de retentativas.');
      break;
    }
    waitRemaining -= delay;
    await wait(delay);
  }
  log(`Health público: ${status || 'sem resposta'}`);
  return status;
}

if (require.main === module) {
  probeStageApi(process.env.HEALTH_URL).then(status => {
    appendFileSync(process.env.GITHUB_OUTPUT, `status=${status}\n`);
  }).catch(() => {
    console.error('Não foi possível registrar o resultado da sonda de Stage.');
    process.exitCode = 1;
  });
}

module.exports = { probeStageApi };
