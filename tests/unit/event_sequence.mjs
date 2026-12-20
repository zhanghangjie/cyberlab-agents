// R-132 §3.7. Offline single-session reference; the caller supplies ordered, authorized replies.
import { isAsyncFunction, isPromise } from "node:util/types";
function check(ok) {
  if (!ok) throw new Error("Invalid event input");
}

function parse(raw) {
  check(typeof raw === "string");
  const value = JSON.parse(raw, (key, item, context) => {
    if (key !== "seq") return item;
    const text = context?.source;
    return typeof text === "string" && /^[1-9]\d{0,18}$/.test(text) ? BigInt(text) : null;
  });
  // JSON.parse retains only the last duplicate. Inspect member names on already valid JSON.
  const stack = [];
  for (const [token, colon] of raw.matchAll(/"(?:[^"\\]|\\.)*"(\s*:)?|[{}]/g)) {
    if (token === "{") stack.push(new Set());
    else if (token === "}") stack.pop();
    else if (colon) {
      const name = JSON.parse(token.slice(0, -colon.length));
      check(!stack.at(-1).has(name));
      stack.at(-1).add(name);
    }
  }
  return value;
}

// One complete server frame, never an arbitrary network chunk.
function data(raw) {
  check(typeof raw === "string");
  const frame = raw.replaceAll("\r\n", "\n");
  if (frame === ": ping\n\n") return null;
  const parts = /^id: ([0-9]{1,19})\nevent: ([^\r\n]+)\ndata: ([^\r\n]+)\nretry: 3000\n\n$/.exec(frame);
  check(parts);
  const item = parse(parts[3]);
  check(item.seq === BigInt(parts[1]) && item.event_type === parts[2]);
  return item;
}

export class SessionReader {
  #session;
  #ticket;
  #issued = new WeakSet();
  #last;
  #cursor;
  #live;
  #busy = false;

  invalidate() {
    this.#issued = new WeakSet();
    this.#ticket = this.#session = this.#cursor = null;
    this.#last = 0n;
    this.#live = false;
  }
  begin(scope) {
    this.invalidate();
    if (!scope || Object.keys(scope).length !== 2 || !Object.hasOwn(scope, "identity") ||
        !Object.hasOwn(scope, "session")) return false;
    for (const v of [scope.identity, scope.session]) {
      if (typeof v !== "string" || !v.trim() || v.includes("\0")) return false;
    }
    this.#session = scope.session;
    return true;
  }

  // Each call replaces the old request. Reissue on failure from the last confirmed prefix.
  next() {
    if (!this.#session || this.#busy) return null;
    const last = String(this.#last);
    this.#ticket = Object.freeze(this.#live
      ? { "Last-Event-ID": last }
      : { after_seq: last, cursor: this.#cursor });
    this.#issued.add(this.#ticket);
    return this.#ticket;
  }

  page(ticket, status, raw, commit) {
    return this.#handle(ticket, false, status, raw, commit);
  }
  frame(ticket, raw, commit) {
    return this.#handle(ticket, true, 200, raw, commit);
  }

  #handle(ticket, live, status, raw, commit) {
    // A denial invalidates the entire generation, even during another request's commit.
    if ((status === 401 || status === 403) && this.#issued.has(ticket)) {
      this.invalidate();
      return false;
    }
    if (!ticket || ticket !== this.#ticket || this.#busy || live !== this.#live) return false;
    this.#busy = true;
    try {
      check(status === 200);
      const reply = live ? data(raw) : parse(raw);
      if (live && reply === null) return true;
      const items = live ? [reply] : reply.items;
      check(Array.isArray(items) && items.length <= 100);
      if (!live && reply.next_cursor !== null) {
        check(items.length && typeof reply.next_cursor === "string" && reply.next_cursor.length);
      }
      let previous = 0n;
      for (const item of items) {
        const seq = item.seq;
        check(item.session_id === this.#session && typeof seq === "bigint" && seq < 2n ** 63n);
        check(seq >= previous);
        previous = seq;
        if (seq <= this.#last) continue;
        check(!isAsyncFunction(commit));
        const ok = commit(String(seq));
        if (isPromise(ok)) ok.catch(() => {});
        check(ok === true && ticket === this.#ticket);
        this.#last = seq;
      }
      if (!live) {
        this.#cursor = reply.next_cursor;
        this.#live = this.#cursor === null;
        this.#ticket = null;
      }
      return true;
    } catch {
      this.#ticket = null;
      return false;
    } finally {
      this.#busy = false;
    }
  }
}
