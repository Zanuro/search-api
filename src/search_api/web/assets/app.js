import {MAX_DOCUMENTS, createSample, rerollDocuments, resizeDocuments, searches, seeded, writes}
  from "./sample.js";

const $ = id => document.getElementById(id);
const locked = document.documentElement.dataset.auth === "true";
const modal = $("modal"), results = $("results"), detail = $("detail");
const paths = {
  search: "M20 20l-5-5 M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0",
  external: "M6 18 18 6 M7 6h11v11",
  enter: "M20 5v10H4m5-5-5 5 5 5",
  plus: "M12 5v14M5 12h14", close: "M6 6l12 12M18 6 6 18",
  arrow: "M5 12h14m-6-6 6 6-6 6", back: "M19 12H5m6-6-6 6 6 6",
  key: "M15 13a5 5 0 1 0-4-4l-8 8v4h4v-3h3v-3l3-3",
  mail: "M3 5h18v14H3z M3 6l9 7 9-7",
  user: "M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 20a8 6 0 0 1 16 0",
  file: "M5 2h9l5 5v15H5z M14 2v6h5 M9 12h6m-6 4h4",
  sparkle: "M10 4q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9zM19 2v6m-3-3h6",
  refresh: "M3 10a9 9 0 0 1 15-4l2 2m0-5v5h-5m6 6a9 9 0 0 1-15 4l-2-2m0 5v-5h5",
  delete: "M3 6h18M9 6V3h6v3m-10 0 1 15h12l1-15m-9 4v7m4-7v7",
  text: "M4 5h16M4 10h10M4 15h15M4 20h8",
};
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", paths[name]);
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.append(path);
  return svg;
}
document.querySelectorAll("[data-icon]").forEach(el => el.replaceWith(icon(el.dataset.icon)));

// API content is always inserted as plain text, including snippets and JSON.
function el(tag, cls, ...children) {
  const node = document.createElement(tag);
  node.className = cls;
  node.append(...children);
  return node;
}
function button(label, fn, cls = "", symbol) {
  const node = el("button", cls, label);
  if (symbol) node.prepend(icon(symbol));
  node.type = "button";
  node.onclick = fn;
  return node;
}
function heading(label, action) {
  return el("div", "heading", el("h2", "", label), action || "");
}
function row(title, subtitle, symbol, fn, end = icon("arrow")) {
  const b = button("", fn, "row");
  b.append(el("span", "tile " + symbol, icon(symbol)),
    el("span", "grow", el("strong", "", title), el("small", "", subtitle)), end);
  return b;
}
const fullName = c => c.first_name + " " + c.last_name;
const date = d => new Date(d).toLocaleDateString("en-GB", {dateStyle:"medium"});
let key = "", busy = false, last;
function notice(message = "", error = false) {
  const box = $(modal.open ? "error" : "notice");
  box.hidden = !message;
  box.className = error ? "problem" : "success";
  box.textContent = message;
}
async function request(path, method = "GET", data, token = key) {
  const start = performance.now();
  const headers = token ? {"X-API-Key": token} : {};
  if (data) headers["Content-Type"] = "application/json";
  let response;
  try {
    response = await fetch(path, {method, headers, body: JSON.stringify(data),
      redirect:"error", cache:"no-store", signal: AbortSignal.timeout(60000)});
  } catch {
    throw Error("No response. Check your connection and verify any changes before retrying.");
  }
  const value = response.status === 204 ? null : await response.json().catch(() => null);
  const elapsed = Math.round(performance.now() - start);
  const cursor = response.headers.get("X-Next-Cursor");
  last = {method, path, status: response.status, elapsed, cursor, body:value};
  $("activity").textContent = method + " " + path.split("?")[0] + "  ·  " + response.status + "  ·  " + elapsed + " ms";
  $("inspect").hidden = false;
  if (!response.ok) {
    const reason = value?.errors?.map(e => e.field + " — " + e.message).join(" ") ||
      value?.detail || "Request failed. Please try again.";
    if (response.status === 401) key = "";
    throw Error(response.status + " · " + reason);
  }
  if (value === null && response.status !== 204) throw Error("Unexpected response from the API.");
  return {value, cursor};
}
function syncAccess() {
  $("access").hidden = !locked;
  $("access").replaceChildren(icon("key"), key ? "Disconnect" : "Connect");
}
async function run(work) {
  if (busy) return;
  busy = true;
  notice();
  document.body.setAttribute("aria-busy","true");
  $("save").disabled = true;
  try { await work(); }
  catch (error) { notice(error.message, true); }
  finally {
    busy = false;
    $("save").disabled = false;
    document.body.removeAttribute("aria-busy");
    syncAccess();
  }
}
function field(name, label, type, max, required = true) {
  const input = document.createElement(type === "textarea" ? type : "input");
  if (type !== "textarea") input.type = type;
  input.name = name;
  input.required = required;
  input.maxLength = max;
  input.autocomplete = "off";
  return el("label", "", label, input);
}
function closeModal() {
  modal.close();
  $("fields").replaceChildren();
  $("editor").onsubmit = null;
}
function show(title, fields, submit, handler, danger = false) {
  $("modal-heading").textContent = title;
  $("fields").replaceChildren(...fields);
  $("error").hidden = true;
  $("save").hidden = !submit;
  $("save").textContent = submit;
  $("save").className = danger ? "danger" : "primary";
  $("cancel").textContent = submit ? "Cancel" : "Close";
  $("editor").onsubmit = event => {
    event.preventDefault();
    if (handler) run(() => handler(Object.fromEntries(new FormData($("editor")))));
  };
  modal.showModal();
  modal.querySelector("input,textarea")?.focus();
}
modal.oncancel = event => { event.preventDefault(); if (!busy) closeModal(); };
$("close").onclick = $("cancel").onclick = () => { if (!busy) closeModal(); };
$("inspect").onclick = () => show("API response", [el("pre", "", JSON.stringify(last,null,2))]);
function connect(after) {
  show("Connect to the API", [
    el("p", "", "Enter your reviewer key. It stays in this tab until you disconnect or reload."),
    field("token","API key","password",512)
  ], "Connect", async ({token}) => {
    await request("/search?q=%40%40%40&type=client&limit=1","GET",undefined,token.trim());
    key = token.trim();
    closeModal();
    if (after) await after();
    else notice("Connected. Use fictional data only.");
  });
}
function authorized(action) {
  if (busy) return;
  if (locked && !key) connect(action);
  else run(action);
}
$("access").onclick = () => {
  if (busy) return;
  if (key) location.reload();
  else connect();
};
syncAccess();
fetch("/health",{cache:"no-store",signal:AbortSignal.timeout(15000)})
  .then(r => { if (!r.ok) throw Error(); $("health").textContent="API online"; $("health").className="up"; })
  .catch(() => { $("health").textContent="API unavailable"; });

