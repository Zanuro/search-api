"""Browser regression on the isolated, seeded loopback API."""

import os
from pathlib import Path

from playwright.sync_api import Page, Request, Response, Route, expect, sync_playwright


def swagger(page: Page) -> None:
    origin = f"http://127.0.0.1:{int(os.environ['DEMO_LOCAL_PORT'])}"

    def local_only(route: Route) -> None:
        if route.request.url.startswith(origin + "/"):
            route.continue_()
        else:
            route.abort()

    page.route("**/*", local_only)
    page.goto(origin + "/docs")
    expect(page.locator(".opblock")).to_have_count(11)
    page.get_by_role("button", name="Authorize", exact=True).first.click()
    expect(page.locator(".auth-container")).to_contain_text("X-API-Key")
    page.get_by_role("button", name="Close", exact=True).last.click()
    page.locator(".opblock-summary").filter(has_text="/health").click()
    page.get_by_role("button", name="Try it out").click()
    page.get_by_role("button", name="Execute", exact=True).click()
    expect(page.locator(".live-responses-table")).to_contain_text('"database": "ok"')
    page.locator(".opblock-summary").filter(has_text="/search").click()
    search = page.locator(".opblock").filter(has=page.locator('tr[data-param-name="q"]'))
    search.get_by_role("button", name="Try it out").click()
    query = search.locator('tr[data-param-name="q"]')
    expect(query.locator("input")).to_have_value("NevisWealth")
    query.get_by_role("combobox").select_option(label="Find a utility bill")
    expect(query.locator("input")).to_have_value("address proof")
    page.unroute("**/*", local_only)


def public_pdf_samples(page: Page) -> None:
    origin = f"http://127.0.0.1:{int(os.environ['DEMO_LOCAL_PORT'])}"
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto(origin + "/#pdf-samples")
    expect(page.get_by_role("button", name="PDF samples")).to_be_in_viewport(ratio=1)
    expect(page.get_by_role("button", name="PDF samples")).to_have_attribute("aria-pressed", "true")
    expect(page.get_by_role("link", name="Preview Bank statement PDF")).to_have_attribute(
        "href", "/playground/samples/bank-statement.pdf"
    )
    assert page.locator(".brand").evaluate("img => img.complete && img.naturalWidth > 0")
    with page.expect_download() as downloaded:
        page.get_by_role("link", name="Download Payslip").click()
    assert downloaded.value.suggested_filename == "payslip.pdf"
    assert downloaded.value.path().read_bytes().startswith(b"%PDF-")
    page.get_by_role("button", name="Create PDF sample").click()
    expect(page.get_by_label("API key", exact=True)).to_be_visible()
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Random sample").click()
    page.set_viewport_size({"width": 1280, "height": 850})


def searches(page: Page) -> None:
    page.goto(f"http://127.0.0.1:{int(os.environ['DEMO_LOCAL_PORT'])}/", wait_until="networkidle")
    page.get_by_text("NevisWealth", exact=True).click()
    key = page.get_by_label("API key", exact=True)
    key.fill("invalid")
    page.locator("#save").click()
    expect(page.get_by_role("alert")).to_contain_text("401")
    key.fill(os.environ["DEMO_LOCAL_KEY"])
    page.locator("#save").click()
    page.locator("#results summary").first.click()
    expect(page.locator("#results details").first).to_contain_text("Email")
    page.get_by_text("John Doe", exact=True).first.click()
    expect(page.locator("#detail")).to_contain_text("john.doe@neviswealth.com")
    page.get_by_text("Electricity bill March 2024", exact=True).click()
    expect(page.locator("#detail")).to_contain_text("utility bill")
    page.get_by_text("View JSON").click()
    expect(page.locator("pre")).to_contain_text("summary_source")
    page.keyboard.press("Escape")
    assert not page.evaluate("localStorage.length + sessionStorage.length")
    assert os.environ["DEMO_LOCAL_KEY"] not in page.content()


GENERATOR = """async () => {
  const g = await import("/playground/sample.js");
  const runs = [];
  for (let seed = 1; seed <= 300; seed++) runs.push(g.createSample(g.seeded(seed)));
  const two = g.createSample(g.seeded(5), {documents: 2});
  const grown = g.resizeDocuments(g.seeded(6), two, 5);
  return {
    runs,
    writes: runs.map(g.writes),
    searches: runs.map(g.searches),
    repeat: [JSON.stringify(g.createSample(g.seeded(7))), JSON.stringify(runs[6])],
    counts: [0, 1, 2, 3, 4, 5, 9].map(n =>
      g.createSample(g.seeded(40 + n), {documents: n}).documents.length),
    two, grown,
    capped: g.resizeDocuments(g.seeded(7), grown, 9).documents.length,
    shrunk: g.resizeDocuments(g.seeded(7), grown, 3),
    rerolled: g.rerollDocuments(g.seeded(8), grown, 4),
    same: g.createSample(g.seeded(9), {firm: g.FIRMS[3]}).domain,
    firm: g.FIRMS[3].domain,
    types: g.DOCUMENT_TYPES.map(t => t.title),
    firms: g.FIRMS.map(f => f.domain),
    personal: g.PERSONAL_DOMAINS,
  };
}"""
PURPOSES = {
    "proof of address",
    "proof of identity",
    "proof of income",
    "source of wealth",
    "risk profile",
}


