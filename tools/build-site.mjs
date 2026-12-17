// Renders docs/*.md into ./site and fails on a document-list mismatch.
import { readFileSync, writeFileSync, readdirSync, mkdirSync, rmSync, copyFileSync } from 'node:fs';
import { marked } from 'marked';
const root = new URL('../', import.meta.url);
const out = new URL('site/', root);
rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });
const order = ['UMUMIY_KORINISH','PRODUCT_REQUIREMENTS','SOFTWARE_REQUIREMENTS','BUSINESS_RULES','SYSTEM_ARCHITECTURE','DATABASE_DESIGN','ERD','API_SPECIFICATION','UI_UX_GUIDELINES','DESIGN_SYSTEM','SECURITY_POLICY','TENANT_ISOLATION','TESTING_STRATEGY','DEPLOYMENT_GUIDE','COMPLIANCE_CHECKLIST','DEVELOPMENT_ROADMAP','RISK_REGISTER','OPEN_QUESTIONS'];
const found = readdirSync(new URL('docs/', root)).filter(f => f.endsWith('.md')).map(f => f.slice(0, -3));
const mismatch = [...order.filter(n => !found.includes(n)), ...found.filter(n => !order.includes(n))];
if (mismatch.length) throw new Error('Document list mismatch: ' + mismatch);
const slug = n => (n === order[0] ? 'index' : n.toLowerCase().replace(/_/g, '-')) + '.html';
const title = md => md.match(/^# (.+)$/m)[1].trim();
const docs = order.map(n => ({ n, md: readFileSync(new URL(`docs/${n}.md`, root), 'utf8') }));
for (const doc of docs) {
  const nav = docs.map(d => `<a href="${slug(d.n)}"${d === doc ? ' aria-current="page"' : ''}>${title(d.md).replace(/^MedFlow( —)? /, '')}</a>`).join('');
  const body = marked.parse(doc.md)
    .replace(/<pre><code class="language-mermaid">([\s\S]*?)<\/code><\/pre>/g, '<pre class="mermaid">$1</pre>')
    .replace(/<table>/g, '<div class="t"><table>').replace(/<\/table>/g, '</table></div>')
    .replace(/\b([A-Z_]{3,})\.md\b/g, (m, n) => order.includes(n) ? `<a href="${slug(n)}">${m}</a>` : m);
  const mermaid = body.includes('class="mermaid"') ? '<script type="module">import m from "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs";m.initialize({startOnLoad:true})</script>' : '';
  writeFileSync(new URL(slug(doc.n), out), `<!doctype html><html lang="${doc === docs[0] ? 'uz' : 'en'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>${title(doc.md)}</title><link rel="stylesheet" href="style.css"></head><body><nav><strong>MedFlow</strong>${nav}</nav><main>${body}</main>${mermaid}</body></html>`);
}
copyFileSync(new URL('tools/style.css', root), new URL('style.css', out));
console.log(`OK: ${docs.length} pages in site/`);
