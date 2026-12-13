// Fictional sample clients and KYC documents for the playground (TASK-051, D-081).
// Pure: every choice comes from the `random` function passed in, so a fixed seed always gives the
// same sample. No DOM, network, clock or crypto here; app.js supplies the seed and the tag.

export const MAX_DOCUMENTS = 5;

// Compound firm names chosen to be unlikely to exist. No email is ever sent (D-081).
export const FIRMS = [
  ["harbourlight-capital.com", "Harbourlight Capital"],
  ["brackenfold-wealth.com", "Brackenfold Wealth"],
  ["cobaltreed-ventures.com", "Cobaltreed Ventures"],
  ["marrowgate-consulting.com", "Marrowgate Consulting"],
  ["alder-and-finch.co.uk", "Alder & Finch"],
  ["quillmere-partners.co.uk", "Quillmere Partners"],
  ["fernhollow-architects.co.uk", "Fernhollow Architects"],
  ["kranichsee-vermoegen.de", "Kranichsee Vermögen"],
  ["lindwurm-maschinenbau.de", "Lindwurm Maschinenbau"],
  ["orvella-asesores.es", "Orvella Asesores"],
  ["montclaro-patrimonio.es", "Montclaro Patrimonio"],
  ["valdorne-family-office.ch", "Valdorne Family Office"],
  ["aarbrunn-treuhand.ch", "Aarbrunn Treuhand"],
  ["tidewell-labs.io", "Tidewell Labs"],
  ["plinthwave.io", "Plinthwave"],
  ["velmora-studio.io", "Velmora Studio"],
].map(([domain, name]) => ({domain, name}));
export const PERSONAL_DOMAINS = ["gmail.com", "outlook.com", "proton.me"];
const PERSONAL_SHARE = 0.25;

const FIRST_NAMES = ["Lena", "Nico", "Maya", "Oliver", "Amara", "Tomás", "Ingrid", "Kenji",
  "Priya", "Mateo", "Zoë", "Felix", "Hana", "Rafael", "Saoirse", "Elias", "Noor", "Lucía", "Arjun",
  "Freya", "Dario", "Yara", "Hugo", "Inès", "Malik", "Clara", "Søren", "Aiko", "Jonas", "Leila",
  "Emeka", "Astrid", "Marco", "Chloé", "Teodor", "Nadia", "Callum", "Imani", "Pablo", "Signe"];
const LAST_NAMES = ["Bennett", "Santos", "Chen", "Brooks", "Okafor", "Lindqvist", "Moreau",
  "Tanaka", "Raman", "Novak", "Fischer", "Haddad", "Kowalski", "Delgado", "O'Brien", "Byrne",
  "Achterberg", "Rinaldi", "Nakamura", "Mensah", "Petrov", "Castellanos", "Whitfield", "Varga",
  "Sørensen", "Abara", "Iqbal", "Hargreaves", "Laurent", "Ferreira", "Kaur", "Holm", "Duarte",
  "Okonkwo", "Weiss", "Marchetti", "Quinn", "Aydın", "Brandt", "Navarro"];
const OCCUPATIONS = ["Software engineer", "Paediatric nurse", "Restaurant owner",
  "Marine biologist", "Airline pilot", "Architect", "Illustrator", "Wine importer", "Orthodontist",
  "Data scientist", "Secondary school teacher", "Film producer", "Civil engineer",
  "Startup founder", "Veterinary surgeon", "Physiotherapist", "Management consultant",
  "Product designer", "Commercial lawyer", "Pharmacist", "Translator", "Sound engineer"];
const CITIES = [["London", "GBP", "the United Kingdom"], ["Manchester", "GBP", "the United Kingdom"],
  ["Edinburgh", "GBP", "the United Kingdom"], ["Bristol", "GBP", "the United Kingdom"],
  ["Dublin", "EUR", "Ireland"], ["Lisbon", "EUR", "Portugal"], ["Porto", "EUR", "Portugal"],
  ["Madrid", "EUR", "Spain"], ["Valencia", "EUR", "Spain"], ["Barcelona", "EUR", "Spain"],
  ["Zurich", "CHF", "Switzerland"], ["Geneva", "CHF", "Switzerland"], ["Basel", "CHF", "Switzerland"],
  ["Munich", "EUR", "Germany"], ["Berlin", "EUR", "Germany"], ["Hamburg", "EUR", "Germany"],
  ["Amsterdam", "EUR", "the Netherlands"], ["Milan", "EUR", "Italy"], ["Lyon", "EUR", "France"],
  ["Vienna", "EUR", "Austria"], ["Copenhagen", "DKK", "Denmark"], ["Stockholm", "SEK", "Sweden"]];