def generator_module(page: Page) -> None:
    """Check repeatability, variety, 1 to 5 documents per client and no example.org addresses."""
    data = page.evaluate(GENERATOR)
    runs = data["runs"]
    assert data["repeat"][0] == data["repeat"][1], "the same seed must give the same sample"
    clients = [r["client"] for r in runs]
    assert len({c["first_name"] for c in clients}) >= 25
    assert len({c["last_name"] for c in clients}) >= 25
    assert len({c["description"] for c in clients}) >= 150
    assert len({r["person"]["city"] for r in runs}) >= 12
    domains = [r["domain"] for r in runs]
    assert set(data["personal"]) == {"gmail.com", "outlook.com", "proton.me"}
    assert set(data["personal"]) <= set(domains)
    assert len(set(domains) & set(data["firms"])) >= 12
    tlds = {d.split(".", 1)[1] for d in data["firms"]}
    assert {"com", "co.uk", "de", "es", "ch", "io"} <= tlds, tlds
    assert len({r["tag"] for r in runs}) == len(runs)
    assert 0 < sum(bool(c["social_links"]) for c in clients) < len(clients)
    assert {len(r["documents"]) for r in runs} == {1, 2, 3, 4, 5}
    assert {d["kind"] for r in runs for d in r["documents"]} == set(data["types"])
    assert len(data["types"]) >= 20
    assert {d["purpose"] for r in runs for d in r["documents"]} == PURPOSES
    for run, writes, searches in zip(runs, data["writes"], data["searches"], strict=True):
        client, domain, tag = run["client"], run["domain"], run["tag"]
        email = client["email"]
        assert email == email.lower() and email.endswith("." + tag + "@" + domain), email
        assert "example.org" not in email and "example" not in domain
        assert all(link.strip() and len(link) <= 2048 for link in client["social_links"])
        assert writes == 1 + len(run["documents"])
        if domain in data["firms"]:  # D-061: the firm label starts a word right after the @
            assert searches[0]["q"] == domain.split(".")[0] and searches[0]["q"][0].isalnum()
        else:
            assert searches[0]["purpose"] == run["documents"][0]["purpose"]
        titles = [d["title"] for d in run["documents"]]
        assert len(set(titles)) == len(titles)
        for doc in run["documents"]:
            text = doc["content"].lower()
            assert doc["purpose"] in text and doc["kind"].lower() in text, doc
            assert doc["title"].startswith(doc["kind"])
    assert data["counts"] == [1, 1, 2, 3, 4, 5, 5]
    two, grown = data["two"], data["grown"]
    assert grown["client"] == two["client"] and grown["documents"][:2] == two["documents"]
    assert len(grown["documents"]) == 5 and data["capped"] == 5
    assert data["shrunk"]["documents"] == grown["documents"][:3]
    rerolled = data["rerolled"]
    assert rerolled["client"] == grown["client"] and len(rerolled["documents"]) == 4
    assert rerolled["documents"] != grown["documents"][:4]
    assert data["same"] == data["firm"]


FINDABLE = """async key => {
  const g = await import("/playground/sample.js");
  const headers = {"X-API-Key": key, "Content-Type": "application/json"};
  const call = async (path, method = "GET", body) => {
    const r = await fetch(path, {method, headers, body: body && JSON.stringify(body)});
    if (!r.ok) throw Error(method + " " + path + " " + r.status);
    return r.status === 204 ? null : r.json();
  };
  const missing = new Set(g.DOCUMENT_TYPES.map(t => t.title));
  const created = [], misses = [];
  for (let seed = 1000; missing.size; seed++) {
    const sample = g.createSample(g.seeded(seed), {documents: 5});
    if (!sample.documents.some(d => missing.has(d.kind))) continue;
    const client = await call("/clients", "POST", sample.client);
    created.push(client.id);
    for (const doc of sample.documents) {
      const saved = await call("/clients/" + client.id + "/documents", "POST",
        {title: doc.title, content: doc.content});
      if (!missing.delete(doc.kind)) continue;
      const q = g.searches(sample).find(s => s.purpose === doc.purpose).q;
      const hits = await call("/search?type=document&limit=50&q=" + encodeURIComponent(q));
      if (!hits.some(h => h.document.id === saved.id)) misses.push(doc.kind + " by " + q);
    }
    if (sample.firm) {
      const q = g.searches(sample)[0].q;
      const hits = await call("/search?type=client&q=" + encodeURIComponent(q));
      if (!hits.some(h => h.client.id === client.id)) misses.push(sample.client.email + " by " + q);
    }
  }
  for (const id of created) await call("/clients/" + id, "DELETE");
  return {misses, created: created.length};
}"""


