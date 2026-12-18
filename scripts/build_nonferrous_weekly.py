# -*- coding: utf-8 -*-
import argparse
import html
import json
import re
import shutil
from pathlib import Path
from zipfile import ZipFile

from lxml import etree

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / 'nonferrous-weekly'
DEFAULT_SOURCE = Path(r'D:\Kimi\锡年报_冬隐归途焰烬曙明\有色周报_20261215_配图更新版.docx')
NS = {
    'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'wp': 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing',
}
METALS = {'铜': 'copper', '铝': 'aluminum', '锌': 'zinc', '铅': 'lead', '锡': 'tin', '镍': 'nickel'}
WEEKLY = {
    '铜': ('copper-weekly', '铜'), '铝': ('aluminum-weekly', '铝'),
    '锌': ('zinc-weekly', '锌'), '铅': ('lead-weekly', '铅'),
    '锡': ('tin-weekly', '锡'), '镍': ('nickel-weekly', '镍'),
}
VIEW_DEFAULTS = {
    'core': ('偏空', '未来一个季度有色供需季节性走弱，做空仍为中期阻力更小的方向。'),
    'copper': ('偏空', '格局性看空；第一目标已兑现，第二目标看 10000 美元/8 万元人民币。'),
    'aluminum': ('套利观察', '关注内外反套的建仓机会。'),
    'zinc': ('套利观察', '考虑明年滚动 borrow 伦锌。'),
    'lead': ('震荡', '短期偏震荡，交易价值弱。'),
    'tin': ('偏空', '关注云锡套保交仓、RKAB 配额与印尼出口变化。'),
    'nickel': ('偏空', '关注配额、LME 仓单注册和成本下探。'),
}
CSS = r'''
:root{--bg:#f2efeb;--paper:#fffdf9;--ink:#25282c;--muted:#77736d;--line:#d9d4cb;--navy:#183b4e;--gold:#9c762c;--soft:#eee8dc;--red:#b34d46;--green:#16836f}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.85 Inter,"Microsoft YaHei",system-ui,sans-serif}a{color:var(--navy);text-decoration:none}a:hover{text-decoration:underline}.shell{max-width:1440px;margin:auto;padding:22px}.topbar{display:flex;justify-content:space-between;gap:24px;align-items:flex-end;padding:28px 30px;background:var(--paper);border:1px solid var(--line);border-top:4px solid var(--navy)}.eyebrow{font:11px Consolas,monospace;letter-spacing:.16em;color:var(--gold)}h1{font-family:Georgia,"Noto Serif SC",serif;font-size:clamp(32px,4vw,48px);margin:7px 0 10px;line-height:1.15}h1 span{color:var(--gold)}.subtitle{color:var(--muted);max-width:850px}.stamp{text-align:right;color:var(--muted);font-size:12px;white-space:nowrap}.stamp b{display:block;color:var(--navy);font-size:18px}.downloads{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}.downloads a,.metal-link{display:inline-block;padding:5px 10px;border:1px solid var(--line);background:var(--paper);font-size:12px}.nav{display:flex;gap:6px;flex-wrap:wrap;margin:12px 0 18px}.nav a{padding:6px 11px;border:1px solid var(--line);background:var(--paper);font-size:13px}.nav a.active{background:var(--navy);color:#fff}.section-nav{position:sticky;top:0;z-index:5;display:flex;gap:4px;flex-wrap:wrap;padding:9px;background:#f2efebeF;border:1px solid var(--line);backdrop-filter:blur(8px);margin-bottom:16px}.section-nav a{padding:4px 12px;font-size:12px}.section-nav a:hover{background:var(--soft);text-decoration:none}.card{scroll-margin-top:62px;background:var(--paper);border:1px solid var(--line);padding:24px 26px;margin-bottom:16px}.card-head{display:flex;justify-content:space-between;gap:16px;align-items:center;border-bottom:1px solid var(--line);padding-bottom:10px;margin-bottom:16px}.card h2{font-family:Georgia,"Noto Serif SC",serif;color:var(--navy);font-size:25px;margin:0}.card h2 small{font:11px Consolas,monospace;color:var(--gold);letter-spacing:.12em;margin-left:10px}.card p{margin:9px 0;line-height:1.9}.core-card{border-left:4px solid var(--gold)}.core-card p{padding-left:14px;border-left:2px solid var(--soft)}.core-edit-note{display:flex;justify-content:space-between;gap:12px;align-items:center;color:var(--muted);font-size:12px;margin-bottom:8px}.core-edit-note button{border:1px solid var(--line);background:var(--paper);color:var(--navy);padding:4px 9px;cursor:pointer}.core-narrative{min-height:220px;padding:10px;border:1px dashed var(--line);outline:none}.core-narrative:focus{border-color:var(--gold);background:#fff}.live-block{margin:18px 0 8px}.live-heading{display:flex;justify-content:space-between;gap:12px;align-items:center;margin-bottom:8px;color:var(--navy);font-weight:700}.live-heading span{font-size:11px;color:var(--green);font-weight:400}.live-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.live-panel[data-live^="appendix"] .live-grid{grid-template-columns:1fr}.live-chart{min-width:0;border:1px solid var(--line);background:#fff;padding:12px}.live-chart-head{display:flex;justify-content:space-between;gap:10px;align-items:flex-start;min-height:42px}.live-chart h3{font-family:inherit;color:var(--navy);font-size:14px;margin:0}.live-chart-head span{color:var(--muted);font-size:10px;white-space:nowrap}.live-canvas{height:255px;position:relative}.live-error{padding:18px;border:1px solid var(--line);color:var(--red);background:#fff}.archive{margin:8px 0 4px;border-top:1px dashed var(--line);padding-top:8px}.archive>summary{cursor:pointer;color:var(--muted);font-size:12px}.figure-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:16px 0 4px}.figure-grid.single{grid-template-columns:1fr}.figure{margin:0;min-width:0}.image-button{display:block;width:100%;padding:0;border:1px solid var(--line);background:#fff;cursor:zoom-in;overflow:hidden}.image-button img{display:block;width:100%;height:auto}.image-button:hover{border-color:var(--gold)}figcaption{padding:5px 2px;color:var(--muted);font-size:11px}.view-actions{display:flex;gap:7px;flex-wrap:wrap}.view-actions button,.view-reset{border:1px solid var(--line);background:var(--paper);color:var(--navy);padding:5px 10px;cursor:pointer}.view-actions button:hover,.view-reset:hover{border-color:var(--gold)}.view-note{color:var(--muted);font-size:12px;margin:10px 0}.view-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.view-card{border:1px solid var(--line);background:#fff;padding:14px;min-width:0}.view-card:first-child{grid-column:1/-1}.view-card-head{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:8px}.view-card h3{margin:0;color:var(--navy);font-size:17px}.view-card label{display:block;color:var(--muted);font-size:11px;margin:8px 0 3px}.view-card select,.view-card textarea{width:100%;border:1px solid var(--line);background:var(--paper);color:var(--ink);padding:7px;font:inherit}.view-card textarea{resize:vertical;min-height:88px;line-height:1.65}.view-card textarea.strategy{min-height:58px}.view-card textarea.invalid{min-height:48px}.view-card select{max-width:180px}.view-save-status{font-size:11px;color:var(--green);margin-left:auto}.view-import{display:none}.footer{display:flex;justify-content:space-between;gap:16px;color:var(--muted);border-top:1px solid var(--line);padding:18px 2px;font-size:11px}dialog{width:min(96vw,1500px);max-height:94vh;padding:12px;border:1px solid var(--line);background:var(--paper)}dialog::backdrop{background:#16140fcc}dialog img{display:block;max-width:100%;height:auto;margin:auto}.dialog-close{position:sticky;float:right;top:0;border:1px solid var(--line);background:var(--paper);color:var(--navy);padding:5px 11px;cursor:pointer;z-index:2}
@media(max-width:820px){.shell{padding:10px}.topbar{flex-direction:column;align-items:flex-start;padding:20px}.stamp{text-align:left;white-space:normal}.card{padding:18px 15px}.card-head{align-items:flex-start;flex-direction:column}.figure-grid,.live-grid,.view-grid{grid-template-columns:1fr}.section-nav{flex-wrap:nowrap;overflow-x:auto}.section-nav a{flex:0 0 auto}.footer{flex-direction:column}}
@media print{body{background:#fff}.shell{max-width:none;padding:0}.nav,.section-nav,.downloads,.metal-link,.dialog-close{display:none}.topbar,.card{break-inside:avoid;box-shadow:none}.card{padding:16px}.image-button{break-inside:avoid}}
'''


