"""Record and verify the actual UI on the disposable stack used by demo-local.sh."""

import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from demo_clients import namesakes
from playwright.sync_api import Browser, Locator, Page, ViewportSize, expect, sync_playwright

OUTPUT = Path("docs/demos")
SIZE: ViewportSize = {"width": 1280, "height": 960}

# A recording overlay adds captions and a pointer. No app state or responses are mocked.
OVERLAY = """
() => {
  const bar = document.createElement('aside');
  const label = document.createElement('span');
  const action = document.createElement('span');
  const cursor = document.createElement('div');
  Object.assign(bar.style, {position:'fixed',bottom:'0',left:'0',right:'0',height:'76px',
    background:'#141413',color:'#f7f6f0',display:'flex',alignItems:'center',gap:'22px',
    font:'500 20px -apple-system, sans-serif',padding:'0 52px',zIndex:'9999',pointerEvents:'none'});
  Object.assign(label.style,{font:'bold 16px monospace', color:'#e0e5c4',letterSpacing:'1px'});
  Object.assign(cursor.style,{position:'fixed',left:'-40px',width:'26px',height:'26px',
    border:'2px solid #346c83',background:'#5394ad44',borderRadius:'50%',
    transform:'translate(-50%, -50%)',pointerEvents:'none',zIndex:'10000'});
  bar.append(label,action);
  const position = () =>
    (document.querySelector('dialog[open]') || document.body).append(bar,cursor);
  position();
  const dialog = document.querySelector('dialog');
  if (dialog) new MutationObserver(position).observe(dialog, {
    attributes:true,attributeFilter:['open']
  });
  document.addEventListener('pointermove', e => {
    cursor.style.left=e.clientX+'px';cursor.style.top=e.clientY+'px';
  });
  document.addEventListener('pointerdown', () => cursor.animate(
    [{transform:'translate(-50%, -50%) scale(1.7)'},{transform:'translate(-50%, -50%)'}],350));
  window.caption = ([title, description]) => {
    label.textContent=title;action.textContent=description;
  };
}
"""


def note(page: Page, label: str, action: str, delay: int = 1300) -> None:
    page.evaluate("pair => window.caption(pair)", [label, action])
    page.wait_for_timeout(delay)  # Reading time. State transitions use Playwright assertions.


def click(node: Locator) -> None:
    expect(node).to_be_visible()
    # Keep controls above the caption strip, including in long Swagger forms.
    node.evaluate("""node => {
        const box = node.getBoundingClientRect();
        if (box.bottom > innerHeight - 84 || box.top < 0)
            node.scrollIntoView({block: 'center'});
    }""")
    node.hover()
    node.page.wait_for_timeout(330)
    node.click()


def enter(page: Page, label: str, text: str) -> None:
    field = page.get_by_label(label, exact=True)
    field.fill("")
    field.press_sequentially(text, delay=50)


def search(page: Page, q: str) -> None:
    enter(page, "Search query", q)
    click(page.locator("#search button"))


def login(page: Page, *, invalid: bool = False) -> None:
    note(page, "NEVIS SEARCH API", "Connect with a temporary reviewer key.")
    click(page.locator("#access"))
    field = page.get_by_label("API key", exact=True)
    assert field.get_attribute("type") == "password"
    if invalid:
        field.fill("wrong-demo-key")
        click(page.locator("#save"))
        expect(page.get_by_role("alert")).to_contain_text("401")
        note(
            page,
            "401 · UNAUTHORIZED",
            "An invalid key is rejected. Enter the correct key to continue.",
            2100,
        )
    field.fill(os.environ["DEMO_LOCAL_KEY"])
    click(page.locator("#save"))
    expect(page.locator("#access")).to_have_text("Disconnect")


def find_evidence(page: Page) -> None:
    login(page)
    note(page, "GET /search", "Search for a client by company email domain.")
    click(page.get_by_text("NevisWealth", exact=True))
    hit = page.get_by_text("John Doe", exact=True)
    expect(hit).to_be_visible()
    note(page, "200 · CLIENT MATCH", "John Doe matches the domain in his email address.", 1800)
    click(hit)
    bill = page.get_by_text("Electricity bill March 2024", exact=True)
    expect(bill).to_be_visible()
    note(
        page,
        "GET /clients/{id}/documents",
        "Open the client's inventory and select the electricity bill.",
        1800,
    )
    click(bill)
    expect(page.locator(".content")).to_contain_text("utility bill")
    note(page, "GET /documents/{id}", "Compare the summary with the original document.", 2400)
    click(page.locator("#inspect"))
    expect(page.locator("pre")).to_contain_text("summary_source")
    note(page, "200 · JSON", "Inspect the response, document ID and owner ID.", 2200)
    page.keyboard.press("Escape")
    search(page, "address proof")
    expect(page.locator("#results")).to_contain_text("Electricity bill March 2024")
    click(page.locator("#results summary").first)
    expect(page.locator("#results mark").first).to_be_visible()
    note(
        page,
        "WHY THIS MATCHED",
        "Address proof finds the bill through the highlighted evidence.",
        2600,
    )


