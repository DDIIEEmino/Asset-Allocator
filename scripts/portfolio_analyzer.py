#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Portfolio Analyzer - 投资组合分析器
分析投资组合的风险收益特征
"""

import json
import sys
import re
from datetime import datetime, timedelta
import numpy as np
import pandas as pd

try:
    import akshare as ak
except ImportError:
    print("Error: akshare not installed. Run: pip install akshare")
    sys.exit(1)


def get_stock_price(stock_code: str) -> dict:
    """获取股票实时价格"""
    # 输入验证：股票代码必须是6位数字
    if not re.match(r'^\d{6}$', stock_code):
        return {"error": "Invalid stock code format"}
    
    try:
        df = ak.stock_zh_a_spot_em()
        stock = df[df['代码'] == stock_code]
        if len(stock) > 0:
            return {
                "code": stock_code,
                "name": str(stock.iloc[0]['名称']),
                "price": float(stock.iloc[0]['最新价']),
                "change_pct": float(stock.iloc[0]['涨跌幅']),
                "volume": float(stock.iloc[0]['成交量']),
                "turnover": float(stock.iloc[0]['换手率'])
            }
    except Exception as e:
        return {"error": "Data fetch error"}
    return {"error": "No data"}


def get_fund_nav(fund_code: str) -> dict:
    """获取基金净值数据"""
    # 输入验证：基金代码必须是6位数字或字母数字组合
    if not re.match(r'^[0-9A-Za-z]{6}$', fund_code):
        return {"error": "Invalid fund code format"}
    
    try:
        df = ak.fund_open_fund_info_em(fund=fund_code, indicator="单位净值走势")
        if df is not None and len(df) > 0:
            latest = df.iloc[-1]
            return {
                "nav": float(latest.get("单位净值", 0)),
                "date": str(latest.get("净值日期", "")),
                "name": fund_code
            }
    except Exception as e:
        return {"error": "Data fetch error"}
    return {"error": "No data"}


def get_index_data(index_code: str = "sh000001") -> dict:
    """获取指数数据 (默认沪深300)"""
    try:
        df = ak.stock_zh_index_spot_em()
        idx = df[df['代码'] == index_code]
        if len(idx) > 0:
            return {
                "code": index_code,
                "name": str(idx.iloc[0]['名称']),
                "price": float(idx.iloc[0]['最新价']),
                "change_pct": float(idx.iloc[0]['涨跌幅'])
            }
    except Exception as e:
        return {"error": str(e)}
    return {"error": "No data"}


def analyze_portfolio(portfolio: dict) -> dict:
    """
    分析投资组合
    portfolio format:
    {
        "holdings": [
            {"type": "stock", "code": "600519", "shares": 100, "cost": 1800},
            {"type": "fund", "code": "000001", "shares": 1000, "cost": 1.5},
            {"type": "cash", "amount": 50000}
        ]
    }
    """
    results = {
        "analysis_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "holdings": [],
        "summary": {},
        "risk_metrics": {}
    }
    
    total_value = 0
    total_cost = 0
    holdings_detail = []
    
    for holding in portfolio.get("holdings", []):
        h_type = holding.get("type")
        
        if h_type == "stock":
            stock_data = get_stock_price(holding.get("code"))
            if "error" not in stock_data:
                current_price = stock_data.get("price", 0)
                shares = holding.get("shares", 0)
                cost = holding.get("cost", 0)
                value = current_price * shares
                profit = value - (cost * shares)
                profit_pct = (profit / (cost * shares) * 100) if cost > 0 else 0
                
                holdings_detail.append({
                    "type": "stock",
                    "code": holding.get("code"),
                    "name": stock_data.get("name"),
                    "shares": shares,
                    "cost_price": cost,
                    "current_price": current_price,
                    "value": value,
                    "profit": profit,
                    "profit_pct": round(profit_pct, 2),
                    "change_pct": stock_data.get("change_pct")
                })
                total_value += value
                total_cost += cost * shares
                
        elif h_type == "fund":
            fund_data = get_fund_nav(holding.get("code"))
            if "error" not in fund_data:
                nav = fund_data.get("nav", 0)
                shares = holding.get("shares", 0)
                cost = holding.get("cost", 0)
                value = nav * shares
                profit = value - (cost * shares)
                profit_pct = (profit / (cost * shares) * 100) if cost > 0 else 0
                
                holdings_detail.append({
                    "type": "fund",
                    "code": holding.get("code"),
                    "nav": nav,
                    "shares": shares,
                    "cost_nav": cost,
                    "value": value,
                    "profit": profit,
                    "profit_pct": round(profit_pct, 2)
                })
                total_value += value
                total_cost += cost * shares
                
        elif h_type == "cash":
            amount = holding.get("amount", 0)
            holdings_detail.append({
                "type": "cash",
                "amount": amount,
                "value": amount,
                "profit": 0,
                "profit_pct": 0
            })
            total_value += amount
            total_cost += amount
    
    results["holdings"] = holdings_detail
    results["summary"] = {
        "total_value": round(total_value, 2),
        "total_cost": round(total_cost, 2),
        "total_profit": round(total_value - total_cost, 2),
        "total_profit_pct": round((total_value - total_cost) / total_cost * 100, 2) if total_cost > 0 else 0
    }
    
    # Calculate asset allocation
    asset_allocation = {}
    for h in holdings_detail:
        h_type = h.get("type")
        if h_type not in asset_allocation:
            asset_allocation[h_type] = 0
        asset_allocation[h_type] += h.get("value", 0)
    
    for h_type in asset_allocation:
        asset_allocation[h_type] = {
            "value": round(asset_allocation[h_type], 2),
            "weight": round(asset_allocation[h_type] / total_value * 100, 2) if total_value > 0 else 0
        }
    
    results["asset_allocation"] = asset_allocation
    
    return results


def main():
    if len(sys.argv) < 2:
        print("Usage: python portfolio_analyzer.py --input portfolio.json [--output result.json]")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file = sys.argv[3] if len(sys.argv) > 3 else "portfolio_analysis_result.json"
    
    with open(input_file, 'r', encoding='utf-8') as f:
        portfolio = json.load(f)
    
    results = analyze_portfolio(portfolio)
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"Analysis complete. Results saved to {output_file}")


if __name__ == "__main__":
    main()