def findable(page: Page) -> None:
    """Every generated document type is found by its purpose phrase, and firm clients by their
    domain word, through the real search on the disposable stack."""
    result = page.evaluate(FINDABLE, os.environ["DEMO_LOCAL_KEY"])
    assert result["created"] >= 4 and not result["misses"], result


def preview_count(page: Page) -> int:
    return page.locator("#detail .fileline").count()


def create_sample(page: Page) -> None:
    page.get_by_text("Generator", exact=True).click()
    identity = page.locator(".identity small")
    first = identity.inner_text()
    page.get_by_role("button", name="Shuffle").click()
    assert first != identity.inner_text()
    for _ in range(40):  # a firm email (not gmail/outlook/proton), so its domain can be searched
        if identity.inner_text().split("@")[1] not in {"gmail.com", "outlook.com", "proton.me"}:
            break
        page.get_by_role("button", name="Shuffle").click()
    hint = page.locator("#detail .hint")
    page.get_by_label("Documents", exact=True).select_option("3")
    expect(page.locator("#detail .fileline")).to_have_count(3)
    expect(hint).to_contain_text("4 writes: 1 client + 3 documents")
    page.get_by_role("button", name="Add another").click()
    expect(page.locator("#detail .fileline")).to_have_count(4)
    expect(hint).to_contain_text("5 writes")
    page.get_by_role("button", name="Re-roll documents").click()
    expect(page.locator("#detail .fileline")).to_have_count(4)
    page.get_by_label("Documents", exact=True).select_option("5")
    expect(page.get_by_role("button", name="Add another")).to_be_disabled()
    expect(hint).to_contain_text("6 writes")
    page.get_by_label("Documents", exact=True).select_option("2")
    expect(page.locator("#detail .fileline")).to_have_count(2)
    expect(hint).to_contain_text("3 writes: 1 client + 2 documents")
    email = identity.inner_text()
    word = email.split("@")[1].split(".")[0]
    posts = []
    page.on("request", lambda r: posts.append(r.url) if r.method == "POST" else None)
    page.get_by_role("button", name="Create sample").click()
    expect(page.get_by_text("Delete client", exact=True)).to_be_visible()
    expect(identity).to_have_text(email)
    expect(page.locator("#detail .row")).to_have_count(2)
    assert len(posts) == 3, posts
    expect(page.locator("#query")).to_have_value(word)
    expect(page.locator("#results")).to_contain_text("Try this sample")
    page.locator("#results .row").first.click()
    expect(page.locator("#results")).to_contain_text(email)
    # The same company again: a domain search now returns both clients.
    page.get_by_text("Generator", exact=True).click()
    page.get_by_label("Same company as last sample").check()
    second = identity.inner_text()
    assert second.endswith("@" + email.split("@")[1]) and second != email
    page.get_by_label("Documents", exact=True).select_option("1")
    page.get_by_role("button", name="Create sample").click()
    expect(page.get_by_text("Delete client", exact=True)).to_be_visible()
    page.locator("#results .row").first.click()
    expect(page.locator("#results")).to_contain_text(email)
    expect(page.locator("#results")).to_contain_text(second)
    for address in [second, email]:
        page.locator("#results .row").filter(has_text=address).click()
        expect(identity).to_have_text(address)
        page.locator("#detail .remove").click()
        page.locator("#save").click()
        expect(page.locator("#modal")).to_be_hidden()
        expect(page.locator("#activity")).to_contain_text("DELETE /clients/")
        expect(page.locator("#activity")).to_contain_text("204")
        page.locator("#query").fill(word)
        page.locator("#query").press("Enter")


