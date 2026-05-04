# -*- coding: utf-8 -*-
"""ETF选品脚本 - 基于跟踪误差、信息比率、流动性、费率等维度综合评分"""

import argparse
import io
import json
import sys
import warnings
from datetime import datetime, timedelta

# Windows UTF-8 输出
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import akshare as ak
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

# ── 赛道配置 ──────────────────────────────────────────────
TRACKS = {
    "沪深300": {
        "index_code": "000300",
        "index_source": "zh",
        "candidates": "auto",
        "track_type": "a_share",
        "min_volume": 10000,
        "min_aum": 2,
        "name_keywords": ["沪深300"],
    },
    "中证500": {
        "index_code": "000905",
        "index_source": "zh",
        "candidates": "auto",
        "track_type": "a_share",
        "min_volume": 10000,
        "min_aum": 2,
        "name_keywords": ["中证500"],
    },
    "红利低波": {
        "index_code": "h30269",
        "index_source": "zh",
        "candidates": "auto",
        "track_type": "a_share",
        "min_volume": 5000,
        "min_aum": 1,
        "name_keywords": ["红利低波"],
    },
    "标普500": {
        "index_code": "SPX",
        "index_source": "us",
        "candidates": ["513500", "513650", "159655", "159612"],
        "track_type": "qdii",
        "min_volume": 1000,
    },
    "纳斯达克100": {
        "index_code": "NDX100",
        "index_source": "us",
        "candidates": ["513100", "159659", "513300", "159632", "159696", "159501"],
        "track_type": "qdii",
        "min_volume": 1000,
    },
    "黄金": {
        "index_code": "AU9999",
        "index_source": "commodity",
        "candidates": ["518880", "518850", "518660", "518800", "159934", "159937"],
        "track_type": "commodity",
        "min_volume": 5000,
    },
}

# ── 费率表 ────────────────────────────────────────────────
FEE_MAP = {
    "510300": 0.20, "510310": 0.15, "510500": 0.20, "512890": 0.20,
    "510330": 0.20, "159919": 0.20,
    "513500": 0.60, "513100": 0.80, "159655": 0.60, "159632": 0.80,
    "518800": 0.60, "518880": 0.60,
}
DEFAULT_FEE = {"a_share": 0.50, "qdii": 0.80, "commodity": 0.60}

# ── 日期 ──────────────────────────────────────────────────
TODAY = datetime.now()
START_DATE = (TODAY - timedelta(days=365)).strftime("%Y%m%d")
END_DATE = TODAY.strftime("%Y%m%d")


def get_fee(code, track_type):
    return FEE_MAP.get(code, DEFAULT_FEE.get(track_type, 0.50))


def fetch_etf_hist(code):
    """获取ETF日行情，返回df[date, close, 成交额]"""
    try:
        df = ak.fund_etf_hist_em(
            symbol=code, period="daily", start_date=START_DATE, end_date=END_DATE,
            adjust="qfq"
        )
        if df is None or df.empty:
            return None
        df = df[["日期", "收盘", "成交额"]].copy()
        df.columns = ["date", "close", "amount"]
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").reset_index(drop=True)
        return df
    except Exception as e:
        print(f"  ⚠ 获取 {code} 日行情失败: {e}", file=sys.stderr)
        return None


def fetch_index_hist(code, source):
    """获取指数日行情"""
    try:
        if source == "zh":
            df = ak.index_zh_a_hist(
                symbol=code, period="daily", start_date=START_DATE, end_date=END_DATE
            )
        elif source == "commodity":
            # 使用上海黄金交易所 AU9999 对应 akshare 接口
            df = ak.futures_main_sina(symbol="AU0", start_date=START_DATE, end_date=END_DATE)
            if df is not None and not df.empty:
                df = df.rename(columns={"date": "日期", "close": "收盘"})
        else:
            # 美股指数：用SPY/QQQ作为代理
            proxy = "SPY" if code == "SPX" else "QQQ"
            df = ak.stock_us_hist(symbol=proxy, period="daily", adjust="qfq")
            if df is not None and not df.empty:
                df = df.rename(columns={"Date": "日期", "Close": "收盘"})

        if df is None or df.empty:
            return None
        df = df[["日期", "收盘"]].copy()
        df.columns = ["date", "close"]
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").reset_index(drop=True)
        return df
    except Exception as e:
        print(f"  ⚠ 获取指数 {code} 行情失败: {e}", file=sys.stderr)
        return None


