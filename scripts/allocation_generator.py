#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Allocation Generator - 资产配置生成器
基于用户画像生成最优资产配置方案
"""

import json
import sys
from datetime import datetime


def generate_allocation(user_profile: dict) -> dict:
    """
    生成资产配置方案
    
    user_profile format:
    {
        "investable_amount": 1000000,
        "investment_horizon": "long",  # short/medium/long
        "risk_tolerance": "moderate",  # conservative/moderate/aggressive
        "return_target": 8,  # %
        "liquidity_needs": "low",  # low/medium/high
        "current_age": 35,
        "financial_goals": ["退休储备", "子女教育"]
    }
    """
    amount = user_profile.get("investable_amount", 0)
    horizon = user_profile.get("investment_horizon", "medium")
    risk = user_profile.get("risk_tolerance", "moderate")
    age = user_profile.get("current_age", 35)
    liquidity = user_profile.get("liquidity_needs", "low")
    goals = user_profile.get("financial_goals", [])
    
    # Step 1: 诊断与定位
    diagnosis = diagnose_user(amount, horizon, risk, age, liquidity, goals)
    
    # Step 2: 战略资产配置 (SAA)
    saa = generate_saa(amount, risk, age, horizon)
    
    # Step 3: 战术资产配置 (TAA) - 工具选择
    taa = generate_taa(saa, risk, horizon)
    
    # Step 4: 风险对冲与收益优化
    optimization = generate_optimization(saa)
    
    # Step 5: 预期与纪律
    expectations = generate_expectations(horizon, risk)
    
    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "user_diagnosis": diagnosis,
        "strategic_allocation": saa,
        "tactical_allocation": taa,
        "optimization": optimization,
        "expectations": expectations
    }


def diagnose_user(amount, horizon, risk, age, liquidity, goals):
    """诊断用户画像"""
    stage = ""
    if age < 30:
        stage = "财富积累期"
    elif age < 50:
        stage = "财富增长期"
    else:
        stage = "财富保值期"
    
    risk_capacity = ""
    if risk == "conservative":
        risk_capacity = "低风险承受能力，优先保本"
    elif risk == "moderate":
        risk_capacity = "中等风险承受能力，平衡增值"
    else:
        risk_capacity = "高风险承受能力，追求超额收益"
    
    time_advantage = ""
    if horizon == "long":
        time_advantage = "长期投资，可承受短期波动"
    elif horizon == "medium":
        time_advantage = "中期投资，需要平衡波动"
    else:
        time_advantage = "短期投资，优先流动性"
    
    return {
        "financial_stage": stage,
        "risk_capacity": risk_capacity,
        "time_advantage": time_advantage,
        "core_objective": f"在{stage}实现{risk_capacity}",
        "goals": goals
    }


def generate_saa(amount, risk, age, horizon):
    """生成战略资产配置 (Strategic Asset Allocation)"""
    
    # 基于80定律计算高风险资产比例
    high_risk_pct = max(0, 80 - age)
    
    # 根据风险偏好调整
    if risk == "conservative":
        high_risk_pct = min(high_risk_pct, 20)
        low_risk_pct = 60
        med_risk_pct = 20
    elif risk == "aggressive":
        high_risk_pct = min(high_risk_pct + 20, 60)
        low_risk_pct = 20
        med_risk_pct = 100 - high_risk_pct - low_risk_pct
    else:  # moderate
        high_risk_pct = min(high_risk_pct, 30)
        low_risk_pct = 40
        med_risk_pct = 100 - high_risk_pct - low_risk_pct
    
    # 根据投资期限调整
    if horizon == "short":
        # 短期需要更多流动性
        low_risk_pct += 20
        high_risk_pct -= 10
        med_risk_pct -= 10
    
    # 确保比例合理
    total = low_risk_pct + med_risk_pct + high_risk_pct
    if total != 100:
        med_risk_pct += (100 - total)
    
    return {
        "total_amount": amount,
        "allocation": {
            "low_risk": {
                "label": "低风险层（压舱石）",
                "percentage": low_risk_pct,
                "amount": round(amount * low_risk_pct / 100, 2),
                "purpose": "确保本金安全与流动性",
                "expected_return": "2-4%"
            },
            "medium_risk": {
                "label": "中风险层（稳健增长）",
                "percentage": med_risk_pct,
                "amount": round(amount * med_risk_pct / 100, 2),
                "purpose": "获取市场平均增长并降低波动",
                "expected_return": "5-8%"
            },
            "high_risk": {
                "label": "高风险层（进取）",
                "percentage": high_risk_pct,
                "amount": round(amount * high_risk_pct / 100, 2),
                "purpose": "博取超额收益",
                "expected_return": "8-15%"
            }
        },
        "rationale": f"基于您的年龄{age}岁，风险偏好{risk}，投资期限{horizon}，采用{low_risk_pct}%-{med_risk_pct}%-{high_risk_pct}%的配置结构"
    }


def generate_taa(saa, risk, horizon):
    """生成战术资产配置 - 具体工具选择"""
    
    low_risk_amount = saa["allocation"]["low_risk"]["amount"]
    med_risk_amount = saa["allocation"]["medium_risk"]["amount"]
    high_risk_amount = saa["allocation"]["high_risk"]["amount"]
    
    return {
        "low_risk_instruments": [
            {
                "type": "货币基金",
                "amount": round(low_risk_amount * 0/3, 2),
                "examples": ["余额宝", "理财通", "招商银行朝朝宝"],
                "features": "T+0赎回，收益稳定，流动性极佳",
                "current_rate": "1.5-2.5%"
            },
            {
                "type": "国债/国开债",
                "amount": round(low_risk_amount * 1/3, 2),
                "features": "国家信用背书，收益略高于存款",
                "current_rate": "2.5-3.5%"
            },
            {
                "type": "大额存单/结构性存款",
                "amount": round(low_risk_amount * 1/3, 2),
                "features": "本金安全，收益固定",
                "current_rate": "3.0-4.0%"
            }
        ],
        "medium_risk_instruments": [
            {
                "type": "宽基指数基金",
                "amount": round(med_risk_amount * 0.5, 2),
                "examples": ["沪深300ETF(510300)", "中证500ETF(510500)", "创业板ETF(159915)"],
                "features": "分散风险, 获取市场平均收益",
                "allocation_tip": "定投策略. 每月固定投入"
            },
            {
                "type": "债券基金/固收+",
                "amount": round(med_risk_amount * 0.3, 2),
                "features": "股债结合. 降低单一资产波动",
                "examples": ["易方达稳健收益", "广发聚财"]
            },
            {
                "type": "红利低波指数",
                "amount": round(med_risk_amount * 0.2, 2),
                "features": "高股息+低波动. 防守型资产",
                "examples": ["红利ETF(510880)", "中证红利低波ETF"]
            }
        ],
        "high_risk_instruments": [
            {
                "type": "行业主题基金",
                "amount": round(high_risk_amount * 0.4, 2),
                "examples": ["新能源车ETF", "医药ETF", "科技ETF"],
                "features": "高成长性行业. 高波动高收益",
                "risk_warning": "单一行业风险较高. 建议分散2-3个行业"
            },
            {
                "type": "优质主动管理基金",
                "amount": round(high_risk_amount * 0.3, 2),
                "features": "依靠基金经理选股能力",
                "examples": ["张坤-易方达蓝筹精选", "朱少醒-富国天惠"]
            },
            {
                "type": "个股投资",
                "amount": round(high_risk_amount * 0.3, 2),
                "features": "深入研究后的个股投资",
                "warning": "需要较强的研究能力和风险承受能力"
            }
        ]
    }


def generate_optimization(saa):
    """生成风险对冲与收益优化建议"""
    
    return {
        "hedging_strategy": {
            "stock_bond_correlation": "股债负相关性约-0.2到-0.4. 可有效对冲系统性风险",
            "implementation": "当股市下跌时. 债券部分通常上涨或跌幅较小. 起到缓冲作用"
        },
        "rebalancing": {
            "trigger_conditions": [
                "每年定期检视一次（推荐年初或年中）",
                "某一类资产比例偏离目标超过±5%",
                "重大市场事件发生后"
            ],
            "benefits": [
                "自动实现高抛低吸",
                "保持风险水平稳定",
                "避免情绪化决策"
            ],
            "example": f"如果高风险资产从{saa['allocation']['high_risk']['percentage']}%涨到{min(saa['allocation']['high_risk']['percentage'] + 5, 100)}%. 卖出超额部分. 买入表现落后的资产"
        },
        "risk_management": {
            "stop_loss": "单个资产最大回撤超过20%需要重新评估",
            "position_limit": "单一资产不超过总资产的10%",
            "sector_limit": "单一行业不超过总资产的20%"
        }
    }


def generate_expectations(horizon, risk):
    """生成预期与纪律建议"""
    
    base_return = 5 if risk == "conservative" else (7 if risk == "moderate" else 9)
    
    return {
        "expected_return": {
            "range": f"{base_return-2}%-{base_return+3}%",
            "assumption": "基于历史数据. 不代表未来收益",
            "timeframe": "3-5年长期年化收益"
        },
        "discipline": [
            "坚持长期主义. 避免追涨杀跌",
            "定期检视. 但不要每日盯盘",
            "遵守再平衡纪律. 不因市场情绪偏离计划",
            "保持充足的现金储备. 应对突发需求"
        ],
        "warnings": [
            "过往业绩不代表未来表现",
            "投资有风险. 入市需谨慎",
            "建议咨询专业理财顾问"
        ]
    }


def main():
    if len(sys.argv) < 2:
        print("Usage: python allocation_generator.py --input user_profile.json [--output allocation.json]")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file = sys.argv[3] if len(sys.argv) > 3 else "allocation_result.json"
    
    with open(input_file, 'r', encoding='utf-8') as f:
        user_profile = json.load(f)
    
    results = generate_allocation(user_profile)
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"Allocation plan generated. Results saved to {output_file}")


if __name__ == "__main__":
    main()
