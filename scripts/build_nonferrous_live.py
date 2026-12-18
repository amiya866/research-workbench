# -*- coding: utf-8 -*-
import datetime as dt
import json
import re
import sqlite3
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / 'nonferrous-weekly' / 'data' / 'live_charts.json'
DATA = BASE / 'data'
METALS = ('copper', 'aluminum', 'zinc', 'lead', 'tin', 'nickel')
MACRO_PANELS = {
    'core-01': ('美国增长、通胀与就业', [
        ('制造业与服务业PMI', [('EM_PMI', '制造业PMI'), ('EM_PMI_NM', '服务业PMI')], '2018-01-01'),
        ('CPI与核心CPI同比', [('CPIAUCSL_YOY', 'CPI同比'), ('CPILFESL_YOY', '核心CPI同比')], '2018-01-01'),
        ('非农就业月度变化', [('PAYEMS_CHG', '非农就业变化（千人）')], '2018-01-01'),
        ('失业率', [('UNRATE', '失业率（%）')], '2018-01-01')]),
    'core-02': ('美债收益率与期限结构', [
        ('美债收益率', [('DGS2', '2年'), ('DGS10', '10年'), ('DGS30', '30年')], '2023-01-01'),
        ('期限利差', [('T10Y2Y', '10年−2年'), ('T10Y3M', '10年−3个月')], '2023-01-01')]),
    'core-03': ('全球增长景气跟踪', [
        ('美国与中国景气', [('EM_PMI', '美国制造业PMI'), ('EM_PMI_NM', '美国服务业PMI'), ('EM_CN_PMI_MFG', '中国制造业PMI')], '2022-01-01')]),
    'core-04': ('中美通胀对照', [
        ('通胀同比', [('CPIAUCSL_YOY', '美国CPI'), ('CPILFESL_YOY', '美国核心CPI'), ('EM_CN_CPI_YOY', '中国CPI')], '2022-01-01')]),
    'core-05': ('纳指与美国信用压力', [
        ('纳斯达克综合指数', [('Y_IXIC', '纳斯达克综合指数')], '2021-01-01'),
        ('美国公司债利差', [('BAMLC0A1CAAA', 'AAA'), ('BAMLC0A4CBBB', 'BBB'), ('BAMLH0A0HYM2EY', '高收益债有效收益率')], '2021-01-01')]),
    'core-06': ('纳指与美国信用利差 · 近三年', [
        ('纳斯达克与SOX', [('Y_IXIC', '纳斯达克综合指数'), ('Y_SOX', '费城半导体指数')], '2023-01-01'),
        ('信用压力', [('BAMLC0A4CBBB', 'BBB利差'), ('BAMLH0A0HYM2EY', '高收益债有效收益率')], '2023-01-01')]),
}
METAL_PANELS = {
    'core-07': ('算力租赁、Token与半导体', 'tin', [
        'a_llm_token.png', 'a_dram.png', 'a_nand.png', 'a_nasdaq.png']),
    'copper-01': ('铜 · 库存、结构与持仓', 'copper', [
        'overview_global_stock', 'a10083949', 'FU00015680', 'a10134435',
        'overview_lme03', 'ID01030232', 'overview_domestic_premium', 'FU00017551']),
    'aluminum-01': ('铝 · 库存、结构、利润与氧化铝', 'aluminum', [
        'overview_global_stock', 'ID00188281', 'a10166772', 'ID00188307', 'ID00188313',
        'overview_lme03', 'FU00024308', 'a10016216', 'ID00188139']),
    'zinc-01': ('锌 · 库存、月差、升贴水与进口', 'zinc', [
        'overview_global_stock', 'ID00188293', 'ID00188329', 'FU00016165',
        'a10097491', 'ID02038785', 'FU00024317', 'ID01030236', 'ID01241108']),
    'lead-01': ('铅 · 库存、结构、矿端与产量', 'lead', [
        'overview_global_stock', 'ID00188315', 'FU00015325', 'a10134441',
        'overview_lme03', 'overview_domestic_premium', 'a10127385', 'a10127388', 'ID01001562']),
    'tin-01': ('锡 · 库存、结构、升贴水与供应', 'tin', [
        'i_global.png', 'i_lme.png', 'i_shfed.png', 'i_smm.png', 'p_lme03.png', 'p_basis.png',
        'p_prem.png', 't_pnl2.png', 's_tc.png', 's_output.png']),
    'nickel-01': ('镍 · 库存、结构、硫磺与成本', 'nickel', [
        'overview_global_stock', 'inventory_lme', 'inventory_shfe', 'inventory_social',
        'lme03', 'import_profit', 'premium_jinchuan', 'sulfate_price', 'cost_npi_profit', 'sulfur_cif']),
}
TIN_TITLES = {
    'i_global.png': '全球显性库存', 'i_lme.png': 'LME锡库存', 'i_shfed.png': 'SHFE锡库存（日度）',
    'i_smm.png': '锡锭社会库存', 'p_lme03.png': 'LME锡0-3升贴水', 'p_basis.png': '锡现货基差',
    'p_prem.png': '锡现货升贴水', 't_pnl2.png': '锡进口盈亏与沪伦比值', 's_tc.png': '锡精矿加工费',
    's_output.png': '国内精炼锡产量', 'a_llm_token.png': '全市场平均Token价格',
    'a_dram.png': 'DRAM价格', 'a_nand.png': 'NAND价格', 'a_nasdaq.png': '纳斯达克指数',
}
CFTC_PANELS = {
    'appendix-01': ('COMEX铜非商业净持仓', 'CFTC_HG_NET'),
    'appendix-02': ('COMEX黄金非商业净持仓', 'CFTC_GC_NET'),
    'appendix-03': ('COMEX白银非商业净持仓', 'CFTC_SI_NET'),
    'appendix-04': ('NYMEX铂金非商业净持仓', 'CFTC_PL_NET'),
    'appendix-05': ('NYMEX钯金非商业净持仓', 'CFTC_PA_NET'),
    'appendix-06': ('10年美债非商业净持仓', 'CFTC_TY_NET'),
    'appendix-07': ('美元指数非商业净持仓', 'CFTC_DX_NET'),
}


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def load_macro():
    text = (DATA / 'chart_series.js').read_text(encoding='utf-8')
    return json.loads(text[text.index('{'):text.rindex('}') + 1])


