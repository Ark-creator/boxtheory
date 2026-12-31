# GoldLogic / BoxTheory

- **Current Round 19 M1 tester · MT5 broker history only** · [MT5 tester ZIP](docs/releases/goldlogic-m1-momentum-broker-mt5-2026-12-26.zip) · [Setup and presets](mt5/GoldLogic_M1_Evidence/README.md) · [Broker results](docs/research/m1-momentum-mt5-2026-12-26/REPORT.md) · [Interactive chart](docs/research/m1-momentum-mt5-2026-12-26/windows.html)

Use the broker’s MT5 XAUUSD-STDc candles and recorded bid and ask ticks for strategy comparisons going forward. The current offline workflow runs `scripts/research/m1_momentum.py` and `scripts/research/render_m1_momentum.py`. The earlier studies below preserve their original assumptions.

- [Earlier version 1.08 comparison archive](docs/releases/goldlogic-m1-momentum-mt5-2026-12-26.zip)
- [Version 1.07 with extended holds and entry filters](docs/releases/goldlogic-m1-target-mt5-2026-12-26.zip) · [One- and two-month results](docs/research/m1-target-2026-12-26/REPORT.md) · [Earlier interactive chart](docs/research/m1-target-2026-12-26/windows.html)
- [Version 1.06 with selective hedging and group exits](docs/releases/goldlogic-m1-group-mt5-2026-12-26.zip) · [Hedge comparison](docs/research/m1-group-2026-12-26/REPORT.md) · [Group results](docs/research/m1-group-2026-12-26/comparison.html)
- [Version 1.05 with ten open positions](docs/releases/goldlogic-m1-ten-mt5-2026-12-26.zip) · [Capacity and historical price comparison](docs/research/m1-ten-2026-12-26/REPORT.md)
- [Version 1.04 with four independent positions](docs/releases/goldlogic-m1-overlap-mt5-2026-12-26.zip) · [Entry and profit comparison](docs/research/m1-overlap-2026-12-26/REPORT.md)
- [Version 1.03 with one direction at a time](docs/releases/goldlogic-m1-round19-four-mt5-2026-12-26.zip) · [Offline hedging comparison](docs/research/m1-hedge-2026-12-26/REPORT.md)
- [Version 1.02 at 2% risk per trade](docs/releases/goldlogic-m1-round19-risk2-mt5-2026-12-26.zip) · [Risk comparison](docs/research/m1-risk-2026-12-26/comparison.csv)
- [Archived Round 19 tester at 0.10%](docs/releases/goldlogic-m1-round19-restored-mt5-2026-12-26.zip) · [0.10% preset for version 1.02](mt5/GoldLogic_M1_Evidence/Round19-0.10pct.set)
- [Round 19 entry quality and higher targets](docs/research/m1-quality-2026-12-26/REPORT.md) · [Compare 24 variants](docs/research/m1-quality-2026-12-26/comparison.csv)
- [Round 19 trailing stops and gradual activity increases](docs/research/m1-trailing-2026-12-26/comparison.html) · [Identical entries and volumes](docs/research/m1-trailing-2026-12-26/matched.csv) · [All scenarios](docs/research/m1-trailing-2026-12-26/comparison.csv)
- [Offline 10× trade frequency, lot size and trailing stops](docs/research/m1-frequency-2026-12-26/REPORT.md) · [Scenario results](docs/research/m1-frequency-2026-12-26/comparison.csv)
- [Ten more M1 gold trials](docs/research/m1-evidence-2026-12-26/REPORT.md) · [Compare 231 trading days](docs/research/m1-evidence-2026-12-26/comparison.html) · [Archived Study9 tester ZIP](docs/releases/goldlogic-m1-evidence-mt5-2026-12-26.zip)
- [M1 momentum and exits at 1:500](docs/research/m1-impulse-2026-12-17/REPORT.md) · [Compare 36 configurations](docs/research/m1-impulse-2026-12-17/comparison.html) · [Tester guide](mt5/GoldLogic_M1_Impulse/README.md) · [MT5 tester ZIP](docs/releases/goldlogic-m1-impulse-mt5-2026-12-17.zip)
- [M1 trade frequency comparison](docs/research/m1-activity-2026-12-17/REPORT.md) · [Daily results](docs/research/m1-activity-2026-12-17/daily.csv) · [Tester modes](mt5/GoldLogic_M1_Activity/README.md) · [MT5 tester ZIP](docs/releases/goldlogic-m1-activity-mt5-2026-12-17.zip)
- [M1 rounds 11–20 and validation](docs/research/m1-refine-2026-12-17/REPORT.md) · [Interactive lot sizing](docs/research/m1-refine-2026-12-17/sizing.html) · [Round 19 tester guide](mt5/GoldLogic_M1_Refine/README.md) · [MT5 research ZIP](docs/releases/goldlogic-m1-refine-mt5-2026-12-17.zip)
- [Ten M1 confirmation trials](docs/research/m1-confirmation-2026-12-16/REPORT.md) · [Trial 10 tester guide](mt5/GoldLogic_M1_Confirm/README.md) · [MT5 research ZIP](docs/releases/goldlogic-m1-confirm-mt5-2026-12-16.zip)
- [GoldLogic M1 Swing chart indicator and tester EA](mt5/GoldLogic_M1_Swing/README.md) · [Broker results and failed validation](docs/research/m1-swing-2026-12-16/REPORT.md) · [MT5 research ZIP](docs/releases/goldlogic-m1-swing-mt5-2026-12-16.zip)

