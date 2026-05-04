# ETF 选品工具 (etf_selector.py)

基于 akshare 的 ETF 综合评分选品脚本。

## 使用方法

```powershell
# 全赛道扫描
python etf_selector.py

# 单赛道分析
python etf_selector.py --track 沪深300
python etf_selector.py --track 标普500

# 验证指定ETF
python etf_selector.py --code 510300

# JSON输出（程序调用）
python etf_selector.py --track 沪深300 --format json
```

## 支持赛道

沪深300、中证500、红利低波、标普500、纳斯达克100、黄金

## 评分维度

| 赛道类型 | 评分指标 |
|---------|---------|
| A股 | 跟踪误差(30%)、信息比率(25%)、成交额(20%)、折溢价波动(15%)、费率(10%) |
| QDII | 年化收益率(40%)、成交额(35%)、费率(25%) |
| 商品 | 年化收益率(30%)、成交额(40%)、费率(30%) |

## 依赖

```
pip install akshare pandas numpy
```
