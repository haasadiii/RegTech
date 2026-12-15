"""Re-perform the V3 regulatory reference verification against official texts.

Downloads the Official Journal texts from the EU Publications Office Cellar
(official machine-readable repository behind EUR-Lex), extracts the cited
articles and confirms that each anchored verbatim quote is present.

    python scripts/regulatory_verification_v3.py --fetch   # download (needs network)
    python scripts/regulatory_verification_v3.py           # check cached texts

Output: data/regulatory/verification_v3_checks.yaml (results + SHA-256 of each source).
EUR-Lex HTML pages answer automated clients with an empty HTTP 202 challenge,
so the Cellar content-negotiation endpoint is used instead (same OJ document).
"""

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "var" / "regsources"
OUT = ROOT / "data" / "regulatory" / "verification_v3_checks.yaml"

DOCS = {
    "32022R2554": {
        "short": "DORA",
        "title": "Regulation (EU) 2022/2554 (DORA)",
        "oj": "OJ L 333, 27.12.2022",
        "eli": "https://eur-lex.europa.eu/eli/reg/2022/2554/oj",
    },
    "32016R0679": {
        "short": "GDPR",
        "title": "Regulation (EU) 2016/679 (GDPR)",
        "oj": "OJ L 119, 4.5.2016",
        "eli": "https://eur-lex.europa.eu/eli/reg/2016/679/oj",
    },
    "32024R1689": {
        "short": "AI Act",
        "title": "Regulation (EU) 2024/1689 (Artificial Intelligence Act)",
        "oj": "OJ L, 2024/1689, 12.7.2024",
        "eli": "https://eur-lex.europa.eu/eli/reg/2024/1689/oj",
    },
    "32026R1744": {
        "short": "Digital Omnibus on AI",
        "title": "Regulation (EU) 2026/1744 amending Regulation (EU) 2024/1689 (Digital Omnibus on AI)",
        "oj": "OJ L, 2026/1744, 24.7.2026",
        "eli": "https://eur-lex.europa.eu/eli/reg/2026/1744/oj",
    },
    "32025R0301": {
        "short": "RTS 2025/301",
        "title": "Commission Delegated Regulation (EU) 2025/301 (content and time limits of major ICT incident reports)",
        "oj": "OJ L, 2025/301, 20.2.2025",
        "eli": "https://eur-lex.europa.eu/eli/reg_del/2025/301/oj",
    },
    "32024R1772": {
        "short": "RTS 2024/1772",
        "title": "Commission Delegated Regulation (EU) 2024/1772 (classification of ICT-related incidents, materiality thresholds)",
        "oj": "OJ L, 2024/1772, 25.6.2024",
        "eli": "https://eur-lex.europa.eu/eli/reg_del/2024/1772/oj",
    },
    "32024R2956": {
        "short": "ITS 2024/2956",
        "title": "Commission Implementing Regulation (EU) 2024/2956 (register of information templates)",
        "oj": "OJ L, 2024/2956, 2.12.2024",
        "eli": "https://eur-lex.europa.eu/eli/reg_impl/2024/2956/oj",
    },
    "32025R0302": {
        "short": "ITS 2025/302",
        "title": "Commission Implementing Regulation (EU) 2025/302 (forms and templates for major ICT incident reporting)",
        "oj": "OJ L, 2025/302, 20.2.2025",
        "eli": "https://eur-lex.europa.eu/eli/reg_impl/2025/302/oj",
    },
    "32024R1774": {
        "short": "RTS 2024/1774",
        "title": "Commission Delegated Regulation (EU) 2024/1774 (ICT risk management tools, methods, processes and policies)",
        "oj": "OJ L, 2024/1774, 25.6.2024",
        "eli": "https://eur-lex.europa.eu/eli/reg_del/2024/1774/oj",
    },
}

