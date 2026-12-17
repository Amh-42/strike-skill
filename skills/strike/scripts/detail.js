// strike · detail.js: run inside an upwork.com tab with the browser JS tool.
// Set this first: window.STRIKE = {urls:["https://www.upwork.com/jobs/~01..."]}   (up to 10 per call)
// Returns a JSON string: [{id, proposals, interviewing, invites, unanswered, connects, hires, active,
//   hireRate, jobsPosted, spent, rating, reviews, memberSince, country, verified, jss, talent, location,
//   risingOk, questions, lastViewed, avgRate, place, givenRatings, noFeedback, jobHires, bidHigh, bidAvg, bidLow, desc}]
// Keeps results in the page at window.__strike.details and returns a short JSON summary (copy.js moves the data out).
// Pass return:true to get the full array instead. descLen (default 1500) trims the description.
// Read-only: it only sends GET requests to public job pages. It works logged out too, with fewer fields.

// ---- patterns: the only part to update when Upwork changes its wording ----
const RX = {
  proposals: /Proposals:\s*([^:]+?)\s*(?=Last viewed|Interviewing|Invites|Hires|$)/i,
  lastViewed: /Last viewed by client:\s*([^:]+?)\s*(?=Interviewing|Hires|Invites|$)/i,
  interviewing: /Interviewing:\s*(\d+)/i,
  invites: /Invites sent:\s*(\d+)/i,
  unanswered: /Unanswered invites:\s*(\d+)/i,
  connects: /(?:Send a proposal for|Required Connects to submit a proposal):\s*(\d+)/i,
  connects2: /(\d+)\s+Connects?\b(?! to)/i,
  hires: /(\d+)\s+hires?\b/i,
  active: /(\d+)\s+active\b/i,
  hireRate: /(\d+)%\s+hire rate/i,
  jobsPosted: /(\d+)\s+jobs? posted/i,
  spent: /\$([\d.,]+[KkMm]?)\+?\s+total spent/i,
  rating: /Rating is\s+([\d.]+)\s+out of 5/i,
  reviews: /([\d.]+)\s+of\s+(\d+)\s+reviews?/i,
  memberSince: /Member since\s+([A-Z][a-z]{2,8}\s+\d{1,2},\s+\d{4})/,
  verified: /Payment method verified/i,
  unverified: /Payment method not verified|Payment unverified/i,
  jss: /Job Success Score:\s*At least\s*(\d+)%/i,
  talent: /Talent type:\s*(Independent|Agency|Either)/i,
  location: /Location:\s*([^:]+?)\s*(?=Talent|English|Job Success|Rising|Amount|$)/i,
  rising: /Rising Talent:\s*([A-Za-z ]+?)(?=\s[A-Z][a-z]+:|$)/,
  questions: /You will be asked to answer the following questions/i,
  avgRate: /\$([\d.,]+)\s*\/hr avg hourly rate paid/i,
  jobHires: /Activity on this job.{0,400}?Hires:\s*(\d+)/i, // only shown once someone is hired
  bids: /Bid range - High \$([\d.,]+)\s*\|\s*Avg \$([\d.,]+)\s*\|\s*Low \$([\d.,]+)/i,
  place: /(?:reviews?|No reviews yet)\s*(.{2,60}?)\s*\d{1,2}:\d{2}\s*[AP]M/i,
  // client's history: "To freelancer: Mina L. No feedback given" or "To freelancer: Abdullo D. Rating is 1.0 out of 5"
  given: /To freelancer:\s*[^.]{1,40}\.\s*(No feedback given|Rating is ([\d.]+) out of 5)/g,
};
// ----------------------------------------------------------------------------

const cfg = window.STRIKE || {};
const num = (s) => {
  if (!s) return null;
  const m = String(s).replace(/,/g, '').match(/([\d.]+)\s*([KkMm])?/);
  if (!m) return null;
  return parseFloat(m[1]) * (m[2] ? (/k/i.test(m[2]) ? 1e3 : 1e6) : 1);
};
const g = (t, rx, i = 1) => (t.match(rx) || [])[i] || null;

async function one(url) {
  const id = (url.match(/~0[0-9a-z]+/i) || [''])[0];
  const html = await (await fetch(url, { credentials: 'include' })).text();
  const doc = new DOMParser().parseFromString(html, 'text/html');
  doc.querySelectorAll('script,style,noscript').forEach((n) => n.remove());
  const t = (doc.body ? doc.body.textContent : '').replace(/\s+/g, ' ');
  const client = t.slice(Math.max(0, t.indexOf('About the client')), t.indexOf('About the client') + 1200);
  const desc = (doc.querySelector('[data-test~="Description"]') || {}).textContent || '';
  const hi = t.indexOf("Client's recent history");
  const history = hi < 0 ? '' : t.slice(hi, hi + 8000);
  const given = [...history.matchAll(RX.given)];
  return {
    id,
    proposals: g(t, RX.proposals),
    lastViewed: g(t, RX.lastViewed),
    interviewing: num(g(t, RX.interviewing)),
    invites: num(g(t, RX.invites)),
    unanswered: num(g(t, RX.unanswered)),
    connects: num(g(t, RX.connects) || g(t, RX.connects2)),
    hires: num(g(client, RX.hires)),
    active: num(g(client, RX.active)),
    hireRate: num(g(client, RX.hireRate)),
    jobsPosted: num(g(client, RX.jobsPosted)),
    spent: num(g(client, RX.spent)),
    rating: num(g(client, RX.rating)),
    reviews: num(g(client, RX.reviews, 2)),
    memberSince: g(client, RX.memberSince),
    verified: RX.verified.test(t) ? true : RX.unverified.test(t) ? false : null,
    jss: num(g(t, RX.jss)),
    talent: g(t, RX.talent),
    location: g(t, RX.location),
    rising: g(t, RX.rising),
    questions: RX.questions.test(t),
    avgRate: num(g(client, RX.avgRate)),
    jobHires: num(g(t, RX.jobHires)),
    bidHigh: num(g(t, RX.bids, 1)),
    bidAvg: num(g(t, RX.bids, 2)),
    bidLow: num(g(t, RX.bids, 3)),
    place: g(client, RX.place),
    givenRatings: given.filter((m) => m[2]).map((m) => +m[2]).slice(0, 20),
    noFeedback: given.filter((m) => !m[2]).length,
    desc: desc.replace(/\s+/g, ' ').trim().slice(0, cfg.descLen || 1500),
  };
}

window.__strike = window.__strike || { tiles: {}, details: {} };
const res = [];
const t0 = Date.now();
for (const u of (cfg.urls || []).slice(0, 10)) { // 10 pages take ~30 s; the browser tool times out at 45 s
  try { res.push(await one(u)); } catch (e) { res.push({ id: (u.match(/~0[0-9a-z]+/i) || [''])[0], error: String(e) }); }
  await new Promise((r) => setTimeout(r, 600 + Math.random() * 500));
}
for (const d of res) if (d.id && !d.error) window.__strike.details[d.id] = d;
JSON.stringify(cfg.return ? res : {
  fetched: res.length,
  ok: res.filter((d) => !d.error).length,
  withProposals: res.filter((d) => d.proposals).length,
  withSpent: res.filter((d) => d.spent != null).length,
  errors: res.filter((d) => d.error).map((d) => `${d.id}: ${String(d.error).slice(0, 60)}`),
  total: Object.keys(window.__strike.details).length,
  seconds: Math.round((Date.now() - t0) / 1000),
});
