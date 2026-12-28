# DABS-TOTALITY-

Hybrid orchestration scaffold for DABS / Totality:

- BullMQ for high-frequency queues and reconciliation
- Temporal for the durable purchase saga
- an integer-cent, seven-way revenue ledger
- an input-mesh connector and narrative registry
- a standalone webhook receiver under `receiver/`

This repository is **not live**. Provider credentials and infrastructure
connections must be supplied through environment variables or the secure
vault. The source-of-truth manifest is `mesh/MESH_MANIFEST_v63.json`.

## Commands

```bash
npm install
npm run typecheck
npm run test
npm run build
```

BullMQ workers and the Temporal worker are separate processes:

```bash
npm run worker:bullmq
npm run worker:temporal
```

The standalone receiver has its own package and deployment configuration:

```bash
cd receiver
npm install
npm run typecheck
npm run build
npm start
```

## Environment

Never commit secret values. Copy names from `.env.example` and
`receiver/.env.example`, then set real values in the Render dashboard or a
local secret store.

## Money rule

Net profit is split across seven buckets with the largest-remainder method:

Executive Vault 20%, Legacy Trust 20%, Crypto Scale 20%, Operations 10%,
Event Reserve 10%, Co-Manager A 10%, and Co-Manager B 10%.

All ledger values are integer cents and every split sums exactly to the input.