def fetch_etf_spot():
    """获取所有ETF实时数据"""
    try:
        df = ak.fund_etf_spot_em()
        if df is not None and not df.empty:
            df = df.rename(columns={
                "代码": "code", "名称": "name", "最新价": "price",
                "涨跌幅": "pct", "成交额": "amount",
            })
        return df
    except Exception as e:
        print(f"  ⚠ 获取ETF实时数据失败: {e}", file=sys.stderr)
        return None


def auto_discover_candidates(track_name, spot_df, min_volume):
    """自动从spot数据中按名称关键词筛选候选ETF"""
    if spot_df is None or spot_df.empty:
        return []
    keywords = TRACKS[track_name].get("name_keywords", [track_name])
    mask = spot_df["name"].apply(
        lambda n: any(kw in n for kw in keywords)
    )
    candidates = spot_df[mask].copy()
    if "amount" in candidates.columns:
        candidates["amount"] = pd.to_numeric(candidates["amount"], errors="coerce")
        # akshare spot数据成交额单位是元，min_volume配置的是万元
        candidates = candidates[candidates["amount"] >= min_volume * 10000]
    return candidates["code"].tolist()


def score_a_share(results_df, index_df, track_cfg):
    """A股赛道评分"""
    scored = []
    for _, row in results_df.iterrows():
        code = row["code"]
        name = row["name"]
        etf_df = row["hist"]
        if etf_df is None or etf_df.empty or index_df is None or index_df.empty:
            scored.append({"code": code, "name": name, "score": 0, "error": "数据缺失"})
            continue

        merged = pd.merge(etf_df, index_df, on="date", suffixes=("_etf", "_idx"))
        if merged.shape[0] < 60:
            scored.append({"code": code, "name": name, "score": 0, "error": "数据不足"})
            continue

        ret_etf = merged["close_etf"].pct_change().dropna()
        ret_idx = merged["close_idx"].pct_change().dropna()
        excess = ret_etf - ret_idx

        tracking_error = excess.std() * np.sqrt(252)
        info_ratio = (excess.mean() / excess.std() * np.sqrt(252)) if excess.std() > 0 else 0
        daily_amount = etf_df["amount"].tail(60).mean() / 10000  # 万元
        premium = (merged["close_etf"] / merged["close_idx"] - 1)
        premium_vol = premium.std()
        fee = get_fee(code, track_cfg["track_type"])

        scored.append({
            "code": code, "name": name,
            "tracking_error": tracking_error,
            "info_ratio": info_ratio,
            "daily_amount": daily_amount,
            "premium_vol": premium_vol,
            "fee": fee,
        })

    df = pd.DataFrame(scored)
    if df.empty:
        return df

    # 归一化评分
    valid = df[df["error"].isna() if "error" in df.columns else pd.Series(True, index=df.index)].copy()
    if valid.empty:
        return df

    for col in ["tracking_error", "premium_vol", "fee"]:
        rng = valid[col].max() - valid[col].min()
        if rng > 0:
            # 越低越好：max得0分，min得100分
            valid[col + "_norm"] = (valid[col].max() - valid[col]) / rng * 100
        else:
            valid[col + "_norm"] = 100

    for col in ["info_ratio", "daily_amount"]:
        rng = valid[col].max() - valid[col].min()
        if rng > 0:
            valid[col + "_norm"] = (valid[col] - valid[col].min()) / rng * 100
        else:
            valid[col + "_norm"] = 100

    valid["score"] = (
        valid["tracking_error_norm"] * 0.30
        + valid["info_ratio_norm"] * 0.25
        + valid["daily_amount_norm"] * 0.20
        + valid["premium_vol_norm"] * 0.15
        + valid["fee_norm"] * 0.10
    )
    valid = valid.sort_values("score", ascending=False).reset_index(drop=True)
    valid["rank"] = range(1, len(valid) + 1)
    return valid


