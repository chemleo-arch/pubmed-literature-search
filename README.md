# pubmed-literature-search

A portable skill that searches PubMed via NCBI E-utilities (esearch + efetch) and generates a Markdown file with titles, authors, journals, years, PMIDs, DOIs, and abstracts. Supports keyword queries, date ranges, relevance sorting, batch abstract retrieval, and a keyword-based classification summary section.

一个可移植的技能：通过 NCBI E-utilities（esearch + efetch）检索 PubMed 文献，生成带题录（标题/作者/期刊/年份/PMID/DOI）与摘要的 Markdown 文件，支持关键词、时间范围、相关度排序、批量取摘要，以及关键词粗分类总结。

## Structure

- `SKILL.md` — skill instructions (QwenWork / Claude-style agent skill format)
- `.skill-metadata.yaml` — recommended queries for the QwenWork UI (bilingual)
- `scripts/pubmed_search.py` — reusable search script (Python 3.6+, standard library only)

## Prerequisites

- Python 3.6+ (standard library only, no pip dependencies)
- A tool identifier and developer email registered with NCBI E-utilities
- (Optional) an NCBI API key to raise the request rate limit

## Usage

```bash
python scripts/pubmed_search.py \
  --query "polysaccharides AND diabetes" \
  --mindate 2021 \
  --maxdate 2026 \
  --retmax 50 \
  --tool your-tool-id \
  --email you@example.com \
  --api_key YOUR_NCBI_API_KEY \
  --outfile "results.md"
```

Run `python scripts/pubmed_search.py --help` for all options.

## Classification

By default the script appends a "分类总结" section with a keyword-based coarse classification (review/plant/fungal/algal/chitosan/oligosaccharide/gut microbiota/clinical/other) plus a summary table. Disable with `--no-classify`. Optionally dump structured records with `--json-out records.json`.

The coarse classification should be reviewed and refined by the agent or reader against the abstracts; the skill instructs agents to do so.

## Compliance

This tool uses NCBI E-utilities. Per NCBI policy, requests must include a registered `tool` and `email`; the script enforces this and rate-limits requests. Generated files include the required NCBI courtesy and disclaimer notice. PubMed data is provided courtesy of the U.S. National Library of Medicine.

This project is not affiliated with, endorsed by, or sponsored by NCBI, NLM, or NIH. "PubMed" is a trademark used here for identification only.

## License

MIT. See [LICENSE](LICENSE).
