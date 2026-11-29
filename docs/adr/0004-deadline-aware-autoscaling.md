# ADR 0004: Size the GPU fleet to the deadlines, not to the queue

Status: accepted

A first autoscaler scaled to the backlog plus smoothed arrivals and over-provisioned (peak 31 GPUs against 15 for a
fixed fleet on dev, with lower utilisation). The current one asks: how many GPUs, available after the provisioning
lag, let every pending job meet its deadline? It takes the largest (GPU work due by deadline d) / (hours until d),
or the smoothed arrival rate if larger, divided by the target utilisation. Jobs are served earliest deadline first.
