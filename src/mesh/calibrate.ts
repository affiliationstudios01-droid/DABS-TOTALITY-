/**
 * Calibrates the input-mesh manifest in memory and verifies that generated
 * configuration is safe to integrate. Secret values are never accepted.
 */

import { CONNECTORS } from "./connectors.js";
import { NARRATIVE_LAYERS } from "./narrative.js";

function fail(message: string): never {
  throw new Error(`[mesh:calibrate] ${message}`);
}

export function calibrateMesh() {
  const ids = new Set<string>();

  for (const connector of CONNECTORS) {
    if (ids.has(connector.id)) {
      fail(`duplicate connector id: ${connector.id}`);
    }
    ids.add(connector.id);

    if (!connector.secretRef.startsWith("vault://mesh/")) {
      fail(`unsafe secret_ref for ${connector.id}: use a vault://mesh/ pointer`);
    }
    if (connector.status !== "pending") {
      fail(`connector ${connector.id} must remain pending until credentials are activated`);
    }
  }

  if (NARRATIVE_LAYERS.length !== 45) {
    fail(`expected 45 narrative layers, found ${NARRATIVE_LAYERS.length}`);
  }

  const weight = NARRATIVE_LAYERS.reduce((sum, layer) => sum + layer.weight, 0);
  if (Math.abs(weight - 1) > 0.00005) {
    fail(`narrative weights must sum to 1.0000, found ${weight.toFixed(4)}`);
  }

  return {
    connectors: CONNECTORS.length,
    narrativeLayers: NARRATIVE_LAYERS.length,
    status: "calibrated",
  };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  try {
    const result = calibrateMesh();
    console.log(JSON.stringify(result));
  } catch (error) {
    console.error(error instanceof Error ? error.message : error);
    process.exit(1);
  }
}
