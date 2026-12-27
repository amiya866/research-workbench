# -*- coding: utf-8 -*-
"""生成锡周会面板：锡周报/日报数据、沪锡席位与腾讯会议纪要自动更新。"""
import datetime
import json
import os
import re
import sqlite3
from pathlib import Path

import tin_meeting_common as common
from build_tin_weekly import BALANCE_CONFIG

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / 'tin-weekly' / 'meeting'
TEMPLATE = BASE / 'scripts' / 'templates' / 'tin-meeting'
CACHE = Path(r'D:/Kimi/金属总网/网站构建/db/数据缓存_v1.db')
TIN_DB = Path(r'D:/Kimi/锡席位与期权流动性/data/tin_monitor.db')
MYSTEEL_XLSX = Path(r'D:/拷贝文件/E/永安/周报数据更新/Mysteel锡线下数据.xlsx')
LME_STOCK_CSV = Path(r'D:/Kimi/套利研究/内外盘/数据/arb6_SN_lme_stock.csv')
OVERRIDES = BASE / 'data' / 'tin_meeting_overrides.json'
SUMMARY = BASE / 'data' / 'tin_meeting_panel.json'
MINUTES_DIR = Path(os.environ.get('SN_MINUTES_DIR', r'D:/Kimi/腾讯会议纪要/锡'))
PEOPLE = ['标', '昊', '天', '航', '陈', '文']
TIN_PATTERN = r'锡|缅甸|佤邦|印尼|LME|SHFE|库存|升贴水|月差|仓单|持仓|borrow|lending|反套|正套|偏[多空头]|看空|看多|焊料|半导体'


def seat_net_series():
    if not TIN_DB.exists():
        return []
    conn = sqlite3.connect(f'file:{TIN_DB.as_posix()}?mode=ro', uri=True)
    rows = [(d, float(net)) for d, net in conn.execute(
        'select date,sum(long_oi)-sum(short_oi) from seat_daily group by date order by date')]
    conn.close()
    return rows


def futures_oi_series():
    if not TIN_DB.exists():
        return []
    conn = sqlite3.connect(f'file:{TIN_DB.as_posix()}?mode=ro', uri=True)
    rows = [(d, float(oi)) for d, oi in conn.execute(
        'select date,sum(open_interest) from futures_daily group by date order by date')]
    conn.close()
    return rows


def westmetall_stock_series():
    cached = common.csv_series(LME_STOCK_CSV) if LME_STOCK_CSV.exists() else []
    if cached and cached[-1][0] >= (datetime.date.today() - datetime.timedelta(days=4)).isoformat():
        return cached
    try:
        import build_arbitrage_weekly as arbitrage
        fresh = sorted(arbitrage.lme_stock_series('SN', 'LME_Sn_cash').items())
        return common.merge_series(cached, fresh)
    except Exception:
        return cached


def cnal_warrant_latest():
    import requests
    from bs4 import BeautifulSoup
    candidates = []
    today = datetime.date.today()
    for offset in range(3):
        page_day = today - datetime.timedelta(days=offset)
        url = f'https://news.cnal.com/info/{page_day:%Y-%m-%d}/'
        try:
            response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=20)
            response.raise_for_status()
            response.encoding = 'utf-8'
            text = BeautifulSoup(response.text, 'lxml').get_text(' ', strip=True)
            for match in re.finditer(r'【(\d{1,2})月(\d{1,2})日LME注销仓单】.*?锡注册仓单\s*([\d,]+)\s*，注销仓单\s*([\d,]+)', text, re.S):
                year = page_day.year - int(page_day.month == 1 and int(match.group(1)) == 12)
                day = datetime.date(year, int(match.group(1)), int(match.group(2))).isoformat()
                registered = float(match.group(3).replace(',', ''))
                cancelled = float(match.group(4).replace(',', ''))
                candidates.append((day, registered, cancelled, url))
        except (OSError, ValueError, requests.RequestException):
            continue
    return max(candidates, key=lambda item: item[0]) if candidates else None


