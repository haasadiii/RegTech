"""Self-contained HTML assessment report (no external assets, light/dark aware)."""

from __future__ import annotations

from html import escape
from pathlib import Path

from . import PROJECT_NAME, __author__, __version__
from .engine import AssessmentResult
from .mapping import THEME_LABELS

STATUS_LABEL = {
    "verified_official": "official",
    "verified_secondary": "secondary",
    "pending_paragraph": "pending paragraph check",
    "licensed_text": "licensed text (ISO)",
    "internal": "internal",
}

E = lambda s: escape(str(s), quote=True)  # noqa: E731

RATING_CLS = {"Low": "good", "Moderate": "warn", "High": "serious", "Critical": "crit"}
STATUS_CLS = {"met": "good", "partial": "warn", "not_met": "crit", "unable": "unk", "na": "neutral"}
EFF_CLS = {
    "Effective": "good",
    "Partially effective": "warn",
    "Weak": "serious",
    "Ineffective": "crit",
    "Not demonstrated": "unk",
}
EVID_CLS = {
    "Sufficient": "good",
    "Insufficient — outdated": "warn",
    "Insufficient — missing": "crit",
    "No evidence registered": "crit",
}
CONCERN_CLS = {"Low": "good", "Medium": "warn", "High": "crit"}
PRIO_CLS = {"P1": "crit", "P2": "warn", "P3": "good"}
VER_CLS = {
    "verified_official": "good",
    "verified_secondary": "warn",
    "pending_paragraph": "serious",
    "licensed_text": "neutral",
    "internal": "neutral",
}
APPETITE_CLS = {"Within appetite": "good", "Above appetite (within tolerance)": "warn", "Outside tolerance": "crit"}
ICON = {"good": "✓", "warn": "!", "serious": "▲", "crit": "✕", "neutral": "–", "unk": "?"}
OBLIGATION_SHORT = {
    "legal_requirement": "Legal obligation",
    "level2_binding": "Level 2 obligation",
    "supervisory_requirement": "CSSF supervisory requirement",
    "voluntary_framework": "Voluntary framework outcome",
    "voluntary_standard": "Voluntary standard topic",
    "internal_policy": "Internal policy",
}
FW_LABEL = {
    "DORA": "DORA",
    "NIST_CSF": "NIST CSF 2.0",
    "GDPR": "GDPR",
    "AI_ACT": "EU AI Act",
    "ISO27001": "ISO/IEC 27001",
    "CSSF": "CSSF circulars",
    "INTERNAL": "Internal policy",
}

