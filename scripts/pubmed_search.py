#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Search PubMed via NCBI E-utilities and generate a Markdown citation file.

Compliance with NCBI E-utilities usage policy:
- Requires --tool and --email, which must be registered with NCBI.
- Optional --api_key raises the default rate limit from 3 to 10 requests/second.
- Batches efetch requests and sleeps between calls.
- The generated Markdown includes the required NCBI courtesy/disclaimer notice.
- Appends a keyword-based classification summary section (disable with --no-classify).
"""

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
USER_AGENT = "qwenwork-pubmed-search/1.0"

CATEGORY_RULES = [
    ("综述/Review", ["review", "systematic review", "meta-analysis", "meta analysis", "overview", "perspective", "mini-review", "minireview"]),
    ("植物来源/Plant", ["plant", "herbal", "botanical", "phytochemical", "ginseng", "astragalus", "polygonatum", "moringa", "radix"]),
    ("真菌来源/Fungal", ["fung", "mushroom", "cordyceps", "morel", "pleurotus", "ganoderma", "phellinus", "sanghuang", "mycelia", "grifola"]),
    ("海藻/海洋来源/Algal", ["alga", "seaweed", "marine", "fucoidan", "ulvan", "microalga", "spirulina", "laminaria", "sargassum"]),
    ("壳聚糖类/Chitosan", ["chitosan", "chitin"]),
    ("寡糖/低聚糖/Oligosaccharide", ["oligosaccharide", "stachyose", "fructo-oligosaccharide", "galacto-oligosaccharide", "xylo-oligosaccharide", "fructooligosaccharide", "galactooligosaccharide"]),
    ("肠道菌群互作/Gut microbiota", ["gut microbiota", "microbiome", "probiotic", "prebiotic", "short-chain fatty acid", "scfa"]),
    ("临床研究/Clinical", ["clinical trial", "randomized", "placebo", "cohort", "patients"]),
]
DEFAULT_CATEGORY = "其他/Other"


def build_common_params(tool, email, api_key=None):
    params = {"tool": tool, "email": email}
    if api_key:
        params["api_key"] = api_key
    return params


def http_get(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def esearch(query, retmax, mindate, maxdate, sort, tool, email, api_key, sleep_sec):
    q = query
    if mindate and maxdate:
        q = '{} AND ("{}"[dp] : "{}"[dp])'.format(query, mindate, maxdate)
    elif mindate:
        q = '{} AND ("{}"[dp] : "3000"[dp])'.format(query, mindate)
    elif maxdate:
        q = '{} AND ("0001"[dp] : "{}"[dp])'.format(query, maxdate)

    params = build_common_params(tool, email, api_key)
    params.update({
        "db": "pubmed",
        "term": q,
        "retmode": "json",
        "retmax": retmax,
        "sort": sort,
    })
    url = BASE + "esearch.fcgi?" + urllib.parse.urlencode(params)
    time.sleep(sleep_sec)
    data = json.loads(http_get(url).decode("utf-8"))
    result = data.get("esearchresult", {})
    count = int(result.get("count", 0))
    idlist = result.get("idlist", [])
    return count, idlist


def efetch(pmids, tool, email, api_key, sleep_sec):
    params = build_common_params(tool, email, api_key)
    params.update({
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "xml",
    })
    url = BASE + "efetch.fcgi?" + urllib.parse.urlencode(params)
    time.sleep(sleep_sec)
    return http_get(url).decode("utf-8")


def _itertext(node):
    return "".join(node.itertext())


def parse_xml(xml_text):
    root = ET.fromstring(xml_text)
    records = []

    for article in root.findall(".//PubmedArticle"):
        rec = {}

        pmid_el = article.find(".//PMID")
        rec["pmid"] = pmid_el.text.strip() if pmid_el is not None and pmid_el.text else ""

        title_el = article.find(".//ArticleTitle")
        rec["title"] = " ".join(_itertext(title_el).split()) if title_el is not None else "[No title]"

        authors = []
        for author in article.findall(".//Author"):
            coll = author.find("CollectiveName")
            if coll is not None and coll.text:
                authors.append(coll.text.strip())
                continue
            last = author.find("LastName")
            if last is not None:
                name = (last.text or "").strip()
                fore = author.find("ForeName")
                if fore is not None and fore.text:
                    name += " " + fore.text.strip()
                if name:
                    authors.append(name)
        rec["authors"] = ", ".join(authors) if authors else "[No authors listed]"

        journal_el = article.find(".//Journal/Title")
        rec["journal"] = journal_el.text.strip() if journal_el is not None and journal_el.text else "[No journal]"

        year = ""
        year_el = article.find(".//PubDate/Year")
        if year_el is not None and year_el.text:
            year = year_el.text.strip()
        else:
            medline_date = article.find(".//PubDate/MedlineDate")
            if medline_date is not None and medline_date.text:
                year = medline_date.text.strip()[:4]
        rec["year"] = year or "[No year]"

        doi = ""
        for el in article.findall(".//ELocationID") + article.findall(".//ArticleId"):
            if el.get("EIdType") == "doi" or el.get("IdType") == "doi":
                doi = (el.text or "").strip()
                break
        rec["doi"] = doi or "[No DOI]"

        abstract_parts = []
        for atext in article.findall(".//AbstractText"):
            label = atext.get("Label")
            text = " ".join(_itertext(atext).split())
            if label:
                text = "{}: {}".format(label, text)
            if text:
                abstract_parts.append(text)
        rec["abstract"] = " ".join(abstract_parts) if abstract_parts else "[No abstract available]"

        records.append(rec)

    return records


def classify_record(rec):
    text = "{} {}".format(rec.get("title", ""), rec.get("abstract", "")).lower()
    for category, keywords in CATEGORY_RULES:
        for kw in keywords:
            if kw in text:
                return category
    return DEFAULT_CATEGORY


def classify_records(records):
    from collections import Counter
    counts = Counter()
    groups = {}
    order = []
    for i, rec in enumerate(records, 1):
        cat = classify_record(rec)
        if cat not in groups:
            groups[cat] = []
            order.append(cat)
        counts[cat] += 1
        groups[cat].append((i, rec))
    return counts, groups, order


def render_classification_section(records):
    counts, groups, order = classify_records(records)
    lines = ["## 分类总结（初筛，供人工复核）\n"]
    lines.append("> 以下为脚本按关键词自动粗分，请结合摘要复核并修正。")
    lines.append("")
    lines.append("| 分类 | 篇数 | 文献编号 |")
    lines.append("|------|------|----------|")
    for cat in order:
        nums = [str(i) for i, _ in groups[cat]]
        lines.append("| {} | {} | {} |".format(cat, counts[cat], ", ".join(nums)))
    lines.append("")
    for cat in order:
        lines.append("### {}\n".format(cat))
        for i, rec in groups[cat]:
            lines.append("- **{}.** {}（{}，PMID {}，DOI {}）".format(i, rec["title"], rec["year"], rec["pmid"], rec["doi"]))
        lines.append("")
    return "\n".join(lines)


def render_markdown(records, query, count, mindate, maxdate, sort, retmax, classify=True):
    lines = []
    lines.append("# PubMed 文献检索结果\n")
    lines.append("> 检索式：`{}`  ".format(query))
    date_range = "{}–{}".format(mindate or "不限", maxdate or "不限")
    lines.append("> 时间范围：{}  ".format(date_range))
    lines.append("> 命中总数：{}，本文件取前 {} 篇  ".format(count, retmax))
    lines.append("> 排序：{}\n".format(sort))

    for i, r in enumerate(records, 1):
        lines.append("## {}. {}\n".format(i, r["title"]))
        lines.append("- **Authors**: {}".format(r["authors"]))
        lines.append("- **Journal**: {}".format(r["journal"]))
        lines.append("- **Year**: {}".format(r["year"]))
        lines.append("- **PMID**: {}".format(r["pmid"]))
        lines.append("- **DOI**: {}\n".format(r["doi"]))
        lines.append("**Abstract**: {}\n".format(r["abstract"]))
        lines.append("---\n")

    if classify:
        lines.append(render_classification_section(records))

    lines.append("_Courtesy of the U.S. National Library of Medicine._  ")
    lines.append("_本文件数据来自 PubMed，仅供研究参考，不构成医疗建议。摘要版权可能归属相应出版商。_\n")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Search PubMed and generate a Markdown citation file.")
    parser.add_argument("--query", required=True, help="PubMed query string (MeSH + free-text terms).")
    parser.add_argument("--retmax", type=int, default=50, help="Maximum number of PMIDs to fetch (default 50).")
    parser.add_argument("--mindate", default=None, help="Start year (e.g. 2021).")
    parser.add_argument("--maxdate", default=None, help="End year (e.g. 2026).")
    parser.add_argument("--sort", default="relevance", choices=["relevance", "pub_date"], help="Sort order.")
    parser.add_argument("--tool", required=True, help="Registered NCBI tool identifier (no internal spaces).")
    parser.add_argument("--email", required=True, help="Registered developer email.")
    parser.add_argument("--api_key", default=None, help="Optional NCBI API key.")
    parser.add_argument("--outfile", required=True, help="Output Markdown path.")
    parser.add_argument("--no-classify", action="store_true", help="Disable the classification summary section.")
    parser.add_argument("--json-out", default=None, help="Optional path to also write records as JSON.")
    parser.add_argument("--sleep", type=float, default=0.34, help="Seconds between requests (default 0.34, ~3 req/s).")
    args = parser.parse_args()

    tool = args.tool.strip()
    if not tool or " " in tool:
        sys.exit("Error: --tool must be a non-empty string with no internal spaces and must be registered with NCBI.")
    if "@" not in args.email:
        sys.exit("Error: --email must be a valid email address registered with NCBI.")

    print("Searching PubMed: {}".format(args.query), file=sys.stderr)
    count, idlist = esearch(
        args.query, args.retmax, args.mindate, args.maxdate,
        args.sort, tool, args.email, args.api_key, args.sleep,
    )
    print("Total hits: {}, retrieving top {}".format(count, len(idlist)), file=sys.stderr)

    if not idlist:
        print("No results found.", file=sys.stderr)
        sys.exit(0)

    records = []
    batch_size = 200
    for i in range(0, len(idlist), batch_size):
        batch = idlist[i:i + batch_size]
        xml_text = efetch(batch, tool, args.email, args.api_key, args.sleep)
        records.extend(parse_xml(xml_text))
        print("Fetched {}/{}".format(len(records), len(idlist)), file=sys.stderr)

    md = render_markdown(records, args.query, count, args.mindate, args.maxdate, args.sort, args.retmax, classify=not args.no_classify)
    with open(args.outfile, "w", encoding="utf-8") as f:
        f.write(md)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
    print("Wrote {} records to {}".format(len(records), args.outfile), file=sys.stderr)


if __name__ == "__main__":
    main()
