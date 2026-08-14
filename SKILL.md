---
name: pubmed-literature-search
description: Search PubMed literature via NCBI E-utilities (esearch + efetch) and generate a Markdown file with titles, authors, journals, years, PMIDs, DOIs, and abstracts. Supports keyword queries, date ranges, relevance sorting, and batch abstract retrieval. Use when the user wants to search PubMed, find papers, retrieve PMIDs, or export citations and abstracts (PubMed 文献检索、论文检索、题录与摘要导出).
---

# PubMed 文献检索

## 何时使用

当用户需要检索 PubMed 文献、查找论文、获取 PMID、生成文献清单，或导出题录（标题/作者/期刊/年份/DOI）与摘要时使用。核心链路固定：esearch（JSON 取 PMID）→ efetch（XML 解析题录与摘要）→ 生成 Markdown。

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

脚本已封装检索、分批取摘要、解析和 Markdown 生成。缺少 `--tool` 或 `--email` 时会报错并提示注册。

## 工作流步骤

1. 澄清参数：主题关键词（中文需求转英文 MeSH/自由词）、时间范围、结果数量、是否要摘要、输出文件名。
2. 构造检索式：MeSH 词 + `[tiab]` 自由词 + 日期范围 `[dp]` 过滤，默认 `sort=relevance`。
3. esearch：`https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi`，`retmode=json`、`retmax=N`，取 PMID 列表。
4. efetch：`https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi`，`retmode=xml`，按 PMID 分批（每批 ≤200）取完整记录。
5. 解析 XML：提取标题、作者、期刊、年份、PMID、DOI、摘要。
6. 生成 Markdown 并呈现给用户，文件末尾必须保留 NCBI 声明。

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

## 法律与许可

- 本技能与 NCBI/NLM/NIH 无关联、未获其认可。「PubMed」为 NLM/NIH 的注册商标，此处仅作描述性使用。
- 本技能采用 MIT 许可证发布。
- 生成文件中的摘要版权可能归属期刊/出版商，个人研究使用通常可行；对外再分发需遵守 NLM 条款并核对出版商权利。