CSS = """
.viz-root{color-scheme:light;--surface-1:#ffffff;--page:#f9f9f9;--ink:#191919;--ink-2:#666666;--grid:#e7e7e7;
 --axis:#c2c2c2;--ring:rgba(11,11,11,.10);--good:#0aac23;--warn:#fbb315;--serious:#f18a59;--crit:#dc3c3d;--neutral:#c2c2c2;
 --accent:#257de0;--chip-bg:rgba(11,11,11,.04)}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;--surface-1:#191919;
 --page:#0b0b0b;--ink:#efefef;--ink-2:#9c9c9c;--grid:#303030;--axis:#474747;--ring:rgba(255,255,255,.10);--neutral:#474747;
 --accent:#338ced;--chip-bg:rgba(255,255,255,.06)}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--surface-1:#191919;--page:#0b0b0b;--ink:#efefef;--ink-2:#9c9c9c;
 --grid:#303030;--axis:#474747;--ring:rgba(255,255,255,.10);--neutral:#474747;--accent:#338ced;--chip-bg:rgba(255,255,255,.06)}
*{box-sizing:border-box}
body{margin:0}
.viz-root{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;background:var(--page);color:var(--ink);line-height:1.45;
 padding:28px clamp(16px,4vw,48px) 64px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:19px;margin:36px 0 6px}h3{font-size:15px;margin:18px 0 8px}
.sub{color:var(--ink-2);font-size:14px;margin:0 0 4px}
.banner{border:1px solid var(--ring);border-left:4px solid var(--warn);background:var(--surface-1);padding:10px 14px;border-radius:6px;
 font-size:13px;margin:16px 0 8px}
.card{background:var(--surface-1);border:1px solid var(--ring);border-radius:10px;padding:18px 20px;margin-top:12px}
.lede{color:var(--ink-2);font-size:13.5px;margin:0 0 12px;max-width:110ch}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-top:18px}
.tile{background:var(--surface-1);border:1px solid var(--ring);border-radius:10px;padding:14px 16px}
.tile .v{font-size:28px;font-weight:650}.tile .v small{font-size:15px;color:var(--ink-2);font-weight:500}
.tile .l{font-size:12.5px;color:var(--ink-2)}
.legend{display:flex;flex-wrap:wrap;gap:14px;font-size:12.5px;color:var(--ink-2);margin:4px 0 10px}
.sw{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.s-unk{background:var(--serious);opacity:.55}.s-good{background:var(--good)}.s-warn{background:var(--warn)}.s-serious{background:var(--serious)}.s-crit{background:var(--crit)}.s-neutral{background:var(--neutral)}
.bars{display:grid;grid-template-columns:150px 1fr 210px;gap:8px 12px;align-items:center;font-size:13px}
.bar{display:flex;gap:2px;height:18px}
.seg{height:100%;min-width:3px}.seg:first-child{border-radius:4px 0 0 4px}.seg:last-child{border-radius:0 4px 4px 0}
.seg:only-child{border-radius:4px}
.num{color:var(--ink-2);font-variant-numeric:tabular-nums}
.maps{display:flex;flex-wrap:wrap;gap:28px}
table.hm{border-collapse:separate;border-spacing:2px;font-size:12px}
table.hm td.cell{width:96px;height:62px;text-align:center;vertical-align:middle;border-radius:4px;color:#0b0b0b;font-weight:600;font-size:11px;line-height:1.35;padding:3px}
table.hm td.cell.empty{opacity:.28}
table.hm th{font-weight:500;color:var(--ink-2);font-size:11.5px;padding:2px 4px}
.axis-y{writing-mode:vertical-rl;transform:rotate(180deg);color:var(--ink-2);font-size:12px;text-align:center}
table.t{border-collapse:collapse;width:100%;font-size:12.5px}
table.t th{text-align:left;font-weight:600;color:var(--ink-2);border-bottom:1px solid var(--axis);padding:6px 8px;position:sticky;top:0;background:var(--surface-1)}
table.t td{border-bottom:1px solid var(--grid);padding:6px 8px;vertical-align:top}
table.t td:first-child,table.t td.id{white-space:nowrap}
table.t td.n{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}
.scroll{max-height:560px;overflow:auto;border:1px solid var(--ring);border-radius:8px}
.chip{display:inline-flex;align-items:center;gap:6px;white-space:nowrap}
.dot{width:9px;height:9px;border-radius:50%;display:inline-block}
.ic{font-size:11px;color:var(--ink-2);width:12px;display:inline-block;text-align:center}
.filters{display:flex;gap:12px;flex-wrap:wrap;margin:6px 0 10px;font-size:13px}
select{font:inherit;padding:4px 8px;border-radius:6px;border:1px solid var(--axis);background:var(--surface-1);color:var(--ink)}
.muted{color:var(--ink-2)}.small{font-size:12px}
a{color:var(--accent)}
details summary{cursor:pointer;color:var(--ink-2);font-size:13px;margin-top:10px}
#tip{position:fixed;pointer-events:none;z-index:9;background:var(--surface-1);color:var(--ink);border:1px solid var(--ring);
 box-shadow:0 4px 18px rgba(0,0,0,.14);border-radius:6px;padding:8px 10px;font-size:12px;max-width:340px;display:none;white-space:pre-line}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:16px}
code{font-size:12px}
footer{margin-top:40px;font-size:12px;color:var(--ink-2)}
"""