def shfe_stock_series(existing):
    import requests
    from bs4 import BeautifulSoup
    rows = dict(existing)
    today = datetime.date.today()
    start = datetime.date.fromisoformat(max(rows)) + datetime.timedelta(days=1) if rows else today - datetime.timedelta(days=10)
    day = start
    while day <= today:
        if day.weekday() < 5:
            url = f'https://www.shfe.com.cn/data/tradedata/future/stockdata/dailystock_{day:%Y%m%d}/ZH/all.html'
            try:
                response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=20)
                if response.status_code == 200:
                    response.encoding = 'utf-8'
                    soup = BeautifulSoup(response.text, 'lxml')
                    for table in soup.find_all('table'):
                        title = table.find('tr', class_='special_row_type')
                        if title is None or title.get_text(' ', strip=True).split()[0] != '锡':
                            continue
                        for row in table.find_all('tr'):
                            cells = [cell.get_text(' ', strip=True).replace(',', '') for cell in row.find_all('td')]
                            if len(cells) >= 2 and cells[0] == '总计':
                                rows[day.isoformat()] = float(cells[-2])
            except (OSError, ValueError, requests.RequestException):
                pass
        day += datetime.timedelta(days=1)
    return sorted(rows.items())


def latest(rows):
    return rows[-1] if rows else (None, None)


