// 스포츠 한눈정리 - 조회수·익명 댓글 API (Cloudflare Workers + D1)
// 원본 IP는 저장하지 않는다: 중복 확인용 암호화 값(iphash)과 화면 표시용 앞자리(ip_masked)만 저장.

import { ADMIN_HTML } from "./admin.js";

const SITE = "https://sportshannun.com";
const ALLOWED_ORIGINS = [SITE, "https://sportshannun.com", "https://www.sportshannun.com", "https://good-delishop.github.io"];
const SLUG_RE = /^[a-z0-9-]{1,80}$/;
const NICK_MAX = 12;
const BODY_MIN = 2;
const BODY_MAX = 500;

// 욕설·도박·광고 차단어 (공백·특수문자를 뺀 글자에서 검사)
const BLOCK_WORDS = [
  "시발", "씨발", "씨팔", "ㅅㅂ", "ㅆㅂ", "병신", "ㅂㅅ", "개새끼", "개새기", "좆", "지랄", "ㅈㄹ",
  "미친놈", "미친년", "느금", "니애미", "니애비", "애미뒤", "꺼져", "닥쳐",
  "카지노", "바카라", "홀덤", "슬롯사이트", "먹튀", "텔레그램", "텔레문의", "카톡문의", "대출", "성인방송",
];
const LINK_RE = /(https?:\/\/|www\.|\.com\b|\.net\b|\.kr\b|\.io\b|\.me\b|bit\.ly|t\.me)/i;
const PHONE_RE = /01[016789][-\s.]?\d{3,4}[-\s.]?\d{4}/;

