#!/usr/bin/env python3
"""抓取两个指数，写入 data.js，然后打开网页。只用标准库。"""
import json, os, sys, time, pathlib, webbrowser, datetime as dt, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
PAGE = HERE / 'index.html'

def get(url, referer):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Referer': referer})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def tencent():
    j = get('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sz399006,day,,,640,qfq', 'https://gu.qq.com/')
    s = j['data']['sz399006']
    return {r[0]: float(r[2]) for r in s.get('day') or s['qfqday']}

def csindex():
    end = dt.date.today()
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

def main():
    c = fetch('创业板指', [('腾讯', tencent), ('东方财富', lambda: eastmoney('0.399006'))])
    h = fetch('红利低波', [('中证官网', csindex), ('东方财富', lambda: eastmoney('2.H30269'))])
    rows = [[d, c[d], h[d]] for d in sorted(c.keys() & h.keys())]
    if not rows:
        raise RuntimeError('两个指数没有共同交易日')
    data = {'updated': time.strftime('%Y-%m-%d %H:%M'), 'rows': rows}
    (HERE / 'data.js').write_text('window.DATA=' + json.dumps(data) + ';', encoding='utf-8')
    d, a, b = rows[-1]
    x = a / b
    signal = '买入创业板' if x < 0.19 else '买入红利低波' if x > 0.34 else '观望'
    print(f'{d} 比值 {x:.4f}，{signal}')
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
