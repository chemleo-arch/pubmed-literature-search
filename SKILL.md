---
name: pubmed-literature-search
description: Search PubMed literature via NCBI E-utilities (esearch + efetch) and generate a Markdown file with titles, authors, journals, years, PMIDs, DOIs, and abstracts. Supports keyword queries, date ranges, relevance sorting, batch abstract retrieval, and keyword-based classification summaries. Use when the user wants to search PubMed, find papers, retrieve PMIDs, export citations and abstracts, or classify/summarize results (PubMed 文献检索、论文检索、题录与摘要导出、分类总结).
---

# PubMed 文献检索

## 何时使用

当用户需要检索 PubMed 文献、查找论文、获取 PMID、生成文献清单、导出题录（标题/作者/期刊/年份/DOI）与摘要，或对检索结果做分类总结时使用。核心链路固定：esearch（JSON 取 PMID）→ efetch（XML 解析题录与摘要）→ 生成 Markdown → 分类总结（脚本粗分 + agent 复核）。

## 快速开始

直接使用现成脚本，不要重新生成代码。先看参数：

```bash
python scripts/pubmed_search.py --help
```

典型调用：

```bash
python scripts/pubmed_search.py \
  --query "polysaccharides AND diabetes" \
  --mindate 2021 \
  --maxdate 2026 \
  --retmax 50 \
  --tool qwenwork-pubmed-search \
  --email you@example.com \
  --outfile "outputs/文献检索结果.md"
```

脚本已封装检索、分批取摘要、解析、Markdown 生成和关键词粗分类。默认会在文件末尾追加「分类总结」章节，可用 `--no-classify` 关闭；如需结构化数据供后续处理，加 `--json-out records.json` 额外导出 JSON。缺少 `--tool` 或 `--email` 时会报错并提示注册。

## 工作流步骤

1. 澄清参数：主题关键词（中文需求转英文 MeSH/自由词）、时间范围、结果数量、是否要摘要、输出文件名。
2. 构造检索式：MeSH 词 + `[tiab]` 自由词 + 日期范围 `[dp]` 过滤，默认 `sort=relevance`。
3. esearch：`https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi`，`retmode=json`、`retmax=N`，取 PMID 列表。
4. efetch：`https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi`，`retmode=xml`，按 PMID 分批（每批 ≤200）取完整记录。
5. 解析 XML：提取标题、作者、期刊、年份、PMID、DOI、摘要。
6. 生成 Markdown 并呈现给用户，文件末尾必须保留 NCBI 声明。
7. 分类总结：脚本自动按关键词粗分（综述/植物/真菌/海藻/壳聚糖/寡糖/肠道菌群/临床/其他），agent 再读摘要复核修正，把最终分类总结（统计表 + 分类列表）保留在 Markdown 中。

## 检索式构造要点

- 主题词用 MeSH：`"Polysaccharides"[MeSH Terms]`；自由词用 `polysaccharide[tiab]`。
- 日期过滤：`AND ("2021"[dp] : "2026"[dp])`。
- 排序：`sort=relevance`（默认）或 `sort=pub_date`。
- 交叉限定：`AND (natural[tiab] OR plant[tiab] OR fungal[tiab] OR algal[tiab])`。

## Markdown 输出模板

```markdown
# {主题}文献检索结果

> 检索式：{query}
> 时间范围：{mindate}–{maxdate}
> 命中总数：{count}，本文件取前 {retmax} 篇
> 排序：{sort}

## 1. {Title}

- **Authors**: {authors}
- **Journal**: {journal}
- **Year**: {year}
- **PMID**: {pmid}
- **DOI**: {doi}

**Abstract**: {abstract}

---

（后续文献依此类推）

## 分类总结（初筛，供人工复核）

| 分类 | 篇数 | 文献编号 |
|------|------|----------|
| 综述/Review | N | 1, 5, ... |
| 植物来源/Plant | N | ... |
| ... | ... | ... |

### 综述/Review

- **1.** {Title}（{year}，PMID {pmid}，DOI {doi}）
- ...

（agent 复核后修正分类、标注偏离主题的文献）

---

_Courtesy of the U.S. National Library of Medicine._
_本文件数据来自 PubMed，仅供研究参考，不构成医疗建议。摘要版权可能归属相应出版商。_
```

## 合规要求（必须遵守）

NCBI E-utilities 使用政策要求：

- 每次请求必须携带 `tool`（唯一标识软件，无内部空格）和 `email`（开发者邮箱），且二者需在 NCBI 注册过，仅填占位值不合规。
- 无 API key 时每秒 ≤3 个请求；有 key 时每秒 ≤10 个请求。脚本内置 sleep 与分批，勿移除限速。
- 终端用户必须能看到 NCBI 的免责/版权声明，因此生成文件末尾必须保留上述声明块。
- 可选 `--api_key` 提升限速，key 从 NCBI 账号 Settings 获取。

## 常见坑

- 无摘要文献（editorial、letter 等）摘要字段可能缺失，脚本用 `[No abstract available]` 占位。
- efetch 单次 ID 上限约 200，超过需分批，脚本已处理。
- Windows 控制台输出中文可能乱码，脚本显式 UTF-8 读写，勿改编码。
- 相关度排序下前 N 篇可能混入综述或间接相关文献，若需更精准可收紧检索式或改用 `sort=pub_date`。

## 分类总结

脚本按标题+摘要做关键词粗分（`CATEGORY_RULES`，可编辑），生成「分类总结（初筛）」章节，含统计表和按分类排列的文献列表。粗分规则按优先级顺序命中，一篇文献归入首个命中的分类，因此综述优先、来源类型其次。

**agent 必须复核**：脚本粗分只是起点，agent 应读取生成的 Markdown，结合摘要判断并修正误分类，例如把偏题文献标注出来、把多标签文献归到更准确的类，必要时调整 `CATEGORY_RULES` 关键词。最终交付的分类总结应是复核后的版本，而不是未改动的初筛结果。

分类维度默认按「研究对象/来源」组织；如需按活性或机制/通路分类，让 agent 在复核阶段基于摘要直接重写分类章节，脚本不负责语义细分。

## 法律与许可

- 本技能与 NCBI/NLM/NIH 无关联、未获其认可。「PubMed」为 NLM/NIH 的注册商标，此处仅作描述性使用。
- 本技能采用 MIT 许可证发布。
- 生成文件中的摘要版权可能归属期刊/出版商，个人研究使用通常可行；对外再分发需遵守 NLM 条款并核对出版商权利。
