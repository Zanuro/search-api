import {MAX_DOCUMENTS, createSample, pdfSample, rerollDocuments, resizeDocuments, searches, seeded, writes}
  from "./sample.js";
import {meetingFacts} from "./meeting.js";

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
  download: "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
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
let key = "", busy = null, last;
let activeSearch, displayedQuery, scopedClient;
function notice(message = "", error = false) {
  const box = $(modal.open ? "error" : "notice");
  box.hidden = !message;
  box.className = error ? "problem" : "success";
  box.textContent = message;
}
async function request(path, method = "GET", data, {token = key, signal} = {}) {
  const start = performance.now();
  const headers = token ? {"X-API-Key": token} : {};
  const multipart = data instanceof FormData;
  if (data && !multipart) headers["Content-Type"] = "application/json";
  const timeout = AbortSignal.timeout(60000);
  let response;
  try {
    response = await fetch(path, {method, headers, body: multipart ? data : JSON.stringify(data),
      redirect:"error", cache:"no-store", signal: signal ? AbortSignal.any([signal,timeout]) : timeout});
  } catch {
    signal?.throwIfAborted();
    throw Error("No response. Check your connection and verify any changes before retrying.");
  }
  const value = response.status === 204 ? null : await response.json().catch(() => null);
  signal?.throwIfAborted();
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
  return {value, cursor, degraded:response.headers.get("X-Search-Degraded") === "semantic"};
}
function syncAccess() {
  $("access").hidden = !locked;
  $("access").replaceChildren(icon("key"), key ? "Disconnect" : "Connect");
}
async function run(work) {
  if (busy) return;
  const operation = new AbortController();
  busy = operation;
  activeSearch = null;
  notice();
  document.body.setAttribute("aria-busy","true");
  $("save").disabled = true;
  $("type").disabled = true;
  try { await work(); }
  catch (error) { if (!operation.signal.aborted) notice(error.message, true); }
  finally {
    // A replacement search owns the controls as soon as it starts.
    if (busy === operation) {
      busy = null;
      $("save").disabled = false;
      $("type").disabled = Boolean(scopedClient);
      document.body.removeAttribute("aria-busy");
      delete $("search").dataset.searching;
      syncAccess();
    }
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
    await request("/search?q=%40%40%40&type=client&limit=1","GET",undefined,{token:token.trim()});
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
  {q:"Maria Garcia proof of address", description:"Find one client’s documents without typing accents", symbol:"user"},
  {q:"employee shares vesting", description:"Search by meaning across documents", symbol:"sparkle"},
  {q:"bakery owner", description:"Find a client by their occupation", symbol:"text"}
];
const globalPlaceholder = $("query").placeholder;
function setScope(client) {
  scopedClient = client;
  $("type").value = client ? "document" : "";
  $("type").disabled = Boolean(client);
  $("query").placeholder = client ? "Search this client’s documents" : globalPlaceholder;
  $("scope").hidden = !client;
  $("scope").replaceChildren();
  if (client) {
    $("scope").append(icon("user"),el("span","grow",el("strong","",fullName(client)),
      el("small","",client.email)),button("All clients", () => {
        if (busy) return;
        setScope(null);
        examples();
        if ($("query").value.trim()) submitQuery();
        $("query").focus();
      },"link","close"));
  }
}
function searchClient(client) {
  if (busy) return;
  setScope(client);
  $("query").value = "";
  examples();
  $("query").focus();
  $("scope").scrollIntoView({block:"nearest"});
}
function examplesButton() {
  return button(scopedClient ? "Clear search" : "Examples", () => {
    $("query").value = "";
    examples();
    $("query").focus();
  }, "link", "back");
}
let resultOrigin;
function fromResults(event, action) {
  resultOrigin = {button:event.currentTarget, top:window.scrollY};
  authorized(action);
}
function renderResults(...nodes) {
  resultOrigin = null;
  detail.querySelector(".back-to-results")?.remove();
  results.replaceChildren(...nodes);
}
function suggest(title, list, back) {
  displayedQuery = null;
  renderResults(heading(title, back ? examplesButton() : ""),
    ...list.map(({q, description, symbol}) => row(q, description, symbol, () => {
      $("query").value = q;
      $("type").value = "";
      submitQuery();
    })));
}
function searchRequest(params) {
  activeSearch = busy;
  $("search").dataset.searching = "true";
  if (scopedClient) params.set("client_id", scopedClient.id);
  return request("/search?" + params,"GET",undefined,{signal:activeSearch.signal});
}
function examples() {
  if (activeSearch) {
    activeSearch.abort();
    notice();
  }
  if (scopedClient) {
    displayedQuery = null;
    renderResults(heading("Search client documents"),
      el("p","caption","Try a document title, a year or a purpose such as proof of address."));
  } else suggest("Example searches", EXAMPLES);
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
  const open = event => fromResults(event, () => c ? openClient(c.id) : openDocument(d.id,{source:hit.source}));
  const card = el("article","hit",row(title,blurb,c ? "user" : "file",open));
  if (d) card.append(el("p","abstract",d.summary));
  if (hit.source) card.append(button("Page "+hit.source.page,open,"link citation","file"));
  card.append(explain(hit));
  return card;
}
function comparisonColumn(mode, title, hits, other) {
  const column = el("section",mode,el("h3","",title));
  if (!hits.length) column.append(el("p","caption","No matching documents"));
  for (const [i,hit] of hits.entries()) {
    const d = hit.document;
    const position = other.findIndex(item => item.document.id === d.id);
    const difference = position < 0 ? title+" only" : "In both";
    const open = () => { closeModal(); authorized(()=>openDocument(d.id,{source:hit.source})); };
    const item = button("",open,"source");
    item.append(el("small",position < 0 ? "unique" : "","#"+(i+1)+" · "+difference),
      el("strong","",d.title),el("small","",d.owner_name),
      hit.matched_terms.length ? highlighted(hit.highlight) : el("p","passage",hit.highlight));
    if (hit.source) item.append(el("small","","Page "+hit.source.page));
    column.append(item);
  }
  return column;
}
async function compareDocuments(q) {
  const params = new URLSearchParams({q,type:"document",limit:"5"});
  params.set("mode","hybrid");
  const hybrid = await searchRequest(params);
  if (hybrid.degraded) {
    notice("Semantic search is unavailable. Try comparing again later.",true);
    return;
  }
  params.set("mode","keyword");
  const keywords = await searchRequest(params);
  const grid = el("div","",
    comparisonColumn("keyword","Keyword",keywords.value,hybrid.value),
    comparisonColumn("hybrid","Hybrid",hybrid.value,keywords.value));
  grid.id = "comparison";
  show("Compare documents",[
    el("p","basis","Top 5 documents for “"+q+"”"),
    el("p","caption","Both use keywords and purpose phrases. Hybrid adds similar passages. Labels compare only these two lists."),
    grid
  ]);
  $("cancel").textContent = "Back to results";
}
const draftHint = el("p","draft","Search again to update results.");
draftHint.setAttribute("role","status");
function syncDraft() {
  draftHint.hidden = $("query").value === displayedQuery;
}
function resultCount(count, cursor, paged) {
  if (cursor) return "Showing " + count + " · More available";
  const label = count === 1 ? "1 result" : count + " results";
  return paged ? label + " on this page" : label;
}
async function search(q, type, pages = []) {
  const params = new URLSearchParams({q,limit:"5"});
  if (type) params.set("type",type);
  if (pages.length) params.set("cursor",pages.at(-1));
  const {value:hits,cursor,degraded} = await searchRequest(params);
  displayedQuery = q;
  const caption = el("div","query-caption",el("p","caption","For “" + q + "”" + (type ? " · " + type + "s" : "")));
  if (type !== "client" && !degraded) {
    caption.append(button("Compare documents",event=>fromResults(event,()=>compareDocuments(q)),"link","sparkle"));
  }
  syncDraft();
  const title = resultCount(hits.length,cursor,pages.length > 0);
  renderResults(heading(title,examplesButton()),caption,draftHint);
  if (degraded) results.append(el("p","basis","Semantic search is unavailable. Showing keyword matches."));
  if (!hits.length) results.append(el("p","empty","No matches. Try a name, email domain or document topic."));
  results.append(...hits.map(resultCard));
  navigation(results,pages,cursor, async history => {
    await search(q,type,history);
    results.focus({preventScroll:true});
    results.scrollIntoView({block:"start"});
  });
}
function submitQuery() {
  const q = $("query").value, type = $("type").value;
  if (!q) return examples();
  if (busy && busy === activeSearch) {
    activeSearch.abort();
    busy = null;
  }
  authorized(async () => {
    const {signal} = busy;
    draftHint.hidden = true;
    try { await search(q,type); }
    catch (error) {
      // A failed new query must not leave the previous query's hits on screen.
      if (!signal.aborted && displayedQuery) { activeSearch = null; examples(); }
      throw error;
    }
  });
}
$("query").oninput = () => {
  if (!$("query").value.trim()) examples();
  else if (displayedQuery) syncDraft();
};
$("type").onchange = () => {
  if (!displayedQuery) return;
  if ($("query").value === displayedQuery) submitQuery();
  else examples();
};
$("search").onsubmit = e => {e.preventDefault(); submitQuery();};
function panel(title, ...nodes) {
  const header = heading(title, button("Generator",generator,"link","sparkle"));
  detail.replaceChildren(header, ...nodes);
  if (resultOrigin) {
    const {button:source, top} = resultOrigin;
    const back = button("Back to results", () => {
      source.focus({preventScroll:true});
      window.scrollTo(0,top);
    }, "link back-to-results", "back");
    header.after(back);
    back.focus({preventScroll:true});
  }
  if (matchMedia("(max-width: 760px)").matches) detail.scrollIntoView({block:"start"});
}
function identity(client) {
  return el("div","identity",el("span","avatar",client.first_name[0]+client.last_name[0]),
    el("div","grow",el("strong","",fullName(client)),el("small","",client.email)));
}
// Public, reviewed phrase lists from the same concept map as search.
const purposes = Object.entries(JSON.parse(detail.dataset.evidence)).map(([name, phrases]) => {
  const pattern = phrases.map(s => s.replace(/[.*+?^${}()|[\]\\]/g,"\\$&").replaceAll(" ","\\s+")).join("|");
  return {label:name[0].toUpperCase()+name.slice(1),
    matcher:new RegExp("(?<![\\p{L}\\p{N}])(?:"+pattern+")(?![\\p{L}\\p{N}])","iu")};
});
function markedText(text, matcher, preview=false) {
  const match = matcher?.exec(text);
  if (!match) return text;
  const start = match.index, end = start+match[0].length;
  const before = preview && start>48 ? "…"+text.slice(start-48,start) : text.slice(0,start);
  const after = preview && end+64<text.length ? text.slice(end,end+64)+"…" : text.slice(end);
  return el("span","",before,el("mark","",match[0]),after);
}
function profileEntry(doc) {
  // Retain short evidence excerpts across pages, never the full document bodies.
  const evidence = new Map();
  for (const {matcher} of purposes) {
    const source = [doc.content,doc.title].find(text => matcher.test(text));
    if (source) evidence.set(matcher, markedText(source,matcher,true));
  }
  return {id:doc.id,title:doc.title,created_at:doc.created_at,evidence,facts:meetingFacts(doc)};
}
function checklist(documents, more) {
  const list = el("div","checklist",el("p","caption",documentsLabel(documents.length)+" checked"+
    (more ? " · Partial results. Load more to continue." : " · All pages checked.")),
    el("p","caption","Phrase matches are suggestions. Review the original before relying on them."));
  for (const {label, matcher} of purposes) {
    const matches = documents.filter(d=>d.evidence.has(matcher));
    const status = matches.length ? matches.length+(matches.length === 1 ? " match" : " matches")
      : more ? "Pending review" : "No matching evidence";
    const count = el("span",matches.length ? "counted" : "",status);
    if (!matches.length) {
      list.append(el("div","category",label,count));
      continue;
    }
    const group = el("details","",el("summary","category",label,count));
    for (const d of matches) {
      const link = button("",()=>authorized(()=>openDocument(d.id,{matcher})),"source");
      link.append(el("strong","",d.title),d.evidence.get(matcher));
      group.append(link);
    }
    list.append(group);
  }
  return list;
}
function meetingPrep(documents, more, showProfile) {
  const prep = el("section","prep");
  prep.setAttribute("aria-label","Meeting prep");
  prep.append(el("p","caption",documentsLabel(documents.length)+" checked"+
    (more ? " · Partial review" : " · All pages loaded")));
  const gaps = purposes.filter(({matcher})=>!documents.some(d=>d.evidence.has(matcher)));
  const followUp = el("div","follow-up",el("h4","","Evidence to follow up"));
  if (more) {
    followUp.append(el("p","","Load more documents before checking for gaps."));
  } else {
    if (gaps.length) followUp.append(el("ul","",...gaps.map(({label})=>el("li","",label))));
    followUp.append(el("p","",gaps.length
      ? "No matching phrases found for these categories. Check the originals before requesting evidence."
      : "All five categories have possible matches. Verify the originals in Evidence."));
  }
  prep.append(followUp, el("h4","","Documents on file"));
  if (!documents.length) prep.append(el("p","copy","No documents yet."));
  if (documents.length) prep.append(el("p","caption",
    "Select a date or amount to check its context. Up to three of each per document."));
  for (const doc of documents) {
    function open(fact) {
      return event => {
        const link = event.currentTarget, top = window.scrollY;
        const back = () => {
          showProfile();
          link.focus({preventScroll:true});
          window.scrollTo(0,top);
        };
        authorized(()=>openDocument(doc.id,{fact,back}));
      };
    }
    const entry = el("article","prep-doc",button(doc.title,open(),"link","file"));
    for (const kind of ["Date","Amount"]) {
      const facts = doc.facts.filter(f=>f.kind === kind);
      if (facts.length) entry.append(el("div","facts",el("small","",kind),
        ...facts.map(f=>button(f.value,open(f),"fact"))));
    }
    prep.append(entry);
  }
  return prep;
}
async function openClient(id) {
  const path = "/clients/" + encodeURIComponent(id);
  const {value:c} = await request(path);
  const documents = [];
  let cursor, view = "Documents";
  const list = el("div","inventory");
  const tabs = ["Documents","Evidence","Meeting prep"].map(label=>button(label,()=>switchView(label)));
  const more = button("Load more",()=>authorized(load),"link");
  function switchView(selected) {
    view = selected;
    for (const tab of tabs) tab.setAttribute("aria-pressed",String(tab.textContent === view));
    list.replaceChildren();
    if (view === "Evidence") list.append(checklist(documents,Boolean(cursor)));
    else if (view === "Meeting prep") list.append(meetingPrep(documents,Boolean(cursor),showProfile));
    else {
      for (const d of documents) list.append(row(d.title,date(d.created_at),"file",()=>authorized(()=>openDocument(d.id))));
      if (!documents.length) list.append(el("p","copy","No documents yet."));
    }
    more.hidden = !cursor;
  }
  async function load() {
    const page = await request(path + "/documents?limit=4" + (cursor ? "&cursor="+encodeURIComponent(cursor) : ""));
    documents.push(...page.value.map(profileEntry));
    cursor = page.cursor;
    switchView(view);
  }
  await load();
  function showProfile() {
    panel("Client",identity(c));
    if (c.description) detail.append(el("p","copy",c.description));
    detail.append(el("div","heading profile-actions",
      button("Search this client’s documents",()=>searchClient(c),"link","search"),
      button("Add document",()=>newDocument(c),"link","plus")),
      el("div","switches profile-tabs",...tabs),list,more,
      button("Delete client",()=>remove(c,true),"remove","delete"));
  }
  showProfile();
}
async function openDocument(id, {matcher,source,fact,back} = {}) {
  const {value:d} = await request("/documents/" + encodeURIComponent(id));
  function marked(field) {
    const text = d[field];
    if (fact?.field !== field || !text.startsWith(fact.value,fact.index)) return markedText(text,matcher);
    return el("span","",text.slice(0,fact.index),el("mark","",fact.value),text.slice(fact.index+fact.value.length));
  }
  const content = el("p","copy content",marked("content"));
  let label = "Content";
  if (source) {
    // API offsets count Unicode code points. String.slice would count UTF-16 units.
    const chars = Array.from(d.content);
    const {start,end,excerpt,page} = source;
    if (chars.slice(start,end).join("") === excerpt) {
      content.replaceChildren(chars.slice(0,start).join(""),el("mark","",excerpt),chars.slice(end).join(""));
      label += " · Page "+page;
    }
  }
  panel("Document", back ? button("Back to meeting prep",back,"link","back") : "",
    el("h3","",marked("title")),el("small","",date(d.created_at)),
    el("h4","","Summary"),el("p","copy",d.summary),el("h4","",label),content,
    button("View client",()=>authorized(()=>openClient(d.client_id)),"link","back"),
    button("Delete document",()=>remove(d,false),"remove","delete"));
  if (back) detail.scrollIntoView({block:"start"});
  const match = content.querySelector("mark");
  if (match) content.scrollTop = match.getBoundingClientRect().top - content.getBoundingClientRect().top - 55;
}
examples();

// The generator itself is pure (sample.js); this tab only supplies randomness and renders it.
const random = seeded(crypto.getRandomValues(new Uint32Array(1))[0]);
const documentsLabel = n => n + (n === 1 ? " document" : " documents");
let preview, pdfPreview = null, lastFirm = null, sameCompany = false, chosenCount = "";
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
function chooseSampleMode(pdf) {
  if (pdf !== Boolean(pdfPreview)) {
    pdfPreview = pdf ? pdfSample(crypto.randomUUID().slice(0,8)) : null;
  }
}
function samplePicker() {
  const tabs = el("div", "switches sample-picker");
  for (const [label, pdf] of [["Random sample", false], ["PDF samples", true]]) {
    const tab = button(label, update(() => chooseSampleMode(pdf)));
    tab.setAttribute("aria-pressed", String(pdf === Boolean(pdfPreview)));
    tabs.append(tab);
  }
  return tabs;
}
const samplePath = doc => "/playground/samples/" + doc.file;
function pdfRow(doc) {
  const link = el("a", "pdf-title", doc.title, icon("external"));
  link.href = samplePath(doc);
  link.target = "_blank";
  link.rel = "noopener";
  link.setAttribute("aria-label", "Preview " + doc.title + " PDF in a new tab");
  const download = el("a", "pdf-download", icon("download"));
  download.href = link.href;
  download.download = doc.file;
  download.setAttribute("aria-label", "Download " + doc.title);
  download.title = "Download " + doc.file;
  const pages = doc.pages === 1 ? "1 page" : doc.pages + " pages · Background";
  return el("div", "fileline", el("span", "pdf-badge", "PDF"),
    el("span", "grow", link, el("small", "", pages + " · " + doc.reference)), download);
}
async function loadSampleFile(doc) {
  try {
    const response = await fetch(samplePath(doc), {redirect:"error", signal:AbortSignal.timeout(15000)});
    if (!response.ok || !response.headers.get("Content-Type")?.startsWith("application/pdf")) {
      throw Error();
    }
    return new File([await response.blob()], doc.file, {type:"application/pdf"});
  } catch {
    throw Error("Could not load " + doc.file + ". No records were created. Please retry.");
  }
}
function generator() {
  const toggle = button("Collapse generator",()=>{
    if (busy) return;
    detail.replaceChildren(heading("Sample generator",button("Expand generator",generator,"link")));
  },"link");
  detail.replaceChildren(heading("Sample generator",toggle), samplePicker());
  if (pdfPreview) {
    const {client, documents} = pdfPreview;
    const progress = el("p", "caption");
    progress.setAttribute("role", "status");
    detail.append(identity(client),
      el("p", "caption", "Open a title to preview the PDF, or download a copy. Creating the sample uploads all three files."),
      ...documents.map(pdfRow), progress,
      button("Create PDF sample", () => authorized(() => saveSample(pdfPreview, progress)), "primary wide", "file"),
      el("small", "hint", writes(pdfPreview) + " writes · 1 fictional client + 3 PDFs. Hosted summaries send text to Groq."));
    return;
  }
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
  detail.append(
    button("Shuffle", update(shuffle), "link", "refresh"),
    el("p","caption","Preview a fictional client and " + documentsLabel(documents.length) + "."),
    identity(client), el("p", "copy", client.description));
  if (client.social_links.length) detail.append(el("p", "caption", client.social_links.join(" · ")));
  detail.append(...documents.map(d => el("div", "fileline", icon("file"),
      el("span", "grow", el("strong", "", d.title), el("small", "", d.purpose)))),
    el("div", "controls", control("Documents", count), add, reroll), company,
    button("Create sample",()=>authorized(()=>saveSample(preview)),"primary wide","sparkle"),
    el("small","hint","Uses " + writes(preview) + " writes: 1 client + " + documentsLabel(documents.length) +
      (locked ? ". The default limit is 30 writes per minute per key." : ".")));
}
async function saveSample(sample, progress) {
  const {client, documents} = sample;
  // Fetch all fixtures before writing the client, so an unavailable asset leaves no record.
  const files = progress ? await Promise.all(documents.map(loadSampleFile)) : null;
  const {value:c} = await request("/clients","POST",client);
  const path = "/clients/" + encodeURIComponent(c.id);
  if (sample.firm) lastFirm = sample.firm;
  if (files) pdfPreview = null;
  else shuffle();
  let count = 0;
  const pending = [];
  try {
    for (const {title, content} of documents) {
      if (files) {
        const job = await sendFile(path + "/documents", files[count], title, progress);
        if (job.status === "pending") pending.push({job, title});
      } else {
        await request(path + "/documents", "POST", {title, content});
      }
      count++;
    }
  } catch (error) {
    generator();
    try { await openClient(c.id); }
    finally { notice("Client saved. Confirmed " + count + " uploads. Check " + c.email + " before retrying. " + error.message,true); }
    return;
  }
  const found = files ? documents.map(d => ({
    q: d.reference, description: d.title + (d.pages > 1 ? " · Last page" : ""), symbol: "file"
  })) : searches(sample).map(f => ({...f, symbol: f.purpose ? "file" : "mail"}));
  setScope(null);
  suggest("Try this sample", found, true);
  $("query").value = found[0].q;
  $("type").value = "";
  notice(files ? "Uploaded three PDFs for " + c.email + ". Try the reference searches below." :
    "Created " + fullName(client) + " and " + documentsLabel(count) + ". Search “" + found[0].q + "” to find them.");
  try { await openClient(c.id); }
  finally { for (const {job, title} of pending) trackImport(job, title); }
}
function remove(record, client) {
  const title = client ? "Delete client" : "Delete document";
  const label = client ? fullName(record) : record.title;
  show(title,[el("p","","Permanently delete “" + label + "”" +
    (client ? " and all their documents" : "") + " from the shared workspace? This cannot be undone.")],
    title,async () => {
      await request((client ? "/clients/" : "/documents/")+encodeURIComponent(record.id),"DELETE");
      closeModal();
      if (client && record.id === scopedClient?.id) setScope(null);
      examples();
      generator();
      $("query").value = "";
      notice("Deleted “" + label + "”." );
      if (!client) await openClient(record.client_id);
    },true);
}
shuffle();
chooseSampleMode(location.hash === "#pdf-samples");
generator();
if (pdfPreview && matchMedia("(max-width: 760px)").matches) detail.scrollIntoView({block:"start"});

$("new").onclick = () => authorized(() => {
  show("New client", [
    el("p","","Use fictional data only. This workspace is shared."),
    el("div","names",field("first_name","First name","text",100),field("last_name","Last name","text",100)),
    field("email","Email","email",254),
    field("description","Description (optional)","textarea",2000,false)
  ],"Create client", async data => {
    const {value:c} = await request("/clients","POST", data);
    closeModal();
    if (scopedClient) { setScope(null); examples(); }
    $("query").value = c.email;
    syncDraft();
    $("type").value = "";
    notice("Client created.");
    await openClient(c.id);
  });
});
async function sendFile(path, file, title, progress) {
  const size = 4 * 1024 * 1024, parts = Math.ceil(file.size / size);
  let value;
  for (let i = 0; i < parts; i++) {
    const form = new FormData();
    form.set("file", file.slice(i * size, (i + 1) * size), file.name);
    form.set("title", title);
    form.set("part", String(i + 1));
    form.set("parts", String(parts));
    if (i) form.set("upload_id", value.id);
    progress.textContent = parts === 1 ? "Reading file…" : "Uploading part " + (i + 1) + " of " + parts;
    ({value} = await request(path + "/upload", "POST", form));
  }
  return value;
}

function trackImport(job, title) {
  const message = el("span", "", "Waiting to index…");
  const progress = el("progress", "");
  progress.max = job.total;
  progress.value = 0;
  progress.setAttribute("aria-label", "Passages indexed");
  const status = el("div", "import-status", el("strong", "", title), message, progress);
  status.setAttribute("role", "status");
  $("imports").append(status);
  const original = detail.firstChild;
  async function check() {
    try {
      const {value} = await request("/documents/" + job.id + "/status");
      if (value.status === "ready") {
        if (!busy && !modal.open && detail.firstChild === original) {
          status.remove();
          authorized(() => openDocument(job.id));
        } else {
          status.replaceChildren(el("strong", "", title), "Ready",
            button("Open document", () => authorized(async () => {
              await openDocument(job.id);
              status.remove();
            }), "link"));
        }
        return;
      }
      if (value.status === "failed") {
        message.textContent = "Indexing failed after three attempts. Upload the file again.";
        progress.replaceWith(button("Dismiss", () => status.remove(), "link"));
        return;
      }
      progress.value = value.completed;
      message.textContent = value.completed === value.total ? "Preparing summary…" :
        "Indexed " + value.completed + " of " + value.total + " passages";
      setTimeout(check, 3000);
    } catch (error) {
      message.textContent = error.message;
      progress.replaceWith(button("Check again", () => authorized(async () => {
        status.lastChild.replaceWith(progress);
        await check();
      }), "link"));
    }
  }
  setTimeout(check, 2000);
}

function newDocument(client) {
  authorized(() => {
    const title = field("title","Title","text",300);
    const content = field("content","Content","textarea",100000);
    const input = el("input","");
    input.type = "file";
    input.accept = ".pdf,.docx,.txt";
    const caption = el("strong","","Choose a file or drop it here");
    const zone = el("label","drop",input,icon("file"),caption,el("small","","PDF, DOCX or TXT · Up to 25 MiB"));
    let selected, suggested = "";
    const reset = button("Remove file", () => choose(null), "link");
    reset.hidden = true;
    const progress = el("p","caption");
    progress.setAttribute("role","status");
    function choose(file) {
      if (busy) return;
      notice();
      progress.textContent = "";
      input.value = "";
      if (file && (!/\.(pdf|docx|txt)$/i.test(file.name) || !file.size || file.size > 25 * 1024 * 1024)) {
        notice("Choose a non-empty PDF, DOCX or TXT file up to 25 MiB.", true);
        return;
      }
      selected = file;
      const name = file ? file.name.replace(/\.[^.]+$/, "").slice(0,300) : "";
      if (!title.firstElementChild.value || title.firstElementChild.value === suggested) {
        title.firstElementChild.value = name;
      }
      suggested = name;
      caption.textContent = file ? file.name : "Choose a file or drop it here";
      reset.hidden = !file;
      content.hidden = content.firstElementChild.disabled = Boolean(file);
    }
    input.onchange = () => choose(input.files[0]);
    zone.ondragover = event => { event.preventDefault(); zone.classList.add("over"); };
    zone.ondragleave = () => zone.classList.remove("over");
    zone.ondrop = event => {
      event.preventDefault();
      zone.classList.remove("over");
      if (event.dataTransfer.files.length !== 1) return notice("Choose one file at a time.",true);
      choose(event.dataTransfer.files[0]);
    };
    show("Add document",[
      el("p","","For "+fullName(client)+" · Fictional data only"),
      zone,reset,el("p","caption","Or enter text below. Scans need OCR first. Only extracted text is saved. Hosted summaries send text to Groq."),
      title,content,progress
    ],"Save document",async data=>{
      const path = "/clients/"+encodeURIComponent(client.id)+"/documents";
      let doc;
      try {
        doc = selected ? await sendFile(path,selected,data.title,progress) :
          (await request(path,"POST",data)).value;
      } finally { progress.textContent = ""; }
      closeModal();
      if (doc.status === "pending") return trackImport(doc,data.title);
      notice("Document saved and indexed.");
      await openDocument(doc.id);
    });
  });
}
