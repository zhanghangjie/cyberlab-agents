// R-132 E1. Offline wire fixture -> actual reader tickets -> encoded request components.
import { readFileSync } from "node:fs";
import { SessionReader } from "./event_sequence.mjs";

function check(valid) {
  if (!valid) throw new Error("Invalid resume fixture");
}

function query(ticket) {
  const params = new URLSearchParams({ session_id: "s", after_seq: ticket.after_seq });
  if (ticket.cursor !== null) params.set("cursor", ticket.cursor);
  return params.toString();
}

try {
  const { first, last, empty, all, frames, replay } = JSON.parse(readFileSync(0, "utf8"));
  const r = new SessionReader(), scope = { identity: "student", session: "s" };
  const accept = () => true;
  check(r.begin(scope));
  const start = r.next();
  check(r.page(start, 200, first, accept));
  const page = r.next();
  check(page.cursor === Buffer.from(":" + page.after_seq).toString("base64"));
  // Synthetic overlap: replay all rows, stop after the first new success, keep the old cursor.
  let calls = 0;
  check(!r.page(page, 200, all, () => ++calls === 1) && calls === 2);
  const retry = r.next();
  check(retry.cursor === page.cursor && BigInt(retry.after_seq) > BigInt(page.after_seq));
  const queries = { start: query(start), page: query(page), retry: query(retry) };
  check(r.begin(scope) && r.page(r.next(), 200, empty, accept));
  const zero = r.next();
  check(r.begin(scope) && r.page(r.next(), 200, first, accept) && r.page(r.next(), 200, last, accept));
  const edge = r.next();
  check(r.frame(edge, frames[1], accept));
  const adjacent = r.next();
  check(r.frame(adjacent, replay[1], accept));
  const maximum = r.next();
  const ids = [zero, edge, adjacent, maximum].map(ticket => ticket["Last-Event-ID"]);
  check(ids.join() === "0,9007199254740992,9007199254740993,9223372036854775807");
  const headers = { absent: {}, zero, edge, adjacent, maximum };
  console.log(JSON.stringify({ queries, headers }));
} catch {
  console.error("Cannot encode resume requests");
  process.exitCode = 1;
}