def generate(page: Page) -> None:
    login(page)
    note(page, "PREVIEW", "Shuffle draws a fictional client, company and KYC documents locally.")
    identity = page.locator(".identity small")
    first = identity.inner_text()
    click(page.get_by_role("button", name="Shuffle"))
    for _ in range(20):
        if identity.inner_text().split("@")[1] not in {"gmail.com", "outlook.com", "proton.me"}:
            break
        page.get_by_role("button", name="Shuffle").click()  # a company domain to search for
    else:
        raise AssertionError("Could not draw a sample with a company email")
    assert identity.inner_text() != first
    page.get_by_label("Documents", exact=True).select_option("3")
    expect(page.locator("#detail .fileline")).to_have_count(3)
    note(page, "3 DOCUMENTS", "Choose one to five documents. The hint counts the writes.", 2000)
    email = identity.inner_text()
    note(page, "POST /clients", "Save one client and three documents to the test database.", 1700)
    click(page.get_by_role("button", name="Create sample"))
    expect(page.locator("#detail .row")).to_have_count(3)
    expect(identity).to_have_text(email)
    note(page, "201 · CREATED", "The search box now holds the company's domain word.", 2100)
    click(page.locator("#search button"))
    expect(page.locator("#results")).to_contain_text(email)
    note(page, "GET /search", "Searching the domain finds the new client immediately.", 1800)
    click(page.locator("#detail .row").first)
    expect(page.locator(".content")).to_be_visible()
    note(page, "GET /documents/{id}", "Each document names what it is and what it proves.", 2100)
    click(page.get_by_text("View client", exact=True))
    click(page.locator("#detail .remove"))
    note(
        page,
        "DELETE /clients/{id}",
        "Confirm removal of this sample and its three documents.",
        2000,
    )
    click(page.locator("#save"))
    expect(page.locator("#activity")).to_contain_text("204")
    note(page, "204 · DELETED", "The client and their documents were removed.", 1600)
    search(page, email)
    expect(page.locator("#results")).to_contain_text("No matches")
    note(page, "200 · EMPTY", "The deleted client no longer appears in search.", 2100)


def client_search(page: Page) -> None:
    note(page, "CLIENT SEARCH", "Start with a client record and check the email.")
    click(page.get_by_text("NevisWealth", exact=True))
    click(page.locator("#results").get_by_text("John Doe", exact=True))
    expect(page.locator(".identity")).to_contain_text("john.doe@neviswealth.com")
    note(
        page,
        "JOHN DOE",
        "Use the selected record to limit the search to John\u2019s documents.",
        2100,
    )
    click(page.get_by_role("button", name="Search this client"))
    expect(page.locator("#scope")).to_contain_text("john.doe@neviswealth.com")
    search(page, "proof of address")
    results = page.locator("#results")
    expect(results).to_contain_text("Electricity bill March 2024")
    expect(results).not_to_contain_text("María García")
    note(
        page,
        "ONE CLIENT",
        "The search includes John\u2019s bill. Compare the two search modes.",
        2200,
    )
    click(page.get_by_role("button", name="Compare documents"))
    for mode in ("keyword", "hybrid"):
        column = page.locator(f"#comparison .{mode}")
        expect(column).to_contain_text("Electricity bill March 2024")
        expect(column).not_to_contain_text("María García")
    note(page, "COMPARE", "Both columns keep the same client ID.", 2400)
    click(page.locator("#cancel"))
    click(page.get_by_role("button", name="All clients", exact=True))
    expect(results).to_contain_text("María García")
    note(
        page, "ALL CLIENTS", "Clearing the filter brings other clients\u2019 documents back.", 2500
    )