const EXAMPLES = [
  {q:"NevisWealth", description:"Find a client by email domain", symbol:"mail"},
  {q:"address proof", description:"Find a utility bill by its purpose", symbol:"file"},
  {q:"maria garcia", description:"Match a name without accents", symbol:"user"},
  {q:"employee shares vesting", description:"Search by meaning across documents", symbol:"sparkle"},
  {q:"vineyard", description:"Look inside client descriptions", symbol:"text"}
];
function suggest(title, list, back) {
  results.replaceChildren(heading(title, back ? button("Examples",examples,"link","back") : ""),
    ...list.map(({q, description, symbol}) => row(q, description, symbol, () => {
      $("query").value = q;
      $("type").value = "";
      submitQuery();
    })));
}
function examples() {
  suggest("Example searches", EXAMPLES);
}
function navigation(container, pages, cursor, load) {
  if (!pages.length && !cursor) return;
  const bar = el("div", "pagination");
  if (pages.length) bar.append(button("Previous", () => run(() => load(pages.slice(0,-1))),"link","back"));
  bar.append(el("small","","Page " + (pages.length + 1)));
  if (cursor) bar.append(button("Next", () => run(() => load([...pages,cursor])), "link"));
  container.append(bar);
}
function highlighted(text) {
  // Only marker pairs have meaning. Everything else, including markup, stays text.
  const node = el("p","passage");
  text.split(/<mark>([^<]*)<\/mark>/g).forEach((part,i) =>
    node.append(i % 2 ? el("mark","",part) : part));
  return node;
}
function explain(hit) {
  const box = el("details","why",el("summary","","Why this matched"));
  const fields = hit.matched_fields.map(field =>
    field[0].toUpperCase()+field.slice(1).replaceAll("_"," ")).join(" · ");
  if (hit.client) {
    box.append(el("p","basis",fields));
    if (hit.matched_fields.includes("description")) {
      box.append(el("p","passage",hit.client.description));
    }
  } else if (hit.matched_terms.length) {
    box.append(el("p","basis",fields + " · " + hit.matched_terms.join(", ")),
      highlighted(hit.highlight));
  } else {
    box.append(el("p","basis","Similar meaning · closest passage"),
      el("p","passage",hit.highlight));
  }
  box.append(el("small","", "Ranking score " + hit.score.toFixed(2)));
  return box;
}
function resultCard(hit) {
  const c = hit.client, d = hit.document;
  const title = c ? fullName(c) : d.title;
  const blurb = c ? c.email : d.owner_name;
  const open = () => authorized(() => c ? openClient(c.id) : openDocument(d.id));
  const card = el("article","hit",row(title,blurb,c ? "user" : "file",open));
  if (d) card.append(el("p","abstract",d.summary));
  card.append(explain(hit));
  return card;
}
async function search(q, type, pages = []) {
  const params = new URLSearchParams({q,limit:"5"});
  if (type) params.set("type",type);
  if (pages.length) params.set("cursor",pages.at(-1));
  const {value:hits,cursor} = await request("/search?" + params);
  results.replaceChildren(heading("Results",button("Examples",examples,"link","back")),
    el("p","caption","For “" + q + "”" + (type ? " · " + type + "s" : "")));
  if (!hits.length) results.append(el("p","empty","No matches. Try a name, email domain or document topic."));
  results.append(...hits.map(resultCard));
  navigation(results,pages,cursor,history => search(q,type,history));
}
function submitQuery() {
  const q = $("query").value, type = $("type").value;
  authorized(() => search(q,type));
}
$("search").onsubmit = e => {e.preventDefault(); submitQuery();};
function panel(title, ...nodes) {
  detail.replaceChildren(heading(title, button("Generator",generator,"link","sparkle")), ...nodes);
  if (matchMedia("(max-width: 760px)").matches) detail.scrollIntoView({block:"start"});
}
function identity(client) {
  return el("div","identity",el("span","avatar",client.first_name[0]+client.last_name[0]),
    el("div","grow",el("strong","",fullName(client)),el("small","",client.email)));
}
async function openClient(id, pages = []) {
  const path = "/clients/" + encodeURIComponent(id);
  const {value:c} = await request(path);
  const {value:docs,cursor} = await request(path + "/documents?limit=4" +
    (pages.length ? "&cursor="+encodeURIComponent(pages.at(-1)) : ""));
  panel("Client",identity(c));
  if (c.description) detail.append(el("p","copy",c.description));
  detail.append(heading("Documents",button("Add document",()=>newDocument(c),"link","plus")));
  for (const d of docs) detail.append(row(d.title,date(d.created_at),"file",()=>authorized(()=>openDocument(d.id))));
  if (!docs.length) detail.append(el("p","copy","No documents yet."));
  navigation(detail,pages,cursor,p=>openClient(id,p));
  detail.append(button("Delete client",()=>remove(c,true),"remove","delete"));
}
async function openDocument(id) {
  const {value:d} = await request("/documents/" + encodeURIComponent(id));
  panel("Document", el("h3","",d.title),el("small","",date(d.created_at)),
    el("h4","","Summary"),el("p","copy",d.summary),el("h4","","Content"),
    el("p","copy content",d.content),
    button("View client",()=>authorized(()=>openClient(d.client_id)),"link","back"),
    button("Delete document",()=>remove(d,false),"remove","delete"));
}
examples();