# id: (celex, provision checked, verbatim anchor that must appear in the official text, note)
CHECKS = {
    # ---- DORA (31 pending + 11 secondary + 6 previously verified via NCA/ESA pages)
    "DORA-05-2": (
        "32022R2554",
        "Art. 5(2)",
        "shall define, approve, oversee and be responsible for the implementation of all arrangements related to the ICT risk management framework",
        "Points (a)-(i) include ultimate responsibility, resilience strategy, BC policy, ICT audit plan, budget and the ICT third-party policy. The text says 'responsible'; the paraphrase says 'accountable'.",
    ),
    "DORA-05-4": (
        "32022R2554",
        "Art. 5(4)",
        "shall actively keep up to date with sufficient knowledge and skills to understand and assess ICT risk",
        "",
    ),
    "DORA-06-1": (
        "32022R2554",
        "Art. 6(1), 6(5)",
        "shall be documented and reviewed at least once a year",
        "Annual review is in Art. 6(5); Art. 6(1) sets the 'sound, comprehensive and well-documented' framework.",
    ),
    "DORA-06-4": (
        "32022R2554",
        "Art. 6(4)",
        "according to the three lines of defence model, or an internal risk management and control model",
        "Applies to entities other than microenterprises.",
    ),
    "DORA-06-6": (
        "32022R2554",
        "Art. 6(6), 6(7)",
        "shall establish a formal follow-up process, including rules for the timely verification and remediation of critical ICT audit findings",
        "",
    ),
    "DORA-06-8": (
        "32022R2554",
        "Art. 6(8)",
        "establishing the risk tolerance level for ICT risk, in accordance with the risk appetite of the financial entity",
        "Points (b)-(e) match the paraphrase.",
    ),
    "DORA-07": (
        "32022R2554",
        "Art. 7",
        "technologically resilient in order to adequately deal with additional information processing needs as required under stressed market conditions",
        "",
    ),
    "DORA-08-1": (
        "32022R2554",
        "Art. 8(1), 8(4), 8(6)",
        "shall review as needed, and at least yearly, the adequacy of this classification",
        "",
    ),
    "DORA-08-2": (
        "32022R2554",
        "Art. 8(2), 8(3)",
        "shall perform a risk assessment upon each major change in the network and information system infrastructure",
        "Art. 8(2) also requires the risk scenarios to be reviewed at least yearly.",
    ),
    "DORA-08-5": (
        "32022R2554",
        "Art. 8(5)",
        "shall identify and document all processes that are dependent on ICT third-party service providers",
        "",
    ),
    "DORA-08-7": (
        "32022R2554",
        "Art. 8(7)",
        "conduct a specific ICT risk assessment on all legacy ICT systems",
        "Previously verified via an EIOPA Q&A; now checked on the OJ text.",
    ),
    "DORA-09-2": ("32022R2554", "Art. 9(2), 9(3)", "whether at rest, in use or in transit", ""),
    "DORA-09-4C": (
        "32022R2554",
        "Art. 9(4)(c)",
        "implement policies that limit the physical or logical access to information assets and ICT assets",
        "Official text reads 'physical or logical'; paraphrase said 'physical and logical' (wording corrected in V3).",
    ),
    "DORA-09-4D": (
        "32022R2554",
        "Art. 9(4)(d)",
        "protection measures of cryptographic keys whereby data is encrypted based on results of approved data classification and ICT risk assessment processes",
        "",
    ),
    "DORA-09-4E": (
        "32022R2554",
        "Art. 9(4)(e)",
        "implement documented policies, procedures and controls for ICT change management",
        "",
    ),
    "DORA-09-4F": (
        "32022R2554",
        "Art. 9(4)(f)",
        "have appropriate and comprehensive documented policies for patches and updates",
        "",
    ),
    "DORA-10": ("32022R2554", "Art. 10(1), 10(3)", "mechanisms to promptly detect anomalous activities", ""),
    "DORA-11-1": (
        "32022R2554",
        "Art. 11(1), 11(2), 11(5)",
        "shall conduct a business impact analysis (BIA) of their exposures to severe business disruptions",
        "",
    ),
    "DORA-11-6": (
        "32022R2554",
        "Art. 11(4), 11(6)",
        "test the ICT business continuity plans and the ICT response and recovery plans in relation to ICT systems supporting all functions at least yearly",
        "Previously verified via an ESMA Q&A; now checked on the OJ text.",
    ),
    "DORA-11-7": ("32022R2554", "Art. 11(7)", "shall have a crisis management function", ""),
    "DORA-12": (
        "32022R2554",
        "Art. 12(1)-(3), 12(6)",
        "In determining the recovery time and recovery point objectives for each function",
        "",
    ),
    "DORA-13-2": (
        "32022R2554",
        "Art. 13(2), 13(3)",
        "shall put in place post ICT-related incident reviews after a major ICT-related incident disrupts their core activities",
        "",
    ),
    "DORA-13-6": (
        "32022R2554",
        "Art. 13(6)",
        "ICT security awareness programmes and digital operational resilience training as compulsory modules in their staff training schemes",
        "",
    ),
    "DORA-14": (
        "32022R2554",
        "Art. 14(1)",
        "crisis communication plans enabling a responsible disclosure of, at least, major ICT-related incidents or vulnerabilities",
        "Cited as 'Art. 14'; the obligation is in paragraph 1.",
    ),
    "DORA-17": (
        "32022R2554",
        "Art. 17(1)-(3)",
        "Financial entities shall record all ICT-related incidents and significant cyber threats",
        "",
    ),
    "DORA-18": (
        "32022R2554",
        "Art. 18(1)",
        "shall classify ICT-related incidents and shall determine their impact based on the following criteria",
        "Criteria (a)-(f) match. Art. 18(1)(c) refers to 'more than two Member States'; the RTS threshold (Art. 9(4) RTS 2024/1772) is 'two or more Member States'.",
    ),
    "DORA-19": (
        "32022R2554",
        "Art. 19(1), 19(4)",
        "shall report major ICT-related incidents to the relevant competent authority",
        "Time limits verified in RTS (EU) 2025/301 Art. 5 (see LEVEL2-301-05).",
    ),
    "DORA-24": (
        "32022R2554",
        "Art. 24(1), 24(6)",
        "at least yearly, that appropriate tests are conducted on all ICT systems and applications supporting critical or important functions",
        "",
    ),
    "DORA-25": (
        "32022R2554",
        "Art. 25(1)",
        "such as vulnerability assessments and scans, open source analyses, network security assessments, gap analyses",
        "",
    ),
    "DORA-26": (
        "32022R2554",
        "Art. 26(1), 26(8)",
        "shall carry out at least every 3 years advanced testing by means of TLPT",
        "Identification by the competent authority is in Art. 26(8), third subparagraph.",
    ),
    "DORA-28-1": (
        "32022R2554",
        "Art. 28(1), 28(2)",
        "remain fully responsible for compliance with, and the discharge of, all obligations under this Regulation",
        "Previously verified via an EBA Q&A; now checked on the OJ text.",
    ),
    "DORA-28-3": (
        "32022R2554",
        "Art. 28(3)",
        "a register of information in relation to all contractual arrangements on the use of ICT services provided by ICT third-party service providers",
        "Templates verified in ITS (EU) 2024/2956 (14 templates B_01.01-B_07.01).",
    ),
    "DORA-28-4": (
        "32022R2554",
        "Art. 28(4), 28(5)",
        "may only enter into contractual arrangements with ICT third-party service providers that comply with appropriate information security standards",
        "",
    ),
    "DORA-28-8": (
        "32022R2554",
        "Art. 28(8)",
        "Exit plans shall be comprehensive, documented and",
        "No exemption for regulated providers found in Art. 28(8) (supports INT-06 position).",
    ),
    "DORA-29": (
        "32022R2554",
        "Art. 29(1)",
        "contracting an ICT third-party service provider that is not easily substitutable",
        "",
    ),
    "DORA-30": (
        "32022R2554",
        "Art. 30(2), 30(3)",
        "unrestricted rights of access, inspection and audit by the financial entity",
        "",
    ),
    # ---- GDPR
    "GDPR-05": (
        "32016R0679",
        "Art. 5(1)(f), 5(2)",
        "against accidental loss, destruction or damage, using appropriate technical or organisational measures",
        "",
    ),
    "GDPR-22": (
        "32016R0679",
        "Art. 22(1)",
        "not to be subject to a decision based solely on automated processing, including profiling",
        "",
    ),
    "GDPR-24": (
        "32016R0679",
        "Art. 24(1), 24(2)",
        "shall include the implementation of appropriate data protection policies by the controller",
        "",
    ),
    "GDPR-25": (
        "32016R0679",
        "Art. 25(1), 25(2)",
        "by default, only personal data which are necessary for each specific purpose of the processing are processed",
        "",
    ),
    "GDPR-28": (
        "32016R0679",
        "Art. 28(1)-(4)",
        "shall not engage another processor without prior specific or general written authorisation of the controller",
        "",
    ),
    "GDPR-30": (
        "32016R0679",
        "Art. 30(1), 30(5)",
        "shall not apply to an enterprise or an organisation employing fewer than 250 persons unless",
        "Exemption lost where processing is likely to result in a risk, is not occasional, or includes Art. 9(1)/Art. 10 data.",
    ),
    "GDPR-32": (
        "32016R0679",
        "Art. 32(1), 32(2)",
        "a process for regularly testing, assessing and evaluating the effectiveness of technical and organisational measures",
        "",
    ),
    "GDPR-33": ("32016R0679", "Art. 33(1), 33(5)", "not later than 72 hours after having become aware of it", ""),
    "GDPR-34": (
        "32016R0679",
        "Art. 34(1)",
        "the controller shall communicate the personal data breach to the data subject without undue delay",
        "",
    ),
    "GDPR-35": (
        "32016R0679",
        "Art. 35(1), 35(7)",
        "an assessment of the necessity and proportionality of the processing operations in relation to the purposes",
        "",
    ),
    "GDPR-44": (
        "32016R0679",
        "Art. 44, 46(1)",
        "on condition that enforceable data subject rights and effective legal remedies for data subjects are available",
        "Original OJ L 119 text checked; later corrigenda were not reviewed.",
    ),
    # ---- AI Act (+ 2026/1744 amendment)
    "AIA-04": (
        "32026R1744",
        "Art. 4 as replaced by Reg. (EU) 2026/1744 Art. 1(5)",
        "shall take measures to support the development of AI literacy of their staff",
        "Replaced text: no obligation to guarantee a specific level of AI literacy.",
    ),
    "AIA-05": (
        "32024R1689",
        "Art. 5(1)",
        "to infer emotions of a natural person in the areas of workplace and education institutions",
        "Emotion recognition is Art. 5(1)(f) and also covers education institutions. Reg. (EU) 2026/1744 adds points (ba)/(bb) (intimate imagery / CSAM), applicable from 2 Dec 2026 - not relevant to ACFM's use cases.",
    ),
    "AIA-06": (
        "32024R1689",
        "Art. 6(2), 6(3), Annex III",
        "AI systems intended to be used to evaluate the creditworthiness of natural persons or establish their credit score",
        "Annex III point 4 = employment; 5(b) = creditworthiness; 5(c) = life/health insurance pricing. Art. 6(3) derogation conditions (a)-(d) confirmed.",
    ),
    "AIA-26": (
        "32026R1744",
        "Art. 26 (base text) + Art. 113(c)(i) as amended by Reg. (EU) 2026/1744",
        "2 December 2027 as regards AI systems classified as high-risk pursuant to Article 6(2) and Annex III",
        "Art. 26(1),(2),(4),(5),(6),(7) checked on the base text (logs at least six months). Art. 26 itself is not amended by 2026/1744.",
    ),
    "AIA-50": (
        "32024R1689",
        "Art. 50(4)",
        "which is published with the purpose of informing the public on matters of public interest shall disclose",
        "General application date 2 Aug 2026 (Art. 113). Art. 50(4) is not amended by 2026/1744 (only Art. 50(7) and a new transitional rule for Art. 50(2)).",
    ),
}