def pdf_samples(page: Page) -> None:
    page.get_by_role("button", name="PDF samples", exact=True).click()
    expect(page.locator(".identity")).to_contain_text("Nora Reed")
    expect(page.locator("#detail .fileline")).to_have_count(3)
    expect(page.locator("#detail .hint")).to_contain_text("4 writes")
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    page.set_viewport_size({"width": 1280, "height": 850})
    posts = []

    def record_post(request: Request) -> None:
        if request.method == "POST":
            posts.append(request.url)

    page.on("request", record_post)
    page.route("**/samples/payslip.pdf", lambda route: route.abort(), times=1)
    page.get_by_role("button", name="Create PDF sample").click()
    expect(page.locator("#notice")).to_contain_text("No records were created")
    page.remove_listener("request", record_post)
    assert not posts
    email = page.locator(".identity small").inner_text()
    uploads = []

    def observe(response: Response) -> None:
        if response.url.endswith("/documents/upload"):
            uploads.append(response.status)

    page.on("response", observe)
    page.get_by_role("button", name="Create PDF sample").click()
    expect(page.locator(".import-status")).to_contain_text("Electricity bills", timeout=20000)
    expect(page.locator(".content")).to_contain_text("HARBOUR2021", timeout=40000)
    page.remove_listener("response", observe)
    assert uploads == [201, 201, 202]
    page.get_by_text("View client", exact=True).click()
    expect(page.locator(".identity small")).to_have_text(email)
    expect(page.locator("#detail .row")).to_have_count(3)
    query = page.locator("#query")
    for reference in ("CEDAR2841", "LARK6732", "HARBOUR2021"):
        query.fill(reference)
        query.press("Enter")
        expect(page.locator("#results .caption")).to_contain_text(reference)
        hit = page.locator("#results article").first
        expect(hit).to_contain_text("Nora Reed")
        number = 21 if reference == "HARBOUR2021" else 1
        expect(hit.get_by_role("button", name=f"Page {number}", exact=True)).to_be_visible()
    page.get_by_role("button", name="Search this client").click()
    query.fill("bill HARBOUR2021")
    query.press("Enter")
    expect(page.locator("#results .caption")).to_contain_text("bill HARBOUR2021")
    page.get_by_role("button", name="Compare documents").click()
    for channel in ("keyword", "hybrid"):
        expect(page.locator(f"#comparison .{channel} button").first).to_contain_text("Page 21")
    page.locator("#cancel").click()
    page.set_viewport_size({"width": 375, "height": 812})
    page.get_by_role("button", name="Page 21", exact=True).first.click()
    expect(page.locator("#detail h4").last).to_have_text("Content · Page 21")
    mark = page.locator("#detail .content mark")
    expect(mark).to_contain_text("HARBOUR2021")
    expect(mark).to_be_in_viewport()
    assert page.locator("#detail .content").evaluate("el => el.scrollTop > 0")
    page.set_viewport_size({"width": 1280, "height": 850})
    page.get_by_text("View client", exact=True).click()
    page.get_by_role("button", name="Meeting prep").click()
    bills = page.locator(".prep-doc").filter(has_text="Electricity bills")
    expect(bills.locator(".fact")).to_have_count(6)
    page.locator("#detail .remove").click()
    page.locator("#save").click()
    expect(page.locator("#notice")).to_contain_text("Deleted")
    query.fill("HARBOUR2021")
    query.press("Enter")
    expect(page.locator("#results")).to_contain_text("No matches")


def manual(page: Page) -> None:
    page.locator("#new").click()
    page.get_by_label("First name").fill("Nora")
    page.get_by_label("Last name").fill("Reed")
    email = page.get_by_label("Email", exact=True)
    email.fill("john.doe@neviswealth.com")
    page.locator("#save").click()
    expect(page.get_by_role("alert")).to_contain_text("409")
    email.fill("nora.reed@example.org")
    page.locator("#save").click()
    page.get_by_text("Add document", exact=True).click()
    page.get_by_label("Title", exact=True).fill("Nora receipt")
    page.get_by_label("Content", exact=True).fill(
        "🧾 Paid EUR 90 on 2026-04-06. <b>Plain text</b> Reference 123456."
    )
    page.locator("#save").click()
    expect(page.locator(".content")).to_contain_text("<b>Plain text</b>")
    page.get_by_role("button", name="View client", exact=True).click()
    page.get_by_role("button", name="Meeting prep").click()
    prep = page.get_by_role("region", name="Meeting prep")
    expect(prep.locator(".fact")).to_have_text(["2026-04-06", "EUR 90"])
    prep.get_by_role("button", name="EUR 90").click()
    expect(page.locator(".content mark")).to_have_text("EUR 90")
    expect(page.locator(".content b")).to_have_count(0)
    page.locator("#detail .remove").click()
    page.locator("#save").click()
    expect(page.locator("#detail")).to_contain_text("No documents yet")
    page.get_by_role("button", name="Meeting prep").click()
    expect(prep).to_contain_text("No documents yet")
    expect(prep.locator("li")).to_have_count(5)
    expect(prep.locator(".fact")).to_have_count(0)
    page.get_by_text("Add document", exact=True).click()
    picker = page.locator('input[type="file"]')
    picker.set_input_files(
        {"name": "note.exe", "mimeType": "application/octet-stream", "buffer": b"bad"}
    )
    expect(page.get_by_role("alert")).to_contain_text("PDF")
    picker.set_input_files(Path("docs/samples/harbour-statements.pdf"))
    expect(page.get_by_label("Title", exact=True)).to_have_value("harbour-statements")
    page.locator("#save").click()
    expect(page.locator(".content")).to_contain_text("HARBOUR2021", timeout=40000)
    page.locator("#detail .remove").click()
    page.locator("#save").click()
    expect(page.locator("#detail")).to_contain_text("No documents yet")
    page.locator("#detail .remove").click()
    page.locator("#save").click()
    expect(page.locator("#activity")).to_contain_text("204")