def score_simple(results_df, track_cfg, return_weight=0.40, volume_weight=0.35, fee_weight=0.25):
    """QDII/商品赛道评分（无指数基准）"""
    scored = []
    for _, row in results_df.iterrows():
        code = row["code"]
        name = row["name"]
        etf_df = row["hist"]
        if etf_df is None or etf_df.empty:
            scored.append({"code": code, "name": name, "score": 0, "error": "数据缺失"})
            continue

        total_ret = (etf_df["close"].iloc[-1] / etf_df["close"].iloc[0] - 1)
        n_days = (etf_df["date"].iloc[-1] - etf_df["date"].iloc[0]).days
        ann_ret = (1 + total_ret) ** (365 / max(n_days, 1)) - 1 if n_days > 0 else 0
        daily_amount = etf_df["amount"].tail(60).mean() / 10000
        fee = get_fee(code, track_cfg["track_type"])

        scored.append({
            "code": code, "name": name,
            "ann_ret": ann_ret,
            "daily_amount": daily_amount,
            "fee": fee,
        })

    df = pd.DataFrame(scored)
    if df.empty:
        return df

    valid = df[df["error"].isna() if "error" in df.columns else pd.Series(True, index=df.index)].copy()
    if valid.empty:
        return df

    for col in ["ann_ret", "daily_amount"]:
        rng = valid[col].max() - valid[col].min()
        if rng > 0:
            valid[col + "_norm"] = (valid[col] - valid[col].min()) / rng * 100
        else:
            valid[col + "_norm"] = 100

    rng = valid["fee"].max() - valid["fee"].min()
    if rng > 0:
        valid["fee_norm"] = (1 - (valid["fee"] - valid["fee"].min()) / rng) * 100
    else:
        valid["fee_norm"] = 100

    valid["score"] = (
        valid["ann_ret_norm"] * return_weight
        + valid["daily_amount_norm"] * volume_weight
        + valid["fee_norm"] * fee_weight
    )
    valid = valid.sort_values("score", ascending=False).reset_index(drop=True)
    valid["rank"] = range(1, len(valid) + 1)
    return valid


def analyze_track(track_name, spot_df=None):
    """分析单个赛道，返回评分df"""
    cfg = TRACKS[track_name]
    print(f"📊 正在分析赛道: {track_name} ...")

    # 获取候选列表
    if cfg["candidates"] == "auto":
        if spot_df is None:
            spot_df = fetch_etf_spot()
        codes = auto_discover_candidates(track_name, spot_df, cfg.get("min_volume", 0))
        if not codes:
            print(f"  ⚠ 未找到 {track_name} 候选ETF", file=sys.stderr)
            return pd.DataFrame()
    else:
        codes = cfg["candidates"]

    print(f"  候选ETF数量: {len(codes)}")

    # 获取ETF行情
    results = []
    name_map = {}
    if spot_df is not None and not spot_df.empty:
        name_map = dict(zip(spot_df["code"], spot_df["name"]))

    for code in codes:
        hist = fetch_etf_hist(code)
        name = name_map.get(code, code)
        if hist is not None and not hist.empty and code in name_map:
            pass
        results.append({"code": code, "name": name, "hist": hist})

    results_df = pd.DataFrame(results)

    # 获取指数行情（仅A股和商品需要）
    index_df = None
    if cfg["index_source"] in ("zh", "commodity"):
        index_df = fetch_index_hist(cfg["index_code"], cfg["index_source"])

    # 评分
    if cfg["track_type"] == "a_share":
        scored = score_a_share(results_df, index_df, cfg)
    elif cfg["track_type"] == "commodity":
        scored = score_simple(results_df, cfg, return_weight=0.30, volume_weight=0.40, fee_weight=0.30)
    else:  # qdii
        scored = score_simple(results_df, cfg, return_weight=0.40, volume_weight=0.35, fee_weight=0.25)

    return scored