def namesake_search(page: Page) -> None:
    with namesakes(page):
        note(page, "SAME NAME", "Two clients are called Alex Reed. Each has a utility bill.")
        search(page, "Alex Reed")
        results = page.locator("#results")
        cedar = results.get_by_text("Cedar@example.org", exact=True)
        expect(cedar).to_be_visible()
        expect(results.get_by_text("Maple@example.org", exact=True)).to_be_visible()
        note(page, "CHECK THE EMAIL", "Choose the Alex Reed with the Cedar email address.", 2300)
        click(cedar)
        click(page.get_by_role("button", name="Search this client"))
        expect(page.locator("#scope")).to_contain_text("Cedar@example.org")
        search(page, "proof of address")
        expect(results).to_contain_text("Cedar statement")
        expect(results).not_to_contain_text("Maple statement")
        note(page, "ONE RECORD", "Only the Cedar statement matches within this client ID.", 2400)
        click(page.get_by_role("button", name="Compare documents"))
        for mode in ("keyword", "hybrid"):
            column = page.locator("#comparison ." + mode)
            expect(column).to_contain_text("Cedar statement")
            expect(column).not_to_contain_text("Maple statement")
        note(page, "BOTH MODES", "Keyword and hybrid search use the same client ID.", 2400)
        click(page.locator("#cancel"))
        click(page.get_by_role("button", name="All clients", exact=True))
        expect(results).to_contain_text("Maple statement")
        results.get_by_text("Maple statement", exact=True).first.evaluate(
            "n => n.scrollIntoView({block:'center'})"
        )
        note(
            page,
            "ALL CLIENTS",
            "The same query now includes the other Alex Reed's Maple statement.",
            2800,
        )


def evidence_update(page: Page) -> None:
    note(page, "NEW CLIENT", "Start a review before the first document arrives.")
    click(page.locator("#new"))
    enter(page, "First name", "Ada")
    enter(page, "Last name", "Lake")
    email = "ada.lake@example.org"
    enter(page, "Email", email)
    click(page.locator("#save"))
    panel = page.locator("#detail")
    meeting = panel.get_by_role("button", name="Meeting prep")
    click(meeting)
    prep = panel.get_by_role("region", name="Meeting prep")
    expect(prep.locator("li")).to_have_count(5)
    note(page, "EMPTY FILE", "All five categories need follow-up. Add a payslip.", 2400)
    click(page.get_by_text("Add document", exact=True))
    enter(page, "Title", "April payslip")
    enter(page, "Content", "Monthly payslip. Net pay EUR 3,250 on 2026-04-06.")
    click(page.locator("#save"))
    expect(panel.locator(".content")).to_contain_text("EUR 3,250")
    click(panel.get_by_role("button", name="View client", exact=True))
    click(meeting)
    expect(prep.locator("li")).to_have_count(3)
    expect(prep.locator(".follow-up")).not_to_contain_text("Proof of income")
    expect(prep.locator(".follow-up")).not_to_contain_text("Proof of employment")
    note(
        page,
        "RECHECK",
        "A payslip can support income and employment. Three categories remain.",
        3200,
    )
    amount = prep.get_by_role("button", name="EUR 3,250", exact=True)
    click(amount)
    expect(panel.locator(".content mark")).to_have_text("EUR 3,250")
    note(page, "VERIFY", "Read the source to confirm this amount is net pay.", 2500)
    click(panel.get_by_role("button", name="Back to meeting prep"))
    expect(amount).to_be_focused()
    expect(panel.locator(".identity")).to_contain_text(email)
    note(page, "CLEAN UP", "Remove Ada and her sample payslip.", 1500)
    click(panel.locator(".remove"))
    click(page.locator("#save"))
    expect(page.locator("#notice")).to_contain_text("Deleted")
    search(page, email)
    expect(page.locator("#results")).to_contain_text("No matches")
    note(page, "CHECK", "Searching for Ada's email now returns no matches.", 1700)


def scoped_pdf(page: Page) -> None:
    note(page, "PDF REVIEW", "Create three sample PDFs and open the owner's record.")
    click(page.get_by_role("button", name="PDF samples", exact=True))
    click(page.get_by_role("button", name="Create PDF sample"))
    expect(page.locator(".content")).to_contain_text("HARBOUR2021", timeout=40000)
    click(page.get_by_text("View client", exact=True))
    expect(page.locator(".identity")).to_contain_text("Nora Reed")
    click(page.get_by_role("button", name="Search this client"))
    expect(page.locator("#scope")).to_contain_text("Nora Reed")
    note(page, "NORA REED", "Search only Nora's files for the reference on a bill.", 2000)
    search(page, "bill HARBOUR2021")
    expect(page.locator("#results .citation").first).to_have_text("Page 21")
    click(page.get_by_role("button", name="Compare documents"))
    for mode in ("keyword", "hybrid"):
        expect(page.locator("#comparison ." + mode + " .source").first).to_contain_text("Page 21")
    note(page, "COMPARE", "Both searches point to page 21. Open the hybrid result.", 2800)
    click(page.locator("#comparison .hybrid .source").first)
    mark = page.locator("#detail .content mark")
    expect(mark).to_contain_text("HARBOUR2021")
    mark.evaluate("node => node.scrollIntoView({block:'center'})")
    expect(mark).to_be_in_viewport()
    note(page, "CHECK THE BILL", "Verify the reference in the highlighted passage.", 2500)
    click(page.get_by_text("View client", exact=True))
    click(page.get_by_role("button", name="Meeting prep"))
    expect(page.locator(".prep-doc")).to_have_count(3)
    bills = page.locator(".prep-doc").filter(has_text="Electricity bills")
    expect(bills.locator(".fact")).to_have_count(6)
    bills.evaluate("n => n.scrollIntoView({block:'center'})")
    note(page, "MEETING PREP", "The bill collection counts as one of Nora's three documents.", 2800)
    click(page.locator("#detail .remove"))
    click(page.locator("#save"))
    expect(page.locator("#notice")).to_contain_text("Deleted")