const STREETS = ["Cedar Road", "Harbour Street", "Linden Avenue", "Mill Lane", "Orchard Close",
  "Station Road", "Willow Crescent", "Market Square", "Riverside Walk", "Chestnut Grove",
  "Quay Street", "Hillview Terrace"];
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
  "September", "October", "November", "December"];
const RISK_LEVELS = ["cautious", "balanced", "growth", "adventurous"];
const RELATIVES = ["grandmother", "grandfather", "aunt", "uncle", "godmother"];

// Goals combine with an occupation into a client description.
const GOALS = [
  p => "saving for a first home in " + p.city,
  (p, r) => "planning to retire to " + other(r, p) + " in " + between(r, 3, 12) + " years",
  (p, r) => "relocating from " + p.city + " to " + other(r, p) + " for a new role",
  (p, r) => "selling an inherited flat in " + other(r, p),
  () => "reviewing a portfolio inherited from a grandparent",
  p => "vesting shares after " + p.employer + " was acquired",
  (p, r) => "opening education savings for " + pick(r, ["one child", "two children", "three children"]),
  (p, r) => "consolidating " + pick(r, ["two", "three", "four"]) + " old pension pots",
  (p, r) => "buying a holiday flat near " + other(r, p),
  (p, r) => "investing a " + money(r, p, 8000, 60000) + " bonus",
  () => "setting up a family trust",
  () => "paying down a mortgage early",
  () => "diversifying out of a single technology stock",
  () => "planning a career break to study",
  p => "starting a business in " + p.city,
  () => "funding a parent's care home",
];

// What the concept map understands (search/concept_map.py): each body names the document (the
// evidence phrase) and what it is for (the purpose), so both kinds of query find it.
const QUERIES = {"proof of address": "address proof", "proof of identity": "proof of identity",
  "proof of income": "proof of income", "source of wealth": "source of wealth",
  "risk profile": "risk profile"};
const ADDRESS = "proof of address", IDENTITY = "proof of identity", INCOME = "proof of income",
  WEALTH = "source of wealth", RISK = "risk profile";
