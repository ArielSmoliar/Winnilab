import { env } from "cloudflare:workers";
const origin = "https://arielsmoliar.github.io";
const choices = ["unchanged", "verify-first", "idempotent", "none"];
const allowed = {
  "Access-Control-Allow-Origin": origin, "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type", "Cache-Control": "no-store", Vary: "Origin",
};

export async function accept(request: Request, db?: D1Database): Promise<Response> {
  const reply = (status: number) => Response.json({received: status === 201}, {status, headers: allowed});
  if (request.headers.get("origin") !== origin) return new Response(null, {status: 403});
  if (request.method === "OPTIONS") return new Response(null, {status: 204, headers: allowed});
  if (request.method !== "POST") return reply(405);
  if (request.headers.get("content-type")?.split(";")[0].trim() !== "application/json") return reply(415);
  const length = Number(request.headers.get("content-length"));
  if (!length || length > 8192) return reply(413);

  let data;
  try { data = await request.json<Record<string, unknown>>(); } catch { return reply(400); }
  if (!data || Object.keys(data).sort().join(",") !== "choice,id,note,scenario") return reply(400);
  const {id, scenario, choice, note} = data;
  if (typeof id !== "string" || !/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(id)
      || scenario !== "camera" || typeof choice !== "string" || !choices.includes(choice)
      || typeof note !== "string" || note.length > 1000 || !note.trim() || note.includes("\u0000")) return reply(400);

  db ??= env.DB;
  if (!db) return reply(503);
  try {
    // One atomic insert bounds intake. A replay with the same random id and payload
    // acknowledges the prior insert even if the browser lost the first response.
    const now = Math.floor(Date.now() / 1000);
    const result = await db.prepare(`INSERT OR IGNORE INTO feedback (id, created, scenario, choice, note)
      SELECT ?, ?, ?, ?, ? WHERE
        (SELECT COUNT(*) FROM feedback WHERE created >= ?) < 120`).bind(id, now, scenario, choice, note.trim(), now - 60).run();
    if (result.meta.changes === 1) return reply(201);
    const same = await db.prepare("SELECT 1 FROM feedback WHERE id=? AND choice=? AND scenario=? AND note=?")
      .bind(id, choice, scenario, note.trim()).first();
    return reply(same ? 201 : 429);
  } catch { return reply(503); }
}