JS = """
(function(){
 const tip=document.getElementById('tip');
 document.addEventListener('mousemove',e=>{
  const t=e.target.closest('[data-tip]');
  if(!t){tip.style.display='none';return;}
  tip.textContent=t.getAttribute('data-tip');tip.style.display='block';
  const x=Math.min(e.clientX+14,window.innerWidth-tip.offsetWidth-8);
  const y=Math.min(e.clientY+14,window.innerHeight-tip.offsetHeight-8);
  tip.style.left=x+'px';tip.style.top=y+'px';
 });
 const fw=document.getElementById('f-fw'),st=document.getElementById('f-st');
 function apply(){
  const a=fw.value,b=st.value;let n=0;
  document.querySelectorAll('#req-table tbody tr').forEach(r=>{
   const ok=(!a||r.dataset.fw===a)&&(!b||r.dataset.st===b);r.style.display=ok?'':'none';if(ok)n++;});
  document.getElementById('req-count').textContent=n+' shown';
 }
 fw.addEventListener('change',apply);st.addEventListener('change',apply);apply();
})();
"""


def chip(label: str, cls: str) -> str:
    return f'<span class="chip"><i class="dot s-{cls}"></i><span class="ic">{ICON[cls]}</span>{E(label)}</span>'


def _heat_table(res: AssessmentResult, which: str) -> str:
    m = res.dataset.methodology
    grid = res.heat_maps()[which]
    titles = {ra.risk.id: ra.risk.title for ra in res.risks}
    rows = []
    for im in range(5, 0, -1):
        cells = []
        for li in range(1, 6):
            score = li * im
            rating = next(b["rating"] for b in m["rating_bands"] if score <= b["max_score"])
            ids = grid[im - 1][li - 1]
            tip = f"Impact {im} x Likelihood {li} = {score} ({rating})"
            if ids:
                tip += "\n" + "\n".join(f"{i}: {titles[i]}" for i in ids)
            cells.append(
                f'<td class="cell s-{RATING_CLS[rating]}{"" if ids else " empty"}" data-tip="{E(tip)}">'
                + " ".join(f'<span style="white-space:nowrap">{E(i)}</span>' for i in ids)
                + "</td>"
            )
        rows.append(f"<tr><th>{im}</th>{''.join(cells)}</tr>")
    head = "".join(f"<th>{li}<br>{E(m['likelihood_scale'][li]['label'])}</th>" for li in range(1, 6))
    title = "Inherent risk" if which == "inherent" else "Residual risk (after controls)"
    return (
        f'<div><h3>{title}</h3><table class="hm" aria-label="{title} heat map">'
        f'<tr><td rowspan="6" class="axis-y">Impact →</td></tr>{"".join(rows)}'
        f"<tr><td></td><th></th>{head}</tr></table>"
        f'<div class="small muted" style="margin-left:40px">Likelihood →</div></div>'
    )