def pdf_citations(page: Page) -> None:
    note(page, "PDF CITATIONS", "Create a sample client with a 21-page set of electricity bills.")
    click(page.get_by_role("button", name="PDF samples", exact=True))
    click(page.get_by_role("button", name="Create PDF sample"))
    expect(page.locator(".content")).to_contain_text("HARBOUR2021", timeout=40000)
    note(
        page, "SOURCE TEXT", "The file opens at the first bill. Find one specific reference.", 2200
    )
    search(page, "bill HARBOUR2021")
    hit = page.locator("#results article").first
    link = hit.get_by_role("button", name="Page 21", exact=True)
    expect(link).to_be_visible()
    note(page, "PAGE 21", "Every page mentions a bill. Only the last one has this reference.", 2400)
    click(link)
    mark = page.locator("#detail .content mark")
    expect(mark).to_contain_text("HARBOUR2021")
    mark.evaluate("node => node.scrollIntoView({block:'center'})")
    expect(mark).to_be_in_viewport()
    note(
        page,
        "CHECK THE SOURCE",
        "The highlighted passage shows the reference and USD 114 due.",
        3200,
    )
    click(page.get_by_text("View client", exact=True))
    expect(page.locator(".identity")).to_contain_text("Nora Reed")
    click(page.locator("#detail .remove"))
    click(page.locator("#save"))
    expect(page.locator("#notice")).to_contain_text("Deleted")
    note(page, "CLEANUP", "The sample client and three files have been removed.")


def meeting_prep(page: Page) -> None:
    note(page, "MEETING PREP", "Find María García before her portfolio review.")
    search(page, "Maria Garcia")
    click(page.locator("#results .row").filter(has_text="maria.garcia@"))
    panel = page.locator("#detail")
    expect(panel).to_contain_text("bakeries")
    note(
        page,
        "CLIENT OVERVIEW",
        "Check María\u2019s email and her plans for the bakery profits.",
        2200,
    )
    click(panel.get_by_role("button", name="Meeting prep"))
    prep = panel.get_by_role("region", name="Meeting prep")
    expect(prep).to_contain_text("3 documents checked")
    expect(prep).to_contain_text("Proof of identity")
    prep.evaluate("node => node.scrollIntoView({block:'center'})")
    note(
        page,
        "FOLLOW UP",
        "Three categories have no phrase matches. Verify any gaps with María.",
        3000,
    )
    balance = prep.get_by_role("button", name="EUR 12,400", exact=True)
    note(page, "DOCUMENTS", "Open the amount on the June statement to check what it means.", 2200)
    click(balance)
    expect(panel.locator(".content mark")).to_have_text("EUR 12,400")
    expect(panel.locator(".content")).to_contain_text("Closing balance")
    note(page, "ORIGINAL TEXT", "The statement identifies EUR 12,400 as the closing balance.", 2900)
    click(panel.get_by_role("button", name="Back to meeting prep"))
    expect(balance).to_be_focused()
    note(page, "RETURN", "Continue the review from the same document.", 2000)


