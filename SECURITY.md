# Asset Allocator - Security Guide (安全指南)

## Overview (概述)

Asset Allocator skill provides professional asset allocation advice while maintaining strict security and privacy standards.

## Security Architecture (安全架构)

### Data Flow (数据流)

```
User Input → Validation → Local Processing → Output
    ↓           ↓               ↓              ↓
  No PII    Format Check   No External    Local Display
  collected  & Sanitize    API Calls      Only
```

### Security Layers (安全层)

**Layer 1: Input Validation (输入验证)**

- Stock codes: Must be 6-digit numbers (e.g., "600519")
- Fund codes: Must be 6-digit alphanumeric (e.g., "000001")
- Amounts: Positive numbers only
- No SQL/Command injection possible

**Layer 2: Data Source (数据源)**

- akshare library: Open-source, official data only
- Public market data: Stock prices, fund NAVs
- No private APIs: No authentication required
- No user data sent externally

**Layer 3: Processing (处理)**

- All calculations local
- No external server communication
- No data persistence
- No logging of user data

**Layer 4: Output (输出)**

- Recommendations only
- No automatic trading
- No account access
- User makes all decisions

## Privacy Protection (隐私保护)

### What We DON'T Collect (不收集的内容)

- ❌ Personal information (name, ID, phone)
- ❌ Financial accounts (bank, brokerage)
- ❌ API keys or passwords
- ❌ Investment history (unless you provide)
- ❌ Location data

### What We DO Use (使用的内容)

- ✅ Stock codes (public information)
- ✅ Fund codes (public information)
- ✅ Market prices (public data)
- ✅ Your investment amount (for calculation only, not stored)

## Security Audit Results (安全审计结果)

**Status: ✅ PASSED**

```
[PASS] No security issues found
  [+] No hardcoded sensitive data
  [+] No dangerous command execution
  [+] Only uses official akshare library
  [+] Does not access user private files
  [+] Does not send data to external servers

Data safety:
  [+] akshare only fetches public stock/fund data
  [+] No personal information collection
  [+] No API key required
  [+] All data stays local
```

## Safe Usage Guidelines (安全使用指南)

### ✅ Safe Practices (安全做法)

1. **Verify stock codes** - Only use official 6-digit codes
2. **Review recommendations** - Always make your own decisions
3. **Keep sensitive info private** - Never share API keys or passwords
4. **Use public data only** - This skill doesn't need account access

### ⚠️ Warnings (警告)

1. **Not financial advice** - For reference only
2. **Data delays** - Market data may have delays
3. **No guarantees** - Past performance ≠ future results
4. **Market risks** - All investments carry risk

### 🚫 What This Skill Cannot Do (不能做的事)

- ❌ Access your brokerage account
- ❌ Execute trades automatically
- ❌ See your portfolio history
- ❌ Send data to third parties
- ❌ Store your information

## Source Code Review (源码审查)

All scripts are open for review:

- `scripts/portfolio_analyzer.py`
- `scripts/allocation_generator.py`
- `scripts/risk_assessor.py`
- `scripts/rebalance_advisor.py`

## External Dependencies (外部依赖)

### akshare Library

- **Source**: <https://github.com/akfamily/akshare>
- **License**: MIT
- **Purpose**: Fetch public market data
- **Safety**: Open-source, widely used, no auth required

### pandas/numpy

- **Purpose**: Data processing (local only)
- **Safety**: Standard Python libraries

## Incident Response (事件响应)

If you suspect a security issue:

1. **Stop using the skill** immediately
2. **Review your input** - Check what data was provided
3. **Check logs** - No user data is logged by this skill
4. **Report** - Notify if you find vulnerabilities

## Version History (版本历史)

- **v1.0.0** (2026-03-24)
  - Initial release
  - Security audit passed
  - Input validation added
  - Privacy protection implemented

