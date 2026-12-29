const workflowsByCron = new Map([
  ['17,47 * * * *', 'stage-monitoring-worker.yml'],
  ['2,32 * * * *', 'stage-operational-alerts.yml'],
]);
const workflowsUrl = 'https://api.github.com/repos/SamiaLuvanice/bestprice/actions/workflows';

export default {
  async scheduled(controller, env) {
    const workflow = workflowsByCron.get(controller.cron);
    if (!workflow) {
      throw new Error('Cron de Stage sem workflow configurado.');
    }
    if (!env.GITHUB_ACTIONS_TOKEN) {
      throw new Error('Credencial de disparo de Stage ausente.');
    }

    let response;
    try {
      response = await fetch(`${workflowsUrl}/${workflow}/dispatches`, {
        method: 'POST',
        headers: {
          Accept: 'application/vnd.github+json',
          Authorization: `Bearer ${env.GITHUB_ACTIONS_TOKEN}`,
          'Content-Type': 'application/json',
          'User-Agent': 'bestprice-stage-ops-scheduler',
          'X-GitHub-Api-Version': '2026-03-10',
        },
        body: JSON.stringify({ ref: 'develop', inputs: { source: 'cloudflare' } }),
        redirect: 'manual',
        signal: AbortSignal.timeout(15_000),
      });
    } catch {
      throw new Error(`GitHub indisponível ao disparar ${workflow}.`);
    }
    if (!response.ok) {
      throw new Error(`GitHub recusou o disparo de ${workflow} (HTTP ${response.status}).`);
    }
  },
};
