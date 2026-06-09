param(
  [int]$SleepSeconds = 60,
  [double]$DurationHours = 24,
  [double]$MaxPaperCapitalUsd = 10000,
  [int]$MaxPaperPositions = 5,
  [string]$OperatorId = "LOCAL_OPERATOR"
)

python -u -m data.autoedge_24h_controlled_paper_portfolio_observation_r57_12 `
  --append `
  --progress `
  --operator-id $OperatorId `
  --max-paper-capital-usd $MaxPaperCapitalUsd `
  --max-paper-positions $MaxPaperPositions `
  --allow-public-network `
  --duration-hours $DurationHours `
  --sleep-seconds $SleepSeconds