export const DOCUMENT_TYPES = [
  [ADDRESS, "Utility bill", true, (p, r, m) => `Utility bill for ${p.name}, ${p.address}. ` +
    `Combined electricity and water charges for ${m} 2026: ${money(r, p, 60, 420)}. ` +
    "Accepted as proof of address."],
  [ADDRESS, "Electricity bill", true, (p, r, m) => `Electricity bill for ${p.name} at ` +
    `${p.address}. ${between(r, 120, 900)} kWh used in ${m} 2026, amount due ` +
    `${money(r, p, 40, 300)}. Kept on file as proof of address.`],
  [ADDRESS, "Gas bill", true, (p, r, m) => `Gas bill addressed to ${p.name}, ${p.address}. ` +
    `Meter reading ${between(r, 10000, 99999)} on ${between(r, 1, 28)} ${m} 2026; ` +
    `${money(r, p, 30, 260)} payable by direct debit. Proof of address for the KYC file.`],
  [ADDRESS, "Water bill", true, (p, r, m) => `Water bill for ${p.address}, account holder ` +
    `${p.name}. Charges for ${m} 2026: ${money(r, p, 25, 140)}. Supplied as proof of address.`],
  [ADDRESS, "Bank statement", true, (p, r, m) => `Bank statement for ${p.name}, ${p.address}. ` +
    `Closing balance ${money(r, p, 2000, 90000)} on ${between(r, 1, 28)} ${m} 2026, with ` +
    `salary credits from ${p.employer}. Used as proof of address.`],
  [ADDRESS, "Council tax bill", false, (p, r) => `Council tax bill 2026/27 for ${p.address}, ` +
    `band ${pick(r, ["B", "C", "D", "E", "F"])}, ${money(r, p, 1100, 3400)} a year, payer ` +
    `${p.name}. Proof of address.`],
  [ADDRESS, "Tenancy agreement", false, (p, r, m) => `Tenancy agreement between ${p.name} and ` +
    `landlord ${pick(r, FIRST_NAMES)} ${pick(r, LAST_NAMES)} for ${p.address}: twelve months ` +
    `from ${m} 2026 at ${money(r, p, 900, 4200)} a month. Provided as proof of address.`],
  [IDENTITY, "Passport", false, (p, r) => `Passport copy for ${p.name}, issued by ` +
    `${p.country}, number ${code(r, 9)}, valid until ${between(r, 2027, 2036)}. Certified as ` +
    "proof of identity."],
  [IDENTITY, "Driving licence", false, (p, r) => `Driving licence for ${p.name}, licence ` +
    `number ${code(r, 12)}, categories B and A2, address ${p.address}. Copy kept as proof of ` +
    "identity."],
  [IDENTITY, "National ID card", false, (p, r) => `National ID card for ${p.name}, document ` +
    `number ${code(r, 9)}, issued in ${p.city}, expires ${between(r, 2027, 2036)}. Front and ` +
    "back scanned as proof of identity."],
  [INCOME, "Payslip", true, (p, r, m) => `Payslip from ${p.employer} for ${p.name}, ${m} 2026. ` +
    `Gross pay ${money(r, p, 3200, 14000)}, net pay ${money(r, p, 2100, 9000)}, employee ` +
    `number ${between(r, 1000, 99999)}. Proof of income.`],
  [INCOME, "Salary slip", true, (p, r, m) => `Salary slip for ${p.name}, ` +
    `${p.occupation.toLowerCase()} at ${p.employer}. ${m} 2026 base salary ` +
    `${money(r, p, 3000, 12000)} plus bonus ${money(r, p, 0, 4000)}. Submitted as proof of income.`],
  [INCOME, "Employment contract", false, (p, r, m) => `Employment contract between ` +
    `${p.employer} and ${p.name} as ${p.occupation.toLowerCase()}, starting ` +
    `${between(r, 1, 28)} ${m} 2026, annual salary ${money(r, p, 38000, 180000)}. Proof of ` +
    "income for onboarding."],
  [INCOME, "Tax return 2025", false, (p, r) => `Tax return 2025 for ${p.name}, tax resident in ` +
    `${p.country}. Employment income ${money(r, p, 38000, 220000)}, rental income ` +
    `${money(r, p, 0, 30000)}, tax paid ${money(r, p, 9000, 70000)}. Filed as proof of income.`],
  [WEALTH, "Inheritance certificate", false, (p, r) => `Inheritance certificate naming ` +
    `${p.name} as heir to the estate of their late ${pick(r, RELATIVES)}, ` +
    `${pick(r, FIRST_NAMES)} ${p.last}, valued at ${money(r, p, 60000, 1800000)}. Supports the ` +
    "source of wealth."],
  [WEALTH, "Property sale agreement", false, (p, r, m) => `Property sale agreement: ${p.name} ` +
    `sold a flat at ${between(r, 1, 180)} ${pick(r, STREETS)}, ${other(r, p)} for ` +
    `${money(r, p, 180000, 2400000)} on ${between(r, 1, 28)} ${m} 2026. Evidence for the ` +
    "source of wealth."],
  [WEALTH, "RSU grant letter", false, (p, r) => `RSU grant letter from ${p.employer}: ` +
    `${between(r, 200, 8000)} restricted stock units granted to ${p.name}, vesting over four ` +
    "years. Part of the source of wealth review."],
  [WEALTH, "Share sale confirmation", false, (p, r) => `Share sale confirmation for ${p.name}: ` +
    `${between(r, 500, 40000)} shares sold through ${pick(r, FIRMS).name} for ` +
    `${money(r, p, 40000, 1500000)}. The proceeds explain the source of wealth.`],
  [WEALTH, "Pension statement", true, (p, r) => `Pension statement for ${p.name}: fund value ` +
    `${money(r, p, 80000, 900000)}, projected income ${money(r, p, 9000, 60000)} a year from ` +
    `age ${between(r, 60, 67)}. Supports the source of wealth and proof of income.`],
  [RISK, "Investment questionnaire", false, (p, r, m) => `Investment questionnaire completed ` +
    `by ${p.name} on ${between(r, 1, 28)} ${m} 2026. Risk profile: ${pick(r, RISK_LEVELS)}; ` +
    `horizon ${between(r, 3, 25)} years; suitability assessment signed by the advisor.`],
  [RISK, "KYC questionnaire", false, (p, r) => `KYC questionnaire for ${p.name}: tax resident ` +
    `in ${p.country}, not a politically exposed person, funds from employment at ` +
    `${p.employer}. Risk profile: ${pick(r, RISK_LEVELS)}.`],
].map(([purpose, title, dated, body]) => ({purpose, title, dated, body}));