LEVEL2 = {
    "LEVEL2-301-05": (
        "32025R0301",
        "Art. 5(1)(a)",
        "within four hours from the classification of the ICT-related incident as a major ICT-related incident and no later than 24 hours",
        "Intermediate report within 72 hours of the initial notification; final report within one month of the latest intermediate report; weekend/bank-holiday rule in Art. 5(4) (not for entities in Art. 5(5)).",
    ),
    "LEVEL2-301-05b": (
        "32025R0301",
        "Art. 5(1)(b)",
        "at the latest within 72 hours from the submission of the initial notification",
        "",
    ),
    "LEVEL2-301-05c": (
        "32025R0301",
        "Art. 5(1)(c)",
        "no later than one month after either the submission of the intermediate report",
        "",
    ),
    "LEVEL2-1772-08": (
        "32024R1772",
        "Art. 8(1)",
        "where it has affected critical services as referred to in Article 6 and where either of the following conditions is fulfilled",
        "Major = critical services affected AND (Art. 9(5)(b) malicious unauthorised access threshold OR two or more other thresholds).",
    ),
    "LEVEL2-1772-09-1": (
        "32024R1772",
        "Art. 9(1)",
        "the number of affected clients is higher than 10 % of all clients using the affected service",
        "",
    ),
    "LEVEL2-1772-09-3": (
        "32024R1772",
        "Art. 9(3)",
        "the service downtime is longer than 2 hours for ICT services that support critical or important functions",
        "",
    ),
    "LEVEL2-1772-09-6": ("32024R1772", "Art. 9(6)", "have exceeded or are likely to exceed 100 000 euro", ""),
    "LEVEL2-2956": (
        "32024R2956",
        "Annex I templates",
        "standard templates for the register of information",
        "Templates B_01.01, B_01.02, B_01.03, B_02.01, B_02.02, B_02.03, B_03.01, B_03.02, B_03.03, B_04.01, B_05.01, B_05.02, B_06.01, B_07.01.",
    ),
    "LEVEL2-1774": (
        "32024R1774",
        "Title",
        "specifying ICT risk management tools, methods, processes, and policies",
        "",
    ),
    "LEVEL2-302": (
        "32025R0302",
        "Title",
        "standard forms, templates, and procedures for financial entities to report a major ICT-related incident",
        "",
    ),
    "SUPP-AIA-06-3": (
        "32024R1689",
        "Art. 6(3), last subparagraph",
        "an AI system referred to in Annex III shall always be considered to be high-risk where the AI system performs profiling of natural persons",
        "Used by the V3 AI classification engine: the Art. 6(3) derogation is unavailable when the system profiles natural persons.",
    ),
    "SUPP-AIA-ANNEXIII-4A": (
        "32024R1689",
        "Annex III, point 4(a)",
        "AI systems intended to be used for the recruitment or selection of natural persons, in particular to place targeted job advertisements, to analyse and filter job applications",
        "Employment area used for AI-05 (synthetic CV screening).",
    ),
    "SUPP-AIA-50-1": (
        "32024R1689",
        "Art. 50(1)",
        "are informed that they are interacting with an AI system, unless this is obvious from the point of view of a natural person",
        "Provider obligation (chatbots). Applies from 2 Aug 2026 (Art. 113).",
    ),
    "SUPP-AIA-50-2": (
        "32024R1689",
        "Art. 50(2)",
        "shall ensure that the outputs of the AI system are marked in a machine-readable format and detectable as artificially generated or manipulated",
        "Provider obligation (generative output marking).",
    ),
    "SUPP-AIA-26-9": (
        "32024R1689",
        "Art. 26(9)",
        "shall use the information provided under Article 13 of this Regulation to comply with their obligation to carry out a data protection impact assessment under Article 35",
        "DPIA linkage for deployers of high-risk systems.",
    ),
    "SUPP-AIA-111-4": (
        "32026R1744",
        "Art. 111(4) added by Reg. (EU) 2026/1744 Art. 1(39)(b)",
        "that have been placed on the market before 2 August 2026 shall take the necessary steps in order to comply with Article 50(2) by 2 December 2026",
        "Transitional period for Art. 50(2) marking.",
    ),
    "AIA-113-AMENDED": (
        "32026R1744",
        "Art. 1(40) amending Art. 113 of Reg. (EU) 2024/1689",
        "2 August 2028 as regards AI systems classified as high-risk pursuant to Article 6(1) and Annex I",
        "Entry into force: third day after publication (24.7.2026) = 27 July 2026.",
    ),
    "DORA-64": ("32022R2554", "Art. 64", "It shall apply from 17 January 2025.", ""),
    "DORA-16-1": (
        "32022R2554",
        "Art. 16(1)",
        "Articles 5 to 15 of this Regulation shall not apply to small and non-interconnected investment firms",
        "UCITS management companies and AIFMs are not in the Art. 16(1) list (supports INT-07).",
    ),
}


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, t, a):
        if t in ("script", "style"):
            self.skip += 1
        if t in ("p", "div", "tr", "br", "li", "h1", "h2", "h3", "table"):
            self.out.append("\n")

    def handle_endtag(self, t):
        if t in ("script", "style"):
            self.skip -= 1

    def handle_data(self, d):
        if not self.skip:
            self.out.append(d)


