"""Printable documents (PDF and HTML) for care plans and medicine plans."""
import io, html, pymupdf

def doc_html(title, who, sections, t=lambda s: s, lang="en", rtl=False):
    """sections: list of (heading, 'p'|'ul', [strings]). Returns a full HTML document (also used for the PDF)."""
    e = lambda s: html.escape(t(str(s)))
    body = "".join(f"<h2>{e(h)}</h2>" + ("<ul>" + "".join(f"<li>{e(x)}</li>" for x in xs) + "</ul>" if k == "ul" else "".join(f"<p>{e(x)}</p>" for x in xs)) for h, k, xs in sections)
    css = ("body{font-family:sans-serif;color:#0A2A4A;font-size:10pt} h1{font-size:19pt;margin:0;color:#FFFFFF} h2{font-size:12pt;color:#0A6CD1;margin-top:13pt;margin-bottom:3pt}"
           ".band{background-color:#0A2A4A;color:#FFFFFF;padding:10pt} .small{font-size:8.5pt;color:#51677A} li{margin-bottom:3pt}")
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
