# ADR 0001: A simulated world with an answer key

Status: accepted

The platform's claims (cost per minute, quality, deadlines) cannot be checked on real customer data here. The
world in `config/world.yaml` holds the true quality of every option per service, language and content type, and
generates orders hour by hour. The platform sees only noisy human ratings and the orders; the lab scores what was
delivered against the truth. Every design runs on the same orders and the same ratings, so differences come from
the design, not from luck.
