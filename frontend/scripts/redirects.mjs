// Same-origin proxy to the API, so session cookies stay first-party.
import { writeFileSync } from "node:fs";

const api = (process.env.MEDFLOW_API_URL ?? "").replace(/\/+$/, "");
if (!/^https:\/\/[a-z0-9.-]+$/i.test(api)) {
  console.error("Set MEDFLOW_API_URL to the backend address, e.g. https://medflow-api.onrender.com");
  process.exit(1);
}
writeFileSync("dist/_redirects", `/api/*  ${api}/api/:splat  200!\n/*  /index.html  200\n`);
console.log("Redirects written for", api);
