<?php

use Symfony\Component\Process\Process;

function runOfflineV2Plans(array $bars): Process
{
    $file = tmpfile();
    try {
        fwrite($file, json_encode($bars, JSON_THROW_ON_ERROR));
        fflush($file);
        $process = new Process([PHP_BINARY, dirname(__DIR__, 2).'/scripts/research/mt5_v2_plans.php', stream_get_meta_data($file)['uri']]);
        $process->run();

        return $process;
    } finally {
        fclose($file);
    }
}

function offlineV2Bars(int $decision, int $side): array
{
    // Mirror the strategy unit test crossover. Insert the entire intervening
    // New York maintenance break with extreme prices that must not enter V2.
    $bars = [];
    for ($i = 202, $time = $decision - 300; $i >= 0; $time -= 300) {
        $closed = gmdate('Y-m-d H', $time) === '2026-11-02 22';
        $price = $closed ? 9000 : 2000 + $side * (0.01 * $i + 2 * sin(($i + 20) * 0.2) + ($i % 2 ? -0.8 : 0.8));
        $bars[] = ['time' => $time, 'open' => $price, 'high' => $price + 1, 'low' => $price - 1, 'close' => $price];
        if (! $closed) {
            $i--;
        }
    }

    return array_reverse($bars);
}

test('offline MT5 plans use active history and the UTC close for the V2 session', function (string $hour, int $side, array $levels) {
    $decision = strtotime("2026-11-03T{$hour}:00Z");
    $result = runOfflineV2Plans(offlineV2Bars($decision, $side));
    $expected = $levels ? [['decision' => $decision, 'side' => $side, 'entry' => $levels[0],
        'stop' => $levels[1], 'target' => $levels[2], 'atr' => 2.6235]] : [];
    expect($result->getErrorOutput())->toBe('')
        ->and($result->getExitCode())->toBe(0)
        ->and(json_decode($result->getOutput(), true, 512, JSON_THROW_ON_ERROR))->toBe($expected);
})->with([
    ['06:55', 1, []],
    ['07:00', 1, [2003.6313, 1997.6299, 2012.6335]],
    ['16:55', -1, [1996.3687, 2002.3701, 1987.3665]],
    ['17:00', -1, []],
]);

test('offline MT5 plans reject invalid input without printing partial plans', function (string $fault) {
    $bars = offlineV2Bars(strtotime('2026-11-03T07:00:00Z'), 1);
    match ($fault) {
        'warmup' => array_shift($bars),
        'duplicate' => $bars[] = $bars[array_key_last($bars)],
        'misaligned' => $bars[0]['time']++,
        'non-numeric' => $bars[0]['open'] = 'invalid',
        'inconsistent' => $bars[0]['low'] = 10000,
    };
    $result = runOfflineV2Plans($bars);
    expect($result->getExitCode())->toBe(1)
        ->and($result->getErrorOutput())->not->toBe('')
        ->and($result->getOutput())->toBe('');
})->with(['warmup', 'duplicate', 'misaligned', 'non-numeric', 'inconsistent']);
