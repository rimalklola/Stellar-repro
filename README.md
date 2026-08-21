# STeLLAR Reproduction & Cloud Architecture Extension

This is a fork of [STeLLAR](https://github.com/vhive-serverless/STeLLAR) (EASE Lab,
University of Edinburgh — ASPLOS'21 Distinguished Artifact Award), the open-source,
provider-agnostic framework for measuring **tail latency** in serverless clouds
introduced in:

> D. Ustiugov, T. Amariucai, B. Grot. *"Analyzing Tail Latency in Serverless Clouds
> with STeLLAR."* IISWC 2021.

This fork does two things: (1) reproduces the paper's core warm/cold tail-latency
finding on AWS Lambda in 2026, and (2) extends STeLLAR with a new capability which is
Lambda instruction-set architecture as a controlled variable  to test whether the
paper's 2021 characterization still holds on infrastructure that didn't exist when
it was published.

## Motivation

STeLLAR's central finding is that cold starts, not language runtime choice, drive
serverless tail latency. Since 2021, AWS has shipped platform features that
specifically target cold-start cost  Graviton (arm64) Lambda and SnapStart chief
among them. Neither could have been measured by the original paper. This project
asks: **does the 2021 characterization decay as the platform evolves, and by how
much?**

This is framed deliberately as a **replication-across-platform-generation study**,
not a claim of new mechanism  a recognized, valued contribution type in systems
research when described honestly as such.

## What's original here

- **Reproduction:** re-ran STeLLAR's warm-vs-cold burstiness experiment on current
  AWS Lambda, confirming the paper's core claim and its Section VI-D explanation of
  burst-concurrency effects (see [Reproduction](#reproduction) below).
- **Code contribution:** patched STeLLAR to support `Architecture` (`arm64` /
  `x86_64`) as a sub-experiment config field — this did not previously exist in
  upstream STeLLAR. Three-line change across `src/setup/extract-configuration.go`
  and `src/setup/serverless-config.go`, mirroring the existing `SnapStart` field
  pattern. This is what makes the Phase 1 comparison below possible.
- **Phase 1 result:** a statistically decisive, stochastically-dominant cold-start
  latency advantage for Graviton over x86_64 on AWS Lambda (details below).
- **Phase 2 (planned):** SnapStart on/off, targeting the paper's cold-start
  mechanism even more directly.

## Reproduction

Re-ran the paper's warm/cold burstiness experiment (`hellopy`, Python) at reduced
scale (constrained by account concurrency limits — see Methodology). Result:

| | n | Median | Mean | StdDev |
|---|---|---|---|---|
| Warm (IAT=25s) | 48 | 195ms | 294.8ms | 229.7ms |
| Cold (IAT=600s) | 48 | 679ms | 638.2ms | 93.3ms |

Cold median is ~3.5x warm median, consistent with the paper. The wide warm-condition
variance matches the paper's own Section VI-D explanation: concurrent requests
within a burst exceed what a single warm container can serve, so a subset of
nominally "warm" requests still land on freshly-provisioned instances.

## Phase 1: Graviton (arm64) vs. x86_64

**Design:** single-variable comparison — same function (`hellopy`), same memory
(128MB), same runtime (python3.11), same region (`us-west-1`), same image size,
differing only in `Architecture`. Both cold (IAT=600s) and warm (IAT=3s, matching
the paper's own warm/cold threshold) conditions tested, `n=1200` per
architecture per condition.

**Result — cold start:**

| | n | Median | Mean | p95 |
|---|---|---|---|---|
| arm64 | 1200 | 359ms | 359.3ms | 534ms |
| x86_64 | 1200 | 680ms | 545.2ms | 848ms |

- Mann-Whitney U test: p = 2.15e-114
- Cliff's delta: -0.536 (large effect)
- Bootstrap 95% CI on median difference: [-324.0ms, -183.5ms] (does not include zero)
- **arm64's cold-start CDF is left of x86_64's at every percentile — first-order
  stochastic dominance, not just a shift in central tendency.**

**Result — warm (control condition):**

| | n | Median | Mean |
|---|---|---|---|
| arm64 | 1200 | 186ms | 187.6ms |
| x86_64 | 1200 | 186ms | 187.0ms |

- Mann-Whitney U test: p = 0.80 (no significant difference)

No architecture effect on warm latency, as expected — this is the sanity check that
the harness itself isn't introducing bias, isolating the effect to cold-start
provisioning specifically.

![Cold vs warm CDF overlay, arm64 vs x86_64](results/phase1_cdf_overlay.png)

Both distributions show a staircase (multi-tier) structure — likely provisioning
waves within a 60-concurrent burst rather than a single homogeneous cold-start
population. The tier structure appears in both architectures; arm64 leads at every
tier. Noted here as an observation for the eventual writeup, not yet independently
investigated.

## Methodology notes

- Default AWS account Lambda concurrency limit is 10 (not the commonly-cited 1000)
  for new/free-tier accounts — this constrained early runs to `BurstSizes=8`. A
  quota increase to 1000 was requested and approved for the deploy region
  (`us-west-1`) before the Phase 1 run above.
- Sample sizes come from raising `Bursts` (sequential rounds) rather than
  `BurstSizes` (concurrent requests within a burst) once past the concurrency
  ceiling, to avoid `503` throttling.
- Both architecture arms run concurrently in the same STeLLAR invocation
  (`"Sequential": false`), so both experience identical AWS fleet conditions at each
  timestamp — this removes time-of-day/fleet-state as a confound between arms.
- Most setup friction was environment/tooling (path assumptions, dependency
  versions, `sudo`/credential scoping, Serverless Framework version pinning) rather
  than the core benchmarking logic — see `docs/setup-log.md` for the full trail.

## Repository structure

## Running Phase 1 yourself

```bash
cd src
go build -o stellar .
sudo ./stellar -c ../experiments/tests/aws/phase1-real-run.json \
               -o ../latency-samples -g ../endpoints

python3 scripts/analysis/analyze_phase1.py ../latency-samples/<run_id>
```

## Roadmap

- [x] Reproduce paper's warm/cold tail-latency finding
- [x] Patch STeLLAR for architecture-as-variable support
- [x] Phase 1: Graviton vs. x86_64 cold-start comparison
- [ ] Phase 2: SnapStart on/off (requires python3.12+, published Lambda
      versions/aliases — see `docs/notebook.md` for constraints)
- [ ] Write-up as GitHub artifact / preprint

## Attribution

Built on [STeLLAR](https://github.com/vhive-serverless/STeLLAR) by EASE Lab,
University of Edinburgh, MIT licensed. See `LICENSE`.