def esc(value):
    return html.escape(str(value), quote=True)


def read_document(source):
    with ZipFile(source) as archive:
        root = etree.fromstring(archive.read('word/document.xml'))
        relroot = etree.fromstring(archive.read('word/_rels/document.xml.rels'))
        rels = {rel.get('Id'): rel.get('Target') for rel in relroot}
        paragraphs = []
        for para in root.xpath('//w:body/w:p', namespaces=NS):
            text = ''.join(para.xpath('.//w:t/text()', namespaces=NS)).strip()
            drawings = []
            for drawing in para.xpath('.//w:drawing', namespaces=NS):
                blips = drawing.xpath('.//a:blip', namespaces=NS)
                if not blips:
                    continue
                rid = blips[0].get('{%s}embed' % NS['r'])
                target = rels.get(rid)
                if not target:
                    continue
                src = drawing.xpath('.//a:srcRect', namespaces=NS)
                crop = {key: int(src[0].get(key, '0')) for key in ('l', 't', 'r', 'b')} if src else {}
                drawings.append({'target': target, 'crop': crop,
                                 'bytes': archive.read('word/' + target)})
            if text or drawings:
                paragraphs.append({'text': text, 'drawings': drawings})
    return paragraphs


def parse_content(paragraphs):
    title = next(item['text'] for item in paragraphs if item['text'])
    match = re.search(r'(20\d{2})[/-](\d{1,2})[/-](\d{1,2})', title)
    if not match:
        raise RuntimeError('周报标题缺少日期')
    report_date = '%s-%02d-%02d' % (match.group(1), int(match.group(2)), int(match.group(3)))
    sections = {'core': {'name': '核心矛盾', 'items': [], 'images': 0}}
    for name, code in METALS.items():
        sections[code] = {'name': name, 'items': [], 'images': 0}
    sections['appendix'] = {'name': '附录 · 数据图表', 'items': [], 'images': 0}
    current = 'core'
    for item in paragraphs:
        text = item['text']
        if text == title or text.rstrip('：:') == '核心矛盾':
            continue
        heading = text.rstrip('：:')
        if heading in METALS:
            current = METALS[heading]
            continue
        if current == 'nickel' and not text and item['drawings'] and sections[current]['images']:
            current = 'appendix'
        if text:
            sections[current]['items'].append({'type': 'text', 'text': text})
        if item['drawings']:
            group = []
            for _drawing in item['drawings']:
                sections[current]['images'] += 1
                filename = '%s-%02d.png' % (current, sections[current]['images'])
                group.append({'src': 'assets/' + filename,
                              'alt': sections[current]['name'] + '配图 %d' % sections[current]['images']})
            sections[current]['items'].append({'type': 'figures', 'figures': group})
    return title, report_date, sections


