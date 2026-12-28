import assert from "node:assert/strict";
import { test } from "node:test";
import { checkpointOf, parseCheckpoint } from "./checkpoint.ts";

const hash = "9f3c".repeat(16);

test("a checkpoint can be copied and read again", () => {
  const text = checkpointOf({ records_checked: 124, last_hash: hash });
  assert.equal(text, `124-${hash}`);
  assert.equal(parseCheckpoint(` ${text?.toUpperCase()} `), `?checkpoint_no=124&checkpoint_hash=${hash}`);
  assert.equal(checkpointOf({ records_checked: 0, last_hash: null }), null);
});

test("no checkpoint is fine, half a checkpoint is not", () => {
  assert.equal(parseCheckpoint("  "), "");
  for (const wrong of ["124", hash, `124-${hash.slice(1)}`, `124-${hash}0`, `x-${hash}`, `1-${hash}&limit=1`]) {
    assert.throws(() => parseCheckpoint(wrong), /not a complete checkpoint/);
  }
});
