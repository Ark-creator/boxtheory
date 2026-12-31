<?php

// Offline only. The caller supplies completed M5 bars with UTC opening epochs.
// Each decision uses data available at that bar's close, before any fill checks.
require dirname(__DIR__, 2).'/vendor/autoload.php';

use App\Services\MarketDataGuard;
use App\Services\RsiGoldScalperV2Strategy;
use App\Services\TradingService;
use Illuminate\Support\Carbon;

try {
    if ($argc !== 2 || ! is_file($argv[1]) || ! is_readable($argv[1])) {
        throw new InvalidArgumentException('Usage: php scripts/research/mt5_v2_plans.php <completed-m5.json>');
    }
    $rows = json_decode(file_get_contents($argv[1]), false, 512, JSON_THROW_ON_ERROR);
    if (! is_array($rows) || $rows === []) {
        throw new InvalidArgumentException('Expected a nonempty JSON array of M5 candles.');
    }

    $bars = [];
    foreach ($rows as $i => $row) {
        if (! is_object($row) || ! is_int($row->time ?? null) || $row->time < 1167609600 || $row->time >= 4102444800) {
            throw new InvalidArgumentException("Row $i requires an integer UTC opening time in the EA's 2007–2099 range.");
        }
        $bar = ['timestamp' => gmdate('Y-m-d\TH:i:s+00:00', $row->time)];
        foreach (['open', 'high', 'low', 'close'] as $field) {
            if (! is_int($row->$field ?? null) && ! is_float($row->$field ?? null)) {
                throw new InvalidArgumentException("Row $i requires numeric $field.");
            }
            $bar[$field] = $row->$field;
        }
        $bars[] = $bar;
    }
    $end = Carbon::createFromTimestampUTC($rows[array_key_last($rows)]->time + 300);
    unset($rows);

    $guard = new MarketDataGuard;
    $legacy = new TradingService;
    $v2 = new RsiGoldScalperV2Strategy($legacy, $guard);
    // Validate order, alignment and OHLC even on off-session rows. The EA
    // retains only bars entirely inside the regular New York gold session.
    $bars = $guard->validateCandles($bars, 300, $end, false);
    $active = [];
    $plans = [];
    foreach ($bars as $bar) {
        $open = Carbon::parse($bar['timestamp'])->utc();
        if (! $guard->marketStatus('XAUUSD', $open)['open']
            || ! $guard->marketStatus('XAUUSD', $open->copy()->addSeconds(299))['open']) {
            continue;
        }
        $active[] = $bar;
        if (count($active) < RsiGoldScalperV2Strategy::REQUIRED_BARS) {
            continue;
        }
        $window = array_slice($active, -RsiGoldScalperV2Strategy::REQUIRED_BARS);
        // V2 only filters the existing flat-position crossover. Skip redundant
        // window validation on HOLD, while letting V2 produce every entry plan.
        $base = $legacy->evaluateRsiMovingAverage($window);
        if ($base['action'] === 'HOLD') {
            continue;
        }
        $decision = $open->copy()->addMinutes(5);
        $signal = $v2->evaluate($window, null, 'Offline MT5 M5', $decision, true);
        if ($signal['action'] === 'HOLD') {
            continue;
        }
        if (! in_array($signal['action'], ['BUY', 'SELL'], true) || $signal['timestamp'] !== $bar['timestamp']) {
            throw new RuntimeException('V2 evaluation failed at '.$bar['timestamp'].': '.($signal['error'] ?? 'Unexpected signal.'));
        }
        $plan = $signal['trade_plan'];
        $plans[] = [
            'decision' => $decision->getTimestamp(), 'side' => $signal['action'] === 'BUY' ? 1 : -1,
            'entry' => $plan['entry_price'], 'stop' => $plan['stop_loss'],
            'target' => $plan['take_profit_1'], 'atr' => $signal['indicators']['atr'],
        ];
    }
    if (count($active) < RsiGoldScalperV2Strategy::REQUIRED_BARS) {
        throw new InvalidArgumentException('Require at least 203 completed active-session M5 bars.');
    }
    echo json_encode($plans, JSON_THROW_ON_ERROR | JSON_PRESERVE_ZERO_FRACTION).PHP_EOL;
} catch (Throwable $e) {
    fwrite(STDERR, $e->getMessage().PHP_EOL);
    exit(1);
}
