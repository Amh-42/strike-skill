// strike · scan.js: run inside an upwork.com tab via the browser JS tool.
// Set first: window.STRIKE = {terms:["n8n","stripe webhook"], perPage:50, extra:"&payment_verified=1",
//                             maxHours:24, descLen:160, compact:true}
// maxHours, descLen and compact are optional. They keep the output small: compact drops url and level.
// Keeps tiles in the page at window.__strike.tiles (merged by id across calls; reset:true starts over) and
// returns a short JSON summary. Tool results are cut at about 1 KB, so copy.js moves the data out.
// Pass return:true to get the full array instead: [{id,url,title,term,hours,type,budget,level,proposals,spent,rating,location,verified,skills,desc}]
// Read-only: GET requests to search pages only. Do not navigate the tab between calls: that clears the buffer.

// ---- selectors: the only part to update when Upwork changes its markup ----
const SEL = {
  tile: 'article[data-test~="JobTile"], [data-test~="JobTile"], article.job-tile, article[data-ev-job-uid]', // logged out · logged in
  title: '[data-test~="job-tile-title-link"]',
  posted: '[data-test~="job-pubilshed-date"], [data-test~="job-published-date"]',
  type: '[data-test~="job-type-label"]',
  fixed: '[data-test~="is-fixed-price"]',
  level: '[data-test~="experience-level"]',
  proposals: '[data-test~="proposals-tier"]',
  spent: '[data-test~="total-spent"]',
  rating: '[data-test~="total-feedback"]',
  location: '[data-test~="location"]',
  verified: '[data-test~="payment-verified"], [data-test~="payment-verification-status"]',
  token: '[data-test~="token"]',
  desc: '[data-test~="JobDescription"], [data-test~="job-description-text"], .air3-line-clamp > p, p.rr-mask',
};
// ---------------------------------------------------------------------------

const cfg = window.STRIKE || {};
const terms = cfg.terms || [];
const perPage = cfg.perPage || 50;
const extra = cfg.extra ?? '&payment_verified=1';
const maxHours = cfg.maxHours || Infinity;
const descLen = cfg.descLen || 600;
const txt = (el) => (el ? el.textContent.replace(/\s+/g, ' ').trim() : '');

function hoursAgo(s) {
  s = (s || '').toLowerCase();
  if (/just now|second/.test(s)) return 0;
  const n = parseFloat((s.match(/(\d+(?:\.\d+)?)/) || [])[1] || '1');
  if (/minute/.test(s)) return n / 60;
  if (/hour/.test(s)) return n;
  if (/yesterday/.test(s)) return 24;
  if (/day/.test(s)) return n * 24;
  if (/week/.test(s)) return (/last/.test(s) ? 1 : n) * 168;
  if (/month/.test(s)) return (/last/.test(s) ? 1 : n) * 720;
  return 999;
}

async function scanTerm(term) {
  const url = `/nx/search/jobs/?q=${encodeURIComponent(term)}&sort=recency&per_page=${perPage}${extra}`;
  const html = await (await fetch(url, { credentials: 'include' })).text();
  const doc = new DOMParser().parseFromString(html, 'text/html');
  return [...doc.querySelectorAll(SEL.tile)].map((t) => {
    const a = t.querySelector(SEL.title);
    const href = a ? a.getAttribute('href') : '';
    const uid = t.getAttribute('data-ev-job-uid');
    const id = (href.match(/~0[0-9a-z]+/i) || [''])[0] || (uid ? `~02${uid}` : '');
    const all = txt(t);
    const typeTxt = txt(t.querySelector(SEL.type)) || (all.match(/Hourly[^A-Z]*|Fixed[- ]price/) || [''])[0];
    const budget = txt(t.querySelector(SEL.fixed)) || (all.match(/(?:Est\. budget|Budget):?\s*\$[\d,.]+[kK]?/) || [''])[0] || (typeTxt.match(/\$[\d.,]+\s*-\s*\$[\d.,]+/) || [''])[0];
    return {
      id,
      url: id ? `https://www.upwork.com/jobs/${id}` : '',
      title: txt(a),
      term,
      hours: +hoursAgo(txt(t.querySelector(SEL.posted)) || (all.match(/Posted [^A-Z]+ago|Posted yesterday/) || [''])[0]).toFixed(2),
      type: /fixed/i.test(typeTxt) ? 'fixed' : 'hourly',
      rate: typeTxt,
      budget,
      level: txt(t.querySelector(SEL.level)),
      proposals: txt(t.querySelector(SEL.proposals)).replace(/^Proposals:\s*/i, '') || (all.match(/Proposals:\s*([^A-Z]+)/) || [])[1] || '',
      spent: txt(t.querySelector(SEL.spent)),
      rating: txt(t.querySelector(SEL.rating)),
      location: txt(t.querySelector(SEL.location)),
      verified: t.querySelector(SEL.verified) ? !/unverified|not verified/i.test(txt(t.querySelector(SEL.verified))) : (/payment unverified/i.test(all) ? false : null),
      skills: [...t.querySelectorAll(SEL.token)].map(txt).slice(0, 12),
      desc: txt(t.querySelector(SEL.desc)).slice(0, descLen),
    };
  }).filter((j) => j.id && j.hours <= maxHours)
    .map((j) => (cfg.compact ? (({ url, level, ...rest }) => rest)(j) : j));
}

window.__strike = cfg.reset || !window.__strike ? { tiles: {}, details: {} } : window.__strike;
const byId = window.__strike.tiles;
const out = [];
const sum = { added: 0, perTerm: {}, errors: [] };
for (const term of terms) {
  try {
    const got = await scanTerm(term);
    sum.perTerm[term] = got.length;
    if (!got.length && /captcha|verify you are human|challenge/i.test(document.title)) sum.errors.push('challenge page');
    for (const j of got) {
      if (byId[j.id]) { byId[j.id].also = [...new Set((byId[j.id].also || []).concat(term))].filter((t) => t !== byId[j.id].term); continue; }
      byId[j.id] = j; out.push(j); sum.added++;
    }
  } catch (e) { sum.errors.push(`${term}: ${String(e).slice(0, 80)}`); }
  await new Promise((r) => setTimeout(r, 700 + Math.random() * 600)); // gentle pacing
}
sum.total = Object.keys(byId).length;
JSON.stringify(cfg.return ? out : sum);
