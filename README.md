# arXiv 定时抓取 + LLM 总结 + 飞书推送

## 功能

1. 根据配置中的关键词/标签/作者名搜索 arXiv，按时间从新到旧处理文献。
   - 查询布尔关系：`(关键词组 AND 标签组) OR 作者组`（组内为 OR）。
2. 去重策略：
   - 首次运行：抓取并推送最新 5 篇（可配）。
   - 后续运行：从最新开始取未记录文献，直到遇到第一篇已记录文献即停止。
3. 调用 `qwen/kimi/glm`（OpenAI 兼容接口）对摘要进行中文总结并提炼亮点。
4. 通过飞书机器人 webhook 推送：标题/作者/DOI/关键词/链接 + 总结与亮点。

## 环境要求

- Python 3.10+
- 可访问 arXiv 与对应 LLM API

## 安装

```bash
pip install -r requirements.txt
```

## 配置

1. 复制并编辑配置文件：

```bash
cp config.example.yaml config.yaml
```

2. 在 `config.yaml` 中至少填写：
- `llm.api_key`
- `llm.provider` 和 `llm.model`
- `feishu.webhook_url`
- `runtime.interval_hours`（单位小时）

## 运行

单次执行（调试建议）：

```bash
python main.py --config config.yaml --once
```

常驻定时执行：

```bash
python main.py --config config.yaml
```

## 说明

- 记录文件默认在 `data/seen_papers.json`。
- 若某轮发送失败，程序不会更新去重状态，以避免漏推（下一轮可能重复推送部分文章）。
- `llm.endpoint` 不填时会根据 provider 使用默认地址：
  - `qwen` -> `https://dashscope.aliyuncs.com/compatible-mode/v1`
  - `kimi` -> `https://api.moonshot.cn/v1`
  - `glm` -> `https://open.bigmodel.cn/api/paas/v4`