def advisor_review(page: Page) -> None:
    login(page)
    note(page, "OWNER + PURPOSE", "Find proof of address for one client, even without accents.")
    click(page.get_by_text("Maria Garcia proof of address", exact=True))
    expect(page.locator("#results")).to_contain_text("Water and gas invoice")
    invoice = page.locator("#results article").filter(has_text="Water and gas invoice")
    click(invoice.get_by_text("Why this matched"))
    expect(invoice.locator("mark").first).to_be_visible()
    note(
        page, "MATCHED TERMS", "The water invoice matches a phrase used for proof of address.", 2300
    )
    click(page.locator("#results .row").filter(has_text="maria.garcia@"))
    click(page.get_by_role("button", name="Evidence", exact=True))
    group = page.locator("#detail details").filter(has_text="Proof of address")
    click(group.locator("summary"))
    expect(group.locator("mark").first).to_be_visible()
    note(
        page, "REVIEW", "Two possible address documents. Inspect the sources before deciding.", 2600
    )
    click(group.get_by_text("Bank statement June 2024", exact=True))
    expect(page.locator("#detail .content mark")).to_have_text("bank statement")
    expect(page.locator("#detail .content")).to_contain_text("Calle Mayor")
    note(page, "ORIGINAL", "Check the statement address in the source document.", 2500)
    note(page, "COMPARE", "Can a search for employee shares find a grant letter?", 1700)
    search(page, "employee shares vesting")
    expect(page.locator("#results")).to_contain_text("RSU grant letter")
    click(page.get_by_role("button", name="Compare documents"))
    expect(page.locator("#comparison .hybrid")).to_contain_text("RSU grant letter")
    expect(page.locator("#comparison .keyword")).not_to_contain_text("RSU grant letter")
    note(page, "SEMANTIC SEARCH", "Only hybrid search finds the restricted stock unit grant.", 3300)


def boundaries(page: Page) -> None:
    login(page)
    page.locator("#type").select_option("client")
    search(page, "Maria Garsia")
    expect(page.locator("#results")).to_contain_text("María García")
    note(page, "CLIENT FILTER", "A misspelled surname still finds María García.", 2000)
    search(page, "bakery owner")
    expect(page.locator("#results")).to_contain_text("maria.garcia@")
    click(page.locator("#results summary").first)
    expect(page.locator("#results .passage").first).to_contain_text("Owns a chain of bakeries")
    note(page, "DESCRIPTION", "Bakery owner matches the description of María's business.", 2300)
    page.locator("#type").select_option("")
    search(page, "income")
    next_page = page.get_by_text("Next", exact=True)
    expect(next_page).to_be_visible()
    note(page, "PAGINATION", "Follow the next cursor to see the sixth result.", 2000)
    click(next_page)
    expect(page.locator("#results")).to_contain_text("Page 2")
    note(page, "GET /search", "The next page continues the ranked list.", 1700)
    click(page.get_by_text("Previous", exact=True))
    expect(page.locator("#results")).to_contain_text("Page 1")
    search(page, "quantum chromodynamics")
    expect(page.locator("#results")).to_contain_text("No matches")
    note(page, "200 · NO MATCHES", "An unrelated query returns an empty list.", 2000)


def recovery(page: Page) -> None:
    login(page, invalid=True)
    search(page, "   ")
    expect(page.locator("#notice")).to_contain_text("422")
    note(
        page,
        "422 · INVALID QUERY",
        "Whitespace alone is rejected. The API remains available.",
        2200,
    )
    click(page.locator("#new"))
    note(page, "POST /clients", "Try creating a client with an existing email address.")
    enter(page, "First name", "Nora")
    enter(page, "Last name", "Reed")
    enter(page, "Email", "john.doe@neviswealth.com")
    click(page.locator("#save"))
    expect(page.get_by_role("alert")).to_contain_text("409")
    note(page, "409 · DUPLICATE", "The email is already in use. Correct the field and retry.", 2400)
    enter(page, "Email", "nora.reed@example.org")
    click(page.locator("#save"))
    add = page.get_by_text("Add document", exact=True)
    expect(add).to_be_visible()
    note(page, "201 · CREATED", "Nora's new client record is ready for a document.", 1700)
    click(add)
    enter(page, "Title", "Annual fee receipt")
    enter(page, "Content", "Nora Reed paid EUR 90 on 4 May 2026.")
    note(page, "POST /clients/{id}/documents", "Attach a receipt to this client.")
    click(page.locator("#save"))
    expect(page.locator(".content")).to_contain_text("EUR 90")
    note(page, "201 · CREATED", "The receipt is stored and searchable.", 1800)
    click(page.locator("#detail .remove"))
    note(page, "DELETE /documents/{id}", "Delete the receipt without deleting its owner.", 1500)
    click(page.locator("#save"))
    expect(page.locator("#detail")).to_contain_text("No documents yet")
    note(page, "204 · DELETED", "The client remains, with an empty inventory.", 2000)
    click(page.locator("#detail .remove"))
    click(page.locator("#save"))
    expect(page.locator("#activity")).to_contain_text("204")
    note(page, "CLEANUP", "The temporary client is removed too.", 1400)