def render_figures(item):
    parts = []
    for figure in item['figures']:
        group = Path(figure['src']).stem
        parts.append('<div class="live-block"><div class="live-heading">自动更新图表<span>随本站数据管线刷新</span></div>'
                     '<div class="live-panel" data-live="%s"><div class="live-error">实时图表加载中…</div></div></div>'
                     % esc(group))
    return ''.join(parts)


def render_section(code, section, index):
    body = []
    if code == 'core':
        narrative = ''.join('<p>%s</p>' % esc(item['text']) for item in section['items'] if item['type'] == 'text')
        body.append('<div class="core-edit-note">正文可直接点击编辑，自动保存到本机并与观点工作台同步。<button id="resetCoreNarrative" type="button">恢复原文</button></div>'
                    '<div class="core-narrative" id="coreNarrative" contenteditable="true" spellcheck="false">%s</div>' % narrative)
    for item in section['items']:
        if item['type'] == 'text':
            if code != 'core':
                body.append('<p>%s</p>' % esc(item['text']))
        else:
            body.append(render_figures(item))
    link = ''
    if section['name'] in WEEKLY:
        path, name = WEEKLY[section['name']]
        link = '<a class="metal-link" href="../%s/#sumsec">进入%s品种周报 →</a>' % (path, name)
    return ('<section class="card%s" id="%s"><div class="card-head"><h2>%02d · %s<small>%s</small></h2>%s</div>%s</section>'
            % (' core-card' if code == 'core' else '', code, index, esc(section['name']),
               code.upper(), link, ''.join(body)))


def write_viewpoints(report_date, sections):
    items = []
    for code, section in sections.items():
        if code == 'appendix':
            continue
        direction, strategy = VIEW_DEFAULTS[code]
        items.append({'key': code, 'name': section['name'], 'direction': direction,
                      'view': '\n'.join(item['text'] for item in section['items'] if item['type'] == 'text'),
                      'strategy': strategy, 'invalid': ''})
    override_path = OUT / 'data' / 'view_overrides.json'
    if override_path.exists():
        overrides = json.loads(override_path.read_text(encoding='utf-8')).get('items', {})
        for item in items:
            values = overrides.get(item['key'], {})
            for field in ('direction', 'view', 'strategy', 'invalid'):
                if field in values:
                    item[field] = values[field]
    payload = {'report_date': report_date, 'items': items}
    (OUT / 'data').mkdir(exist_ok=True)
    temporary = OUT / 'data' / 'viewpoints.json.tmp'
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(OUT / 'data' / 'viewpoints.json')