def load_weekly(metal):
    text = (BASE / (metal + '-weekly') / 'index.html').read_text(encoding='utf-8')
    if metal == 'nickel':
        match = re.search(r'const DATA=(\{.*?\});const charts=', text, re.S)
        if not match:
            raise RuntimeError('镍周报数据块缺失')
        return json.loads(match.group(1))['charts']
    match = re.search(r'const charts=(\{.*?\});document\.querySelectorAll', text, re.S)
    if not match:
        raise RuntimeError(metal + ' 周报图表数据块缺失')
    return json.loads(match.group(1))


def freshness(metal):
    path = DATA / (metal + '_weekly_freshness.json')
    if not path.exists():
        return {}, None
    payload = read_json(path)
    rows = {row['key']: row for row in payload.get('rows', []) if row.get('key')}
    return rows, payload.get('asof')


def clean_chart(chart, title, unit=''):
    labels = chart.get('labels') or []
    datasets = []
    for dataset in chart.get('datasets') or []:
        values = dataset.get('data') or []
        if any(value is not None for value in values):
            datasets.append({'label': str(dataset.get('label') or title), 'data': values})
    if not labels or not datasets:
        raise RuntimeError(title + ' 无有效序列')
    latest = ''
    year_datasets = [d for d in datasets if re.search(r'20\d{2}', d['label'])]
    candidates = year_datasets[-1:] or datasets[-1:]
    for dataset in candidates:
        for label, value in reversed(list(zip(labels, dataset['data']))):
            if value is None:
                continue
            if re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(label)):
                latest = str(label)
            elif re.fullmatch(r'\d{2}-\d{2}', str(label)):
                year = re.search(r'20\d{2}', dataset['label'])
                if year:
                    latest = year.group() + '-' + str(label)
            if latest:
                break
        if latest:
            break
    if len(labels) > 120:
        indices = sorted({round(i * (len(labels) - 1) / 119) for i in range(120)})
        labels = [labels[i] for i in indices]
        for dataset in datasets:
            dataset['data'] = [dataset['data'][i] if i < len(dataset['data']) else None for i in indices]
    return {'title': title, 'unit': unit, 'labels': labels, 'datasets': datasets, 'latest': latest}


