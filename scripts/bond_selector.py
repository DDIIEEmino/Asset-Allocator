# -*- coding: utf-8 -*-
"""
短债基金选品脚本 v4 - 天天基金索引 + 好买基金详情
修复: 仅保留C份额/扩展流动性排除关键词/名称前缀分组去重
依赖: requests, pandas, numpy
用法:
    python bond_selector.py                          # 全量扫描
    python bond_selector.py --code 006835            # 查看指定基金
    python bond_selector.py --format json            # JSON输出
"""

import argparse
import sys
import io
import json
import re
import time
import random
import warnings
from datetime import datetime
from pathlib import Path

import requests
import pandas as pd
import numpy as np

warnings.filterwarnings("ignore")

# ============================================================
# 配置
# ============================================================
EASTMONEY_INDEX_URL = "https://fund.eastmoney.com/js/fundcode_search.js"
HOWBUY_URL = "https://www.howbuy.com/fund/{}/"
REPORT_PATH = Path(__file__).parent / "bond_report_v4.md"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
]

WEIGHTS = {
    "return_1y": 0.20,
    "return_3y": 0.10,
    "rank_pct": 0.25,
    "std_annual": 0.15,
    "sharpe": 0.20,
    "scale": 0.10,
}

REQUEST_INTERVAL = 1.0
RETRY_WAIT = 60

# Set UTF-8 encoding
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")


# ============================================================
# Step 1: 动态获取候选池
# ============================================================
def fetch_eastmoney_index():
    """下载天天基金全量基金索引"""
    print("[Step 1] 下载天天基金基金索引...")
    resp = requests.get(EASTMONEY_INDEX_URL, timeout=30,
                        headers={"User-Agent": random.choice(USER_AGENTS)})
    resp.encoding = "utf-8"
    return resp.text


def parse_eastmoney_index(js_text):
    """从索引JS中提取所有基金条目: (code, name, type)"""
    pattern = r'\["(\d{6})","[^"]*","([^"]*?)","([^"]*?)","[^"]*"\]'
    entries = []
    for m in re.finditer(pattern, js_text):
        code, name, ftype = m.group(1), m.group(2), m.group(3)
        entries.append((code, name, ftype))
    return entries


def filter_candidates(entries):
    """
    筛选短债/中短债基金候选池
    规则：
    1. 类型包含"债券型"且名称包含"短债"或"中短债"或"超短债"
    2. 排除流动性受限基金（持有期/定开/滚动持有）
    3. 排除F/I/D/R/Z/V/H/Q/Y等场外专销份额
    4. 仅保留C份额；若无C份额则保留A份额
    """
    # 初筛：类型含"债券型" 且 名称含短债关键词
    short_bond = [(c, n, t) for c, n, t in entries
                  if "债券型" in t and ("短债" in n or "中短债" in n)]
    print(f"  索引中债券型+短债相关: {len(short_bond)} 只")

    # 排除流动性受限基金（扩展关键词）
    def is_liquid(name):
        blacklist = ["持有期", "定开", "滚动持有", "封闭", "锁定期",
                     "最短持有", "定期开放", "封闭式"]
        for kw in blacklist:
            if kw in name:
                return False
        return True

    short_bond = [(c, n, t) for c, n, t in short_bond if is_liquid(n)]
    print(f"  排除流动性受限后: {len(short_bond)} 只")

    # 排除场外专销份额（后缀黑名单）
    def valid_share(name):
        suffix_blacklist = set("FIDRZVHQY")
        if name and name[-1] in suffix_blacklist:
            return False
        return True

    short_bond = [(c, n, t) for c, n, t in short_bond if valid_share(n)]
    print(f"  排除场外专销份额后: {len(short_bond)} 只")

    # 按基金名称前缀分组（同一基金的不同份额名称差异在最后1-2个字符）
    # 比base_code更可靠，因为基金代码前5位不一定对应同一基金
    def share_type(name):
        """提取份额类型：最后一个字母（C/A/E等）"""
        stripped = name.rstrip()
        if stripped and stripped[-1].isalpha() and len(stripped) > 2:
            return stripped[-1].upper()
        return "X"  # 无明确份额标识

    def name_prefix(name):
        """提取基金名称前缀（去掉份额后缀）"""
        stripped = name.rstrip()
        # 去掉末尾的份额字母（A/C/E等）
        if stripped and stripped[-1].isalpha() and len(stripped) > 2:
            # 检查是否是单字母份额后缀
            return stripped[:-1]
        return stripped

    from collections import defaultdict
    groups = defaultdict(list)
    for c, n, t in short_bond:
        prefix = name_prefix(n)
        groups[prefix].append((c, n, t))

    # 每组选择最优份额：仅C份额
    selected = []
    for prefix, items in groups.items():
        c_share = [(c, n, t) for c, n, t in items if share_type(n) == "C"]
        if c_share:
            selected.append(c_share[0])
        # 不再fallback到A份额——蓄水池定位只需要C份额（无申购费、持有>30天无赎回费）
        # 如果没有C份额，跳过该基金

    print(f"  仅保留C份额后候选池: {len(selected)} 只")
    return selected


