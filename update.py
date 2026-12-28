#!/usr/bin/env python3
"""抓取两个指数，写入 data.js，并计算当前应持仓位。只用标准库。"""
import json, os, sys, time, pathlib, webbrowser, datetime as dt, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
PAGE = HERE / 'index.html'
LOW, HIGH = 0.19, 0.34
SEED_DATE, SEED_POS = '2026-05-07', '红'  # 经历史回测确认的最近一次换仓
BJ = dt.timezone(dt.timedelta(hours=8))   # 北京时间，无夏令时

def get(url, referer):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Referer': referer})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def tencent():
    # 指数无除权，直接用不复权日 K 接口（在部分网络比 fqkline 更稳定），失败再退回 fqkline
    try:
        j = get('https://web.ifzq.gtimg.cn/appstock/app/kline/kline?param=sz399006,day,,,640', 'https://gu.qq.com/')
        k = j['data']['sz399006']['day']
        return {r[0]: float(r[2]) for r in k}
    except Exception:
        j = get('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sz399006,day,,,640,qfq', 'https://gu.qq.com/')
        s = j['data']['sz399006']
        return {r[0]: float(r[2]) for r in s.get('day') or s['qfqday']}

def csindex():
    end = dt.datetime.now(BJ).date()
    start = end - dt.timedelta(days=950)
    j = get('https://www.csindex.com.cn/csindex-home/perf/index-perf?indexCode=H30269'
            f'&startDate={start:%Y%m%d}&endDate={end:%Y%m%d}', 'https://www.csindex.com.cn/')
    out = {}
    for x in j['data']:
        d = x['tradeDate'].replace('-', '')
        if x.get('close'):
            out[f'{d[:4]}-{d[4:6]}-{d[6:]}'] = float(x['close'])
    return out

def eastmoney(secid):
    j = get(f'https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={secid}'
            '&fields1=f1,f2,f3&fields2=f51,f53&klt=101&fqt=1&end=20500101&lmt=640', 'https://quote.eastmoney.com/')
    return {d: float(v) for d, v in (k.split(',') for k in j['data']['klines'])}

def fetch(name, sources):
    for label, fn in sources:
        for _ in range(2):
            try:
                data = fn()
                if not data:
                    raise ValueError('返回空数据')
                print(f'{name}：{label} 成功')
                return data
            except Exception as e:
                print(f'{name}：{label} 失败（{e}）')
                time.sleep(2)
    raise RuntimeError(f'{name} 的数据源全部失败')

def position(rows):
    """从最近一次已确认的换仓日起推当前持仓与信号日。"""
    pos, sd = SEED_POS, SEED_DATE
    for d, c, h in rows:
        if d <= SEED_DATE:
            continue
        x = c / h
        n = '创' if x < LOW else ('红' if x > HIGH else pos)
        if n != pos:
            pos, sd = n, d
    return sd, pos, sd == rows[-1][0]

def main():
    # 读取上一次已提交的数据，用于判断本次运行是否出现新信号
    prev_pos, prev_sd = None, None
    data_file = HERE / 'data.js'
    if data_file.exists():
        try:
            txt = data_file.read_text(encoding='utf-8')
            prev = json.loads(txt[len('window.DATA='):].rstrip(';'))
            prev_pos, prev_sd = prev.get('pos'), prev.get('signalDate')
        except Exception as e:
            print('读取旧 data.js 失败（忽略）：', e)

    c = fetch('创业板指', [('腾讯', tencent), ('东方财富', lambda: eastmoney('0.399006'))])
    h = fetch('红利低波', [('中证官网', csindex), ('东方财富', lambda: eastmoney('2.H30269'))])

    # 盘中手动运行时剔除当天未收盘的数据，避免把盘中价当收盘价
    now = dt.datetime.now(BJ)
    today = now.strftime('%Y-%m-%d')
    if now.hour < 16:
        if today in c:
            del c[today]
            print(f'当前北京时间 {now:%H:%M} 尚未收盘，已剔除 {today} 盘中数据')
        if today in h:
            del h[today]

    rows = [[d, c[d], h[d]] for d in sorted(c.keys() & h.keys())]
    if not rows:
        raise RuntimeError('两个指数没有共同交易日')

    sd, pos, fresh = position(rows)
    # 首次运行（无旧状态）时只记录不提醒，避免误发历史旧信号
    is_new_signal = (prev_pos is not None and (pos != prev_pos or sd != prev_sd))
    data = {
        'updated': now.strftime('%Y-%m-%d %H:%M'),
        'pos': pos,
        'signalDate': sd,
        'rows': rows,
    }
    data_file.write_text('window.DATA=' + json.dumps(data) + ';', encoding='utf-8')

    d, a, b = rows[-1]
    x = a / b
    event = {
        'is_new_signal': is_new_signal,
        'pos': pos,
        'signalDate': sd,
        'lastDate': d,
        'x': round(x, 4),
        'prevPos': prev_pos,
    }
    (HERE / 'signal_event.json').write_text(json.dumps(event, ensure_ascii=False), encoding='utf-8')
    print(f'{d} 收盘比值 {x:.4f}，当前按规则持有：{pos}（信号日 {sd}），本次是否新信号：{is_new_signal}')
    if PAGE.exists() and not os.environ.get('CI'):
        webbrowser.open(PAGE.as_uri())

if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(e)
        if sys.stdin and sys.stdin.isatty():
            input('按回车关闭')
        sys.exit(1)
