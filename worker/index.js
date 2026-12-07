import boardHtml from "./.generated/board.html";

const STAGES = ["planned", "in_progress", "waiting_human", "done"];
const ISSUE = /^[a-zA-Z0-9][a-zA-Z0-9-]*\/[a-zA-Z0-9_.-]+#[1-9][0-9]*$/;
const RUN_ID = /^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$/;
const CARD_FIELDS = ["issue", "title", "stage", "next_action", "run_id"];
const CARD_COLUMNS = "issue, title, stage, next_action, run_id";
const NO_STORE = {"Cache-Control": "no-store"};

function json(body, status = 200) {
  return Response.json(body, {status, headers: NO_STORE});
}

function cardFrom(value) {
  if (!value || typeof value !== "object" || Array.isArray(value) ||
      Object.keys(value).some(key => !CARD_FIELDS.includes(key))) return null;
  const {issue, stage, run_id = null} = value;
  const title = typeof value.title === "string" ? value.title.trim() : "";
  const next_action = typeof value.next_action === "string" ? value.next_action.trim() : "";
  if (typeof issue !== "string" || issue !== issue.trim() || !ISSUE.test(issue) || !STAGES.includes(stage) ||
      !title || [...title].length > 240 || !next_action || [...next_action].length > 240 ||
      (run_id !== null && (typeof run_id !== "string" || run_id !== run_id.trim() || !RUN_ID.test(run_id)))) return null;
  return {issue, title, stage, next_action, run_id};
}

async function mayWrite(request, token) {
  const auth = request.headers.get("Authorization");
  if (!token || !auth?.startsWith("Bearer ")) return false;
  const encoder = new TextEncoder();
  const [provided, expected] = await Promise.all([
    crypto.subtle.digest("SHA-256", encoder.encode(auth.slice(7))),
    crypto.subtle.digest("SHA-256", encoder.encode(token)),
  ]);
  return crypto.subtle.timingSafeEqual(provided, expected);
}

async function putCard(request, env) {
  if (!(await mayWrite(request, env.BOARD_WRITE_TOKEN))) return json({error: "Write token required"}, 403);
  const card = cardFrom(await request.json().catch(() => null));
  if (!card) return json({error: "Invalid card"}, 400);
  await env.DB.prepare(`
    INSERT INTO cards (issue, title, stage, next_action, run_id) VALUES (?, ?, ?, ?, ?)
    ON CONFLICT(issue) DO UPDATE SET
      issue = excluded.issue, title = excluded.title, stage = excluded.stage,
      next_action = excluded.next_action, run_id = excluded.run_id,
      updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
  `).bind(card.issue, card.title, card.stage, card.next_action, card.run_id).run();
  return json(card);
}

async function summary(db, limit) {
  const [totals, waiting] = await db.batch([
    db.prepare("SELECT stage, count(*) AS count FROM cards GROUP BY stage"),
    db.prepare(`SELECT issue, next_action FROM cards WHERE stage = 'waiting_human'
      ORDER BY updated_at DESC, issue LIMIT ?`).bind(limit),
  ]);
  const counts = Object.fromEntries(STAGES.map(stage => [stage, 0]));
  for (const {stage, count} of totals.results) counts[stage] = count;
  return json({counts, waiting_human: waiting.results});
}

export default {
  async fetch(request, env, ctx) {
    if (!ctx.access) return json({error: "Cloudflare Access required"}, 403);
    const url = new URL(request.url);
    try {
      if (request.method === "GET" && url.pathname === "/") {
        return new Response(boardHtml, {headers: {
          ...NO_STORE,
          "Content-Type": "text/html; charset=utf-8",
          "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'",
        }});
      }
      if (request.method === "GET" && url.pathname === "/api/v1/board") {
        const {results} = await env.DB.prepare(
          `SELECT ${CARD_COLUMNS} FROM cards ORDER BY updated_at DESC, issue`,
        ).all();
        return json({schema_version: 1, title: env.BOARD_TITLE || "Kaggle 実験ボード", cards: results});
      }
      if (request.method === "GET" && url.pathname === "/api/v1/summary") {
        const limit = Number(url.searchParams.get("limit") ?? "5");
        if (!Number.isInteger(limit) || limit < 1 || limit > 10) return json({error: "Invalid limit"}, 400);
        return await summary(env.DB, limit);
      }
      if (url.pathname === "/api/v1/card") {
        if (request.method === "PUT") return await putCard(request, env);
        if (request.method === "GET") {
          const issue = url.searchParams.get("issue");
          if (!issue || issue !== issue.trim() || !ISSUE.test(issue)) return json({error: "Invalid Issue reference"}, 400);
          const card = await env.DB.prepare(`SELECT ${CARD_COLUMNS} FROM cards WHERE issue = ?`)
            .bind(issue).first();
          return card ? json(card) : json({error: "Issue not found"}, 404);
        }
      }
      return json({error: "Route not found"}, 404);
    } catch (error) {
      console.error("Board request failed", error);
      return json({error: "Board operation failed"}, 500);
    }
  },
};