def raw_chart(macro, title, specs, cutoff):
    labels = sorted({point[0] for key, _name in specs for point in macro.get(key, []) if point[0] >= cutoff})
    datasets = []
    for key, name in specs:
        points = {point[0]: point[1] for point in macro.get(key, []) if point[0] >= cutoff}
        if not points:
            raise RuntimeError(key + ' 宏观序列缺失')
        datasets.append({'label': name, 'data': [points.get(label) for label in labels]})
    return clean_chart({'labels': labels, 'datasets': datasets}, title)


def sulfur_chart():
    con = sqlite3.connect(r'D:\Kimi\smm_mirror\smm_mirror.db')
    try:
        rows = con.execute("SELECT date,avg FROM hq_price WHERE item_id='202503120001' ORDER BY date").fetchall()
    finally:
        con.close()
    return clean_chart({'labels': [row[0] for row in rows],
                        'datasets': [{'label': 'CIF印尼硫磺', 'data': [row[1] for row in rows]}]},
                       'CIF印尼硫磺', '美元/吨')


def build_live_data():
    macro = load_macro()
    weekly = {metal: load_weekly(metal) for metal in METALS}
    metadata = {metal: freshness(metal) for metal in METALS}
    sulfur = sulfur_chart()
    weekly['nickel']['sulfur_cif'] = {
        'labels': sulfur['labels'],
        'datasets': [{'label': 'CIF印尼硫磺', 'data': sulfur['datasets'][0]['data']}],
    }
    panels = {}
    for key, (title, chart_specs) in MACRO_PANELS.items():
        charts = [raw_chart(macro, chart_title, specs, cutoff) for chart_title, specs, cutoff in chart_specs]
        panels[key] = {'title': title, 'charts': charts,
                       'latest': max(chart['latest'] for chart in charts)}
    for key, (title, metal, chart_keys) in METAL_PANELS.items():
        meta, asof = metadata[metal]
        charts = []
        for chart_key in chart_keys:
            row = meta.get(chart_key, {})
            chart_title = row.get('name') or TIN_TITLES.get(chart_key) or chart_key
            charts.append(clean_chart(weekly[metal][chart_key], chart_title, row.get('unit') or ''))
        panels[key] = {'title': title, 'charts': charts,
                       'latest': asof or max(chart['latest'] for chart in charts)}
    for key, (title, series_key) in CFTC_PANELS.items():
        chart = raw_chart(macro, title, [(series_key, '非商业净持仓（手）')], '2023-01-01')
        panels[key] = {'title': title + ' · CFTC周度', 'charts': [chart], 'latest': chart['latest']}
    previous = read_json(OUT) if OUT.exists() else {'panels': {}}
    recovered = []
    for key in set(previous.get('panels', {})) | set(panels):
        if key not in panels and key in previous['panels']:
            panels[key] = previous['panels'][key]
            recovered.append(key)
    expected = set(MACRO_PANELS) | set(METAL_PANELS) | set(CFTC_PANELS)
    if set(panels) != expected:
        raise RuntimeError('动态图位数量或名称异常')
    latest = max(panel['latest'] for panel in panels.values() if panel.get('latest'))
    payload = {'built_at': dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
               'latest': latest, 'panels': panels, 'recovered': recovered,
               'sources': '整合研究站宏观序列、六品种周报、SMM hq、CFTC COT'}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    temporary = OUT.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    temporary.replace(OUT)
    print('有色汇总动态图数据：%d 图位，%d 张实时图，最新 %s' %
          (len(panels), sum(len(panel['charts']) for panel in panels.values()), latest))
    if recovered:
        print('保留上一成功版图位：' + ', '.join(recovered))


if __name__ == '__main__':
    build_live_data()