def _table(headers: list[str], rows: list[list[str]], cls: str = "t", max_h: int | None = None) -> str:
    head = "".join(f"<th>{E(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    tbl = f'<table class="{cls}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'
    return f'<div class="scroll" style="max-height:{max_h}px">{tbl}</div>' if max_h else tbl


def build_html(res: AssessmentResult) -> str:
    from .comparison import summary as v1v2_summary

    ds = res.dataset
    k = res.kpis()
    ent = ds.company["entity"]
    m = ds.methodology
    ce = m["control_effectiveness"]
    cmp = v1v2_summary(res)

    # ------------------------------------------------------------ KPI tiles
    tiles = [
        (
            f"{k['requirements_met']}<small> / {k['requirements_applicable']}</small>",
            "Applicable requirements fully met (after gates)",
        ),
        (f"{k['requirements_unable']}", "Requirements where no conclusion can be formed"),
        (f"{k['requirements_gate_limited']}", "Conclusions set or capped by a gate"),
        (f"{k['controls_key_failed']}<small> / {k['controls_key']}</small>", "Key controls failed"),
        (
            f"{k['controls_not_demonstrated']}<small> / {k['controls_total']}</small>",
            "Controls with no demonstrated operation",
        ),
        (
            f"{k['risks_above_appetite']}<small> / {k['risks_total']}</small>",
            f"Risks above appetite (demonstrated; {k['risks_above_appetite_if_asserted']} if assertions proven)",
        ),
        (f"{k['remediation_p1']}<small> / {k['remediation_actions']}</small>", "P1 remediation actions (all Open)"),
        (
            f"{k['third_parties_high_concern']}<small> / {k['third_parties_tier1']}</small>",
            "High-concern / Tier 1 ICT providers",
        ),
    ]
    tiles_html = "".join(
        f'<div class="tile"><div class="v">{v}</div><div class="l">{E(l)}</div></div>' for v, l in tiles
    )

    # ------------------------------------------------------------ compliance bars
    bar_rows = []
    for fs in res.framework_summary:
        total = fs["Requirements"]
        segs = []
        for key, cls, lab in (
            ("Met", "good", "met"),
            ("Partial", "warn", "partially met"),
            ("Not met", "crit", "not met"),
            ("Unable to conclude", "unk", "unable to conclude"),
            ("Not applicable", "neutral", "not applicable"),
        ):
            n = fs[key]
            if n:
                segs.append(
                    f'<div class="seg s-{cls}" style="flex:{n}" data-tip="{E(FW_LABEL[fs["Framework"]])}: {n} {lab} of {total}"></div>'
                )
        bar_rows.append(
            f'<div>{E(FW_LABEL[fs["Framework"]])}</div><div class="bar">{"".join(segs)}</div>'
            f'<div class="num">{fs["Met"]} met · {fs["Partial"]} partial · {fs["Not met"]} not · {fs["Unable to conclude"]} unable</div>'
        )
    fw_table = _table(
        [
            "Framework",
            "Category",
            "Req.",
            "Met",
            "Partial",
            "Not met",
            "Unable",
            "N/A",
            "Gate-limited",
            "Avg demonstrated",
        ],
        [
            [
                E(FW_LABEL[f["Framework"]]),
                E(f["Category"]),
                f["Requirements"],
                f["Met"],
                f["Partial"],
                f["Not met"],
                f["Unable to conclude"],
                f["Not applicable"],
                f["Gate-limited"],
                f["Average demonstrated score"],
            ]
            for f in res.framework_summary
        ],
    )

    # ------------------------------------------------------------ gates
    gate_rows = [
        [
            E(ra.req.id),
            E(FW_LABEL[ra.req.framework]),
            E(ra.req.title),
            E(ra.baseline_status),
            chip(ra.compliance_status, STATUS_CLS[ra.status_class]),
            E(", ".join(ra.gates)),
            f"{ra.compliance_score:.2f}",
            E(ra.evidence_sufficiency),
        ]
        for ra in res.requirements
        if ra.gates
    ]
    cases = "".join(
        f"<li><b>{E(rid)}</b>: V1 {E(c['V1 status'])} ({c['V1 score']}) → V2 <b>{E(c['V2 conclusion'])}</b> ({E(c['V2 gates'])})</li>"
        for rid, c in cmp["reviewer_cases"].items()
    )

    # ------------------------------------------------------------ control dimensions
    ctrl_rows = [
        [
            E(cid) + (" <b>KEY</b>" if ca.key_control else ""),
            E(ca.control.name),
            f"{ca.maturity_level} · {E(ca.maturity_label)}",
            E(ca.operating_basis),
            chip(ca.assessed_effectiveness, EFF_CLS[ca.assessed_effectiveness]),
            chip(ca.evidence_sufficiency, EVID_CLS[ca.evidence_sufficiency]),
            f"{ca.scores['demonstrated']:.2f} / {ca.scores['prudent']:.2f} / {ca.scores['asserted']:.2f}",
        ]
        for cid, ca in sorted(
            res.controls.items(), key=lambda x: (not x[1].key_control_failed, x[1].scores["demonstrated"], x[0])
        )
    ]

    # ------------------------------------------------------------ risk table
    risk_rows = [
        [
            E(ra.risk.id),
            E(ra.risk.title),
            E(ra.risk.category),
            f"{ra.likelihood}×{ra.impact}={ra.inherent_score}",
            chip(ra.inherent_rating, RATING_CLS[ra.inherent_rating]),
            f'<span data-tip="{E(ra.calculation_trace)}">{ra.residual_by_basis["demonstrated"]}</span>',
            f"{ra.residual_by_basis['prudent']}",
            f"{ra.residual_by_basis['asserted']}",
            f"{ra.appetite} / {ra.tolerance}",
            chip(ra.appetite_status, APPETITE_CLS[ra.appetite_status]),
            "Yes" if ra.breach_due_to_untested else "No",
            E(ra.treatment_decision) + (f" by {ra.plan_due.isoformat()}" if ra.plan_due else ""),
        ]
        for ra in res.risks
    ]
    sweep = _table(
        ["Credit for untested controls", "Basis", "Average residual", "Risks above appetite", "Outside tolerance"],
        [
            [
                s_["Untested-control credit"],
                E(s_["Interpretation"]),
                s_["Average residual"],
                s_["Risks above appetite"],
                s_["Risks outside tolerance"],
            ]
            for s_ in res.sensitivity
        ],
    )
    prio = _table(
        ["#", "Control", "Key", "Assessed", "Risks relying", "Residual reduction if proven", "Brought within appetite"],
        [
            [
                p["Testing priority"],
                E(p["Control ID"]) + " " + E(p["Control"]),
                p["Key control"],
                E(p["Assessed effectiveness"]),
                E(p["Risks relying on it"]),
                p["Residual reduction if proven (sum)"],
                E(p["Risks brought within appetite"]) or "—",
            ]
            for p in res.testing_priorities
        ],
    )

    # ------------------------------------------------------------ remediation
    from collections import Counter

    pc = Counter(a.priority for a in res.actions)
    rem_rows = [
        [
            E(a.id),
            chip(a.priority, PRIO_CLS[a.priority]),
            E(a.control_id),
            E(a.priority_reason),
            E(a.root_cause_category),
            E(a.root_cause),
            E(a.owner),
            a.due.isoformat(),
            E(a.status),
            E(a.retester),
            E(a.approver.split(";")[0]),
        ]
        for a in res.actions
    ]

    # ------------------------------------------------------------ third parties
    tp_rows = [
        [
            E(t["Third party"]),
            E(t["Name"]),
            t["Supports CIF"],
            t["Inherent score"],
            E(t["Tier"]),
            t["Assurance score"],
            chip(t["Overall concern"], CONCERN_CLS[t["Overall concern"]]),
            E(t["Assurance gaps"]) or "—",
            E(t["Notes"]),
        ]
        for t in res.third_party_tiers
    ]
    rfp = res.rfp
    rfp_rows = [
        [
            E(r["Bidder"]),
            E(r["Name"]),
            r["Weighted score (%)"],
            E(r["Knock-out failures"]) or "—",
            E(str(r["Rank"])),
            E(r["Notes"]),
        ]
        for r in rfp["results"]
    ]
    dd = Counter(d["Result"] for d in res.due_diligence)

    # ------------------------------------------------------------ requirements table
    req_rows = []
    for ra in res.requirements:
        r = ra.req
        score = "" if ra.compliance_score is None else f"{ra.compliance_score:.2f}"
        req_rows.append(
            f'<tr data-fw="{E(r.framework)}" data-st="{E(ra.status_class)}">'
            f"<td>{E(r.id)}</td><td>{E(FW_LABEL[r.framework])}</td>"
            f'<td><a href="{E(r.source_url)}" target="_blank" rel="noopener">{E(r.ref)}</a></td>'
            f'<td data-tip="{E(r.summary)}"><b>{E(r.title)}</b><div class="small muted">{E(OBLIGATION_SHORT[ra.category])}</div></td>'
            f'<td>{E(r.applicability_status)}</td><td class="small">{E(", ".join(r.controls))}</td>'
            f'<td class="n">{score}</td><td>{chip(ra.compliance_status, STATUS_CLS[ra.status_class])}</td>'
            f'<td class="small">{E(", ".join(ra.gates))}</td><td class="small">{E(ra.rationale)}</td></tr>'
        )
    fw_opts = "".join(
        f'<option value="{E(fs["Framework"])}">{E(FW_LABEL[fs["Framework"]])}</option>' for fs in res.framework_summary
    )

    # ------------------------------------------------------------ crosswalk
    fws = [fs["Framework"] for fs in res.framework_summary]
    cw_rows = []
    for row in res.theme_matrix:
        cells = []
        for fw in fws:
            ids = [x for x in row.get(fw, "").split(", ") if x]
            cells.append(f'<td class="n" data-tip="{E(", ".join(ids) or "—")}">{len(ids) or "·"}</td>')
        cw_rows.append(
            f'<tr><td>{E(row["Theme label"])}</td>{"".join(cells)}<td class="n">{row["Frameworks covering"]}</td></tr>'
        )
    cw_head = "".join(f"<th>{E(FW_LABEL[f])}</th>" for f in fws)
    top_ctrl = _table(
        ["Control", "Name", "Req.", "Sources", "Risks", "Assessed"],
        [
            [
                E(c["Control ID"]),
                E(c["Control"]),
                c["Requirements served"],
                c["Frameworks served"],
                c["Risks mitigated"],
                chip(c["Effectiveness"], EFF_CLS[c["Effectiveness"]]),
            ]
            for c in res.coverage[:10]
        ],
    )

    # ------------------------------------------------------------ verification
    vc = Counter(r["Verification status"] for r in res.reference_register)
    ver_chips = " ".join(chip(f"{STATUS_LABEL[s_]}: {n}", VER_CLS[s_]) for s_, n in vc.most_common())
    interp_rows = [
        [E(i["ID"]), E(i["Topic"]), E(i["Status"]), E(i["Affects"]), E(i["Resolution path"])]
        for i in res.interpretations
    ]
    src_rows = "".join(
        f'<tr><td><b>{E(FW_LABEL.get(key, key))}</b><div class="small muted">{E(fw.category.replace("_", " "))}</div></td>'
        f'<td>{E(fw.title)}<div class="small"><a href="{E(fw.url)}" target="_blank" rel="noopener">{E(fw.url)}</a></div></td>'
        f'<td class="small">{E(fw.status_on_verification)}</td></tr>'
        for key, fw in ds.frameworks.items()
    )
    appetite_rows = "".join(
        f'<tr><td>{E(cat)}</td><td>{E(a["level"])}</td><td class="n">{a["appetite"]}</td><td class="n">{a["tolerance"]}</td></tr>'
        for cat, a in m["risk_appetite"]["categories"].items()
    )

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(PROJECT_NAME)} — V2 assessment report</title><style>{CSS}</style></head>
<body><div class="viz-root">
<h1>{E(PROJECT_NAME)}</h1>
<p class="sub">ICT risk &amp; regulatory compliance assessment · {E(ent["legal_name"])} · as of {ds.as_of.isoformat()}</p>
<p class="sub">Author: {E(__author__)} · Tool v{__version__} · Methodology v{E(m["methodology_version"])} · Residual basis: {E(m["residual_basis"])}</p>
<div class="banner"><b>Synthetic data — no assurance claimed.</b> The entity, its systems, people, test results, findings, bidders and evidence are fictional.
No legal compliance, formal audit assurance or real-world control testing is claimed. Regulatory summaries are the author's paraphrases (references checked
{E(ds.framework_meta["verified_on"])}, see the verification register); no ISO text is reproduced; control mappings are illustrative. Not legal advice.</div>

