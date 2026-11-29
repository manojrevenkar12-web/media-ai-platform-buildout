# ADR 0003: Spend the rating budget where a decision is worth money

Status: accepted

A flat 20 ratings per cell cannot prove anything for options of equal quality, so the gate keeps the vendor almost
everywhere (`platform_flat_eval`). Rating every cell 300 times wastes money on cells with few minutes. The adaptive
plan starts each cell at 20, then adds 40 ratings at a time to the cheapest open challenger in a cell while the
annual saving it would unlock is at least 20 times the batch's cost, up to 320 per cell. A challenger proven worse
is dropped. Ratings are counted as a cost every 28-day period (monthly re-evaluation).
