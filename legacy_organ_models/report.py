"""Formatted screening report. English PDF carries the verified data inside it, so the clinician portal can open it exactly.
A translated copy is delivered as HTML (browsers render all Indian scripts; PDF base fonts cannot)."""
import io, json, hashlib, uuid, html, datetime as dt, pymupdf
from schema import ORGANS
from predict import pct_text

BAND = {"HIGH": ("High risk", "#C4352B", "Please arrange a consultation with a doctor soon."),
        "ELEVATED": ("Elevated risk", "#B7791F", "Some findings need follow-up. Please see your doctor."),
        "LOW": ("Low risk", "#1F7A4D", "No strong warning signs in these values. A regular check-up is still advisable.")}
EMBED = "mediscreen_data.json"

def checksum(organ, meta, values):
    return hashlib.sha256(json.dumps({"organ": organ, "meta": meta, "values": values}, sort_keys=True).encode()).hexdigest()

def make_payload(organ, meta, values):
    clean = {k: float(v) for k, v in values.items() if v is not None}
    meta = {"name": meta.get("name") or "Not provided", "sample_id": meta.get("sample_id") or "Not provided"}
    return {"app": "MediScreen", "v": 1, "report_id": "MS-" + uuid.uuid4().hex[:8].upper(), "created": dt.datetime.now().strftime("%d %b %Y, %H:%M"),
            "organ": organ, "meta": meta, "values": clean, "checksum": checksum(organ, meta, clean)}

def read_report(pdf_bytes):
    """-> (payload or None, integrity_ok)"""
    try:
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as d:
            if EMBED not in d.embfile_names(): return None, False
            p = json.loads(d.embfile_get(EMBED))
        return p, p.get("checksum") == checksum(p["organ"], p["meta"], p["values"])
    except Exception:
        return None, False

def _flag(spec, v):
    if spec["kind"] == "num":
        if spec.get("lo") is None: return "-"
        return "High" if v > spec["hi"] else "Low" if v < spec["lo"] else "Within range"
    if spec["kind"] == "bin": return "Present / abnormal" if v == 1 else "Absent / normal"
    return "-"

def _val(spec, v):
    if spec["kind"] == "cat": return spec["choices"].get(int(v), str(v))
    if spec["kind"] == "bin": return "Yes" if v == 1 else "No"
    u = f"({spec['unit']})" if "scale" in spec["unit"] else spec["unit"]
    return f"{v:g} {u}".strip()

def _range(spec):
    if spec["kind"] != "num" or spec.get("lo") is None: return ""
    u = "" if "scale" in spec["unit"] else spec["unit"]
    return (f"{spec['lo']:g} {u}" if spec["lo"] == spec["hi"] else f"{spec['lo']:g} - {spec['hi']:g} {u}").strip()

def build_html(r, payload, T=lambda s: s, lang="en", rtl=False):
    """r = predict() result (status ok). T translates a string. Returns a complete HTML document."""
    organ, schema = payload["organ"], ORGANS[payload["organ"]]["schema"]; label, color, advice = BAND[r["band"]]
    e = lambda s: html.escape(T(s))
    rows = ""
    for f, v in payload["values"].items():
        sp = schema[f]; fl = _flag(sp, v); c = "#C4352B" if fl in ("High", "Low", "Present / abnormal") else "#0D2436"
        rows += (f"<tr><td>{e(sp['label'])}</td><td><b>{html.escape(_val(sp, v))}</b></td><td>{html.escape(_range(sp))}</td>"
                 f"<td style='color:{c}'>{e(fl)}</td></tr>")
    why = "".join(f"<li>{e(s)}</li>" for s in r["reasons_up"] + r["reasons_down"]) or f"<li>{e('Based on a combination of many small factors.')}</li>"
    missing = ""
    if r["imputed"]:
        missing = f"<h2>{e('Values not provided')}</h2><p>{e('These were not provided and were estimated from typical values:')} {html.escape(', '.join(T(x) for x in r['imputed']))}.</p>"
    sure = "" if r["zone"] != "low" else f"<p style='color:#B7791F'><b>{e('The system is not very sure about this result. A doctor should review it carefully.')}</b></p>"
    css = ("body{font-family:sans-serif;color:#0D2436;font-size:10pt} h1{font-size:20pt;margin:0;color:#0D2436} h2{font-size:12pt;color:#165E83;margin-top:14pt;margin-bottom:3pt}"
           "table{width:100%;border-collapse:collapse} td,th{padding:4pt;border-bottom:1px solid #D5E0E6;text-align:left;font-size:9.5pt} th{background-color:#E6EEF2;color:#0D2436}"
           ".band{background-color:#0D2436;color:#FFFFFF;padding:10pt} .res{padding:10pt;border:2px solid " + color + "} .small{font-size:8.5pt;color:#51677A} li{margin-bottom:3pt}")
    return f"""<!doctype html><html lang="{lang}" dir="{'rtl' if rtl else 'ltr'}"><head><meta charset="utf-8"><title>MediScreen report</title><style>{css}</style></head><body>
<div class="band"><span style="font-size:9pt">MediScreen AI</span><h1 style="color:#FFFFFF">{e('Health Screening Report')}</h1><span style="font-size:9pt">{e('AI-assisted screening')}: {e(ORGANS[organ]['title'])}</span></div>
<table style="margin-top:8pt"><tr><td><b>{e('Patient')}</b><br>{html.escape(payload['meta']['name'])}</td><td><b>{e('Sample ID')}</b><br>{html.escape(payload['meta']['sample_id'])}</td>
<td><b>{e('Report ID')}</b><br>{payload['report_id']}</td><td><b>{e('Date')}</b><br>{payload['created']}</td></tr></table>
<h2>{e('Result')}</h2><div class="res"><span style="font-size:16pt;color:{color}"><b>{e(label)}</b></span> &nbsp; <span style="font-size:12pt">{e('Estimated risk')}: <b>{pct_text(r['probability'])}</b></span><br>
<span class="small">{e('Confidence')}: {e(r['zone'].capitalize())} &nbsp; {e('Data completeness')}: {r['completeness']*100:.0f}%</span><br>{e(advice)}</div>{sure}
<h2>{e('What influenced this result')}</h2><ul>{why}</ul>{missing}
<h2>{e('Reported values')}</h2><table><tr><th>{e('Test')}</th><th>{e('Value')}</th><th>{e('Usual range')}</th><th>{e('Status')}</th></tr>{rows}</table>
<h2>{e('Important')}</h2><p class="small">{e('This is an AI-assisted screening aid, not a diagnosis. It uses only the values listed above. Please show this report to a qualified doctor, who will make the final decision.')}</p>
</body></html>"""

