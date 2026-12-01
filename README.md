# 免费节点聚合订阅（OpenClash / mihomo）

每天北京时间 **04:10** 自动重建一次，输出 `clash.yaml`。

## 订阅地址

主地址（GitHub 直连）：

```
https://raw.githubusercontent.com/cesheji4/free-nodes-sub/main/clash.yaml
```

国内直连不稳时换下面任意一条，内容完全一样：

```
https://ghfast.top/https://raw.githubusercontent.com/cesheji4/free-nodes-sub/main/clash.yaml
https://gh-proxy.com/https://raw.githubusercontent.com/cesheji4/free-nodes-sub/main/clash.yaml
https://cdn.jsdelivr.net/gh/cesheji4/free-nodes-sub@main/clash.yaml
```

> jsDelivr 有缓存，刷新不及时，优先用前两条。

## 更新机制

Mac 上用 launchd 定时跑：

| 位置 | 说明 |
| --- | --- |
| `~/Library/LaunchAgents/com.cesheji.freenodes-sub.plist` | 定时器，每天 04:10 触发，关机错过会在开机后补跑 |
| `~/Library/Application Support/freenodes-sub/` | 实际干活的仓库副本，`run-daily.sh` 在这里 |
| `~/Library/Logs/freenodes-sub.log` | 每次运行日志 |

流程：抓上游 → 清洗去重 → 并入实测 AI 节点 → 生成 `clash.yaml` → commit & push。

手动跑一次：

```bash
bash "$HOME/Library/Application Support/freenodes-sub/run-daily.sh"
```

## 文件

| 文件 | 作用 |
| --- | --- |
| `build.py` | 抓上游 → 清洗 → 生成 `clash.yaml` |
| `ai_nodes.json` | 实测「ChatGPT + Gemini 都能对话」的 30 个节点，固定排在策略组最前 |
| `clash.yaml` | 订阅产物，OpenClash 直接吃这个 |
| `run-daily.sh` | 每日构建 + 推送脚本 |

## 策略组

| 组 | 类型 | 说明 |
| --- | --- | --- |
| 🚀 节点选择 | select | 主开关，默认指向自动选择 |
| ♻️ 自动选择 | url-test | 300 个节点测速择优，600s 一次，lazy |
| 🤖 AI 专线 | fallback | 30 个实测双通节点按序兜底，OpenAI / Gemini 域名默认走这里 |
| 🇭🇰 香港节点 | url-test | 名称含「香港 / HK / 🇭🇰」的 23 个节点 |
| 🎯 直连 | select | 强制直连 |

## 节点规模

- 总计 300 个（AI 专线 30 + 香港 23 + 其余 247）
- 协议分布：vless 为主，另有 ss / trojan / vmess / hysteria2 / anytls
- 上限压在 300 是为了让路由器 CPU 扛得住；改大改 `build.py` 里的 `MAX_NODES`

## 上游

- `free18/v2ray`
- `Barabama/FreeNodes`
- `snakem982/proxypool`

三个仓库本身都由 GitHub Actions 每天自动重建，所以订阅不会断更。

## 加自己的服务器

在 `build.py` 里加静态节点，并把它并进 `ai` 或 `hk` 列表即可：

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