- [XAUUSD strategy research](docs/XAUUSD_RESEARCH.md)
- [VT Markets MT5 and VPS deployment](docs/MT5_DEPLOYMENT.md)
- [Admin entry signal emails](docs/ADMIN_SIGNAL_EMAILS.md)
- [Sunday/stale signal fix and update for the email machine](docs/SIGNAL_FRESHNESS_UPDATE.md)
- [V2 paper strategy and current-signal update for the email machine](docs/GOLD_RETEST_V2_UPDATE.md)
- [V2 consistency repair and historical cost comparison](docs/research/retest-v2-2026-11-02/README.md)
- [V2 backtest rerun and trade-by-trade ledger](docs/research/retest-v2-backtest-2026-11-02/REPORT.md)
- [Existing RSI Gold Scalper backtest and trade ledgers](docs/research/rsi-scalper-backtest-2026-11-02/REPORT.md)
- [Updated RSI Gold Scalper V2 and email-PC pull procedure](docs/RSI_SCALPER_UPDATE.md)
- [RSI Gold Scalper V2 native MT5 EA, source and tester guide](mt5/GoldLogic_RSI_Scalper_V2/README.md)
- [RSI Gold Scalper V2 MT5 connection and demo auto trading](docs/MT5_SCALPER_CONNECTION.md)
- [RSI Gold Scalper V2 broker replay and optimization results, 16 December 2026](docs/research/scalper-mt5-2026-12-16/REPORT.md)
- [Scalper upgrade: primary-source research and validation](docs/research/scalper-upgrade-2026-11-02/RESEARCH.md)
- [Four-strategy signal audit and Gold Trend Retest research](docs/research/signal-audit-2026-11-01/REPORT.md)
- [M1 signal replay, timezone scenarios, and candidate results](docs/research/signal-replay-2026-11-01/REPORT.md)

Gold Risk Breakout is an unvalidated strategy candidate with preserved signal emails, dry-run intent logging, and guarded MT5 demo execution. No live trading is enabled by default.

<p align="center"><a href="https://laravel.com" target="_blank"><img src="https://raw.githubusercontent.com/laravel/art/master/logo-lockup/5%20SVG/2%20CMYK/1%20Full%20Color/laravel-logolockup-cmyk-red.svg" width="400" alt="Laravel Logo"></a></p>

<p align="center">
<a href="https://github.com/laravel/framework/actions"><img src="https://github.com/laravel/framework/workflows/tests/badge.svg" alt="Build Status"></a>
<a href="https://packagist.org/packages/laravel/framework"><img src="https://img.shields.io/packagist/dt/laravel/framework" alt="Total Downloads"></a>
<a href="https://packagist.org/packages/laravel/framework"><img src="https://img.shields.io/packagist/v/laravel/framework" alt="Latest Stable Version"></a>
<a href="https://packagist.org/packages/laravel/framework"><img src="https://img.shields.io/packagist/l/laravel/framework" alt="License"></a>
</p>

## About Laravel

Laravel is a web application framework with expressive, elegant syntax. We believe development must be an enjoyable and creative experience to be truly fulfilling. Laravel takes the pain out of development by easing common tasks used in many web projects, such as:

- [Simple, fast routing engine](https://laravel.com/docs/routing).
- [Powerful dependency injection container](https://laravel.com/docs/container).
- Multiple back-ends for [session](https://laravel.com/docs/session) and [cache](https://laravel.com/docs/cache) storage.
- Expressive, intuitive [database ORM](https://laravel.com/docs/eloquent).
- Database agnostic [schema migrations](https://laravel.com/docs/migrations).
- [Robust background job processing](https://laravel.com/docs/queues).
- [Real-time event broadcasting](https://laravel.com/docs/broadcasting).

Laravel is accessible, powerful, and provides tools required for large, robust applications.

## Learning Laravel

Laravel has the most extensive and thorough [documentation](https://laravel.com/docs) and video tutorial library of all modern web application frameworks, making it a breeze to get started with the framework. You can also check out [Laravel Learn](https://laravel.com/learn), where you will be guided through building a modern Laravel application.

If you don't feel like reading, [Laracasts](https://laracasts.com) can help. Laracasts contains thousands of video tutorials on a range of topics including Laravel, modern PHP, unit testing, and JavaScript. Boost your skills by digging into our comprehensive video library.

## Laravel Sponsors

We would like to extend our thanks to the following sponsors for funding Laravel development. If you are interested in becoming a sponsor, please visit the [Laravel Partners program](https://partners.laravel.com).

### Premium Partners

- **[Vehikl](https://vehikl.com)**
- **[Tighten Co.](https://tighten.co)**
- **[Kirschbaum Development Group](https://kirschbaumdevelopment.com)**
- **[64 Robots](https://64robots.com)**
- **[Curotec](https://www.curotec.com/services/technologies/laravel)**
- **[DevSquad](https://devsquad.com/hire-laravel-developers)**
- **[Redberry](https://redberry.international/laravel-development)**
- **[Active Logic](https://activelogic.com)**

## Contributing

Thank you for considering contributing to the Laravel framework! The contribution guide can be found in the [Laravel documentation](https://laravel.com/docs/contributions).

## Code of Conduct

In order to ensure that the Laravel community is welcoming to all, please review and abide by the [Code of Conduct](https://laravel.com/docs/contributions#code-of-conduct).

## Security Vulnerabilities

If you discover a security vulnerability within Laravel, please send an e-mail to Taylor Otwell via [taylor@laravel.com](mailto:taylor@laravel.com). All security vulnerabilities will be promptly addressed.

## License

The Laravel framework is open-sourced software licensed under the [MIT license](https://opensource.org/licenses/MIT).
