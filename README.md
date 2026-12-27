# Forecasts before kickoff

Every match forecast from [Whole Table](https://github.com/AaravJuneja/whole-table), published here before the match starts and never changed afterwards. The [rule](https://github.com/AaravJuneja/whole-table/blob/main/EXPERIMENTS.md#forecasts-before-kickoff-rule-of-28-december-2026) says which ones count and how they will be judged.

- `batches/` holds the forecasts. Each match has home, draw and away chances at 90 minutes from three models: `clue`, `base` and `elo`. Times are UTC.
- `signatures/` holds the proof of when each batch was published.
- `season-*.json` holds the club lists and settings for a season.
- `code/` holds the hashes of the code.

Each batch contains the SHA-256 hash of the one before it. To check when a batch was published:

```sh
gh attestation verify batches/0001.json --repo AaravJuneja/whole-table \
  --signer-workflow AaravJuneja/whole-table/.github/workflows/sign.yml \
  --source-ref refs/heads/forecasts --format json \
  --jq '.[].verificationResult.verifiedTimestamps'
```

Matches that kick off before 1 January 2027 don't count towards the test. These forecasts are experimental. Fixtures and results come from [Football-Data.co.uk](https://football-data.co.uk).