def format_markdown(track_name, scored_df):
    """格式化为Markdown"""
    lines = [
        f"# {track_name} ETF 排名",
        f"> 数据区间：{START_DATE[:4]}-{START_DATE[4:6]}-{START_DATE[6:]} 至 {END_DATE[:4]}-{END_DATE[4:6]}-{END_DATE[6:]} | 候选数：{len(scored_df)}",
        "",
    ]

    if scored_df.empty:
        lines.append("暂无数据")
        return "\n".join(lines)

    # 判断赛道类型以确定列
    has_te = "tracking_error" in scored_df.columns
    if has_te:
        header = "| 排名 | 代码 | 名称 | 综合评分 | 跟踪误差 | 信息比率 | 日均成交额(万) | 折溢价波动 | 费率 |"
        sep = "|------|------|------|----------|----------|----------|---------------|------------|------|"
    else:
        header = "| 排名 | 代码 | 名称 | 综合评分 | 年化收益率 | 日均成交额(万) | 费率 |"
        sep = "|------|------|------|----------|------------|---------------|------|"

    lines.extend([header, sep])

    for _, row in scored_df.iterrows():
        if "error" in row and pd.notna(row.get("error")):
            lines.append(f"| - | {row['code']} | {row['name']} | 数据缺失 | - | - | - | - | - |")
            continue
        score = row.get("score", 0)
        fee_str = f"{row.get('fee', 0):.2f}%"
        amount = f"{row.get('daily_amount', 0):.0f}"

        if has_te:
            lines.append(
                f"| {row['rank']} | {row['code']} | {row['name']} | {score:.1f} "
                f"| {row.get('tracking_error', 0):.4f} | {row.get('info_ratio', 0):.2f} "
                f"| {amount} | {row.get('premium_vol', 0):.4f} | {fee_str} |"
            )
        else:
            lines.append(
                f"| {row['rank']} | {row['code']} | {row['name']} | {score:.1f} "
                f"| {row.get('ann_ret', 0):.2%} | {amount} | {fee_str} |"
            )

    return "\n".join(lines)


def format_json(scored_df):
    """格式化为JSON"""
    if scored_df.empty:
        return json.dumps([], ensure_ascii=False, indent=2)
    # 只保留需要的列
    cols = ["rank", "code", "name", "score"]
    for c in ["tracking_error", "info_ratio", "daily_amount", "premium_vol", "fee", "ann_ret"]:
        if c in scored_df.columns:
            cols.append(c)
    out = scored_df[cols].to_dict(orient="records")
    return json.dumps(out, ensure_ascii=False, indent=2, default=str)


def find_track_for_code(code):
    """查找ETF所属赛道"""
    for name, cfg in TRACKS.items():
        if cfg["candidates"] == "auto":
            continue
        if code in cfg["candidates"]:
            return name
    return None


def main():
    parser = argparse.ArgumentParser(description="ETF选品工具")
    parser.add_argument("--track", type=str, help="指定赛道名称")
    parser.add_argument("--code", type=str, help="指定ETF代码")
    parser.add_argument("--format", type=str, default="markdown", choices=["markdown", "json"], help="输出格式")
    args = parser.parse_args()

    if args.code:
        # 模式C：验证指定ETF
        track_name = find_track_for_code(args.code)
        if not track_name:
            # 尝试所有auto赛道
            spot_df = fetch_etf_spot()
            for name, cfg in TRACKS.items():
                if cfg["candidates"] == "auto":
                    candidates = auto_discover_candidates(name, spot_df, cfg.get("min_volume", 0))
                    if args.code in candidates:
                        track_name = name
                        break
        if not track_name:
            print(f"未找到ETF {args.code} 所属赛道", file=sys.stderr)
            sys.exit(1)
        scored = analyze_track(track_name)
        if args.format == "json":
            print(format_json(scored))
        else:
            md = format_markdown(track_name, scored)
            print(md)
            # 高亮目标ETF
            target = scored[scored["code"] == args.code]
            if not target.empty:
                r = target.iloc[0]
                print(f"\n📌 **{args.code}** 在 {track_name} 中排名第 **{r.get('rank', '?')}**，评分 **{r.get('score', 0):.1f}**")

    elif args.track:
        # 模式B：单赛道
        if args.track not in TRACKS:
            print(f"未知赛道: {args.track}，可选: {list(TRACKS.keys())}", file=sys.stderr)
            sys.exit(1)
        scored = analyze_track(args.track)
        if args.format == "json":
            print(format_json(scored))
        else:
            print(format_markdown(args.track, scored))

    else:
        # 模式A：全赛道
        print("=" * 60)
        print("  ETF 全赛道扫描")
        print("=" * 60)
        spot_df = fetch_etf_spot()
        output = []
        for track_name in TRACKS:
            scored = analyze_track(track_name, spot_df=spot_df)
            if args.format == "json":
                output.append({track_name: json.loads(format_json(scored))})
            else:
                output.append(format_markdown(track_name, scored))
                output.append("")

        if args.format == "json":
            print(json.dumps(output, ensure_ascii=False, indent=2))
        else:
            print("\n".join(output))


if __name__ == "__main__":
    main()