/** A seeded source of numbers in [0, 1) (mulberry32): the same seed, the same sequence. */
export function seeded(seed) {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(state ^ (state >>> 15), state | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * A fictional client and 1–5 documents. `documents` fixes the count (clamped to 1–5; random when
 * omitted), `firm` reuses a company domain, `tag` makes the email unique (random when omitted).
 */
export function createSample(random, {documents, firm, tag} = {}) {
  const first = pick(random, FIRST_NAMES), last = pick(random, LAST_NAMES);
  const [city, currency, country] = pick(random, CITIES);
  const company = firm ?? (random() < PERSONAL_SHARE ? null : pick(random, FIRMS));
  const domain = company ? company.domain : pick(random, PERSONAL_DOMAINS);
  const unique = tag ?? code(random, 6).toLowerCase();
  const person = {first, last, name: first + " " + last, city, currency, country,
    employer: (company ?? pick(random, FIRMS)).name, occupation: pick(random, OCCUPATIONS),
    address: between(random, 1, 180) + " " + pick(random, STREETS) + ", " + city};
  const local = random() < 0.7 ? plain(first) + "." + plain(last) : plain(first)[0] + plain(last);
  const client = {first_name: first, last_name: last, email: local + "." + unique + "@" + domain,
    description: person.occupation + " " + pick(random, GOALS)(person, random) + ".",
    social_links: links(random, person, unique)};
  const sample = {client, person, firm: company, domain, tag: unique, documents: []};
  return resizeDocuments(random, sample, documents);
}

/** The same client with `count` documents: keeps the first ones and adds new kinds as needed. */
export function resizeDocuments(random, sample, count) {
  const target = documentCount(random, count);
  const documents = sample.documents.slice(0, target);
  while (documents.length < target) documents.push(newDocument(random, sample.person, documents));
  return {...sample, documents};
}

/** The same client with `count` freshly drawn documents. */
export function rerollDocuments(random, sample, count) {
  return resizeDocuments(random, {...sample, documents: []}, count);
}

/** API writes the sample costs under the per-key budget (D-069): one client plus each document. */
export const writes = sample => 1 + sample.documents.length;

/** Searches that find this sample: the firm's domain word (D-061), then each document purpose. */
export function searches(sample) {
  const list = sample.firm ? [{q: sample.domain.split(".")[0],
    description: "Clients at " + sample.firm.name}] : [];
  for (const purpose of new Set(sample.documents.map(d => d.purpose))) {
    list.push({q: QUERIES[purpose], description: "This sample's " + purpose, purpose});
  }
  return list;
}

function newDocument(random, person, existing) {
  const used = new Set(existing.map(d => d.kind));
  const type = pick(random, DOCUMENT_TYPES.filter(t => !used.has(t.title)));
  const month = pick(random, MONTHS);
  return {kind: type.title, purpose: type.purpose,
    title: type.dated ? type.title + " " + month + " 2026" : type.title,
    content: type.body(person, random, month) + " Fictional sample data."};
}

function documentCount(random, count) {
  if (count === undefined || count === null) return between(random, 1, MAX_DOCUMENTS);
  return Math.min(MAX_DOCUMENTS, Math.max(1, Math.trunc(count)));
}

function links(random, person, unique) {
  const handle = plain(person.first) + "-" + plain(person.last);
  const roll = random();
  if (roll < 0.5) return [];
  const linkedin = "linkedin.com/in/" + handle + "-" + unique.slice(0, 4);
  return roll < 0.8 ? [linkedin] : [linkedin, "@" + handle.replace("-", "_")];
}

function pick(random, list) {
  return list[Math.floor(random() * list.length)];
}

function between(random, low, high) {
  return low + Math.floor(random() * (high - low + 1));
}

function other(random, person) {
  return pick(random, CITIES.filter(c => c[0] !== person.city))[0];
}

function money(random, person, low, high) {
  const step = high >= 10000 ? 100 : 1;
  const amount = Math.round(between(random, low, high) / step) * step;
  return person.currency + " " + String(amount).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

function code(random, length) {
  const symbols = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  return Array.from({length}, () => pick(random, [...symbols])).join("");
}

// `Søren O'Brien` → `soren`, `obrien`: ASCII letters and digits for the email's local part.
function plain(name) {
  return name.toLowerCase().normalize("NFKD").replace(/[̀-ͯ]/g, "")
    .replace(/ø/g, "o").replace(/ı/g, "i").replace(/[^a-z0-9]/g, "");
}

// The PDFs share one fictional owner. Each creation gets its own client email for cleanup.
export function pdfSample(tag) {
  return {
    client: {first_name: "Nora", last_name: "Reed", email: "nora.reed." + tag + "@larkstudio.example.com",
      description: "Product designer at Lark Studio."},
    documents: [
      {file: "bank-statement.pdf", title: "Bank statement", pages: 1, reference: "CEDAR2841"},
      {file: "payslip.pdf", title: "Payslip", pages: 1, reference: "LARK6732"},
      {file: "harbour-statements.pdf", title: "Electricity bills", pages: 21, reference: "HARBOUR2021"},
    ],
  };
}