const knownSlugs = new Map(); // 존재하는 글인지 확인 결과 캐시 (slug -> {ok, at})

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const origin = req.headers.get("Origin") || "";
    const cors = {
      "Access-Control-Allow-Origin": ALLOWED_ORIGINS.includes(origin) ? origin : SITE,
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
      "Access-Control-Max-Age": "86400",
      Vary: "Origin",
    };
    const json = (data, status = 200) =>
      new Response(JSON.stringify(data), {
        status,
        headers: { ...cors, "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" },
      });

    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    // 쓰기 요청은 우리 사이트에서 온 것만 받는다
    if (req.method === "POST" && !ALLOWED_ORIGINS.includes(origin)) return json({ error: "허용되지 않은 요청입니다." }, 403);

    try {
      const ip = req.headers.get("CF-Connecting-IP") || "0.0.0.0";

      // 조회수 +1 (같은 IP는 글마다 한 번만)
      if (url.pathname === "/api/view" && req.method === "POST") {
        const { slug, own } = await readJson(req);
        if (!(await validSlug(slug))) return json({ error: "잘못된 글입니다." }, 400);
        if (!own && !isBot(req)) { // 운영자 기기·검색 로봇은 세지 않는다
          await env.DB.prepare("INSERT OR IGNORE INTO views (slug, iphash, created_at) VALUES (?, ?, ?)")
            .bind(slug, await hashIp(ip, env), new Date().toISOString()).run();
        }
        const row = await env.DB.prepare("SELECT COUNT(*) AS n FROM views WHERE slug = ?").bind(slug).first();
        return json({ views: row.n });
      }

      // 방문 기록 (운영자 통계용): 하루·페이지·방문자마다 1줄. 유입 사이트는 이름(host)만 받는다
      if (url.pathname === "/api/visit" && req.method === "POST") {
        const d = await readJson(req);
        const path = String(d.path || "");
        if (!PATH_RE.test(path)) return json({ error: "잘못된 주소입니다." }, 400);
        const ref = /^[a-z0-9.-]{1,80}$/i.test(d.ref || "") ? d.ref.toLowerCase() : "";
        const ua = req.headers.get("User-Agent") || "";
        const src = isBot(req) ? "bot" : classify(ref, ua);
        const now = new Date();
        await env.DB.prepare("INSERT OR IGNORE INTO visits (day, path, iphash, src, ref, device, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)")
          .bind(kst(now).slice(0, 10), path, await hashIp(ip, env), src, src === "other" ? ref : "", /Mobi|Android|iPhone|iPad/i.test(ua) ? "m" : "p", now.toISOString()).run();
        return json({ ok: true });
      }

      // 운영자 전용 통계 화면(내용 없음)과 데이터(비밀 열쇠 필요)
      if (url.pathname === "/admin" && req.method === "GET") {
        return new Response(ADMIN_HTML, { headers: {
          "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow",
          "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff",
          "Content-Security-Policy": `default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self' ${SITE}; form-action 'none'; base-uri 'none'; frame-ancestors 'none'`,
        } });
      }
      if (url.pathname === "/admin/data" && req.method === "GET") {
        if (!(await isOwner(req, env))) return json({ error: "권한이 없습니다." }, 401);
        return json(await stats(env, Math.min(90, Math.max(1, parseInt(url.searchParams.get("days"), 10) || 7))));
      }

      // 여러 글의 조회수 (목록 화면용)
      if (url.pathname === "/api/views" && req.method === "GET") {
        const slugs = (url.searchParams.get("slugs") || "").split(",").filter((s) => SLUG_RE.test(s)).slice(0, 60);
        if (!slugs.length) return json({ views: {} });
        const q = `SELECT slug, COUNT(*) AS n FROM views WHERE slug IN (${slugs.map(() => "?").join(",")}) GROUP BY slug`;
        const { results } = await env.DB.prepare(q).bind(...slugs).all();
        const views = {};
        for (const r of results) views[r.slug] = r.n;
        return json({ views });
      }

      // 공감(글마다 IP 암호화 값 1개당 1개, 같은 걸 다시 누르면 취소)
      if (url.pathname === "/api/react") {
        const TYPES = ["good", "fun", "wow", "more"];
        const counts = async (slug) => {
          const { results } = await env.DB.prepare("SELECT type, COUNT(*) AS n FROM reactions WHERE slug = ? GROUP BY type").bind(slug).all();
          const c = {};
          for (const r of results) c[r.type] = r.n;
          return c;
        };
        const iphash = await hashIp(ip, env);
        if (req.method === "GET") {
          const slug = url.searchParams.get("slug") || "";
          if (!SLUG_RE.test(slug)) return json({ error: "잘못된 글입니다." }, 400);
          const mine = await env.DB.prepare("SELECT type FROM reactions WHERE slug = ? AND iphash = ?").bind(slug, iphash).first();
          return json({ counts: await counts(slug), mine: mine ? mine.type : null });
        }
        if (req.method === "POST") {
          const { slug, type } = await readJson(req);
          if (!TYPES.includes(type)) return json({ error: "잘못된 요청입니다." }, 400);
          if (!(await validSlug(slug))) return json({ error: "잘못된 글입니다." }, 400);
          const cur = await env.DB.prepare("SELECT type FROM reactions WHERE slug = ? AND iphash = ?").bind(slug, iphash).first();
          let mine = type;
          if (cur && cur.type === type) {
            await env.DB.prepare("DELETE FROM reactions WHERE slug = ? AND iphash = ?").bind(slug, iphash).run();
            mine = null;
          } else {
            await env.DB.prepare("INSERT INTO reactions (slug, iphash, type, created_at) VALUES (?, ?, ?, ?) ON CONFLICT(slug, iphash) DO UPDATE SET type = excluded.type, created_at = excluded.created_at")
              .bind(slug, iphash, type, new Date().toISOString()).run();
          }
          return json({ counts: await counts(slug), mine });
        }
      }

      // 댓글 목록
      if (url.pathname === "/api/comments" && req.method === "GET") {
        const slug = url.searchParams.get("slug") || "";
        if (!SLUG_RE.test(slug)) return json({ error: "잘못된 글입니다." }, 400);
        const { results } = await env.DB.prepare(
          "SELECT id, nick, body, ip_masked AS ip, created_at FROM comments WHERE slug = ? AND hidden = 0 ORDER BY id ASC LIMIT 300"
        ).bind(slug).all();
        return json({ comments: results });
      }

      // 댓글 등록
      if (url.pathname === "/api/comments" && req.method === "POST") {
        const data = await readJson(req);
        if (data.website) return json({ ok: true }); // 스팸 봇용 숨은 칸에 값이 있으면 조용히 무시
        const slug = String(data.slug || "");
        if (!(await validSlug(slug))) return json({ error: "잘못된 글입니다." }, 400);
        const nick = clean(data.nick).slice(0, NICK_MAX) || "익명";
        const body = clean(data.body, true);
        if (body.length < BODY_MIN) return json({ error: `댓글을 ${BODY_MIN}자 이상 써 주세요.` }, 400);
        if (body.length > BODY_MAX) return json({ error: `댓글은 ${BODY_MAX}자까지 쓸 수 있어요.` }, 400);
        if (LINK_RE.test(body) || LINK_RE.test(nick)) return json({ error: "링크(주소)는 댓글에 쓸 수 없어요." }, 400);
        if (PHONE_RE.test(body)) return json({ error: "전화번호 같은 개인정보는 쓸 수 없어요." }, 400);
        if (hasBlocked(body) || hasBlocked(nick)) return json({ error: "욕설·광고성 표현이 있어 등록할 수 없어요." }, 400);

        const iphash = await hashIp(ip, env);
        const now = new Date();
        const since = (sec) => new Date(now.getTime() - sec * 1000).toISOString();
        const recent = await env.DB.prepare("SELECT COUNT(*) AS n FROM comments WHERE iphash = ? AND created_at > ?")
          .bind(iphash, since(30)).first();
        if (recent.n > 0) return json({ error: "잠시 후 다시 등록해 주세요. (30초에 1개)" }, 429);
        const daily = await env.DB.prepare("SELECT COUNT(*) AS n FROM comments WHERE iphash = ? AND created_at > ?")
          .bind(iphash, since(86400)).first();
        if (daily.n >= 20) return json({ error: "오늘은 댓글을 더 쓸 수 없어요. (하루 20개)" }, 429);
        const dup = await env.DB.prepare("SELECT COUNT(*) AS n FROM comments WHERE iphash = ? AND body = ? AND created_at > ?")
          .bind(iphash, body, since(86400)).first();
        if (dup.n > 0) return json({ error: "같은 댓글이 이미 등록되어 있어요." }, 409);

        const ipMasked = maskIp(ip);
        const created = now.toISOString();
        const res = await env.DB.prepare(
          "INSERT INTO comments (slug, nick, body, ip_masked, iphash, created_at) VALUES (?, ?, ?, ?, ?, ?)"
        ).bind(slug, nick, body, ipMasked, iphash, created).run();
        return json({ comment: { id: res.meta.last_row_id, nick, body, ip: ipMasked, created_at: created } }, 201);
      }

      if (url.pathname === "/" || url.pathname === "/api") return json({ ok: true, service: "sports-site-api" });
      return json({ error: "없는 주소입니다." }, 404);
    } catch (e) {
      console.error(e);
      return json({ error: "잠시 후 다시 시도해 주세요." }, 500);
    }
  },

  // 매일 정리: 90일 지난 댓글의 IP 암호화 값은 지운다 (화면용 앞자리 IP는 유지)
  async scheduled(event, env) {
    const cutoff = new Date(Date.now() - 90 * 86400 * 1000).toISOString();
    await env.DB.prepare("UPDATE comments SET iphash = '' WHERE created_at < ? AND iphash != ''").bind(cutoff).run();
    await env.DB.prepare("DELETE FROM visits WHERE created_at < ?").bind(cutoff).run(); // 방문 기록은 90일만 보관
  },
};

