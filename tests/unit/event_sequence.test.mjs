// R-132 §3.7. Pipe event_wire.py directly into node (no test-runner subprocess).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { SessionReader } from "./event_sequence.mjs";

let wire;
try { wire = JSON.parse(readFileSync(0, "utf8")); }
catch { throw new Error("Missing or invalid event_wire.py output"); }
const { first, last, empty, all, frames, replay } = wire;
const expected = ["9007199254740991", "9007199254740992", "9007199254740993", "9223372036854775807"];
const scope = { identity: "student", session: "s" };
const accept = () => true;

test("L01/03/04/12 history tail, gap, exact SSE replay and deduplication", () => {
  const r = new SessionReader(), seen = [];
  const save = seq => { seen.push(seq); return true; };
  assert(r.begin(scope));
  assert.deepEqual(r.next(), { after_seq: "0", cursor: null });
  assert(r.page(r.next(), 200, first, save));
  const tail = r.next();
  assert.equal(tail.after_seq, expected[0]);
  assert(tail.cursor && !("Last-Event-ID" in tail));
  assert(r.page(tail, 200, last, save));
  const stream = r.next();
  assert.deepEqual(stream, { "Last-Event-ID": expected[1] });
  assert(frames[0] === ": ping\n\n" && replay[0] === frames[0] && replay.length === 2);
  assert(r.frame(stream, frames[0], save));
  assert.deepEqual(seen, expected.slice(0, 2));
  assert(r.frame(stream, frames[1], save));
  assert(r.frame(stream, frames[1], save));
  let failed;
  assert(!r.frame(stream, frames[2], seq => { failed = seq; return false; }) && failed === expected[3]);
  assert(!r.frame(stream, frames[2], save));
  const retry = r.next();
  assert.deepEqual(retry, { "Last-Event-ID": expected[2] });
  for (const frame of replay) assert(r.frame(retry, frame, save));
  assert.deepEqual(seen, expected);
  assert.deepEqual(r.next(), { "Last-Event-ID": expected[3] });
});

test("L04/12 history interruption keeps exactly the successful prefix", () => {
  const r = new SessionReader(), seen = [];
  const save = seq => { seen.push(seq); return true; };
  assert(r.begin(scope));
  const page = r.next();
  assert(!r.page(page, 200, all, seq => seq !== expected[2] && save(seq)));
  assert.deepEqual(seen, expected.slice(0, 2));
  assert(!r.page(page, 200, all, save));
  assert.deepEqual(r.next(), { after_seq: expected[1], cursor: null });
  assert(r.page(r.next(), 200, all, save));
  assert.deepEqual(seen, expected);
  assert.equal(r.next()["Last-Event-ID"], expected[3]);
});

test("L02/06/07/09 empty pages, stale requests, authority and filter changes", () => {
  const r = new SessionReader();
  assert(r.begin(scope));
  const oldPage = r.next();
  assert(r.begin({ identity: "other", session: "s" }) && r.begin(scope));
  assert(!r.page(oldPage, 200, all, accept));
  assert(r.page(r.next(), 200, first, accept));
  assert(!r.page(r.next(), 500, empty, accept));
  assert.equal(r.next().after_seq, expected[0]);
  assert(r.page(r.next(), 200, empty, accept));
  const oldStream = r.next();
  assert.equal(oldStream["Last-Event-ID"], expected[0]);
  assert(!r.begin({ ...scope, visibility: "student" }) && !r.next());
  assert(r.begin({ identity: "other", session: "s" }) && r.begin(scope));
  const page = r.next();
  assert(r.page(page, 200, empty, accept));
  const current = r.next();
  assert.equal(current["Last-Event-ID"], "0");
  assert(!r.frame(oldStream, frames[1], accept));
  assert(!r.frame(current, frames[1], () => r.begin(scope)));
  assert.equal(r.next().after_seq, "0");
  assert(!r.page(r.next(), 403, empty, accept) && !r.next());
  assert(r.begin({ ...scope, session: "other" }));
  assert(!r.page(r.next(), 200, all, accept));
  r.invalidate();
  assert.equal(r.next(), null);
});

test("L11/12 exact tokens only, no number fallback even for safe inputs", t => {
  const r = new SessionReader();
  assert(r.begin(scope));
  for (const value of ["0", "-1", "1.0", "1e1", '"1"', "null", "true", "9223372036854775808"]) {
    assert(!r.page(r.next(), 200, first.replace('"seq":' + expected[0], '"seq":' + value), accept));
    assert.equal(r.next().after_seq, "0");
  }
  const parse = JSON.parse;
  t.mock.method(JSON, "parse", (s, fn) => parse(s, fn && ((k, v) => fn(k, v))));
  assert(!r.page(r.next(), 200, first, accept));
  assert.equal(r.next().after_seq, "0");
});

test("L04/07/12 invalid frame, stale connection and callback failure", () => {
  const r = new SessionReader(), frame = frames[1];
  assert(r.begin(scope) && r.page(r.next(), 200, empty, accept));
  const old = r.next(), fresh = r.next();
  assert(!r.frame(old, frame, accept));
  assert(r.frame(fresh, frame.replace('"payload_json":{', '"payload_json":{"seq":0,'), accept));
  assert.equal(r.next()["Last-Event-ID"], expected[2]);
  const lastData = frames[2].replace('"seq":' + expected[3], '"seq":' + expected[3] + '.0');
  for (const bad of [lastData, frame.slice(frame.indexOf("\n") + 1), "id: 1\n" + frame,
    frame.replace(expected[2], expected[1]), frame.replace('"seq":', '"s\\u0065q":1,"seq":'),
    frame.replaceAll('"session_id":"s"', '"session_id":"other"'), frame.replace("data:", "data: null\n")]) {
    const ticket = r.next();
    assert(!r.frame(ticket, bad, accept));
    assert(!r.frame(ticket, frames[2], accept));
  }
  for (const callback of [async () => true, () => Promise.resolve(true), () => { throw Error("probe"); }]) {
    assert(!r.frame(r.next(), frames[2], callback));
    assert.equal(r.next()["Last-Event-ID"], expected[2]);
  }
});

for (const status of [401, 403]) {
  for (const switched of [false, true]) {
    test("L07 late " + status + (switched ? " from former identity" : " within generation"), () => {
      const r = new SessionReader(), seen = [];
      const save = seq => { seen.push(seq); return true; };
      assert(r.begin(scope));
      const earlier = r.next();
      if (switched) {
        assert(r.begin({ ...scope, identity: "other" }));
        assert(r.begin(scope));
      }
      const active = r.next();
      assert(!r.page(earlier, status, empty, save));
      const consumed = r.page(active, 200, all, save);
      assert.deepEqual(seen, switched ? expected : []);
      assert.equal(consumed, switched);
      assert.deepEqual(r.next(), switched ? { "Last-Event-ID": expected[3] } : null);
    });
  }
}