<div class="tiles">{tiles_html}</div>

<h2>Regulatory conclusions by framework</h2>
<div class="card"><p class="lede">Conclusions are formed through ordered gates. A failed key control makes the requirement Non-compliant whatever the average.
If nothing has been demonstrated (no current test or no current evidence) and no deficiency is evident, the result is "Unable to conclude".
Otherwise the demonstrated score sets a baseline, and evidence, testing and deficiency caps can only lower it.</p>
<div class="legend"><span><i class="sw s-good"></i>✓ Met</span><span><i class="sw s-warn"></i>! Partially met</span>
<span><i class="sw s-crit"></i>✕ Not met</span><span><i class="sw s-unk"></i>? Unable to conclude</span><span><i class="sw s-neutral"></i>– Not applicable</span></div>
<div class="bars">{"".join(bar_rows)}</div>
<details><summary>Table view</summary>{fw_table}</details></div>

<h2>Where gates changed the answer</h2>
<div class="card"><p class="lede">{k["requirements_gate_limited"]} conclusions were set or capped by a gate. V1 averaged scores and would have reported several of these as compliant. Reviewer findings on V1:</p>
<ul class="small">{cases}</ul>
{_table(["ID", "Source", "Requirement", "Score-only status", "Conclusion", "Gates", "Demonstrated", "Evidence"], gate_rows, max_h=420)}</div>

