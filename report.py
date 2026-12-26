"""Local shop overview with printable sheet maps and full scale vector links."""
import html
from pathlib import Path

def write_overview(folder,pages,w,h,t,notes,operations):
    out=['''<!doctype html><meta charset="utf-8"><title>CarveLink | Sheet plan</title>
<style>body{font:16px/1.55 Segoe UI,sans-serif;color:#173842;background:#f3f2ed;margin:auto;max-width:1050px;padding:36px}
h1{letter-spacing:-1px;font-weight:600}h2{margin:0 0 12px}b,a{color:#086354}header{border-bottom:3px solid #086354}
section{display:grid;grid-template-columns:40% 1fr;gap:4%;margin:30px 0;background:white;padding:24px;break-inside:avoid}
svg{max-height:70vh;width:100%}table{width:100%;border-collapse:collapse;text-align:left}td,th{border-bottom:1px solid #ddd;padding:5px}
p{white-space:pre-line}small{letter-spacing:2px}a{margin-right:18px}@media(max-width:660px){section{display:block}}@media print{section{break-before:page}body{padding:0}a{display:none}}</style>
<header><small>CARVELINK &nbsp; / &nbsp; SHOP DRAWING</small><h1>Sheet layout and cutting schedule</h1></header>''']
    count=sum(m["op"]=="PROFILE_OUTSIDE" for page in operations for m in page)
    out.append(f'<h2>{count} parts &nbsp; / &nbsp; {len(pages)} sheets &nbsp; / &nbsp; {w:g} × {h:g} × {t:g} in</h2>')
    out.append('<a href="parts.csv">Cut list</a><a href="operations.csv">Operations</a><a href="assembly.txt">Build notes</a>')
    out.append('<p>'+html.escape(notes)+'</p><p>Check stock, datum and clearance before calculating toolpaths. Dimensions are in inches. Numbers refer to parts on each sheet.</p>')
    for i,page in enumerate(pages,1):
        cells=[]
        out.append(f'<section><svg viewBox="0 0 {w} {h}"><rect width="{w}" height="{h}" fill="#fcfaf4" stroke="#294f53" stroke-width=".23"/>')
        for j,(name,pts) in enumerate(page,1):
            x,y=zip(*pts)
            a,b=max(x)-min(x),max(y)-min(y)
            m=operations[i-1][j-1]
            text=html.escape(name)+" / "+m["op"]
            if "depth" in m: text+=f" ({m['depth']:.4f} in deep)"
            cells.append(f'<tr><td>{j}<td>{text}<td>{a:.5g} × {b:.5g}')
            coords=" ".join(f"{x},{h-y}" for x,y in pts)
            color=['#e3d0a9','#c1ddd4','#b8d3df','#f1c8a3'][j%4]
            if m["op"]!="PROFILE_OUTSIDE": continue
            size=min(a*.35,b*.5,w*.05)
            out.append(f'<polygon points="{coords}" stroke="#335858" fill="{color}" stroke-width=".025"><title>{text}</title></polygon>')
            out.append(f'<text x="{min(x)+a/2}" y="{h-min(y)-b/2}" text-anchor="middle" dominant-baseline="central" font-size="{size}" fill="#173842">{j}</text>')
        out.append(f'</svg><div><h2>Sheet {i:02}</h2><a href="{i}.dxf">DXF</a><a href="{i}.svg">SVG</a><table><tr><th>No.<th>Part<th>Bounds</tr>'+''.join(cells)+'</table></div></section>')
    (folder/"overview.html").write_text("".join(out),encoding="utf-8")
