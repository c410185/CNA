#!/usr/bin/env python3
"""出现新换仓信号时发提醒：建 GitHub Issue + 可选 SMTP 邮件。失败不阻塞网页部署。"""
import json, os, sys, pathlib, urllib.request, smtplib
from email.message import EmailMessage

HERE = pathlib.Path(__file__).resolve().parent
N = {'创': ('创业板', '159915'), '红': ('红利低波', '512890')}

def send_issue(title, body):
    token = os.environ.get('GITHUB_TOKEN')
    repo = os.environ.get('GITHUB_REPOSITORY', 'endongxu555-beep/CNA')
    owner = repo.split('/')[0]
    if not token:
        print('未设置 GITHUB_TOKEN，跳过创建 Issue')
        return
    url = f'https://api.github.com/repos/{repo}/issues'
    payload = json.dumps({
        'title': title,
        'body': f'@{owner} 出现换仓信号，请查看详情：\n\n' + body,
        'assignees': [owner],
    }).encode('utf-8')
    req = urllib.request.Request(url, data=payload, method='POST', headers={
        'Authorization': f'Bearer {token}',
        'Accept': 'application/vnd.github+json',
        'User-Agent': 'cna-rotation-bot',
        'X-GitHub-Api-Version': '2022-11-28',
    })
    with urllib.request.urlopen(req, timeout=20) as r:
        j = json.load(r)
    print('已创建 Issue：', j.get('html_url'))

def send_smtp(subject, body):
    user, pwd = os.environ.get('SMTP_USER'), os.environ.get('SMTP_PASS')
    if not user or not pwd:
        print('未配置 SMTP_USER / SMTP_PASS，跳过 SMTP 邮件（不影响 Issue 提醒）')
        return
    host = os.environ.get('SMTP_HOST')
    if not host:
        domain = user.split('@')[-1].lower()
        host = {'qq.com': 'smtp.qq.com', '163.com': 'smtp.163.com', '126.com': 'smtp.126.com',
                'gmail.com': 'smtp.gmail.com', 'outlook.com': 'smtp.office365.com'}.get(domain)
    if not host:
        print('无法推断 SMTP 服务器，请在 Secrets 设置 SMTP_HOST')
        return
    to = os.environ.get('MAIL_TO') or user
    msg = EmailMessage()
    msg['Subject'], msg['From'], msg['To'] = subject, user, to
    msg.set_content(body)
    print(f'正在通过 {host}:465 发送邮件到 {to} ...')
    with smtplib.SMTP_SSL(host, 465, timeout=20) as s:
        s.login(user, pwd)
        s.send_message(msg)
    print('SMTP 邮件已发送')

def main():
    f = HERE / 'signal_event.json'
    if not f.exists():
        print('没有 signal_event.json，跳过提醒')
        return
    ev = json.loads(f.read_text(encoding='utf-8'))
    if not ev.get('is_new_signal'):
        print('本次运行没有新换仓信号，不发送提醒')
        return

    pos, other = ev['pos'], ('红' if ev['pos'] == '创' else '创')
    name, code = N[pos]
    subject = f'【轮动换仓信号】换入{name} ETF（{code}）'
    body = f"""按“创业板指 ÷ 中证红利低波”规则出现了新的换仓信号：

- 信号日期（收盘）：{ev['signalDate']}
- 最新数据：{ev['lastDate']} 收盘，比值 {ev['x']:.4f}
- 当前规则持仓：{name} ETF（{code}）
- 原持仓：{N[other][0]} ETF（{N[other][1]}）

执行参考（来自你的规则）：
1. 只看收盘比值，盘中穿线不算。
2. 下一个交易日卖出原 ETF、买入新 ETF（回测按次日收盘价计算）。
3. 也可分批切换，历史回测分 60 天与一次换完差别不大。

网页查看：https://endongxu555-beep.github.io/CNA/

提醒：本提醒由自动化脚本根据固定规则生成，非持牌投资顾问意见，不构成投资建议。
"""
    # 两种渠道互不影响，都尝试过后再报告是否有失败
    failed = False
    for fn in (send_issue, send_smtp):
        try:
            fn(subject, body)
        except Exception as e:
            failed = True
            print(f'提醒渠道 {fn.__name__} 失败：{e}', file=sys.stderr)
    if failed:
        sys.exit(1)  # workflow 中已设 continue-on-error，不影响网页

if __name__ == '__main__':
    main()
