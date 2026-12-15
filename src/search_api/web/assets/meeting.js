// Keep the original wording and location. A reference number alone is neither a date nor money.
const month = "Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?";
const year = "(?:19|20)\\d{2}", day = "(?:0?[1-9]|[12]\\d|3[01])";
const dates = new RegExp(
  `\\b(?:${year}-(?:0[1-9]|1[0-2])-${day}|(?:${day} )?(?:${month}) (?:${day},? )?${year}|` +
  `(?:expires|expiry date|valid until|tax year) ${year}|${year}(?= tax return))\\b`, "gi");
const amounts = /(?<![\p{L}\p{N}])[+\-−]?(?:USD|EUR|GBP|CHF|CAD|AUD|DKK|SEK|JPY|[$€£¥])\s{0,3}[+\-−]?\d{1,15}(?:[., \u00a0]\d{3}){0,5}(?:[.,]\d{1,2})?(?: (?:million|billion|thousand))?(?![\p{L}\p{N}]|[.,]\d)/giu;

// A compact preview per document, even for long statements. Indices stay in JS string units.
export function meetingFacts(doc) {
  const facts = [];
  for (const [kind, pattern] of [["Date",dates],["Amount",amounts]]) {
    const seen = new Set();
    for (const field of ["content","title"]) {
      for (const match of doc[field].matchAll(pattern)) {
        const value = match[0];
        if (seen.has(value)) continue;
        seen.add(value);
        facts.push({kind,field,index:match.index,value});
        if (seen.size === 3) break;
      }
      if (seen.size === 3) break;
    }
  }
  return facts;
}