<h2>Control assessment — four separate dimensions</h2>
<div class="card"><p class="lede">Maturity (derived rubric 0–5), operating basis (Demonstrated / Not tested), assessed effectiveness and evidence sufficiency are recorded separately.
Scores are shown as demonstrated / prudent (V1) / asserted. A control can be implemented and well designed yet untested (CTL-INC-02), or tested effective yet lack current evidence (CTL-SEC-02).</p>
{_table(["Control", "Name", "Maturity", "Operating basis", "Assessed effectiveness", "Evidence", "Scores D / P / A"], ctrl_rows, max_h=460)}</div>

<h2>ICT risk heat maps</h2>
<div class="card"><p class="lede">Zone colour = rating band of likelihood × impact. Residual positions use the demonstrated basis and are rounded to whole levels for plotting only.</p>
<div class="legend"><span><i class="sw s-good"></i>✓ Low</span><span><i class="sw s-warn"></i>! Moderate</span><span><i class="sw s-serious"></i>▲ High</span><span><i class="sw s-crit"></i>✕ Critical</span></div>
<div class="maps">{_heat_table(res, "inherent")}{_heat_table(res, "residual")}</div></div>

<h2>Risk register — demonstrated vs asserted control effectiveness</h2>
<div class="card"><p class="lede">The headline residual gives no credit to untested controls. The prudent (V1) and asserted columns show what the result would be with half or full credit.
{k["risks_breach_due_to_untested"]} appetite breaches would disappear if untested controls were proven effective; the others need control improvement. Hover a residual for the calculation trace.</p>
{_table(["ID", "Risk", "Category", "L×I", "Inherent", "Residual D", "P", "A", "Appetite / tol.", "Status (D)", "Due to untested", "Treatment"], risk_rows, max_h=520)}</div>