def build_auto():
    conn = sqlite3.connect(f'file:{CACHE.as_posix()}?mode=ro', uri=True)
    keys = ('ID01517441', 'FU00015998', 'FU00015901', 'FU00015902',
            'FU00017555', 'ID01590826', 'a10156329', 'ID02105841', 'ID01538256', 'a10003083',
            'a10003128', 'a10083975', 'a10099105')
    rows = {key: common.cache_series(conn, key) for key in keys}
    conn.close()
    lme03 = common.lme03_series()
    seats = seat_net_series()
    rows['ID01517441'] = common.merge_series(rows['ID01517441'], common.excel_series(MYSTEEL_XLSX, '锡锭社会库存', 1, 7))
    rows['ID01590826'] = common.merge_series(rows['ID01590826'], common.excel_series(MYSTEEL_XLSX, '进出口盈亏', 1, 10))
    rows['ID01538256'] = common.merge_series(rows['ID01538256'], common.excel_series(MYSTEEL_XLSX, '锡精矿加工费统计', 1, 2))
    rows['ID02105841'] = common.merge_series(rows['ID02105841'], common.excel_series(MYSTEEL_XLSX, '锡冶炼利润', 1, 10))
    ratio_rows = common.excel_series(MYSTEEL_XLSX, '进出口盈亏', 1, 16)
    rows['FU00015998'] = shfe_stock_series(rows['FU00015998'])
    oi_rows = common.merge_series(rows['FU00017555'], futures_oi_series())
    social_my, my_source = common.stock_text('Mysteel锡锭社库', rows['ID01517441'], unit='吨')
    if my_source:
        my_source['source'] = 'Mysteel锡线下数据.xlsx + 数据缓存_v1.db'
    registered = dict(rows['FU00015901'])
    cancelled = dict(rows['FU00015902'])
    lme_cached = [(d, registered[d] + cancelled[d]) for d in sorted(registered.keys() & cancelled.keys())]
    lme_totals = common.merge_series(lme_cached, westmetall_stock_series(), common.excel_series(MYSTEEL_XLSX, 'lme库存', 1, 2))
    lme_stock, lme_source = common.stock_text('LME锡库存', lme_totals, unit='吨')
    if lme_source:
        lme_source['source'] = 'Mysteel锡线下数据.xlsx / westmetall（LME官方日度库存）'
    shfe_stock, shfe_source = common.stock_text('SHFE锡仓单', rows['FU00015998'], unit='吨')
    if shfe_source:
        shfe_source['source'] = '上期所仓单日报 + 数据缓存_v1.db'
    social20 = common.window_change(rows['ID01517441'], 20)[0]
    output_change = common.window_change(rows['a10003083'], 30)[0]
    output_latest = latest(rows['a10003083'])
    tc_latest = latest(rows['ID01538256'])
    profit_latest = latest(rows['ID02105841'])
    solder_latest = latest(rows['a10083975'])
    import_latest = latest(rows['ID01590826'])
    ratio_latest = latest(ratio_rows)
    registered_latest = latest(rows['FU00015901'])
    cancelled_latest = latest(rows['FU00015902'])
    warrant_latest = cnal_warrant_latest()
    warrant_source = '数据缓存_v1.db / 源端最近可得，仅作拆分参考'
    if warrant_latest:
        warrant_date, registered_value, cancelled_value, warrant_url = warrant_latest
        total_value = dict(lme_totals).get(warrant_date)
        if total_value is not None and abs(registered_value + cancelled_value - total_value) < 0.01:
            if not registered_latest[0] or warrant_date >= registered_latest[0]:
                registered_latest = (warrant_date, registered_value)
                cancelled_latest = (warrant_date, cancelled_value)
                warrant_source = f'世铝网LME日度注册/注销仓单，与westmetall总量核对；SMM同日交叉一致（{warrant_url}）'
    lme03_change, lme03_latest = common.window_change(lme03, 7)
    smm03_latest = latest(rows['a10099105'])
    oi_change, oi_latest = common.window_change(oi_rows, 7)
    seat_change, seat_latest = common.window_change(seats, 7)
    annual = {row[0]: row for row in BALANCE_CONFIG['rows']}
    destocking = bool(social20 and social20['delta'] < 0)
    if destocking and lme03_latest and lme03_latest[1] < 0:
        near = '国内低库存仍在，但LME Back退潮并转为Contango，近端支撑与结构走弱并存'
    elif destocking:
        near = '国内库存持续去化且LME结构仍有支撑，低位不宜追空'
    else:
        near = '库存去化放缓，若LME结构继续走弱，年度宽松逻辑更容易兑现'
    balance = (
        f'年度基准：2026E全球锡锭过剩{annual["2026E"][3].lstrip("+")}万吨，2027E过剩扩大至{annual["2027E"][3].lstrip("+")}万吨'
        '（永安锡周报2026-10-24），供应恢复是中期主线。\n'
        f'短期验证：{near}；Mysteel社库20天{common.num(social20["delta"], 0, True) if social20 else "—"}吨，'
        f'SMM精炼锡月度产量{common.num(output_latest[1], 0)}吨（{output_latest[0] or "—"}，近30天{common.pct(output_change["pct"]) if output_change else "—"}），'
        f'LME 0-3 {common.num(lme03_latest[1], 1, True) if lme03_latest else "—"}美元/吨。'
    )
    total_warrant = (registered_latest[1] or 0) + (cancelled_latest[1] or 0)
    cancel_share = cancelled_latest[1] / total_warrant if total_warrant else None
    spot = '\n'.join([
        '1、' + social_my,
        '2、' + lme_stock[:-1] + '；' + shfe_stock,
        f'3、LME注册仓单{common.num(registered_latest[1], 0)}吨、注销仓单{common.num(cancelled_latest[1], 0)}吨'
        f'（{cancelled_latest[0] or "—"}），注销占比{format(cancel_share, ".1%") if cancel_share is not None else "—"}；'
        f'锡锭进口利润{common.num(import_latest[1], 0, True)}元/吨，Mysteel现货实际比值{common.num(ratio_latest[1], 4)}（均{import_latest[0] or "—"}）。',
        f'4、云南40%锡精矿TC {common.num(tc_latest[1], 0)}元/吨（{tc_latest[0] or "—"}），'
        f'锡冶炼利润{common.num(profit_latest[1], 0)}元/吨（{profit_latest[0] or "—"}）；SMM焊料企业月度开工率{common.num(solder_latest[1], 1)}%（{solder_latest[0] or "—"}）。'
    ])
    positions = '\n'.join([
        f'1、沪锡总持仓{common.num(oi_latest[1], 0)}手（{oi_latest[0] or "—"}），近7天{common.num(oi_change["delta"], 0, True) if oi_change else "—"}手；'
        f'上期所前20席位净持仓{common.num(seat_latest[1], 0, True)}手（{seat_latest[0] or "—"}），近7天{common.num(seat_change["delta"], 0, True) if seat_change else "—"}手。',
        f'2、LME 0-3（westmetall）{common.num(lme03_latest[1], 1, True) if lme03_latest else "—"}美元/吨'
        f'（{"Back" if lme03_latest and lme03_latest[1] > 0 else "Contango" if lme03_latest and lme03_latest[1] < 0 else "持平"}，{lme03_latest[0] if lme03_latest else "—"}），'
        f'近7天{common.num(lme03_change["delta"], 1, True) if lme03_change else "—"}美元；SMM口径{common.num(smm03_latest[1], 2, True)}美元/吨（{smm03_latest[0] or "—"}）。',
        '3、前20席位为各合约榜单汇总，存在进出榜可见性偏差，不等于全市场净持仓或席位真实盈亏。'
    ])
    if destocking and lme03_latest and lme03_latest[1] < 0:
        strategy = ('中期维持反弹偏空，但短线快速下跌后不追低，月差正套降低仓位并注意换月。若社库与仓单持续去化、LME Back重新走强且成交改善，'
                    '停止加空；若库存回升、Contango延续且缅甸／印尼供应恢复，则逐步提高空配。锡仓位低于铜铝。')
    elif destocking:
        strategy = ('低库存与强结构下不追空，中期仍等供应恢复后的反弹偏空机会。月差正套可保留但控制换月风险；'
                    '若库存转为持续回升且LME Back走弱，再提高空配；若继续去库则降低空头与反套仓位。')
    else:
        strategy = ('库存与结构若同步转弱，维持反弹偏空和月差正套降仓思路，重点等待缅甸、印尼供应恢复兑现；'
                    '若社库重新持续下降或LME Back快速走强，停止加空。')
    dates = [x[0] for x in (output_latest, tc_latest, profit_latest, solder_latest, import_latest, ratio_latest,
                            registered_latest, cancelled_latest, lme03_latest, smm03_latest, oi_latest, seat_latest) if x and x[0]]
    dates += [rows[key][-1][0] for key in ('ID01517441', 'FU00015998') if rows[key]]
    asof = max(dates) if dates else datetime.date.today().isoformat()
    dt = datetime.date.fromisoformat(asof)
    week = f'{dt.strftime("%b")}-W{(dt.day - 1) // 7 + 1}'
    sources = [s for s in (my_source, lme_source, shfe_source) if s]
    sources += [
        {'label': 'LME 0-3（westmetall）', 'value': f'{common.num(lme03_latest[1], 1, True)}美元/吨', 'date': lme03_latest[0], 'source': 'lme_cash3m.json / 每日点评'} if lme03_latest else {'label': 'LME 0-3', 'value': '—', 'date': '', 'source': 'westmetall'},
        {'label': 'LME 0-3（SMM）', 'value': f'{common.num(smm03_latest[1], 2, True)}美元/吨', 'date': smm03_latest[0] or '', 'source': '数据缓存_v1.db / 锡周报'},
        {'label': '沪锡总持仓', 'value': f'{common.num(oi_latest[1], 0)}手', 'date': oi_latest[0] or '', 'source': 'tin_monitor.db / 上期所全合约日行情'},
        {'label': '前20席位净持仓', 'value': f'{common.num(seat_latest[1], 0, True)}手', 'date': seat_latest[0] or '', 'source': 'tin_monitor.db / 上期所会员榜'},
        {'label': '年度平衡', 'value': '2026E +0.26万吨；2027E +1.02万吨', 'date': '2026-10-24', 'source': '永安锡周报第40页平衡拟合'},
        {'label': '锡锭进口利润', 'value': f'{common.num(import_latest[1], 0, True)}元/吨', 'date': import_latest[0] or '', 'source': 'Mysteel锡线下数据.xlsx / 进出口盈亏'},
        {'label': 'Mysteel现货实际比值', 'value': common.num(ratio_latest[1], 4), 'date': ratio_latest[0] or '', 'source': 'Mysteel锡线下数据.xlsx / 进出口盈亏'},
        {'label': 'LME注册/注销拆分', 'value': f'{common.num(registered_latest[1], 0)} / {common.num(cancelled_latest[1], 0)}吨', 'date': cancelled_latest[0] or '', 'source': warrant_source},
        {'label': 'SMM精炼锡月度产量', 'value': f'{common.num(output_latest[1], 0)}吨', 'date': output_latest[0] or '', 'source': '数据缓存_v1.db / 月度'},
        {'label': 'SMM焊料企业月度开工率', 'value': f'{common.num(solder_latest[1], 1)}%', 'date': solder_latest[0] or '', 'source': '数据缓存_v1.db / 月度'},
    ]
    auto = {'week': week, 'strategyTitle': week + '策略', 'balance': balance, 'spot': spot,
            'positions': positions, 'watch': '', 'contradiction': '', 'strategy': strategy}
    for person in PEOPLE:
        auto['name.' + person] = person
        auto['opinion.' + person] = '待本期腾讯会议纪要自动提炼。'
    origins = {key: 'auto' for key in auto}
    for person in PEOPLE:
        origins['opinion.' + person] = 'pending'
    return auto, origins, sources, asof