def build(source, pdf=None):
    OUT.mkdir(parents=True, exist_ok=True)
    template = BASE / 'scripts' / 'templates' / 'nonferrous-weekly'
    shutil.copyfile(template / 'live.js', OUT / 'live.js')
    shutil.copyfile(template / 'views.js', OUT / 'views.js')
    (OUT / 'lib').mkdir(exist_ok=True)
    shutil.copyfile(BASE / 'copper-weekly' / 'lib' / 'chart.min.js', OUT / 'lib' / 'chart.min.js')
    paragraphs = read_document(source)
    title, report_date, sections = parse_content(paragraphs)
    write_viewpoints(report_date, sections)
    image_count = sum(section['images'] for section in sections.values())
    if image_count != 20:
        raise RuntimeError('配图数量异常：%d，应为 20' % image_count)
    document_name = '有色周报_%s.docx' % report_date.replace('-', '')
    shutil.copyfile(source, OUT / document_name)
    pdf_link = ''
    if pdf:
        pdf_name = '有色周报_%s.pdf' % report_date.replace('-', '')
        if pdf.resolve() != (OUT / pdf_name).resolve():
            shutil.copyfile(pdf, OUT / pdf_name)
        pdf_link = '<a href="%s" target="_blank" rel="noopener">PDF 原版 ↗</a>' % esc(pdf_name)
    metal_nav = ''.join('<a href="../%s/#sumsec">%s</a>' % (path, name) for path, name in WEEKLY.values())
    local_nav = '<a href="#viewpoints">观点编辑</a>' + ''.join('<a href="#%s">%s</a>' % (code, esc(section['name']))
                        for code, section in sections.items() if section['items'])
    content = ''.join(render_section(code, section, index) for index, (code, section) in enumerate(sections.items(), 1)
                      if section['items'])
    page = '''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#f2efeb"><title>有色汇总周报 · __DATE__</title><style>__CSS__</style></head><body><div class="shell">
<header class="topbar"><div><div class="eyebrow">NONFERROUS WEEKLY · MACRO / FUNDAMENTALS / STRATEGY</div><h1>研究周报 <span>有色汇总</span></h1><div class="subtitle">核心矛盾与铜、铝、锌、铅、锡、镍六品种观点，完整收录本期原文，__COUNT__ 个图位已接入自动更新数据，本页为后续动态母版。</div><div class="downloads"><a href="__DOCX__" download>下载 Word 原文 ↓</a>__PDF__<a href="../index.html">返回整合研究站 →</a></div></div><div class="stamp">报告日期<b>__DATE__</b><span id="liveStamp">动态图表数据读取中…</span></div></header>
<nav class="nav" aria-label="研究周报导航"><a class="active" href="./">有色汇总</a>__METAL_NAV__<a href="../arbitrage-weekly/">套利周报</a></nav><nav class="section-nav" aria-label="本期内容目录">__LOCAL_NAV__</nav><main><section class="card" id="viewpoints"><div class="card-head"><h2>观点工作台<small>EDITABLE VIEWS</small></h2><div class="view-actions"><button id="exportViews" type="button">导出观点</button><button id="importViews" type="button">导入观点</button><button id="resetViews" type="button">恢复默认</button><input class="view-import" id="viewFile" type="file" accept="application/json,.json"></div></div><p class="view-note">方向、核心观点、策略与失效条件均可编辑，输入后自动保存到本机；导出 JSON 可同步到其他设备。</p><div id="viewStatus" class="view-note">正在读取观点…</div><div class="view-grid" id="viewGrid"></div></section>__CONTENT__</main>
<footer class="footer"><span>来源：__SOURCE__ · 原文文字保留，图表由本站数据管线自动更新</span><span>研究资料，仅供内部研究参考</span></footer></div>
<script src="lib/chart.min.js"></script><script src="live.js"></script><script src="views.js"></script></body></html>'''
    replacements = {
        '__DATE__': esc(report_date), '__COUNT__': str(image_count), '__DOCX__': esc(document_name),
        '__PDF__': pdf_link, '__METAL_NAV__': metal_nav, '__LOCAL_NAV__': local_nav,
        '__CONTENT__': content, '__SOURCE__': esc(source.name), '__CSS__': CSS,
    }
    for key, value in replacements.items():
        page = page.replace(key, value)
    temporary = OUT / 'index.html.tmp'
    temporary.write_text(page, encoding='utf-8')
    temporary.replace(OUT / 'index.html')
    from build_nonferrous_live import build_live_data
    build_live_data()
    print('有色汇总周报已构建：%s，%d 个内容分区，%d 处配图' % (report_date, len(sections), image_count))
    print(OUT / 'index.html')


def main():
    parser = argparse.ArgumentParser(description='从 Word 构建有色汇总周报独立页面')
    parser.add_argument('--source', type=Path, default=DEFAULT_SOURCE)
    parser.add_argument('--pdf', type=Path)
    args = parser.parse_args()
    build(args.source, args.pdf)


if __name__ == '__main__':
    main()
