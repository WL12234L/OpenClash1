# 免费节点聚合订阅（OpenClash / mihomo）

每天北京时间 04:00 由 GitHub Actions 自动重建一次，输出 `clash.yaml`。

## 订阅地址

主地址（GitHub 直连）：

```
https://raw.githubusercontent.com/cesheji4/free-nodes-sub/main/clash.yaml
```

国内直连不稳时，换下面任意一条（内容完全一样）：

```
https://ghfast.top/https://raw.githubusercontent.com/cesheji4/free-nodes-sub/main/clash.yaml
https://gh-proxy.com/https://raw.githubusercontent.com/cesheji4/free-nodes-sub/main/clash.yaml
https://cdn.jsdelivr.net/gh/cesheji4/free-nodes-sub@main/clash.yaml
```

> jsdelivr 有缓存，刷新不及时；优先用前两条。

## 结构

| 文件 | 作用 |
| --- | --- |
| `build.py` | 抓上游 → 清洗 → 生成 `clash.yaml` |
| `ai_nodes.json` | 实测能开 ChatGPT 且能开 Gemini 的 30 个节点（本地种子，永远排在组里最前） |
| `clash.yaml` | 订阅产物，OpenClash 直接吃这个 |
| `.github/workflows/update.yml` | 每天定时跑 `build.py` 并提交 |

## 策略组

| 组 | 类型 | 说明 |
| --- | --- | --- |
| 🚀 节点选择 | select | 主开关 |
| ♻️ 自动选择 | url-test | 全量节点测速，300s 一次 |
| 🤖 AI 专线 | fallback | 30 个实测双通节点按序兜底，OpenAI / Gemini 域名默认走这里 |
| 🇭🇰 香港节点 | url-test | 名称带「香港/HK/🇭🇰」的节点 |
| 🎯 直连 | select | 强制直连 |

## 上游来源

- free18/v2ray
- Barabama/FreeNodes
- snakem982/proxypool

三个仓库本身都是 GitHub Actions 每天自动重建的，所以订阅不会断更。

## 想加自己的服务器

在 `build.py` 的 `SOURCES` 下面加一段静态节点即可，例如：

```python
MY_NODES = [
    {
        "name": "🇭🇰 香港自建",
        "type": "ss",
        "server": "1.2.3.4",
        "port": 8388,
        "cipher": "aes-256-gcm",
        "password": "your-password",
        "udp": True,
    },
]
```

然后在 `main()` 里把 `MY_NODES` 并进 `ai` 或 `hk` 列表。
