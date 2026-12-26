"""Ask your broker the five questions, in code. This one asks Alpaca.

  1. Can I trade at night?           the account setting disable_overnight_trading
  2. Which stocks?                   each stock's overnight_tradable flag
  3. Which order types?              limit orders only, outside normal hours (Alpaca's rule)
  4. How much margin at night?       Alpaca: at most 2x overnight, no day-trading buying power
  5. Can I switch it off?            yes: the same setting

Run it:  uv run check.py AAPL SPY
"""
import sys


def answers(settings, flags):
    """The lines check.py prints. flags: {symbol: True / False / None (not reported)}."""
    off = settings.get("disable_overnight_trading")
    out = ["Five questions for your broker (asked of Alpaca)", ""]
    out.append(f"  1 trade at night?     {'no, switched off' if off else 'yes'}   (disable_overnight_trading = {str(bool(off)).lower()})")
    for i, (sym, ok) in enumerate(flags.items()):
        said = {True: "yes", False: "no", None: "not reported on this account"}[ok]
        out.append(f"  {'2 which stocks?' if i == 0 else '               '}       {sym:<6} {said}")
    out.append("  3 order types?        limit orders only, outside normal hours")
    out.append(f"  4 margin at night?    at most 2x   (this account's setting: {settings.get('max_margin_multiplier')}x)")
    out.append("  5 switch it off?      yes: set disable_overnight_trading to true")
    return out


def main(argv):
    import broker
    symbols = [s.upper() for s in (argv or ["AAPL"])]
    flags = {s: broker.asset(s).get("overnight_tradable") for s in symbols}
    print("\n".join(answers(broker.account_settings(), flags)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