def search_by_owner(page: Page) -> None:
    query = page.locator("#query")
    query.fill("Maria Garcia proof of address")
    query.press("Enter")
    results = page.locator("#results")
    expect(results).to_contain_text("Water and gas invoice")
    expect(results).to_contain_text("Bank statement June 2024")
    expect(results).not_to_contain_text("Electricity bill March 2024")
    water = results.locator("article").filter(has_text="Water and gas invoice")
    expect(water.locator(".row")).to_contain_text("María García")
    water.get_by_text("Why this matched").click()
    expect(water.locator("details")).to_contain_text("gas invoice")
    expect(water.locator("mark").first).to_be_visible()


def review_evidence(page: Page) -> None:
    # Force the seeded profile across pages without changing the user or documents.
    path = "**/clients/*/documents?*"

    def single(route: Route) -> None:
        route.continue_(url=route.request.url.replace("limit=4", "limit=1"))

    page.route(path, single)
    page.locator("#results .row").filter(has_text="maria.garcia@").click()
    panel = page.locator("#detail")
    panel.get_by_role("button", name="Evidence", exact=True).click()
    expect(panel).to_contain_text("1 document checked")
    expect(panel).not_to_contain_text("No matching evidence")
    panel.get_by_role("button", name="Meeting prep").click()
    prep = panel.get_by_role("region", name="Meeting prep")
    expect(prep).to_contain_text("Partial review")
    expect(prep).not_to_contain_text("Proof of identity")
    for n in (2, 3):
        panel.get_by_role("button", name="Load more").click()
        expect(panel).to_contain_text(f"{n} documents checked")
    expect(prep).to_contain_text("Proof of identity")
    expect(prep).to_contain_text("EUR 96.10")
    expect(prep.get_by_role("button", name="2023", exact=True)).to_be_visible()
    panel.get_by_role("button", name="Evidence", exact=True).click()
    page.unroute(path, single)
    address = panel.locator("details").filter(has_text="Proof of address")
    expect(address.locator("summary")).to_contain_text("2 matches")
    expect(panel).to_contain_text("No matching evidence")
    address.locator("summary").click()
    expect(address.locator("mark").first).to_be_visible()
    address.get_by_text("Bank statement June 2024", exact=True).click()
    expect(panel.locator("h3 mark").or_(panel.locator(".content mark")).first).to_be_visible()
    expect(panel).to_contain_text("View client")


def meeting_prep(page: Page) -> None:
    panel = page.locator("#detail")
    panel.get_by_role("button", name="View client", exact=True).click()
    panel.get_by_role("button", name="Meeting prep").click()
    expect(panel.locator(".identity")).to_contain_text("María García")
    prep = panel.get_by_role("region", name="Meeting prep")
    expect(prep).to_contain_text("3 documents checked")
    expect(prep).to_contain_text("Bank statement June 2024")
    expect(prep).to_contain_text("Proof of identity")
    expect(prep).not_to_contain_text("Proof of address")
    expect(prep).not_to_contain_text("Electricity bill March 2024")
    amount = prep.get_by_role("button", name="EUR 12,400", exact=True)
    amount.click()
    expect(panel.locator(".content mark")).to_have_text("EUR 12,400")
    panel.get_by_role("button", name="Back to meeting prep").click()
    expect(amount).to_be_focused()
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    prep.get_by_role("button", name="June 2024", exact=True).click()
    expect(panel.locator("h3 mark")).to_have_text("June 2024")
    panel.get_by_role("button", name="Back to meeting prep").click()
    page.set_viewport_size({"width": 1280, "height": 850})
    prep.get_by_role("button", name="Bank statement June 2024", exact=True).click()
    expect(panel.locator(".content")).to_contain_text("EUR 12,400")


def client_scope(page: Page) -> None:
    page.get_by_role("button", name="View client", exact=True).click()
    page.get_by_role("button", name="Search this client").click()
    expect(page.locator("#scope")).to_contain_text("maria.garcia@")
    expect(page.locator("#type")).to_be_disabled()
    query = page.locator("#query")
    expect(query).to_be_focused()
    query.fill("proof of address")
    query.press("Enter")
    results = page.locator("#results")
    expect(results.locator("article")).to_have_count(2)
    expect(results).not_to_contain_text("Electricity bill March 2024")
    page.get_by_role("button", name="Compare documents").click()
    expect(page.locator("#comparison")).to_contain_text("Water and gas invoice")
    expect(page.locator("#comparison")).not_to_contain_text("Electricity bill March 2024")
    page.locator("#cancel").click()
    query.fill("")
    expect(page.locator("#scope")).to_be_visible()
    query.fill("address proof")
    query.press("Enter")
    expect(results.locator("article")).to_have_count(2)
    page.get_by_role("button", name="All clients", exact=True).click()
    expect(page.locator("#scope")).to_be_hidden()
    expect(page.locator("#type")).to_be_enabled()
    expect(results).to_contain_text("Electricity bill March 2024")