<h2>Sensitivity analysis and testing priorities</h2>
<div class="grid2"><div class="card"><h3>Credit given to untested controls</h3>{sweep}</div>
<div class="card"><h3>Which untested controls to test first</h3><p class="lede">Ranked by risks that would move within appetite if a test proved the control at its asserted level.</p>{prio}</div></div>

<h2>Remediation tracker</h2>
<div class="card"><p class="lede">{len(res.actions)} actions (P1 {pc.get("P1", 0)}, P2 {pc.get("P2", 0)}, P3 {pc.get("P3", 0)}) cover all {res.remediation_reconciliation["gaps"]} gaps.
<b>All are Open:</b> no remediation, retest or approval has been recorded and none is claimed. Root causes are preliminary hypotheses for owners to confirm.
Closing an action requires closure evidence, a passed retest by someone independent of the owner, and approval.</p>
{_table(["Action", "Priority", "Control", "Why", "Root-cause category", "Root cause (hypothesis)", "Owner", "Due", "Status", "Retest by", "Approver"], rem_rows, max_h=460)}</div>

<h2>Third-party ICT risk and technology due diligence</h2>
<div class="card"><p class="lede">Tiering combines inherent exposure (criticality, data, substitutability, concentration, location) with assurance from the register.
Due-diligence checks: {dd.get("Pass", 0)} pass, {dd.get("Fail", 0)} fail, {dd.get("Not evidenced — request via RFI", 0)} not evidenced (sent to RFI rather than assumed).</p>
{_table(["ID", "Provider", "CIF", "Inherent", "Tier", "Assurance", "Concern", "Assurance gaps", "Notes"], tp_rows)}
<h3>RFP security evaluation (synthetic bidders)</h3><p class="small muted">{E(rfp["tender"])}. Knock-out failures disqualify. Tie-break: {E(rfp["tie_break"])}.</p>
{_table(["Bidder", "Name", "Weighted %", "Knock-outs", "Rank", "Notes"], rfp_rows)}</div>

