#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
每日构建 OpenClash / mihomo 订阅
流程：抓取上游 Clash 源 -> 清洗去重 -> 并入已验证 AI 节点 -> 生成 clash.yaml
"""
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone, timedelta

import yaml

UA = "Mozilla/5.0 (X11; Linux x86_64) clashsub/1.0"

# 上游 Clash 原生源（都是 GitHub Actions 每日自动重建的仓库）
SOURCES = [
    ("free18",    "https://raw.githubusercontent.com/free18/v2ray/refs/heads/main/c.yaml"),
    ("barabama",  "https://raw.githubusercontent.com/Barabama/FreeNodes/main/nodes/merged.yaml"),
    ("snakem982", "https://raw.githubusercontent.com/snakem982/proxypool/main/source/clash-meta-2.yaml"),
]

# 镜像前缀，raw 直连失败时依次回退
MIRRORS = ["", "https://ghfast.top/", "https://gh-proxy.com/", "https://ghproxy.net/"]

# 明显不是节点的“广告位”条目
JUNK = re.compile(
    r"电报|telegram|t\.me|日期[:：]|更新|官网|订阅|加群|剩余|流量|到期|过期|"
    r"invalid|expire|expired|官网地址|请勿|教程|https?://|www\.",
    re.I,
)

# mihomo 不擅长或实测全废的协议，直接丢
DROP_TYPES = {"http", "socks5", "ssr", "hysteria", "wireguard", "mieru"}

# 单节点名称长度上限，太长会让 OpenClash 界面错乱
MAX_NAME = 40
# 总节点上限，OpenClash 跑太多节点会卡
MAX_NODES = 300

HK_PAT = re.compile(r"香港|🇭🇰|HK|Hong", re.I)

AI_DOMAINS = [
    "openai.com", "chatgpt.com", "chat.com", "oaistatic.com", "oaiusercontent.com",
    "sora.com", "openai.org", "anthropic.com", "claude.ai",
    "gemini.google.com", "bard.google.com", "aistudio.google.com",
    "generativelanguage.googleapis.com", "makersuite.google.com",
    "perplexity.ai", "grok.com", "x.ai", "copilot.microsoft.com",
    "poe.com", "midjourney.com", "claudeusercontent.com",
]

CIPHERS = {
    "chacha20-poly1305": "chacha20-ietf-poly1305",
    "chacha20": "chacha20-ietf-poly1305",
    "rc4-md5": "rc4-md5",
    "aes-128-gcm": "aes-128-gcm",
    "aes-192-gcm": "aes-192-gcm",
    "aes-256-gcm": "aes-256-gcm",
    "aes-128-cfb": "aes-128-cfb",
    "aes-192-cfb": "aes-192-cfb",
    "aes-256-cfb": "aes-256-cfb",
    "aes-128-ctr": "aes-128-ctr",
    "aes-192-ctr": "aes-192-ctr",
    "aes-256-ctr": "aes-256-ctr",
    "xchacha20-ietf-poly1305": "xchacha20-ietf-poly1305",
    "2022-blake3-aes-128-gcm": "2022-blake3-aes-128-gcm",
    "2022-blake3-aes-256-gcm": "2022-blake3-aes-256-gcm",
    "2022-blake3-chacha20-poly1305": "2022-blake3-chacha20-poly1305",
    "none": "none",
}


def fetch(url, timeout=40):
    last = None
    for m in MIRRORS:
        try:
            req = urllib.request.Request(m + url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
            if len(data) > 500:
                return data.decode("utf-8", "ignore")
            last = f"too small ({len(data)}B)"
        except Exception as e:  # noqa: BLE001
            last = str(e)
    raise RuntimeError(f"fetch failed {url}: {last}")


def clean_name(s):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    s = s.replace("\u200b", "").replace("\ufeff", "")
    return s[:MAX_NAME] or "node"


def dedupe_key(p):
    cred = p.get("password") or p.get("uuid") or p.get("auth") or p.get("private-key") or ""
    return (p.get("type"), str(p.get("server")), p.get("port"), str(cred)[:40])


def fix_proxy(p):
    """修掉已知会让 mihomo 报错或连不上的字段，返回修好的 dict 或 None"""
    t = p.get("type")
    if t in DROP_TYPES:
        return None
    name = p.get("name", "")
    if JUNK.search(name):
        return None
    if not p.get("server") or not p.get("port"):
        return None

    # ss 加密方式必须是 mihomo 认识的写法
    if t == "ss":
        c = str(p.get("cipher", "")).lower()
        if c not in CIPHERS:
            return None
        p["cipher"] = CIPHERS[c]

    # REALITY short-id 长度必须是 0/8/16 位十六进制，否则 mihomo 直接 fatal
    if p.get("reality-opts"):
        sid = str(p["reality-opts"].get("short-id", "") or "")
        if sid and (len(sid) not in (8, 16) or re.search(r"[^0-9a-fA-F]", sid)):
            p["reality-opts"].pop("short-id", None)

    # vmess / vless 走 TLS 但没有 servername 时，证书按 IP 校验必失败
    if t in ("vmess", "vless") and p.get("tls") and not p.get("servername"):
        p["skip-cert-verify"] = True

    # 这些键 mihomo 不认，去掉免得整份配置加载失败
    for k in ("dialer-proxy", "interface-name", "routing-mark", "ip-version"):
        p.pop(k, None)
    return p


def load_source(tag, url):
    raw = fetch(url)
    try:
        doc = yaml.safe_load(raw)
    except Exception as e:  # noqa: BLE001
        print(f"[warn] {tag} yaml 解析失败: {e}", file=sys.stderr)
        return []
    if not isinstance(doc, dict):
        return []
    out = []
    for p in doc.get("proxies") or []:
        if not isinstance(p, dict):
            continue
        q = fix_proxy(dict(p))
        if q:
            q["_src"] = tag
        if q:
            out.append(q)
    print(f"[ok] {tag}: {len(out)} 条可用")
    return out


def interleave(groups, limit):
    """多源轮转取样，避免某一源把名额吃光"""
    out, i = [], 0
    while len(out) < limit and any(i < len(g) for g in groups):
        for g in groups:
            if i < len(g) and len(out) < limit:
                out.append(g[i])
        i += 1
    return out


def main():
    src_pool = []
    for tag, url in SOURCES:
        try:
            src_pool.append(load_source(tag, url))
        except Exception as e:  # noqa: BLE001
            print(f"[warn] {tag} 拉取失败: {e}", file=sys.stderr)

    if not any(src_pool):
        print("[fatal] 所有上游都拉取失败", file=sys.stderr)
        sys.exit(1)

    # 去重（跨源）
    seen, merged = set(), []
    for group in src_pool:
        bucket = []
        for p in group:
            k = dedupe_key(p)
            if k in seen:
                continue
            seen.add(k)
            bucket.append(p)
        merged.append(bucket)

    # AI 验证节点（本地种子，优先保留，永不截断）
    ai = []
    if os.path.exists("ai_nodes.json"):
        with open("ai_nodes.json", encoding="utf-8") as f:
            for p in json.load(f):
                p = fix_proxy(dict(p))
                if p:
                    ai.append(p)
    ai_names = {p["name"] for p in ai}

    # 香港节点：从合并池里按名称挑
    hk = [p for g in merged for p in g if HK_PAT.search(p.get("name", ""))]
    hk_keys = {dedupe_key(p) for p in hk}

    # 其余节点
    rest = [p for g in merged for p in g if dedupe_key(p) not in hk_keys]
    budget = max(0, MAX_NODES - len(ai) - len(hk))
    # 各源轮转，保证多样性
    per_src, idx = [], {}
    for p in rest:
        idx.setdefault(p.get("_src", "x"), []).append(p)
    per_src = list(idx.values())
    picked = interleave(per_src, budget)

    all_nodes = ai + hk + picked

    # 名称唯一化
    used, final = set(), []
    for p in all_nodes:
        n = clean_name(p.get("name"))
        base, k = n, 2
        while n in used:
            n = f"{base[:MAX_NAME-3]}#{k}"
            k += 1
        used.add(n)
        q = {kk: vv for kk, vv in p.items() if not kk.startswith("_")}
        q["name"] = n
        final.append(q)

    names = [p["name"] for p in final]
    # 唯一化之后再取组名，顺序是 [AI...][HK...][其余...]
    hk_names = [p["name"] for p in final[: len(ai) + len(hk)] if HK_PAT.search(p["name"])]
    ai_names = [p["name"] for p in final[: len(ai)]]
    if not hk_names:
        hk_names = ai_names[:3]  # 兜底，避免空组

    tw = timezone(timedelta(hours=8))
    stamp = datetime.now(tw).strftime("%Y-%m-%d %H:%M")

    cfg = {
        "mixed-port": 7890,
        "allow-lan": False,
        "bind-address": "*",
        "mode": "rule",
        "log-level": "info",
        "ipv6": False,
        "external-controller": "127.0.0.1:9090",
        "dns": {
            "enable": True,
            "ipv6": False,
            "enhanced-mode": "fake-ip",
            "fake-ip-range": "198.18.0.1/16",
            "default-nameserver": ["223.5.5.5", "119.29.29.29"],
            "nameserver": ["223.5.5.5", "119.29.29.29"],
            "fallback": ["https://1.1.1.1/dns-query", "https://8.8.8.8/dns-query"],
            "fallback-filter": {"geoip": True, "geoip-code": "CN", "ipcidr": ["240.0.0.0/4"]},
        },
        "proxies": final,
        "proxy-groups": [
            {
                "name": "🚀 节点选择",
                "type": "select",
                "proxies": ["♻️ 自动选择", "🤖 AI 专线", "🇭🇰 香港节点", "🎯 直连"] + names[:80],
            },
            {
                "name": "♻️ 自动选择",
                "type": "url-test",
                "url": "http://www.gstatic.com/generate_204",
                "interval": 600,
                "tolerance": 50,
                "lazy": True,
                "proxies": names,
            },
            {
                "name": "🤖 AI 专线",
                "type": "fallback",
                "url": "https://www.gstatic.com/generate_204",
                "interval": 600,
                "lazy": True,
                "proxies": ai_names + ["♻️ 自动选择"],
            },
            {
                "name": "🇭🇰 香港节点",
                "type": "url-test",
                "url": "http://www.gstatic.com/generate_204",
                "interval": 600,
                "tolerance": 50,
                "lazy": True,
                "proxies": hk_names,
            },
            {"name": "🎯 直连", "type": "select", "proxies": ["DIRECT"]},
        ],
        "rules": [
            "DOMAIN-SUFFIX,local,DIRECT",
            "IP-CIDR,127.0.0.0/8,DIRECT,no-resolve",
            "IP-CIDR,10.0.0.0/8,DIRECT,no-resolve",
            "IP-CIDR,172.16.0.0/12,DIRECT,no-resolve",
            "IP-CIDR,192.168.0.0/16,DIRECT,no-resolve",
            "IP-CIDR,100.64.0.0/10,DIRECT,no-resolve",
        ]
        + [f"DOMAIN-SUFFIX,{d},🤖 AI 专线" for d in AI_DOMAINS]
        + [
            "GEOIP,CN,DIRECT",
            "MATCH,🚀 节点选择",
        ],
    }

    header = (
        f"# 免费节点聚合订阅 · 自动生成 {stamp} (UTC+8)\n"
        f"# 节点数：AI 专线 {len(ai_names)} / 香港 {len(hk_names)} / 合计 {len(final)}\n"
        f"# 上游：free18 + barabama + snakem982，每天自动重建\n"
    )
    body = yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False, width=4096)
    with open("clash.yaml", "w", encoding="utf-8") as f:
        f.write(header + body)
    print(f"[done] clash.yaml 生成完毕：{len(final)} 个节点，AI {len(ai_names)}，HK {len(hk_names)}")


if __name__ == "__main__":
    main()