def same_name_clients(page: Page) -> None:
    origin = f"http://127.0.0.1:{int(os.environ['DEMO_LOCAL_PORT'])}"
    headers = {"X-API-Key": os.environ["DEMO_LOCAL_KEY"]}
    owners = []
    try:
        for location in ("Cedar", "Maple"):
            client = {"first_name": "Alex", "last_name": "Reed", "email": f"{location}@example.org"}
            saved = page.request.post(origin + "/clients", headers=headers, data=client)
            assert saved.status == 201
            owners.append(saved.json()["id"])
            doc = {"title": location + " statement", "content": "Utility bill for services."}
            response = page.request.post(
                f"{origin}/clients/{owners[-1]}/documents", headers=headers, data=doc
            )
            assert response.status == 201
        query = page.locator("#query")
        query.fill("Alex Reed")
        query.press("Enter")
        results = page.locator("#results")
        results.get_by_text("Cedar@example.org", exact=True).click()
        page.get_by_role("button", name="Search this client").click()
        query.fill("proof of address")
        query.press("Enter")
        expect(results).to_contain_text("Cedar statement")
        expect(results).not_to_contain_text("Maple statement")
        page.get_by_role("button", name="Compare documents").click()
        for mode in ("keyword", "hybrid"):
            column = page.locator(f"#comparison .{mode}")
            expect(column).to_contain_text("Cedar statement")
            expect(column).not_to_contain_text("Maple statement")
        page.locator("#cancel").click()
        page.get_by_role("button", name="All clients", exact=True).click()
        expect(results).to_contain_text("Maple statement")
    finally:
        for owner in owners:
            assert page.request.delete(f"{origin}/clients/{owner}", headers=headers).status == 204


def snippet_safety(page: Page) -> None:
    # Simulate a literal tag in document content, including a semantic-only snippet.
    def document(route: Route) -> None:
        import json

        snippet = "<img src=x> <mark>rent</mark>"
        hit = {
            "type": "document",
            "document": {"title": "Bill", "owner_name": "Fictional client", "summary": "Rent"},
            "matched_fields": ["content"],
            "score": 0.4,
            "highlight": snippet,
        }
        route.fulfill(
            content_type="application/json",
            body=json.dumps([{**hit, "matched_terms": ["rent"]}, {**hit, "matched_terms": []}]),
        )

    page.route("**/search?*", document)
    page.locator("#query").fill("rent")
    page.locator("#query").press("Enter")
    snippets = page.locator("#results .passage")
    expect(snippets).to_have_count(2)
    expect(snippets.first).to_have_text("<img src=x> rent")
    expect(snippets.last).to_have_text("<img src=x> <mark>rent</mark>")
    expect(page.locator("#results img")).to_have_count(0)
    page.unroute("**/search?*", document)


def compare_documents(page: Page) -> None:
    expect(page.locator("#results")).to_contain_text("Example searches")
    page.get_by_text("employee shares vesting", exact=True).click()
    expect(page.locator("#results")).to_contain_text("RSU grant letter")
    page.get_by_role("button", name="Compare documents").click()
    comparison = page.locator("#comparison")
    expect(comparison.locator(".keyword")).not_to_contain_text("RSU grant letter")
    expect(comparison.locator(".hybrid")).to_contain_text("RSU grant letter")
    expect(comparison).to_contain_text("Hybrid only")
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    page.get_by_role("button", name="Back to results").click()
    expect(comparison).to_have_count(0)
    expect(page.locator("#results")).to_contain_text("RSU grant letter")
    page.set_viewport_size({"width": 1280, "height": 850})
    page.get_by_role("button", name="Collapse generator").click()
    expect(page.get_by_role("button", name="Create sample")).to_be_hidden()
    page.get_by_role("button", name="Expand generator").click()
    expect(page.get_by_role("button", name="Create sample")).to_be_visible()

    def degraded(route: Route) -> None:
        route.fulfill(json=[], headers={"X-Search-Degraded": "semantic"})

    page.route("**/search?*mode=hybrid*", degraded)
    page.get_by_role("button", name="Compare documents").click()
    expect(page.locator("#notice")).to_contain_text("Semantic search is unavailable")
    expect(comparison).to_have_count(0)
    page.unroute("**/search?*mode=hybrid*", degraded)