def local_start(page: Page) -> None:
    expect(page.locator("#access")).to_be_hidden()
    note(page, "LOCAL · MAKE SEED", "Open localhost:8000. The local API needs no key.", 2100)
    click(page.locator("#new"))
    note(page, "NEW CLIENT", "Only the name and email are required.")
    enter(page, "First name", "Mina")
    enter(page, "Last name", "Holt")
    enter(page, "Email", "mina.holt@example.org")
    click(page.locator("#save"))
    expect(page.locator("#detail")).to_contain_text("No documents yet")
    note(page, "201 · CLIENT", "Mina has an empty document list. Add her first record.", 2100)
    click(page.get_by_text("Add document", exact=True))
    enter(page, "Title", "March account notice")
    enter(page, "Content", "Utility bill for 12 Cedar Way. Balance due EUR 48 on 6 April 2026.")
    note(page, "DOCUMENT", "Only the body says “utility bill”. The title gives no clue.", 2200)
    click(page.locator("#save"))
    expect(page.locator("#detail .content")).to_contain_text("EUR 48")
    note(page, "201 · INDEXED", "The saved document already has a summary.", 1800)
    page.locator("#type").select_option("document")
    search(page, "Mina Holt address proof")
    hit = page.locator("#results article")
    expect(hit).to_have_count(1)
    expect(hit).to_contain_text("March account notice")
    click(hit.locator("summary"))
    expect(hit.locator(".basis")).to_contain_text("utility bill")
    expect(hit.locator("mark").first).to_be_visible()
    note(page, "200 · MATCH", "The owner and purpose lead back to Mina's bill.", 2700)
    click(page.get_by_text("View client", exact=True))
    click(page.locator("#detail .remove"))
    note(page, "CLEANUP", "Remove this fictional client and her document together.", 1800)
    click(page.locator("#save"))
    expect(page.locator("#notice")).to_contain_text("Deleted")
    page.locator("#type").select_option("client")
    search(page, "mina.holt@example.org")
    expect(page.locator("#results")).to_contain_text("No matches")
    note(page, "204 · DELETED", "A fresh search confirms the client is gone.", 1900)


def pdf_samples(page: Page) -> None:
    note(
        page,
        "SAMPLE GENERATOR",
        "Choose PDF samples to try three fictional financial records.",
        2000,
    )
    click(page.get_by_role("button", name="PDF samples", exact=True))
    expect(page.locator(".identity")).to_contain_text("Nora Reed")
    note(page, "DOWNLOAD", "Open a title to preview it, or use the arrow to download a copy.", 2000)
    with page.expect_download() as downloaded:
        click(page.get_by_role("link", name="Download Payslip"))
    assert downloaded.value.suggested_filename == "payslip.pdf"
    note(page, "CREATE SAMPLE", "Save Nora Reed and upload all three PDFs in one click.", 1600)
    click(page.get_by_role("button", name="Create PDF sample"))
    expect(page.locator(".import-status")).to_contain_text("Electricity bills", timeout=20000)
    note(
        page,
        "INDEXING",
        "Two files are ready. The 21-page statement continues in the background.",
        1700,
    )
    expect(page.locator(".content")).to_contain_text("HARBOUR2021", timeout=40000)
    note(page, "READY", "The statement opens automatically. Try its final reference.", 1800)
    click(page.locator("#results .row").filter(has_text="HARBOUR2021"))
    hit = page.locator("#results article").first
    expect(hit).to_contain_text("Nora Reed")
    click(hit.locator("summary"))
    expect(hit.locator("mark").first).to_have_text("HARBOUR2021")
    note(page, "SEARCH", "The highlighted reference comes from the last bill.", 2400)
    click(page.get_by_text("View client", exact=True))
    expect(page.locator("#detail .row")).to_have_count(3)
    note(
        page,
        "CLIENT RECORD",
        "All three files are searchable. Remove the sample when finished.",
        2100,
    )
    click(page.locator("#detail .remove"))
    click(page.locator("#save"))
    expect(page.locator("#notice")).to_contain_text("Deleted")
    note(page, "CLEANUP", "The client and all three records have been deleted.", 1600)