def build_pdf(r, payload):
    page_html = build_html(r, payload)
    buf = io.BytesIO(); w = pymupdf.DocumentWriter(buf); story = pymupdf.Story(html=page_html); A4 = pymupdf.paper_rect("a4"); more = 1
    while more:
        dev = w.begin_page(A4); more, _ = story.place(A4 + (40, 36, -40, -50)); story.draw(dev); w.end_page()
    w.close(); doc = pymupdf.open("pdf", buf.getvalue())
    for i, pg in enumerate(doc, 1):
        pg.insert_text((40, 815), f"MediScreen AI  |  {payload['report_id']}  |  Page {i} of {len(doc)}  |  Screening aid only, not a diagnosis", fontsize=7.5, color=(0.32, 0.4, 0.48))
    doc.embfile_add(EMBED, json.dumps(payload).encode(), filename=EMBED, desc="MediScreen verified patient values for clinician import")
    doc.set_metadata({"title": f"MediScreen report {payload['report_id']}", "author": "MediScreen AI", "subject": ORGANS[payload["organ"]]["title"]})
    return doc.tobytes(deflate=True)


def doc_html(title, who, sections, t=lambda s: s, lang="en", rtl=False):
    """sections: list of (heading, 'p'|'ul', [strings]). Returns a full HTML document (also used for the PDF)."""
    e = lambda s: html.escape(t(str(s)))
    body = "".join(f"<h2>{e(h)}</h2>" + ("<ul>" + "".join(f"<li>{e(x)}</li>" for x in xs) + "</ul>" if k == "ul" else "".join(f"<p>{e(x)}</p>" for x in xs)) for h, k, xs in sections)
    css = ("body{font-family:sans-serif;color:#0D2436;font-size:10pt} h1{font-size:19pt;margin:0;color:#FFFFFF} h2{font-size:12pt;color:#165E83;margin-top:13pt;margin-bottom:3pt}"
           ".band{background-color:#0D2436;color:#FFFFFF;padding:10pt} .small{font-size:8.5pt;color:#51677A} li{margin-bottom:3pt}")
    return (f'<!doctype html><html lang="{lang}" dir="{"rtl" if rtl else "ltr"}"><head><meta charset="utf-8"><title>{e(title)}</title><style>{css}</style></head><body>'
            f'<div class="band"><span style="font-size:9pt">MediScreen</span><h1>{e(title)}</h1><span style="font-size:9pt">{html.escape(who)}</span></div>{body}'
            f'<p class="small">{e("This is general guidance, not a diagnosis or a prescription. Please follow your doctor or pharmacist.")}</p></body></html>')

def html_to_pdf(page_html):
    buf = io.BytesIO(); w = pymupdf.DocumentWriter(buf); story = pymupdf.Story(html=page_html); A4 = pymupdf.paper_rect("a4"); more = 1
    while more:
        dev = w.begin_page(A4); more, _ = story.place(A4 + (40, 36, -40, -50)); story.draw(dev); w.end_page()
    w.close(); doc = pymupdf.open("pdf", buf.getvalue())
    for i, pg in enumerate(doc, 1): pg.insert_text((40, 815), f"MediScreen  |  Page {i} of {len(doc)}  |  General guidance only, not a diagnosis", fontsize=7.5, color=(0.32, 0.4, 0.48))
    return doc.tobytes(deflate=True)