def change_result_type(page: Page) -> None:
    query = page.locator("#query")
    results = page.locator("#results")
    kind = page.get_by_label("Result type")
    query.fill("income")
    query.press("Enter")
    expect(results).to_contain_text("Page 1")
    kind.select_option("client")
    expect(results).to_contain_text("Jane Doe")
    expect(results.get_by_role("heading")).to_have_text("1 result")
    expect(results).not_to_contain_text("Payslip October")
    expect(results.locator(".pagination")).to_have_count(0)
    expect(results.get_by_role("button", name="Compare documents")).to_have_count(0)
    kind.select_option("document")
    expect(results).to_contain_text("Payslip October")
    expect(results.locator("article strong")).to_have_count(5)
    expect(results.get_by_role("heading")).to_have_text("5 results")
    expect(results.locator("article strong").filter(has_text="Jane Doe")).to_have_count(0)
    query.clear()
    expect(kind).to_have_value("document")
    kind.select_option("")
    expect(results).to_contain_text("Example searches")


def retry_search(page: Page) -> None:
    query = page.locator("#query")
    results = page.locator("#results")
    kind = page.get_by_label("Result type")
    query.fill("Doe")
    query.press("Enter")
    expect(results).to_contain_text("John Doe")
    page.route("**/search?*", lambda route: route.abort(), times=1)
    query.fill("address proof")
    query.press("Enter")
    expect(page.locator("#notice")).to_contain_text("No response")
    expect(page.locator("#search button")).to_have_accessible_name("Search")
    expect(results).not_to_contain_text("John Doe")
    expect(query).to_have_value("address proof")
    page.get_by_role("button", name="Search", exact=True).click()
    expect(results).to_contain_text("Electricity bill March 2024")
    expect(page.locator("#notice")).to_be_hidden()
    requests = []

    def record_search(request: Request) -> None:
        if "/search?" in request.url:
            requests.append(request.url)

    page.on("request", record_search)
    query.fill("unfinished draft")
    kind.select_option("client")
    expect(query).to_have_value("unfinished draft")
    expect(results).to_contain_text("Example searches")
    kind.select_option("")
    query.clear()
    query.press("Enter")
    page.remove_listener("request", record_search)
    assert not requests, requests


def return_to_examples(page: Page) -> None:
    query = page.locator("#query")
    results = page.locator("#results")
    query.fill("Doe")
    query.press("Enter")
    expect(results).to_contain_text("John Doe")
    results.get_by_role("button", name="Examples", exact=True).click()
    expect(query).to_have_value("")
    expect(query).to_be_focused()
    expect(results).to_contain_text("Example searches")


def mobile_return(page: Page) -> None:
    page.set_viewport_size({"width": 375, "height": 667})
    query = page.locator("#query")
    query.fill("income")
    query.press("Enter")
    results = page.locator("#results")
    expect(results).to_contain_text("Page 1")
    hit = results.locator("article").filter(has_text="Payslip October")
    hit.locator("summary").click()
    row = hit.get_by_role("button")
    row.evaluate("button => button.scrollIntoView({block: 'center'})")
    position = page.evaluate("window.scrollY")
    row.click()
    detail = page.locator("#detail")
    expect(detail.locator("h3")).to_have_text("Payslip October")
    back = detail.get_by_role("button", name="Back to results")
    expect(back).to_be_in_viewport()
    back.click()
    expect(row).to_be_focused()
    expect(hit.locator("details")).to_have_attribute("open", "")
    assert abs(page.evaluate("window.scrollY") - position) <= 1
    results.get_by_role("button", name="Next").click()
    expect(results).to_contain_text("Page 2")
    row = results.locator("article .row").first
    row.click()
    expect(back).to_be_in_viewport()
    back.click()
    expect(row).to_be_focused()
    expect(results).to_contain_text("Page 2")
    query.clear()
    expect(back).to_be_hidden()
    page.set_viewport_size({"width": 1280, "height": 850})


def mobile_paging(page: Page) -> None:
    page.set_viewport_size({"width": 320, "height": 640})
    query = page.locator("#query")
    query.fill("income")
    query.press("Enter")
    results = page.locator("#results")
    expect(results.get_by_role("heading")).to_have_text("Showing 5 · More available")
    # Six income hits put one result on the second page.
    for button, number in [("Next", 2), ("Previous", 1)]:
        results.get_by_role("button", name=button).click()
        expect(results).to_contain_text(f"Page {number}")
        label = "1 result on this page" if number == 2 else "Showing 5 · More available"
        expect(results.get_by_role("heading")).to_have_text(label)
        expect(results.locator("article").first).to_be_in_viewport()
        expect(results).to_be_focused()
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
    query.press("Escape")
    expect(results).to_contain_text("Example searches")
    expect(results.locator(".pagination")).to_have_count(0)
    page.set_viewport_size({"width": 1280, "height": 850})


