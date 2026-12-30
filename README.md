# Algo trading

Code for automated trading with AI agents: one folder per project, each one complete on its own,
and every folder's own README lists the commands, in order.

| Folder | What it is |
|---|---|
| [`alert-to-claude/`](alert-to-claude) | A TradingView alert wakes Claude Code, which checks the setup through the Alpaca MCP server and places the order - or explains why not. |
| [`always-on-cloud/`](always-on-cloud) | The same bot on a free Google Cloud e2-micro, always on: systemd, Caddy, keys on the server. |
| [`guardrail-mcp/`](guardrail-mcp) | Your own MCP server: an RSI tool, and an order tool that checks your rules in code before anything reaches the broker. |
| [`scheduled-agents/`](scheduled-agents) | Two Claude Code skills - a morning brief and a trade journal - run by cron, read-only, with nobody at the keyboard. |
| [`agent-desk/`](agent-desk) | A desk of three agents on the Claude Agent SDK - an analyst, a risk manager and a trader - that check each other before an order goes anywhere. |
| [`own-strategy/`](own-strategy) | Your strategy in one plain-English file: the desk reads it back before it may trade, follows it, and names the rule behind every ticket. Template in `strategies/`. |
| [`robinhood-agents/`](robinhood-agents) | Claude Code on Robinhood's own MCP server, trading only in the separate agentic account: the connect command and a settings file that asks before every crypto order and denies stock and option orders. |
| [`tradingview-mcp/`](tradingview-mcp) | Claude Code on TradingView's own MCP server: the connect command, a settings file that lets read-only tools run and asks before anything that changes your watchlists or alerts, every prompt used, and a strategy file that turns a fired alert into an Alpaca paper order. |
| [`wheel-bot/`](wheel-bot) | The wheel in plain Python: pick stocks from your own list or a screen of filters (market cap, RSI, your own), sell a cash-secured put on the best-paying one, and a covered call on shares you hold. No AI. |
| [`iron-condor-bot/`](iron-condor-bot) | A same-day iron condor on SPY in plain Python: strikes from the straddle, all four legs in one order, and exits for the target, the stop, a touched strike and the closing time. Replays any past day. |
| [`backtest/`](backtest) | Backtest a strategy's own code over every trading day since February 2024 on Alpaca's free data: no peeking, no day left out, a range of costs, a sweep of settings, walking forward, and one report with what it cannot test. |
| [`overnight/`](overnight) | Get a trading bot ready for 23-hour stock trading: name the session it is in, refuse an unpriced order outside normal hours, measure a night's spreads against the morning, and ask the broker its night rules. |
| [`backtest-yourself/`](backtest-yourself) | Backtest a simple rule yourself in plain Python: own SPY while it closes above its 200-day average, decide at the close, trade at the next open, and compare it with just holding over ten years of daily prices from Alpaca. Then read the result: win rate, expectancy, the worst drop, and the Sharpe ratio with its error bar - with a report page you open in the browser. |

## Before you run anything

- **Paper trading only.** Every folder is set up for an Alpaca *paper* account. Nothing here is
  financial advice; it is code to learn from.
- **Keys stay in your environment**, never in a file you commit: `ALPACA_API_KEY` and
  `ALPACA_SECRET_KEY` from the Alpaca dashboard (paper), and for Claude either your Claude Code
  sign-in or `CLAUDE_CODE_OAUTH_TOKEN` from `claude setup-token`. If you share or sell what you
  build, sign it in with an API key from the Anthropic console instead.
- Python projects use [uv](https://docs.astral.sh/uv/).

## Licence

MIT - see [LICENSE](LICENSE).