def to_text(raw: str) -> str:
    p = _Text()
    p.feed(raw)
    t = "".join(p.out).replace("\xa0", " ")
    return re.sub(r"\s+", " ", t)


def fetch(celex: str) -> Path:
    """Follow Cellar redirects explicitly over HTTPS (the proxy rejects plain-HTTP hops)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    target = CACHE / f"{celex}.xhtml"
    url = f"https://publications.europa.eu/resource/celex/{celex}"
    hdr = ["-H", "Accept: application/xhtml+xml", "-H", "Accept-Language: eng"]
    for _ in range(5):
        r = subprocess.run(
            ["curl", "-sS", "--max-time", "120", *hdr, "-o", str(target), "-w", "%{http_code} %{redirect_url}", url],
            capture_output=True,
            text=True,
            check=True,
        )
        code, _, nxt = r.stdout.partition(" ")
        if code == "200":
            return target
        url = nxt.strip().replace("http://", "https://", 1)
    raise RuntimeError(f"could not fetch {celex}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    a = ap.parse_args()
    texts, sources = {}, {}
    for celex, meta in DOCS.items():
        path = CACHE / f"{celex}.xhtml"
        if a.fetch:
            path = fetch(celex)
        if not path.exists():
            print(f"missing {path}; run with --fetch", file=sys.stderr)
            return 2
        raw = path.read_bytes()
        texts[celex] = to_text(raw.decode("utf-8", "replace"))
        sources[celex] = {
            **meta,
            "celex": celex,
            "retrieved_from": f"https://publications.europa.eu/resource/celex/{celex} (Cellar, Accept: application/xhtml+xml, English)",
            "sha256": hashlib.sha256(raw).hexdigest(),
        }
    results, failed = {}, 0
    for rid, (celex, prov, anchor, note) in {**CHECKS, **LEVEL2}.items():
        found = anchor in texts[celex]
        failed += not found
        words = anchor.split()
        results[rid] = {
            "status": "verified_official" if found else "anchor_not_found",
            "celex": celex,
            "document": DOCS[celex]["title"],
            "oj_reference": DOCS[celex]["oj"],
            "source_url": DOCS[celex]["eli"],
            "provision_checked": prov,
            "verbatim_quote": " ".join(words[:25]) + (" ..." if len(words) > 25 else ""),
            "note": note,
            "method": "Paragraph read in the official OJ text; anchored quote located by script",
        }
    doc = {
        "verified_on": date.today().isoformat(),
        "sources": sources,
        "checks": results,
        "summary": {"checks": len(results), "anchors_found": len(results) - failed, "anchors_missing": failed},
    }
    OUT.write_text(
        "# GENERATED by scripts/regulatory_verification_v3.py - do not edit by hand\n"
        + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=140),
        encoding="utf-8",
    )
    print(f"{len(results) - failed}/{len(results)} anchors found -> {OUT.relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