# ============================================================
# Step 2: 从好买基金抓取详情
# ============================================================
def fetch_howbuy(code, session):
    """抓取好买基金详情页，返回HTML"""
    url = HOWBUY_URL.format(code)
    headers = {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    for attempt in range(2):
        try:
            resp = session.get(url, headers=headers, timeout=15)
            resp.encoding = "utf-8"
            if resp.status_code == 200:
                return resp.text
            elif resp.status_code == 403 or resp.status_code == 429:
                print(f"  [!] {code} 被限流({resp.status_code})，等待{RETRY_WAIT}秒...")
                time.sleep(RETRY_WAIT)
            else:
                return None
        except Exception as e:
            if attempt == 0:
                print(f"  [!] {code} 请求失败: {e}，重试...")
                time.sleep(5)
            else:
                print(f"  [X] {code} 两次失败，跳过")
                return None
    return None


def _parse_perf_table(html):
    """解析好买业绩表现大表，提取各区间回报、排名、四分位"""
    result = {}
    tables = re.findall(r'<table[^>]*>(.*?)</table>', html, re.DOTALL)
    for t in tables:
        if '同类排名' in t and '近1年' in t[:2000]:
            rows = re.findall(r'<tr[^>]*>(.*?)</tr>', t, re.DOTALL)
            row_map = {}
            headers = []
            for row in rows:
                cells = re.findall(r'<td[^>]*>\s*(.*?)\s*</td>', row, re.DOTALL)
                clean = [re.sub(r'<[^>]+>', '', c).strip() for c in cells]
                if not clean:
                    continue
                label = clean[0]
                values = clean[1:]
                row_map[label] = values
                # First row with empty label is the header
                if not label and '近1年' in values:
                    headers = values
            # Headers: 今年以来, 近1周, 近1月, 近3月, 近6月, 近1年, 近2年, 近3年
            # 近1年 is index 5
            ret_row = row_map.get('区间回报', [])
            rank_row = row_map.get('同类排名', [])

            # Fallback: find by header position
            idx_1y = None
            for i, h in enumerate(headers):
                if h == '近1年':
                    idx_1y = i
                    break
            if idx_1y is None and len(headers) >= 6:
                idx_1y = 5

            if idx_1y is not None and idx_1y < len(ret_row):
                m = re.search(r'([-\d.]+)%', ret_row[idx_1y])
                result['return_1y'] = float(m.group(1)) if m else None

            if idx_1y is not None and idx_1y < len(ret_row):
                # 近3年
                idx_3y = None
                for i, h in enumerate(headers):
                    if h == '近3年':
                        idx_3y = i
                        break
                if idx_3y is not None and idx_3y < len(ret_row):
                    m = re.search(r'([-\d.]+)%', ret_row[idx_3y])
                    result['return_3y'] = float(m.group(1)) if m else None

            # Rank 1y
            if idx_1y is not None and idx_1y < len(rank_row):
                m = re.search(r'(\d+)/(\d+)', rank_row[idx_1y])
                if m:
                    result['rank_1y'] = int(m.group(1))
                    result['rank_total_1y'] = int(m.group(2))
                    result['rank_pct'] = (1 - result['rank_1y'] / result['rank_total_1y']) * 100

            # Quartile 1y - find by prefix
            quartile_vals = None
            for key, vals in row_map.items():
                if '四分位排名' in key:
                    quartile_vals = vals
                    break
            if quartile_vals and idx_1y is not None and idx_1y < len(quartile_vals):
                result['quartile'] = quartile_vals[idx_1y] or "缺失"
            break
    return result


def _parse_risk_table(html):
    """解析风险指标表（标准差、夏普比率）"""
    result = {}
    tables = re.findall(r'<table[^>]*>(.*?)</table>', html, re.DOTALL)
    for t in tables:
        if '年化标准差' in t and '年化夏普' in t:
            rows = re.findall(r'<tr[^>]*>(.*?)</tr>', t, re.DOTALL)
            for row in rows:
                cells = re.findall(r'<td[^>]*>\s*(.*?)\s*</td>', row, re.DOTALL)
                clean = [re.sub(r'<[^>]+>', '', c).strip() for c in cells]
                if not clean:
                    continue
                label = clean[0]
                values = clean[1:]
                if '年化标准差' in label and len(values) >= 1:
                    try:
                        result['std_annual'] = float(values[0])
                    except ValueError:
                        pass
                if '年化夏普' in label and len(values) >= 1:
                    try:
                        result['sharpe'] = float(values[0])
                    except ValueError:
                        pass
            break
    return result


def parse_howbuy(html, code):
    """从好买HTML中提取基金详情"""
    data = {"code": code}

    # 基金名称
    m = re.search(r'<title>(.*?)</title>', html)
    data["name"] = m.group(1).strip() if m else "缺失"

    # 二次验证：名称必须包含"债"或"短"
    if data["name"] != "缺失":
        if "债" not in data["name"] and "短" not in data["name"]:
            data["valid"] = False
            return data
    data["valid"] = True

    # 规模
    m = re.search(r'最新规模<span>([\d.]+)亿</span>', html)
    data["scale"] = float(m.group(1)) if m else None

    # 业绩表现大表
    perf = _parse_perf_table(html)
    data.update(perf)

    # 风险指标表
    risk = _parse_risk_table(html)
    data.update(risk)

    # Fill defaults
    data.setdefault("return_1y", None)
    data.setdefault("return_3y", None)
    data.setdefault("rank_1y", None)
    data.setdefault("rank_total_1y", None)
    data.setdefault("rank_pct", None)
    data.setdefault("quartile", "缺失")
    data.setdefault("std_annual", None)
    data.setdefault("sharpe", None)

    # 基金经理
    m = re.search(r'基金经理</h3>.*?<a[^>]*>([^<]+)</a>', html, re.DOTALL)
    data["manager"] = m.group(1).strip() if m else "缺失"

    # 经理从业时间
    m = re.search(r'从业时间[：:]\s*(\d+)年(\d+)天', html)
    if m:
        data["manager_exp_years"] = int(m.group(1))
        data["manager_exp_days"] = int(m.group(2))
    else:
        data["manager_exp_years"] = None
        data["manager_exp_days"] = None

    # 基金公司
    m = re.search(r'公司简称：<a[^>]*>([^<]+)</a>', html)
    data["company"] = m.group(1).strip() if m else "缺失"

    return data


# ============================================================
# Step 4: 评分体系
# ============================================================
def score_funds(df):
    """6维度加权评分"""
    scored = df.copy()

    # 近1年收益 (越高越好)
    col = scored["return_1y"].dropna()
    if len(col) > 1:
        mn, mx = col.min(), col.max()
        scored["s_return_1y"] = scored["return_1y"].apply(
            lambda x: (x - mn) / (mx - mn) * 100 if pd.notna(x) and mx != mn else 50)
    else:
        scored["s_return_1y"] = 50

    # 近3年收益 (越高越好，缺失用近1年代替)
    scored["return_3y_eff"] = scored["return_3y"].fillna(scored["return_1y"])
    col = scored["return_3y_eff"].dropna()
    if len(col) > 1:
        mn, mx = col.min(), col.max()
        scored["s_return_3y"] = scored["return_3y_eff"].apply(
            lambda x: (x - mn) / (mx - mn) * 100 if pd.notna(x) and mx != mn else 50)
    else:
        scored["s_return_3y"] = 50

    # 同类排名百分位 (越高越好)
    col = scored["rank_pct"].dropna()
    if len(col) > 1:
        mn, mx = col.min(), col.max()
        scored["s_rank_pct"] = scored["rank_pct"].apply(
            lambda x: (x - mn) / (mx - mn) * 100 if pd.notna(x) and mx != mn else 50)
    else:
        scored["s_rank_pct"] = 50

    # 年化标准差 (越低越好)
    col = scored["std_annual"].dropna()
    if len(col) > 1:
        mn, mx = col.min(), col.max()
        scored["s_std"] = scored["std_annual"].apply(
            lambda x: (mx - x) / (mx - mn) * 100 if pd.notna(x) and mx != mn else 50)
    else:
        scored["s_std"] = 50

    # 夏普比率 (越高越好)
    col = scored["sharpe"].dropna()
    if len(col) > 1:
        mn, mx = col.min(), col.max()
        scored["s_sharpe"] = scored["sharpe"].apply(
            lambda x: (x - mn) / (mx - mn) * 100 if pd.notna(x) and mx != mn else 50)
    else:
        scored["s_sharpe"] = 50

    # 规模 (10-100亿最优，用高斯映射)
    def scale_score(x):
        if pd.isna(x):
            return 50
        optimal = 50
        sigma = 80
        return 100 * np.exp(-0.5 * ((x - optimal) / sigma) ** 2)
    scored["s_scale"] = scored["scale"].apply(scale_score)

    # 加权总分
    scored["total_score"] = (
        WEIGHTS["return_1y"] * scored["s_return_1y"]
        + WEIGHTS["return_3y"] * scored["s_return_3y"]
        + WEIGHTS["rank_pct"] * scored["s_rank_pct"]
        + WEIGHTS["std_annual"] * scored["s_std"]
        + WEIGHTS["sharpe"] * scored["s_sharpe"]
        + WEIGHTS["scale"] * scored["s_scale"]
    )

    scored = scored.sort_values("total_score", ascending=False).reset_index(drop=True)
    scored["rank"] = range(1, len(scored) + 1)
    return scored


# ============================================================
# Step 5: 输出报告
# ============================================================
def generate_markdown(scored, total_candidates, valid_count, skipped_count, invalid_count):
    """生成Markdown报告"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = []
    lines.append(f"# 短债基金量化选品报告 v4")
    lines.append(f"\n> 生成时间: {now}")
    lines.append(f"> 候选池来源: 天天基金全量索引 → 好买基金详情")
    lines.append(f"> 数据仅供参考，不构成投资建议\n")

    # 候选池概况
    lines.append("## 候选池概况")
    lines.append(f"| 指标 | 数量 |")
    lines.append(f"|------|------|")
    lines.append(f"| 天天基金索引中提取（短债相关） | {total_candidates} |")
    lines.append(f"| 好买详情抓取成功 | {valid_count} |")
    lines.append(f"| 抓取失败/跳过 | {skipped_count} |")
    lines.append(f"| 二次验证排除（非债券） | {invalid_count} |")
    lines.append(f"| 最终纳入评分 | {len(scored)} |\n")

    lines.append("")

    # Top 20
    lines.append("## Top 20 短债基金排名")
    top20 = scored.head(20)
    lines.append("| 排名 | 代码 | 名称 | 评分 | 近1年 | 近3年 | 排名百分位 | 标准差 | 夏普 | 规模(亿) | 经理 | 公司 |")
    lines.append("|------|------|------|------|-------|-------|-----------|--------|------|----------|------|------|")
    for _, r in top20.iterrows():
        ret1 = f"{r['return_1y']:.2f}" if pd.notna(r["return_1y"]) else "—"
        ret3 = f"{r['return_3y']:.2f}" if pd.notna(r["return_3y"]) else "—"
        rpct = f"{r['rank_pct']:.1f}" if pd.notna(r["rank_pct"]) else "—"
        std = f"{r['std_annual']:.2f}" if pd.notna(r["std_annual"]) else "—"
        shp = f"{r['sharpe']:.2f}" if pd.notna(r["sharpe"]) else "—"
        scl = f"{r['scale']:.2f}" if pd.notna(r["scale"]) else "—"
        mgr = str(r.get("manager", "—"))
        # 标记从业年限
        if pd.notna(r.get("manager_exp_years")):
            yrs = int(r["manager_exp_years"])
            if yrs < 3:
                mgr += " ⚠️"
            elif yrs >= 5:
                mgr += " ✓"
        mark = ""
        name_short = str(r["name"])[:20]
        company_short = str(r.get("company", "—"))[:8]
        lines.append(f"| {int(r['rank'])} | {r['code']} | {name_short}{mark} | {r['total_score']:.2f} | {ret1} | {ret3} | {rpct} | {std} | {shp} | {scl} | {mgr} | {company_short} |")
    lines.append("")

    # 推荐结论
    lines.append("## 推荐结论")
    if len(scored) >= 3:
        t1 = scored.iloc[0]
        t2 = scored.iloc[1]
        t3 = scored.iloc[2]
        lines.append(f"1. 🥇 **{t1['name']}**（{t1['code']}）评分 {t1['total_score']:.2f}")
        lines.append(f"2. 🥈 **{t2['name']}**（{t2['code']}）评分 {t2['total_score']:.2f}")
        lines.append(f"3. 🥉 **{t3['name']}**（{t3['code']}）评分 {t3['total_score']:.2f}")
        lines.append("")
    lines.append("")
    lines.append("---")
    lines.append("*报告由 bond_selector v3 自动生成 | 数据源: 天天基金索引 + 好买基金*")

    return "\n".join(lines)


def generate_json(scored, meta):
    """生成JSON输出"""
    records = scored.to_dict(orient="records")
    # Convert numpy types
    for r in records:
        for k, v in r.items():
            if isinstance(v, (np.integer,)):
                r[k] = int(v)
            elif isinstance(v, (np.floating,)):
                r[k] = float(v)
    result = {"meta": meta, "funds": records}
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================
# Main
# ============================================================
def main():
    parser = argparse.ArgumentParser(description="短债基金选品 v3")
    parser.add_argument("--code", help="仅查看指定基金")
    parser.add_argument("--format", choices=["md", "json"], default="md", help="输出格式")
    parser.add_argument("--no-save", action="store_true", help="不保存文件")
    args = parser.parse_args()

    session = requests.Session()

    # Step 1: 动态获取候选池
    js_text = fetch_eastmoney_index()
    entries = parse_eastmoney_index(js_text)
    print(f"  索引中共 {len(entries)} 只基金")

    candidates = filter_candidates(entries)

    if args.code:
        candidates = [(c, n, t) for c, n, t in candidates if c == args.code]
        if not candidates:
            print(f"未找到基金 {args.code}，尝试直接抓取...")
            candidates = [(args.code, args.code, "直接查询")]

    # Step 2: 抓取好买详情
    print(f"\n[Step 2] 抓取好买基金详情（共{len(candidates)}只）...")
    all_data = []
    skipped = 0
    invalid = 0

    for i, (code, name, ftype) in enumerate(candidates):
        print(f"  [{i+1}/{len(candidates)}] {code} {name}...", end="", flush=True)
        html = fetch_howbuy(code, session)
        if html is None:
            print(" 失败")
            skipped += 1
            continue
        data = parse_howbuy(html, code)
        if not data.get("valid"):
            print(f" 排除（名称: {data['name']}）")
            invalid += 1
            continue
        ret1y = data.get('return_1y')
        print(f" OK 规模={data.get('scale', '?')}亿 近1年={ret1y:.2f}%" if pd.notna(ret1y) else f" OK 规模={data.get('scale', '?')}亿 近1年=None%")
        all_data.append(data)
        time.sleep(REQUEST_INTERVAL)

    print(f"\n  成功: {len(all_data)}, 跳过: {skipped}, 排除: {invalid}")

    if not all_data:
        print("没有有效数据，退出")
        sys.exit(1)

    # Step 4: 评分
    print(f"\n[Step 3] 评分排名...")
    df = pd.DataFrame(all_data)
    scored = score_funds(df)

    # Step 5: 输出
    print(f"\n[Step 4] 生成报告...")

    meta = {
        "version": "v3",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "total_candidates": len(candidates),
        "valid_count": len(all_data),
        "skipped_count": skipped,
        "invalid_count": invalid,
        "final_count": len(scored),
    }

    if args.format == "json":
        report = generate_json(scored, meta)
    else:
        report = generate_markdown(scored, len(candidates), len(all_data), skipped, invalid)
    print(report)

    if not args.no_save:
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(REPORT_PATH, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"\n报告已保存: {REPORT_PATH}")


if __name__ == "__main__":
    main()
