// strike · copy.js: run inside the same upwork.com tab, after scan.js or detail.js.
// Set first: window.STRIKE = {kind:"tiles"}   (or "details")
// Copies the buffered results to the clipboard as one JSON array, so strike.py can read them
// with `stash <kind> --clip`. Nothing passes through the agent's context.
// If the clipboard is blocked (window not focused), it shows the JSON in the page instead:
// read it with the get_page_text tool and pipe it to `stash <kind> -`.

const kind = (window.STRIKE || {}).kind || 'tiles';
const data = JSON.stringify(Object.values(((window.__strike || {})[kind]) || {}));
let how = 'clipboard';
try {
  await navigator.clipboard.writeText(data);
} catch (e) {
  const ta = document.createElement('textarea');
  ta.value = data;
  document.body.appendChild(ta);
  ta.select();
  const ok = document.execCommand('copy');
  ta.remove();
  if (ok) how = 'execCommand';
  else {
    document.body.innerHTML = '';
    const pre = document.createElement('pre');
    pre.id = 'strike-out';
    pre.textContent = data;
    document.body.appendChild(pre);
    how = 'page: use get_page_text';
  }
}
JSON.stringify({ kind, items: JSON.parse(data).length, bytes: data.length, how });