def file_upload(page: Page) -> None:
    note(page, "PDF IMPORT", "Create a fictional client for the 21-page sample statement.", 1800)
    click(page.locator("#new"))
    enter(page, "First name", "Nora")
    enter(page, "Last name", "Reed")
    enter(page, "Email", "nora.reed@example.org")
    click(page.locator("#save"))
    expect(page.locator("#detail")).to_contain_text("No documents yet")
    click(page.get_by_text("Add document", exact=True))
    zone = page.locator("dialog .drop")
    zone.hover()
    note(
        page, "DRAG AND DROP", "Drop harbour-statements.pdf from docs/samples into the form.", 1900
    )
    zone.drop({"files": Path("docs/samples/harbour-statements.pdf")})
    expect(page.get_by_label("Title", exact=True)).to_have_value("harbour-statements")
    note(
        page,
        "FILE SELECTED",
        "The filename supplies the title. Save to extract and index the text.",
        2100,
    )
    with page.expect_response(lambda r: r.url.endswith("/documents/upload")) as upload:
        click(page.locator("#save"))
    assert upload.value.status == 202
    job = upload.value.json()
    assert job["status"] == "pending" and job["total"] > 1
    expect(page.locator(".import-status")).to_contain_text("harbour-statements")
    note(
        page,
        "202 · ACCEPTED",
        "Over 20 pages. The API queues indexing and the playground checks progress.",
        1650,
    )
    content = page.locator("#detail .content")
    expect(content).to_contain_text("HARBOUR2021", timeout=40000)
    note(page, "READY", "The document opens with a summary and the extracted text.", 2000)
    page.locator("#type").select_option("document")
    note(page, "LAST PAGE", "Search for a reference that appears only on page 21.", 1600)
    search(page, "HARBOUR2021")
    hit = page.locator("#results article").filter(has_text="harbour-statements")
    expect(hit.locator(".row")).to_contain_text("Nora Reed")
    click(hit.locator("summary"))
    expect(hit.locator("mark").first).to_have_text("HARBOUR2021")
    note(
        page,
        "WHY THIS MATCHED",
        "The highlighted reference comes from the final electricity bill.",
        2700,
    )
    click(page.get_by_text("View client", exact=True))
    click(page.locator("#detail .remove"))
    note(page, "CLEANUP", "Remove Nora and her sample statement from this local workspace.", 1700)
    click(page.locator("#save"))
    expect(page.locator("#notice")).to_contain_text("Deleted")
    search(page, "HARBOUR2021")
    expect(page.locator("#results")).to_contain_text("No matches")
    note(page, "204 · DELETED", "The same reference now returns no matches.", 2000)


def precise_search(page: Page) -> None:
    note(page, "CLIENTS", "Two clients share a surname. Start with both.")
    page.locator("#type").select_option("client")
    search(page, "Doe")
    rows = page.locator("#results .row")
    expect(rows).to_have_count(2)
    for name in ("John Doe", "Jane Doe"):
        expect(page.locator("#results")).to_contain_text(name)
    note(page, "SHARED SURNAME", "Doe finds Jane and John. Now enter the full name.", 2200)
    search(page, "John Doe")
    expect(rows).to_have_count(1)
    expect(rows).to_contain_text("John Doe")
    note(page, "EXACT NAME", "Only John remains. A shared surname alone is no longer enough.", 2300)
    page.locator("#type").select_option("document")
    note(page, "DOCUMENTS", "Look for María García's tax filing for a particular year.", 1800)
    search(page, "Maria Garcia 2024 tax filing")
    expect(page.locator("#results")).to_contain_text("No matches")
    note(page, "200 · EMPTY", "No 2024 filing is on record. Try the previous year.", 2300)
    search(page, "Maria Garcia 2023 tax filing")
    expect(rows).to_have_count(1)
    expect(rows).to_contain_text("María García")
    click(rows.get_by_text("2023 tax return", exact=True))
    expect(page.locator("#detail .content")).to_contain_text("tax return for 2023")
    note(
        page,
        "CHECK THE SOURCE",
        "The original confirms the tax year, even without accents in the query.",
        2800,
    )


def swagger(page: Page) -> None:
    note(page, "LOCAL · /docs", "Run a search directly in Swagger. No key is required.", 2100)
    click(page.locator(".opblock-summary").filter(has_text="/search"))
    click(page.get_by_role("button", name="Try it out"))
    query = page.locator('tr[data-param-name="q"]')
    query.evaluate("row => row.scrollIntoView({block:'center'})")
    expect(query.locator("input")).to_have_value("NevisWealth")
    note(page, "GET /search", "Use the email domain example. Only q is required.", 2200)
    cursor = page.locator('tr[data-param-name="cursor"] input')
    cursor.evaluate("input => input.scrollIntoView({block:'center'})")
    cursor.press_sequentially("old-page", delay=100)
    note(page, "INVALID CURSOR", "What happens if we supply a bad page token?", 1800)
    execute = page.get_by_role("button", name="Execute", exact=True)
    response = page.locator(".live-responses-table")
    click(execute)
    expect(response).to_contain_text("Invalid or stale cursor")
    response.evaluate("table => table.scrollIntoView({block:'center'})")
    note(
        page,
        "422 · INVALID REQUEST",
        "The error names the field and explains how to recover.",
        3000,
    )
    cursor.evaluate("input => input.scrollIntoView({block:'center'})")
    cursor.fill("")
    note(page, "RETRY", "Clear the cursor to start at the first page.", 1800)
    click(execute)
    expect(response).to_contain_text("john.doe@neviswealth.com")
    response.evaluate("table => table.scrollIntoView({block:'center'})")
    note(page, "200 · SUCCESS", "John Doe is first. The matched field is email.", 3000)