// The generator itself is pure (sample.js); this tab only supplies randomness and renders it.
const random = seeded(crypto.getRandomValues(new Uint32Array(1))[0]);
const documentsLabel = n => n + (n === 1 ? " document" : " documents");
let preview, lastFirm = null, sameCompany = false, chosenCount = "";
function shuffle() {
  preview = createSample(random, {documents: chosenCount ? Number(chosenCount) : undefined,
    firm: sameCompany && lastFirm ? lastFirm : undefined, tag: crypto.randomUUID().slice(0,8)});
}
function update(change) {
  return () => { change(); generator(); };
}
function control(label, input) {
  input.id = "sample-" + input.name;
  const caption = el("label", "", label);
  caption.htmlFor = input.id;
  return input.type === "checkbox" ? el("div", "check", input, caption) : el("div", "count", caption, input);
}
function generator() {
  const {client, documents} = preview;
  const count = document.createElement("select");
  count.name = "count";
  count.append(new Option("Random", ""), ...[1,2,3,4,5].map(n => new Option(String(n))));
  count.value = chosenCount;
  count.onchange = update(() => {
    chosenCount = count.value;
    preview = resizeDocuments(random, preview, chosenCount ? Number(chosenCount) : undefined);
  });
  const add = button("Add another", update(() => {
    chosenCount = String(documents.length + 1);
    preview = resizeDocuments(random, preview, documents.length + 1);
  }), "link", "plus");
  add.disabled = documents.length >= MAX_DOCUMENTS;
  const reroll = button("Re-roll documents", update(() => {
    preview = rerollDocuments(random, preview, documents.length);
  }), "link", "refresh");
  const same = document.createElement("input");
  same.type = "checkbox";
  same.name = "same";
  same.checked = sameCompany;
  same.onchange = update(() => { sameCompany = same.checked; shuffle(); });
  const company = control("Same company as last sample", same);
  company.hidden = !lastFirm;
  detail.replaceChildren(heading("Sample generator", button("Shuffle", update(shuffle), "link", "refresh")),
    el("p","caption","Preview a fictional client and " + documentsLabel(documents.length) + "."),
    identity(client), el("p", "copy", client.description));
  if (client.social_links.length) detail.append(el("p", "caption", client.social_links.join(" · ")));
  detail.append(...documents.map(d => el("div", "fileline", icon("file"),
      el("span", "grow", el("strong", "", d.title), el("small", "", d.purpose)))),
    el("div", "controls", control("Documents", count), add, reroll), company,
    button("Create sample",()=>authorized(()=>saveSample(preview)),"primary wide","sparkle"),
    el("small","hint","Uses " + writes(preview) + " writes: 1 client + " + documentsLabel(documents.length) +
      ". Each key may make 30 writes an hour in the shared workspace."));
}
async function saveSample(sample) {
  const {client, documents} = sample;
  const {value:c} = await request("/clients","POST",client);
  const path = "/clients/" + encodeURIComponent(c.id);
  if (sample.firm) lastFirm = sample.firm;
  shuffle();
  let count = 0;
  try {
    for (const {title, content} of documents) {
      await request(path + "/documents", "POST", {title, content});
      count++;
    }
  } catch (error) {
    generator();
    try { await openClient(c.id); }
    finally { notice("Client saved. Confirmed " + count + " uploads. Check " + c.email + " before retrying. " + error.message,true); }
    return;
  }
  const found = searches(sample);
  suggest("Try this sample", found.map(f => ({...f, symbol: f.purpose ? "file" : "mail"})), true);
  $("query").value = found[0].q;
  $("type").value = "";
  notice("Created " + fullName(client) + " and " + documentsLabel(count) + ". Search “" + found[0].q + "” to find them.");
  await openClient(c.id);
}
function remove(record, client) {
  const title = client ? "Delete client" : "Delete document";
  const label = client ? fullName(record) : record.title;
  show(title,[el("p","","Permanently delete “" + label + "”" +
    (client ? " and all their documents" : "") + " from the shared workspace? This cannot be undone.")],
    title,async () => {
      await request((client ? "/clients/" : "/documents/")+encodeURIComponent(record.id),"DELETE");
      closeModal();
      examples();
      generator();
      $("query").value = "";
      notice("Deleted “" + label + "”." );
      if (!client) await openClient(record.client_id);
    },true);
}
shuffle();
generator();

$("new").onclick = () => authorized(() => {
  show("New client", [
    el("p","","Use fictional data only. This workspace is shared."),
    el("div","names",field("first_name","First name","text",100),field("last_name","Last name","text",100)),
    field("email","Email","email",254),
    field("description","Description (optional)","textarea",2000,false)
  ],"Create client", async data => {
    const {value:c} = await request("/clients","POST", data);
    closeModal();
    $("query").value = c.email;
    $("type").value = "";
    notice("Client created.");
    await openClient(c.id);
  });
});
function newDocument(client) {
  authorized(() => show("Add document",[
    el("p","","For "+fullName(client)+" · Fictional data only"),
    field("title","Title","text",300),field("content","Content","textarea",100000)
  ],"Save document",async data=>{
    const {value:d} = await request("/clients/"+encodeURIComponent(client.id)+"/documents","POST",data);
    closeModal();
    notice("Document saved and indexed.");
    await openDocument(d.id);
  }));
}
