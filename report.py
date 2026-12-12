import json
from html import escape


def render(data, image, points, hits):
    p, s = data["profile"], data["summary"]
    dots = [[(round(x, 2), round(y, 2), 0 if j == i else 1 if j < 0 else 2)
             for (x, y), j in zip(row, hits[i], strict=True)] for i, row in enumerate(points)]
    rows = []
    for rank, c in enumerate(sorted(data["controls"], key=lambda x: -x["friction"]), 1):
        gap = "—" if c["gap"] is None else f'{c["gap"]:.1f}'
        ratio = "待核" if c["contrast"] is None else f'{c["contrast"]:.2f} ∶ 1'
        w, h = c["box"][2:]
        rows.append(f"""<tr><td>{rank:02}</td><td><button data-id="{c['id']}">{escape(c['name'])}</button></td>
        <td><b>{c['friction']:.1f}</b></td><td>{c['miss_rate']:.1%}</td><td>{c['wrong_neighbor_rate']:.1%}</td>
        <td class="{'risk' if c['small'] else ''}">{w:g} × {h:g}</td>
        <td class="{'risk' if c['crowded'] else ''}">{gap}</td>
        <td class="{'risk' if c['low'] else ''}">{ratio}　{'待核' if c['contrast'] is None else '偏低' if c['low'] else '通过'}</td></tr>""")
    return f"""<!doctype html><html lang="zh"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AgeUI-Sim · {escape(data['page'])}</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f5f6f2;color:#173336;font:15px/1.6 'Microsoft YaHei',sans-serif}}
main{{max-width:1064px;padding:32px;margin:auto}}header,nav,.stats{{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}}
header{{border-bottom:1px solid #bccac5;padding-bottom:12px}}header b{{letter-spacing:2px}}
h1{{margin:24px 0 16px;font-size:30px}}h2{{font-size:20px;margin:0}}nav{{margin:32px 0 12px}}
.stats{{padding:18px 26px;background:#103f3e;color:#e4f4ef;border-radius:12px}}
strong{{display:block;font:600 30px/1.35 system-ui;font-variant-numeric:tabular-nums;color:white}}
figure{{position:relative;margin:0}}img,canvas{{width:100%;display:block;border-radius:10px}}canvas{{position:absolute;inset:0}}
button{{background:white;color:#145f5a;padding:5px 10px;border:1px solid #ccd9d3;border-radius:6px;cursor:pointer;font:inherit}}
button:hover,button[aria-pressed=true]{{color:white;background:#16675f}}
section{{overflow:auto;border-radius:10px}}table{{border-collapse:collapse;width:100%;white-space:nowrap;background:white;font-variant-numeric:tabular-nums;text-align:right}}
td,th{{padding:10px 14px;border-bottom:1px solid #e4ece9}}td:first-child,td:nth-child(2),th:nth-child(2){{text-align:left}}
th{{background:#e2ebe6}}.risk{{color:#a3351a}}p,small{{color:#49625f;font-size:14px}}
</style><main>
<header><b>AGEUI / SIM</b><span>{escape(data['page'])}　 ·　种子 {p['seed']}　 ·　{p['hz_min']}–{p['hz_max']} Hz</span></header>
<h1>点击摩擦体检</h1>
<div class="stats"><div>控件 × 每项点击<strong>{len(points)} × {p['trials']}</strong></div>
<div>漏点率<strong>{s['miss_rate']:.2%}</strong></div>
<div>误触率<strong>{s['wrong_neighbor_rate']:.2%}</strong></div>
<div>平均摩擦分 / 100<strong>{s['friction']:.2f}</strong></div></div>
<nav><h2 id="title">全部落点</h2><span><b style="color:#00776c">● 命中</b>　<b style="color:#975200">● 落空</b>　<b style="color:#bf1745">● 误触</b></span>
<div><button id="all">全部控件</button> <button id="toggle">隐藏落点</button></div></nav>
<figure><img alt="离线页面截图" src="data:image/png;base64,{image}"><canvas width="1000" height="{data['height']}"></canvas></figure>
<nav><h2>控件摩擦排行</h2><small>点击控件名可单独查看落点，颜色越深表示落点越集中。</small></nav>
<section><table><thead><tr><th>序</th><th>控件</th><th>摩擦分</th><th>漏点率</th><th>误触率</th><th>热区 px</th><th>间距 px</th><th>WCAG 文本对比度</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></section>
<p>漏点 {s['misses']} 次，其中误触其他控件 {s['wrong']} 次。摩擦分越高越难操作，误触额外计一次，另计热区和对比度惩罚。</p>
<p>标红条件为任一边小于 44 CSS px、最近边距不足 8 CSS px，或文本对比度低于普通字 4.5 ∶ 1、大字 3 ∶ 1。尺寸与间距采用项目阈值。</p>
</main><script>
const dots={json.dumps(dots,separators=(',',':'))},canvas=document.querySelector('canvas'),ctx=canvas.getContext('2d')
const toggle=document.querySelector('#toggle'),buttons=document.querySelectorAll('[data-id]')
function show(on){{canvas.style.visibility=on?'visible':'hidden';toggle.textContent=on?'隐藏落点':'显示落点'}}
function draw(id=-1,label='全部落点'){{
 show(true)
 document.querySelector('#title').textContent=label
 buttons.forEach(b=>b.setAttribute('aria-pressed',+b.dataset.id===id))
 ctx.clearRect(0,0,canvas.width,canvas.height)
 for(let k=0;k<3;k++){{
  ctx.fillStyle=['#008e8045','#f59500a0','#e70049ef'][k]
  dots.forEach((row,i)=>{{if(id<0||id===i)for(const [x,y,t] of row)if(t===k){{
    ctx.beginPath();ctx.arc(x,y,k===2?2.6:1.7,0,2*Math.PI);ctx.fill()
  }}}})
 }}
}}
buttons.forEach(b=>b.onclick=()=>{{draw(+b.dataset.id,b.textContent);canvas.scrollIntoView({{block:'center'}})}})
document.querySelector('#all').onclick=()=>draw()
toggle.onclick=()=>show(canvas.style.visibility==='hidden')
draw()
</script></html>"""