LOCAL_SCENES = {
    "local-start": local_start,
    "namesake-search": namesake_search,
    "evidence-update": evidence_update,
    "scoped-pdf": scoped_pdf,
    "client-search": client_search,
    "pdf-citations": pdf_citations,
    "meeting-prep": meeting_prep,
    "file-upload": file_upload,
    "pdf-samples": pdf_samples,
    "precise-search": precise_search,
    "swagger": swagger,
}

KEYED_SCENES = {
    "advisor-review": advisor_review,
    "search": find_evidence,
    "sample-data": generate,
    "edge-cases": boundaries,
    "error-recovery": recovery,
}


def record(browser: Browser, name: str, journey: Callable[[Page], None], folder: Path) -> None:
    context = browser.new_context(viewport=SIZE, record_video_dir=folder, record_video_size=SIZE)
    page = context.new_page()
    errors = []
    responses = []
    page.on("pageerror", lambda e: errors.append(e.name))
    page.on(
        "response", lambda r: responses.append((r.request.method, urlsplit(r.url).path, r.status))
    )
    try:
        page.goto(
            f"http://127.0.0.1:{int(os.environ['DEMO_LOCAL_PORT'])}/"
            + ("docs" if name == "swagger" else ""),
            wait_until="networkidle",
        )
        if name != "swagger":
            expect(page.locator("#health")).to_have_text("API online")
        page.evaluate(OVERLAY)
        journey(page)
        assert not errors and all(code < 500 for _, _, code in responses), errors
        if key := os.environ["DEMO_LOCAL_KEY"]:
            assert key not in page.content()
        assert ("GET", "/search", 200) in responses
        if name in {
            "precise-search",
            "swagger",
            "search",
            "advisor-review",
            "edge-cases",
            "client-search",
            "meeting-prep",
        }:
            assert all(method == "GET" for method, _, _ in responses)
        if name == "swagger":
            assert [s for _, p, s in responses if p == "/search"] == [422, 200]
        if name in {"search", "advisor-review", "meeting-prep"}:
            assert any(
                m == "GET" and p.endswith("/documents") and s == 200 for m, p, s in responses
            )
            assert any(
                m == "GET" and p.startswith("/documents/") and s == 200 for m, p, s in responses
            )
        if name in {"sample-data", "error-recovery", "local-start", "evidence-update"}:
            assert ("POST", "/clients", 201) in responses
            uploads = [
                p for m, p, s in responses if m == "POST" and p.endswith("/documents") and s == 201
            ]
            assert len(uploads) == (3 if name == "sample-data" else 1)
            assert ("DELETE", uploads[0].removesuffix("/documents"), 204) in responses
        if name in {"pdf-samples", "pdf-citations", "scoped-pdf"}:
            assert [s for m, p, s in responses if m == "POST" and p.endswith("/upload")] == [
                201,
                201,
                202,
            ]
        if name in {"file-upload", "pdf-samples", "pdf-citations", "scoped-pdf"}:
            assert any(m == "GET" and p.endswith("/status") and s == 200 for m, p, s in responses)
            assert any(
                m == "DELETE" and p.startswith("/clients/") and s == 204 for m, p, s in responses
            )
        if name == "error-recovery":
            assert ("GET", "/search", 401) in responses
            assert ("GET", "/search", 422) in responses
            assert ("POST", "/clients", 409) in responses
            assert any(
                m == "DELETE" and p.startswith("/documents/") and s == 204 for m, p, s in responses
            )
    finally:
        context.close()
    video = page.video
    assert video is not None
    out = folder / f"{name}.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(video.path()),
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "17",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-map_metadata",
            "-1",
            str(out),
        ],
        check=True,
    )
    print(
        f"{name} passed. {len(responses)} responses, {out.stat().st_size // 1024} KiB.", flush=True
    )


if __name__ == "__main__":
    OUTPUT.mkdir(exist_ok=True, parents=True)
    scenes = KEYED_SCENES if os.environ["DEMO_LOCAL_KEY"] else LOCAL_SCENES
    if len(sys.argv) > 1:
        scenes = {name: scenes[name] for name in sys.argv[1:]}
    with TemporaryDirectory(dir=OUTPUT) as temp, sync_playwright() as pw:
        browser = pw.chromium.launch()
        for name, journey in scenes.items():
            record(browser, name, journey, Path(temp))
        browser.close()
        for name in scenes:
            (Path(temp) / f"{name}.mp4").replace(OUTPUT / f"{name}.mp4")