def edge_cases(page: Page) -> None:
    query = page.locator("#query")
    query.fill("   ")
    query.press("Enter")
    expect(page.locator("#notice")).to_contain_text("422")
    query.clear()
    expect(page.locator("#notice")).to_be_hidden()
    query.fill("quantum chromodynamics")
    query.press("Enter")
    expect(page.locator("#results")).to_contain_text("No matches")
    expect(page.locator("#results h2")).to_have_text("0 results")
    query.clear()
    results = page.locator("#results")
    expect(results).to_contain_text("Example searches")
    expect(results).not_to_contain_text("quantum chromodynamics")
    expect(results).not_to_contain_text("No matches")
    query.press("Enter")
    assert query.evaluate("input => input.validity.valid")
    expect(page.locator("#notice")).to_be_hidden()


def edited_search(page: Page) -> None:
    query = page.locator("#query")
    results = page.locator("#results")
    hint = results.get_by_text("Search again to update results.")
    query.fill("Doe")
    query.press("Enter")
    expect(results).to_contain_text("John Doe")
    query.fill("address proof")
    expect(hint).to_be_visible()
    expect(results).to_contain_text("For “Doe”")
    query.fill("Doe")
    expect(hint).to_be_hidden()
    query.fill("address proof")
    query.press("Enter")
    expect(results).to_contain_text("Electricity bill March 2024")
    expect(hint).to_be_hidden()


def search_feedback(page: Page) -> None:
    page.set_viewport_size({"width": 320, "height": 640})
    query = page.locator("#query")
    button = page.locator("#search button")
    pending: list[Route] = []
    page.route("**/search?q=delayed&*", pending.append, times=1)
    query.fill("delayed")
    with page.expect_request("**/search?q=delayed&*"):
        button.click()
    expect(button).to_have_accessible_name("Searching…")
    expect(button.locator(".spinner")).to_be_visible()
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    query.fill("address proof")
    with page.expect_event("requestfailed", predicate=lambda r: "q=delayed&" in r.url):
        button.click()
        pending[0].fulfill(json=[])
    expect(button).to_have_accessible_name("Search")
    expect(page.locator("#results")).to_contain_text("Electricity bill March 2024")
    expect(button.locator(".spinner")).to_be_hidden()
    page.set_viewport_size({"width": 1280, "height": 850})


def replace_pending_search(page: Page) -> None:
    query = page.locator("#query")
    results = page.locator("#results")
    query.fill("income")
    query.press("Enter")
    expect(results).to_contain_text("Page 1")
    pending: list[Route] = []
    page.route("**/search?q=delayed&*", pending.append, times=1)
    query.fill("delayed")
    with page.expect_request("**/search?q=delayed&*"):
        query.press("Enter")
    query.fill("NevisWealth")
    query.press("Enter")
    expect(results).to_contain_text("John Doe")
    pending[0].fulfill(json=[])
    expect(results).to_contain_text("NevisWealth")
    expect(results).not_to_contain_text("No matches")
    expect(page.locator("#notice")).to_be_hidden()


def clear_pending_search(page: Page) -> None:
    query = page.locator("#query")
    results = page.locator("#results")

    def delayed_search(route: Route) -> None:
        query.clear()
        query.fill("next draft")
        route.fulfill(json=[])

    page.route("**/search?*", delayed_search, times=1)
    query.fill("slow search")
    query.press("Enter")
    expect(query).to_have_value("next draft")
    expect(page.locator("#search button")).to_have_accessible_name("Search")
    expect(page.locator("body")).not_to_have_attribute("aria-busy", "true")
    expect(results).to_contain_text("Example searches")
    expect(page.locator("#notice")).to_be_hidden()


def disconnect(page: Page) -> None:
    page.set_viewport_size({"width": 390, "height": 844})
    # Deleting the last client left the generator open: its controls must fit the phone too.
    page.get_by_label("Documents", exact=True).select_option("5")
    expect(page.locator("#detail .fileline")).to_have_count(5)
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    page.locator("#access").click()
    expect(page.locator("#access")).to_have_text("Connect")
    expect(page.locator("#inspect")).to_be_hidden()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 850})
        page.set_default_timeout(8000)
        errors = []
        page.on("pageerror", lambda e: errors.append(e.name))
        swagger(page)
        public_pdf_samples(page)
        searches(page)
        mobile_return(page)
        search_by_owner(page)
        review_evidence(page)
        meeting_prep(page)
        client_scope(page)
        same_name_clients(page)
        snippet_safety(page)
        generator_module(page)
        findable(page)
        create_sample(page)
        pdf_samples(page)
        manual(page)
        compare_documents(page)
        change_result_type(page)
        retry_search(page)
        return_to_examples(page)
        mobile_paging(page)
        edge_cases(page)
        edited_search(page)
        search_feedback(page)
        replace_pending_search(page)
        clear_pending_search(page)
        disconnect(page)
        browser.close()
        assert not errors, errors
        print("Browser checks passed on desktop and mobile layouts.")
