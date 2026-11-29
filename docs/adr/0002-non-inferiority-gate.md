# ADR 0002: Traffic moves only on proven non-inferiority

Status: accepted

The cheapest option on point estimates is often a little worse for viewers, and a 20-sample rating cannot tell a
1-point loss from noise (rater noise is 8 points). Routing on point estimates (`platform_no_gating`) is cheaper on
paper and ships minutes below vendor quality. The gate: an option replaces the vendor in a cell only when the
one-sided 95% lower bound of (option minus vendor) is above minus `non_inferiority_margin` (1.5 points).