const PATH_RE = /^\/(?:(?:p|i|category|archive)\/[a-z0-9-]{1,80}\.html|(?:search|about|privacy)\.html)?$/;
const BOT_UA = /bot|crawl|spider|yeti|slurp|headless|lighthouse|facebookexternalhit|scrap|preview|python|curl/i;
const BOT_ORG = /amazon|google|microsoft|digitalocean|hetzner|ovh|oracle|linode|vultr|naver|tencent|alibaba/i; // 서버용 회선

function isBot(req) {
  return BOT_UA.test(req.headers.get("User-Agent") || "") || BOT_ORG.test((req.cf && req.cf.asOrganization) || "");
}

function classify(ref, ua) {
  const is = (d) => ref === d || ref.endsWith("." + d);
  if (["sportshannun.com", "good-delishop.github.io"].some(is)) return "internal";
  if (is("search.naver.com")) return "naver";
  if (is("naver.com") || is("naver.me")) return "naver_etc";
  if (/(^|\.)google\.[a-z.]{2,6}$/.test(ref)) return "google";
  if (is("daum.net")) return "daum";
  if (is("bing.com")) return "bing";
  if (["instagram.com", "facebook.com", "t.co", "x.com", "threads.net", "youtube.com", "kakao.com"].some(is)) return "sns";
  if (ref) return "other";
  if (/KAKAOTALK|Instagram|FBAN|FBAV/i.test(ua)) return "sns";
  if (/NAVER\(inapp/i.test(ua)) return "naver_etc";
  return "direct";
}

function kst(d) {
  return new Date(new Date(d).getTime() + 9 * 3600 * 1000).toISOString().replace("T", " ");
}

async function isOwner(req, env) {
  const given = (req.headers.get("Authorization") || "").replace(/^Bearer /, "");
  if (!env.STATS_KEY || env.STATS_KEY.length < 20 || !given) return false;
  const h = (v) => crypto.subtle.digest("SHA-256", new TextEncoder().encode(v));
  const [a, b] = (await Promise.all([h(given), h(env.STATS_KEY)])).map((x) => new Uint8Array(x));
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a[i] ^ b[i];
  return diff === 0;
}

async function stats(env, days) {
  const from = kst(Date.now() - (days - 1) * 86400 * 1000).slice(0, 10);
  const fromIso = new Date(from + "T00:00:00+09:00").toISOString();
  const [v, r, c, lc] = await env.DB.batch([
    env.DB.prepare("SELECT day, path, iphash, src, ref, device, created_at FROM visits WHERE day >= ? ORDER BY created_at DESC LIMIT 20000").bind(from),
    env.DB.prepare("SELECT COUNT(*) AS n FROM reactions WHERE created_at >= ?").bind(fromIso),
    env.DB.prepare("SELECT COUNT(*) AS n FROM comments WHERE hidden = 0 AND created_at >= ?").bind(fromIso),
    env.DB.prepare("SELECT slug, nick, body, created_at FROM comments WHERE hidden = 0 ORDER BY id DESC LIMIT 10"),
  ]);
  const rows = v.results.filter((x) => x.src !== "bot");
  const ids = new Map(); // 방문자 구분값은 내보내지 않고 번호로만 보여 준다
  for (const x of [...rows].reverse()) if (!ids.has(x.iphash)) ids.set(x.iphash, ids.size + 1);
  const group = (list, key) => {
    const m = new Map();
    for (const x of list) { if (!m.has(x[key])) m.set(x[key], new Set()); m.get(x[key]).add(x.iphash); }
    return m;
  };
  const count = {};
  for (const x of rows) if (x.src !== "internal") count[x.src] = (count[x.src] || 0) + 1;
  const desc = (a, b) => b.n - a.n;
  return {
    visitors: ids.size,
    pageviews: rows.length,
    bots: v.results.length - rows.length,
    reactions: r.results[0].n,
    comments: c.results[0].n,
    sources: Object.entries(count).map(([src, n]) => ({ src, n })).sort(desc),
    pages: [...group(rows, "path")].map(([path, set]) => ({ path, n: set.size })).sort(desc).slice(0, 15),
    daily: [...group(rows, "day")].map(([day, set]) => ({ day, n: set.size })),
    recent: rows.slice(0, 30).map((x) => ({ path: x.path, v: ids.get(x.iphash), src: x.src, ref: x.ref, device: x.device, kst: kst(x.created_at) })),
    latestComments: lc.results.map((x) => ({ slug: x.slug, nick: x.nick, body: x.body, kst: kst(x.created_at) })),
  };
}

async function readJson(req) {
  const t = await req.text();
  if (t.length > 4000) throw new Error("too large");
  try { return JSON.parse(t) || {}; } catch { return {}; }
}

function clean(v, multiline = false) {
  let s = String(v || "").normalize("NFC");
  s = s.replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F\u200B-\u200F\u202A-\u202E\u2066-\u2069]/g, "");
  s = multiline ? s.replace(/\r\n?/g, "\n").replace(/\n{3,}/g, "\n\n") : s.replace(/\s+/g, " ");
  return s.trim();
}

function hasBlocked(text) {
  const t = text.replace(/[\s\d.,!?~^*_\-+=|/\\'"`·ㆍ]/g, "").toLowerCase();
  return BLOCK_WORDS.some((w) => t.includes(w));
}

async function validSlug(slug) {
  if (!SLUG_RE.test(slug || "")) return false;
  const c = knownSlugs.get(slug);
  if (c && Date.now() - c.at < 3600 * 1000) return c.ok;
  let ok = false;
  try {
    const r = await fetch(`${SITE}/p/${slug}.html`, { method: "HEAD", cf: { cacheTtl: 600 } });
    ok = r.ok;
  } catch { ok = false; }
  knownSlugs.set(slug, { ok, at: Date.now() });
  return ok;
}

async function hashIp(ip, env) {
  const salt = env.IP_SALT || "";
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(salt + "|" + ip));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function maskIp(ip) {
  if (ip.includes(".")) {
    const p = ip.split(".");
    return `${p[0]}.${p[1]}.*.*`;
  }
  const p = ip.split(":").filter(Boolean);
  return `${p[0] || "0"}:${p[1] || "0"}:*:*`;
}