<h2>Regulatory requirements database</h2>
<div class="card"><p class="lede">{k["requirements_total"]} requirements across {len(res.framework_summary)} sources. Click a reference to open the official source; hover a title for the paraphrased summary.</p>
<div class="filters"><label>Framework <select id="f-fw"><option value="">All</option>{fw_opts}</select></label>
<label>Status <select id="f-st"><option value="">All</option><option value="met">Met</option><option value="partial">Partially met</option>
<option value="not_met">Not met</option><option value="unable">Unable to conclude</option><option value="na">Not applicable</option></select></label><span class="muted" id="req-count"></span></div>
<div class="scroll"><table class="t" id="req-table"><thead><tr><th>ID</th><th>Source</th><th>Reference</th><th>Requirement</th><th>Applicability</th><th>Controls</th>
<th>Score</th><th>Conclusion</th><th>Gates</th><th>Rationale</th></tr></thead><tbody>{"".join(req_rows)}</tbody></table></div></div>

<h2>Cross-framework mapping</h2>
<div class="grid2">
<div class="card"><h3>Thematic crosswalk</h3><p class="lede">Illustrative mapping by the author. Hover a count for requirement IDs.</p>
<div class="scroll"><table class="t"><thead><tr><th>Theme</th>{cw_head}<th>#</th></tr></thead><tbody>{"".join(cw_rows)}</tbody></table></div></div>
<div class="card"><h3>Test once, comply many</h3>{top_ctrl}</div></div>

<h2>Reference verification and legal interpretations</h2>
<div class="card"><p class="lede">How far each citation was checked: {ver_chips}</p>
{_table(["ID", "Interpretation", "Status", "Affects", "Resolution path"], interp_rows)}</div>

<h2>Methodology</h2>
<div class="grid2">
<div class="card"><h3>Calculation</h3><p class="small">
Control score = implementation × design × operating factor; untested credit: demonstrated {ce["untested_credit"]["demonstrated"]}, prudent {ce["untested_credit"]["prudent"]}, asserted {ce["untested_credit"]["asserted"]}. A test older than {ce["test_validity_months"]} months no longer demonstrates operation.<br>
Gates in order: design gap → critical key-control failure → no assurance → score baseline (≥ {m["compliance"]["thresholds"]["fully_met"]} met, ≥ {m["compliance"]["thresholds"]["partially_met"]} partial) → caps for evidence, testing and deficiency.<br>
Residual level = 1 + (level − 1) × (1 − CE × {ce["max_reduction"]}); supporting-only components ×{ce["supporting_only_factor"]}. Inherent = L × I (impact = {E(m["impact_aggregation"])} of 5 dimensions).<br>
All parameters: <code>config/methodology.yaml</code>. Formula working papers in the Excel workbook reproduce these calculations.</p></div>
<div class="card"><h3>Risk appetite (synthetic Board statement)</h3><table class="t"><tr><th>Category</th><th>Level</th><th>Appetite</th><th>Tolerance</th></tr>{appetite_rows}</table></div>
</div>

<h2>Sources</h2>
<div class="card"><table class="t"><tr><th>Source</th><th>Title / official URL</th><th>Status at verification</th></tr>{src_rows}</table></div>

<footer>{E(PROJECT_NAME)} · {E(__author__)} · Synthetic data for a fictional entity · V1 → V2: {cmp["requirements_changed"]} conclusions changed, fully met {cmp["v1_met"]} → {cmp["v2_met"]} ·
Data validation: {k["validation_errors"]} errors, {k["validation_warnings"]} warnings.</footer>
<div id="tip" role="tooltip"></div>
</div><script>{JS}</script></body></html>
"""


def write_html(res: AssessmentResult, path: Path) -> Path:
    path.write_text(build_html(res), encoding="utf-8")
    return path


__all__ = ["build_html", "write_html", "THEME_LABELS"]
