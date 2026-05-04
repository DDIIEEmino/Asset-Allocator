#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Rebalance Advisor - 再平衡顾问
提供动态再平衡建议
"""

import json
import sys
from datetime import datetime


def calculate_rebalance(current_allocation: dict, target_allocation: dict) -> dict:
    """
    计算再平衡方案
    
    current_allocation: 当前资产配置
    target_allocation: 目标资产配置
    """
    rebalance_plan = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": "balanced",
        "deviations": [],
        "actions": [],
        "summary": {}
    }
    
    total_value = 0
    for asset_class, data in current_allocation.items():
        total_value += data.get("value", 0)
    
    if total_value == 0:
        rebalance_plan["status"] = "error"
        rebalance_plan["error"] = "Total value is zero"
        return rebalance_plan
    
    # 计算每个资产类别的偏离
    max_deviation = 0
    for asset_class, target_pct in target_allocation.items():
        current_data = current_allocation.get(asset_class, {})
        current_value = current_data.get("value", 0)
        current_pct = (current_value / total_value * 100) if total_value > 0 else 0
        
        deviation = current_pct - target_pct
        deviation_abs = abs(deviation)
        
        if deviation_abs > max_deviation:
            max_deviation = deviation_abs
        
        rebalance_plan["deviations"].append({
            "asset_class": asset_class,
            "current_pct": round(current_pct, 2),
            "target_pct": target_pct,
            "deviation": round(deviation, 2),
            "status": "overweight" if deviation > 0 else ("underweight" if deviation < 0 else "balanced")
        })
    
    # 判断是否需要再平衡
    if max_deviation > 5:
        rebalance_plan["status"] = "rebalance_needed"
    elif max_deviation > 3:
        rebalance_plan["status"] = "consider_rebalance"
    else:
        rebalance_plan["status"] = "balanced"
    
    # 生成再平衡操作
    if rebalance_plan["status"] in ["rebalance_needed", "consider_rebalance"]:
        for dev in rebalance_plan["deviations"]:
            asset_class = dev["asset_class"]
            current_value = current_allocation.get(asset_class, {}).get("value", 0)
            target_value = total_value * dev["target_pct"] / 100
            diff_value = target_value - current_value
            
            if abs(diff_value) > total_value * 0.01:  # 忽略小于1%的差异
                action = {
                    "asset_class": asset_class,
                    "action": "buy" if diff_value > 0 else "sell",
                    "amount": round(abs(diff_value), 2),
                    "direction": "增加配置" if diff_value > 0 else "减少配置"
                }
                rebalance_plan["actions"].append(action)
    
    # 生成摘要
    rebalance_plan["summary"] = {
        "total_value": round(total_value, 2),
        "max_deviation": round(max_deviation, 2),
        "status_interpretation": {
            "balanced": "资产配置在目标范围内. 无需调整",
            "consider_rebalance": "部分资产偏离目标3-5%. 可考虑再平衡",
            "rebalance_needed": "资产偏离目标超过5%. 建议进行再平衡"
        }.get(rebalance_plan["status"], "未知状态"),
        "estimated_transaction_cost": round(total_value * 0.002, 2),  # 假设0.2%交易成本
        "recommendation_timing": "建议在市场平稳时进行再平衡. 避免在剧烈波动时操作"
    }
    
    return rebalance_plan


def generate_rebalance_report(rebalance_plan: dict) -> str:
    """生成可读的再平衡报告"""
    report = []
    report.append("=" * 60)
    report.append("资产配置再平衡报告")
    report.append(f"生成时间: {rebalance_plan['generated_at']}")
    report.append("=" * 60)
    
    status = rebalance_plan["status"]
    status_emoji = {
        "balanced": "✅",
        "consider_rebalance": "⚠️",
        "rebalance_needed": "🔴"
    }.get(status, "❓")
    
    report.append(f"\n状态: {status_emoji} {status.upper()}")
    report.append(rebalance_plan["summary"]["status_interpretation"])
    
    report.append("\n" + "-" * 60)
    report.append("当前配置 vs 目标配置")
    report.append("-" * 60)
    
    for dev in rebalance_plan["deviations"]:
        status_mark = "🟢" if dev["status"] == "balanced" else ("🟡" if dev["status"] == "overweight" else "🔵")
        report.append(
            f"{status_mark} {dev['asset_class']}: "
            f"当前{dev['current_pct']}% → 目标{dev['target_pct']}% "
            f"(偏离{dev['deviation']:+}%)"
        )
    
    if rebalance_plan["actions"]:
        report.append("\n" + "-" * 60)
        report.append("再平衡操作建议")
        report.append("-" * 60)
        
        for action in rebalance_plan["actions"]:
            emoji = "📈" if action["action"] == "buy" else "📉"
            report.append(
                f"{emoji} {action['asset_class']}: {action['direction']} "
                f"¥{action['amount']:,.2f}"
            )
        
        report.append(f"\n预计交易成本: ¥{rebalance_plan['summary']['estimated_transaction_cost']:,.2f}")
    
    report.append("\n" + "-" * 60)
    report.append("再平衡纪律提醒")
    report.append("-" * 60)
    report.append("• 触发条件: 单一资产偏离目标±5%或年度定期检视")
    report.append("• 操作原则: 高抛低吸. 不追涨杀跌")
    report.append("• 执行时机: " + rebalance_plan["summary"]["recommendation_timing"])
    
    return "\n".join(report)


def main():
    if len(sys.argv) < 3:
        print("Usage: python rebalance_advisor.py --current current.json --target target.json [--output rebalance.json]")
        sys.exit(1)
    
    current_file = sys.argv[1]
    target_file = sys.argv[2]
    output_file = sys.argv[4] if len(sys.argv) > 4 else "rebalance_plan.json"
    
    with open(current_file, 'r', encoding='utf-8') as f:
        current_allocation = json.load(f)
    
    with open(target_file, 'r', encoding='utf-8') as f:
        target_allocation = json.load(f)
    
    rebalance_plan = calculate_rebalance(current_allocation, target_allocation)
    
    # Save JSON
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(rebalance_plan, f, ensure_ascii=False, indent=2)
    
    # Print report
    print(generate_rebalance_report(rebalance_plan))
    print(f"\n详细结果已保存到: {output_file}")


if __name__ == "__main__":
    main()
