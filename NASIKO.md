# RIPPLE Society Pulse advisor

Branch `sponsor/nasiko-analyst` builds a stateless, read-only A2A service on port 8000.
The two world snapshots in the Dockerfile are the only run inputs. The advisor checks
trip counts, cohort transit spending, weekly household balances and the café revenue
change against the stored metrics. Reconciliation is the saved workflow result.
It does not replay a ledger, run a worker, or apply an intervention.

## Deploy

Import this branch from srodrift/ripple-sf with the repository root as build context.
Keep the Dockerfile command. If the importer only sees main, use a clean source archive
instead. From a checkout of this branch, after connecting the Nasiko CLI to the same workspace:

```bash
nasiko validate .
git archive --format=zip -o /tmp/ripple-impact.zip HEAD Dockerfile .dockerignore AgentCard.json engine.py policies.py policymaker.py src/analyst.py src/requirements.txt evidence/ripple-demo-1330/03-world.json evidence/ripple-stress-1400/03-world.json
nasiko upload /tmp/ripple-impact.zip --name ripple-impact --port 8000
nasiko ps
nasiko logs ripple-impact
```

Use one deployment route only. Attach an enabled OpenAI chat model from the workspace.
Check the provider list before choosing a model. For an existing config use
`nasiko llm-config attach ripple-impact CONFIG_NAME` followed by
`nasiko llm-config get ripple-impact`. Restart the agent after changing its environment if needed.

Nasiko supplies OPENAI_BASE_URL, OPENAI_API_KEY and OPENAI_MODEL. The advisor sends
one chat completion with the inbound traceparent and the selected evidence. It accepts
only intervention IDs in RIPPLE's simulated policy catalog. Model rationale is advisory.
There is no direct provider fallback. Missing configuration or an invalid response produces
a labeled deterministic alternative. NASIKO_STATE_URL and NASIKO_AGENT_TOKEN are
unnecessary for this stateless service. No Dapr endpoints, token, app ID or project are used.

## Acceptance

Use Nasiko chat for ripple-impact, or `nasiko chat --agent ripple-impact`.
Ask: Compare both runs for Maya and Fogline. Cite the transactions and suggest a correction.
Check for Model advice, Maya's balances of -5 and +85 USD, and the recorded operations-response IDs.
In Sessions open that request, check the model and token counts and inspect TokenOps for usage.
A fallback answer, a local test or a running container alone does not establish hosted tracing.

## Local tests

With Python 3.12 and port 8000 free:

```bash
python3.12 -m venv /tmp/ripple-check
/tmp/ripple-check/bin/pip install -r src/requirements.txt
/tmp/ripple-check/bin/python scripts/nasiko_smoke.py
docker build -t ripple-impact:test .
docker run --rm -p 127.0.0.1:8000:8000 ripple-impact:test
```

In another terminal run `nasiko chat http://127.0.0.1:8000 "Compare both for Maya"`.
Local smoke tests use loopback collectors and a mock model router. No credentials required.

References: [Nasiko A2A](https://docs.nasiko.com/build/a2a),
[brief-graph-diagrid](https://github.com/nasiko-ankit/brief-graph-diagrid),
[Diagrid CrewAI demo](https://github.com/diagrid-labs/crewai-research-demo).
