import re
import pypdf

reader = pypdf.PdfReader("docs/thesis/thesis.pdf")
print("Num pages:", len(reader.pages))
full_text = ""
for i, page in enumerate(reader.pages):
    t = page.extract_text() or ""
    full_text += f"\n--- Page {i+1} ---\n" + t

# Filter out known string literal in Lang-17 JUnit trace
text_for_cites = full_text.replace("expected:<A?[?]>", "")
q_cites = re.findall(r"\[\?\]", text_for_cites)
q_refs = re.findall(r"\?\?", full_text)
print("Undefined citations [?]:", len(q_cites))
print("Undefined references ??:", len(q_refs))

# Verify essential 75-bug Fix2 sections/terms, pilot comparison terms, and absence of stale bugs
required_terms = [
    "75",
    "gpt-5.2",
    "50.7%",
    "45.3%",
    "65.3%",
    "54.7%",
    "+13.3%",
    "0.5162",
    "0.5159",
    "0.2559",
    "0.2335",
    "Strict Assertion",
    "Lang-10",
    "Math-63",
    "Math-8",
    "Math-45",
    "65",
    "32.3%",
    "18.5%",
    "pilot",
    "HyRep-BRT",
    "Multi-SWE-bench",
    "Table 1",
]
missing_terms = []
for term in required_terms:
    found = term in full_text
    print(f'Found "{term}":', found)
    if not found:
        missing_terms.append(term)

tost_absent = "TOST" not in full_text
double_minus_absent = "--21.7%" not in full_text and "--29.6%" not in full_text and "--13.3%" not in full_text
false_an_yoo_claim_absent = "realistic SBFL baseline spectra must incorporate" not in full_text
print('Deprecated "TOST" absent:', tost_absent)
print('Double-minus "--21.7%/--29.6%" absent:', double_minus_absent)
print('False An & Yoo baseline claim absent:', false_an_yoo_claim_absent)

if q_cites or q_refs or missing_terms or not tost_absent or not double_minus_absent or not false_an_yoo_claim_absent:
    raise SystemExit(
        f"PDF verification failed: q_cites={len(q_cites)}, q_refs={len(q_refs)}, "
        f"missing_terms={missing_terms}, tost_absent={tost_absent}, "
        f"double_minus_absent={double_minus_absent}, false_an_yoo_claim_absent={false_an_yoo_claim_absent}"
    )