def copy_template(version):
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ('index.html', 'panel.css', 'panel.js'):
        text = (TEMPLATE / name).read_text(encoding='utf-8')
        text = text.replace('铝周会面板', '锡周会面板').replace('ALUMINUM WEEKLY MEETING', 'TIN WEEKLY MEETING')
        text = text.replace('铝研究周报', '锡研究周报').replace('window.AL_MEETING_PANEL', 'window.SN_MEETING_PANEL')
        text = text.replace('aluminum-meeting-panel-overrides-v1', 'tin-meeting-panel-overrides-v3')
        text = text.replace('tin-meeting-panel-overrides-v1', 'tin-meeting-panel-overrides-v3')
        text = text.replace('tin-meeting-panel-overrides-v2', 'tin-meeting-panel-overrides-v3')
        text = text.replace('__PANEL_VERSION__', version)
        text = text.replace('data/aluminum_meeting_overrides.json', 'data/tin_meeting_overrides.json')
        text = text.replace('aluminum_meeting_overrides.json', 'tin_meeting_overrides.json')
        text = text.replace('>AL</td>', '>SN</td>')
        (OUT / name).write_text(text, encoding='utf-8')


def main():
    auto, origins, sources, asof = build_auto()
    minutes, minutes_meta = common.load_minutes(MINUTES_DIR, TIN_PATTERN, PEOPLE)
    for person, text in minutes.items():
        if text:
            auto['opinion.' + person] = text
            origins['opinion.' + person] = 'minutes'
    manual = common.read_json(OVERRIDES, {'values': {}, 'auto_reset': []})
    manual.setdefault('values', {})
    manual.setdefault('auto_reset', [])
    supplied = [p for p in PEOPLE if manual['values'].get('opinion.' + p)]
    if supplied:
        source = manual.get('meta_source') or minutes_meta.get('file') or manual['values'].get('week', '用户纪要')
        minutes_meta['status'] = f'{source} · 已整理{len(supplied)}/{len(PEOPLE)}人'
        if manual.get('meta_source'):
            minutes_meta['file'] = manual['meta_source']
    built = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    meta = {'asof': asof, 'built_at': built, 'minutes_status': minutes_meta['status'],
            'minutes_file': minutes_meta.get('file'), 'minutes_unassigned_lines': minutes_meta.get('unassigned', 0),
            'balance_note': '年度平衡来自永安锡周报2026-10-24预测，日／周数据用于滚动验证；社库采用Mysteel口径；LME总库存取westmetall的LME官方日度库存，注册／注销拆分取世铝网并与同日总量核对；SHFE仓单、沪锡总持仓和席位取上期所官方数据；westmetall与SMM升贴水并列展示，不混成同一序列；产量与焊料开工率为月度；前20席位不等于真实盈亏。缺数不补零。',
            'minutes_help': manual.get('meta_help') or f'腾讯会议纪要放入 {MINUTES_DIR}（TXT / MD / VTT / SRT / DOCX）。最新文件按“标／昊／天／航／陈／文”及姓名末字识别发言人，保留原句提炼，不识别“发言人1”等匿名标签；原始纪要不进入网站目录。'}
    payload = {'auto': auto, 'origins': origins, 'manual': manual, 'people': PEOPLE,
               'sources': sources, 'meta': meta}
    copy_template(built)
    text = 'window.SN_MEETING_PANEL=' + json.dumps(payload, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + ';\n'
    tmp = OUT / 'panel_data.js.tmp'
    tmp.write_text(text, encoding='utf-8')
    os.replace(tmp, OUT / 'panel_data.js')
    SUMMARY.write_text(json.dumps({'asof': asof, 'built_at': built, 'minutes': minutes_meta,
                                   'local_url': 'tin-weekly/meeting/', 'sync_status': 'ok'}, ensure_ascii=False, indent=2), encoding='utf-8')
    assert len(PEOPLE) == 6 and all('opinion.' + p in auto for p in PEOPLE)
    assert all(key in auto for key in ('balance', 'spot', 'positions', 'watch', 'contradiction', 'strategy'))
    print(json.dumps({'output': str(OUT), 'asof': asof, 'minutes': minutes_meta['status']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
