# Synthetic campaign verification

This is a software exercise on generated prices. It carries no market evidence.

## Affordability

The synthetic schedule includes 30 days and 1,440 one-minute slots per pair per day.

- ₹2000 simulation — pass. Both legs cleared on 3 pairs under base and repriced costs.

- ₹1000 simulation — pass. Both legs cleared on 3 pairs under base and repriced costs.

## Walk-forward results

| Rule | Cycles | Net ₹ | Mean gross R | Mean net R | Break-even R |
|---|---:|---:|---:|---:|---:|
| Breakout | 1 | 1.67 | 0.229 | 0.167 | 0.061 |
| Trend | 3 | 2.04 | 0.131 | 0.069 | 0.062 |
| Reversion | 12 | -21.43 | -0.123 | -0.179 | 0.057 |

## Planning power

The simulator shifts returns to a hypothetical effect. Passing this test does not mean that a strategy achieved that effect.

| Rule | Days | Expected cycles | 14-day joint | 7-day joint | 28-day joint | Passed |
|---|---:|---:|---:|---:|---:|---|
| Breakout | 365 | 1.98 | 0.00% | 0.00% | 0.00% | False |
| Breakout | 548 | 2.98 | 0.00% | 0.00% | 0.00% | False |
| Breakout | 730 | 3.97 | 0.00% | 0.00% | 0.00% | False |
| Trend | 365 | 5.95 | 0.00% | 0.00% | 0.00% | False |
| Trend | 548 | 8.93 | 0.00% | 0.00% | 0.00% | False |
| Trend | 730 | 11.90 | 0.00% | 0.00% | 0.00% | False |
| Reversion | 365 | 20.07 | 2.30% | 6.61% | 1.07% | False |
| Reversion | 548 | 30.14 | 96.43% | 91.62% | 98.65% | True |
| Reversion | 730 | 40.15 | 100.00% | 99.98% | 100.00% | True |

The planning floor was 548 days.

## Selection

The frozen manifest contained 144 candidates. The divisor remained 200.

- 139 stopped at base, benchmark or windows.
- 1 stopped at missing.
- 3 stopped at repriced.
- 1 stopped at drop_best.

Campaign closed without a finalist.

## Forward refusal check

The separate incomplete observation replayed as **R1**. Missing dates cannot be replaced with historical prices.

Verified ledger head `da3fec6e933480e84a7e0cf8fda41de4b158f6bd3d90344d7fba7ce542e20465`.

Full calibration and operational approval remain outstanding. No deployment was authorized.
