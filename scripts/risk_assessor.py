#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Risk Assessor - 风险评估器
评估投资组合的风险敞口和最大回撤
"""

import json
import sys
from datetime import datetime
import numpy as np

try:
    import akshare as ak
except ImportError:
    print("Error: akshare not installed. Run: pip install akshare")
    sys.exit(1)


def calculate_var(returns: list, confidence: float = 0.95) -> dict:
    """计算VaR (Value at Risk)"""
    if not returns:
        return {"error": "No return data"}
    
    returns_array = np.array(returns)
    mean_return = np.mean(returns_array)
    std_return = np.std(returns_array)
    
    # 正态分布假设下的VaR
    from scipy import stats
    z_score = stats.norm.ppf(1 - confidence)
    var = -(mean_return - z_score * std_return)
    
    return {
        "var_pct": round(var * 100, 2),
        "interpretation": f"在{confidence*100}%置信度下. 组合最大预期损失为{round(var*100, 2)}%"
    }


def calculate_max_drawdown(values: list) -> dict:
    """计算最大回撤"""
    if not values or len(values) < 2:
        return {"error": "Insufficient data"}
    
    values_array = np.array(values)
    peak = values_array[0]
    max_dd = 0
    
    for value in values_array:
        if value > peak:
            peak = value
        drawdown = (peak - value) / peak
        if drawdown > max_dd:
            max_dd = drawdown
    
    return {
        "max_drawdown_pct": round(max_dd * 100, 2),
        "interpretation": f"历史最大回撤为{round(max_dd*100, 2)}%. 即从最高点下跌的最大幅度"
    }


def calculate_sharpe_ratio(returns: list, risk_free_rate: float = 0.02) -> dict:
    """计算夏普比率"""
    if not returns:
        return {"error": "No return data"}
    
    returns_array = np.array(returns)
    excess_returns = returns_array - risk_free_rate / 252  # 日化无风险利率
    
    if np.std(excess_returns) == 0:
        return {"sharpe_ratio": 0, "interpretation": "无波动"}
    
    sharpe = np.mean(excess_returns) / np.std(excess_returns) * np.sqrt(252)  # 年化
    
    return {
        "sharpe_ratio": round(sharpe, 2),
        "interpretation": f"夏普比率为{round(sharpe, 2)}. {'优秀' if sharpe > 1 else ('良好' if sharpe > 0.5 else '需改进')}"
    }


def assess_portfolio_risk(portfolio_analysis: dict) -> dict:
    """
    评估投资组合风险
    """
    holdings = portfolio_analysis.get("holdings", [])
    summary = portfolio_analysis.get("summary", {})
    
    risk_assessment = {
        "assessment_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "overall_risk_level": "moderate",
        "concentration_risks": [],
        "recommendations": []
    }
    
    # 1. 集中度风险
    total_value = summary.get("total_value", 0)
    if total_value == 0:
        return risk_assessment
    
    asset_allocation = portfolio_analysis.get("asset_allocation", {})
    
    # 股票集中度
    stock_weight = asset_allocation.get("stock", {}).get("weight", 0)
    if stock_weight > 50:
        risk_assessment["concentration_risks"].append({
            "type": "股票集中度过高",
            "value": f"{stock_weight}%",
            "risk": "高",
            "recommendation": "股票配置超过50%. 建议降至30-40%"
        })
        risk_assessment["overall_risk_level"] = "high"
    
    # 单一资产集中度
    for holding in holdings:
        if holding.get("type") in ["stock", "fund"]:
            weight = holding.get("value", 0) / total_value * 100
            if weight > 20:
                risk_assessment["concentration_risks"].append({
                    "type": f"单一{holding.get('type')}集中度过高",
                    "asset": holding.get("name", holding.get("code")),
                    "value": f"{round(weight, 2)}%",
                    "risk": "中高",
                    "recommendation": f"{holding.get('name', holding.get('code'))}占比{round(weight, 2)}%. 建议单一资产不超过10%"
                })
    
    # 2. 流动性风险
    cash_weight = asset_allocation.get("cash", {}).get("weight", 0)
    if cash_weight < 5:
        risk_assessment["concentration_risks"].append({
            "type": "流动性不足",
            "value": f"{cash_weight}%",
            "risk": "中",
            "recommendation": "现金配置低于5%. 建议保持5-10%以应对突发需求"
        })
    
    # 3. 风险等级评估
    high_risk_weight = stock_weight  # 简化假设
    if high_risk_weight > 60:
        risk_assessment["overall_risk_level"] = "high"
    elif high_risk_weight > 30:
        risk_assessment["overall_risk_level"] = "moderate"
    else:
        risk_assessment["overall_risk_level"] = "low"
    
    # 4. 综合建议
    if risk_assessment["overall_risk_level"] == "high":
        risk_assessment["recommendations"].extend([
            "整体风险水平偏高. 建议增加低风险资产配置",
            "考虑增加债券基金或货币基金比例",
            "建议进行资产再平衡"
        ])
    elif risk_assessment["overall_risk_level"] == "moderate":
        risk_assessment["recommendations"].extend([
            "整体风险水平适中. 继续保持多元化配置",
            "定期检视资产配置比例",
            "保持纪律性的再平衡策略"
        ])
    else:
        risk_assessment["recommendations"].extend([
            "整体风险水平较低. 适合保守型投资者",
            "如追求更高收益. 可适度增加权益类资产",
            "确保资产配置与风险承受能力匹配"
        ])
    
    return risk_assessment


def main():
    if len(sys.argv) < 2:
        print("Usage: python risk_assessor.py --input portfolio_analysis.json [--output risk_assessment.json]")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file = sys.argv[3] if len(sys.argv) > 3 else "risk_assessment.json"
    
    with open(input_file, 'r', encoding='utf-8') as f:
        portfolio_analysis = json.load(f)
    
    results = assess_portfolio_risk(portfolio_analysis)
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"Risk assessment complete. Results saved to {output_file}")


if __name__ == "__main__":
    main()
