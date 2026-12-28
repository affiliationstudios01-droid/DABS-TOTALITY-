import assert from "node:assert/strict";
import test from "node:test";

import { splitRevenue } from "./split.js";

test("splits confirmed buckets exactly", () => {
  const shares = splitRevenue(30000);

  assert.deepEqual(
    shares.map((share) => share.cents),
    [6000, 6000, 6000, 3000, 3000, 3000, 3000],
  );
  assert.equal(
    shares.reduce((total, share) => total + share.cents, 0),
    30000,
  );
});

test("uses largest-remainder rounding for non-even totals", () => {
  const shares = splitRevenue(1);

  assert.equal(
    shares.reduce((total, share) => total + share.cents, 0),
    1,
  );
  assert.equal(shares.find((share) => share.cents === 1)?.key, "executive_vault");
});

test("rejects invalid integer-cent totals", () => {
  assert.throws(() => splitRevenue(-1));
  assert.throws(() => splitRevenue(1.5));
  assert.throws(() => splitRevenue(Number.NaN));
});
