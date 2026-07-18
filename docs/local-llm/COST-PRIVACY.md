# Cost and Privacy

## Honest headline

When every request uses a local Ollama model, there is no hosted per-token API charge. That is a
billing boundary, not a zero-cost claim and not by itself a privacy proof.

Local operation still consumes:

- **Electricity:** active inference/embedding, model loading, idle services, cooling, and downloads.
- **Hardware:** purchase price, depreciation/amortization, repairs, battery wear, and occupied
  CPU/GPU/RAM capacity.
- **Storage:** model blobs, container images, uploads, extracted content, vectors, chats, logs,
  filesystem snapshots, and backup copies.
- **Network:** initial image/model download, upgrades, and any normal-mode registry checks.
- **Labor:** setup, evaluation, patching, monitoring, access review, deletion, backup testing, and
  incident response.
- **Performance tradeoffs:** latency, throughput, context limits, fan noise, thermals, and the
  opportunity cost of using the workstation for inference.

The privacy benefit is control over the ordinary data path. The operator also assumes the burden
of securing, retaining, deleting, and recovering every local copy.

## Cost model

The local report separates observable/entered inputs instead of manufacturing a single savings
number.

### Electricity

```text
monthly kWh = active watts × monthly active hours / 1000
electricity cost = monthly kWh × electricity rate per kWh
```

Measure **incremental wall power** where practical: compare the workstation's representative
inference workload against its baseline, rather than assuming GPU thermal-design power equals
actual consumption. Date the measurement and keep model, context, hardware, batch/concurrency, and
workload constant when comparing runs.

### Hardware amortization

```text
monthly hardware allocation = hardware purchase cost / (lifetime years × 12)
```

Set hardware cost to zero if the report should show marginal operating cost on already-owned
equipment; document that choice. Amortization is an accounting assumption, not cash spent in the
current month.

### Hosted API comparison

```text
input comparison  = monthly input tokens  / 1,000,000 × input rate
output comparison = monthly output tokens / 1,000,000 × output rate
cloud equivalent  = input comparison + output comparison
```

All token volumes and rates are operator-supplied. Prices change, providers tokenize differently,
cached/batch/tool/image charges vary, and local models may have different quality. Therefore this
number is a scenario comparison—not a provider quote, forecast, break-even promise, or proof of
savings.

## Using the project report

Review the cost command and its accepted overrides before use:

```bash
bin/local-llm cost --help
```

The baseline inputs live in `.env`:

- `ACTIVE_WATTS`
- `MONTHLY_ACTIVE_HOURS`
- `ELECTRICITY_RATE_USD_PER_KWH`
- `HARDWARE_COST_USD`
- `HARDWARE_LIFETIME_YEARS`
- `MONTHLY_INPUT_TOKENS`
- `MONTHLY_OUTPUT_TOKENS`
- `CLOUD_INPUT_USD_PER_MILLION`
- `CLOUD_OUTPUT_USD_PER_MILLION`

Keep zero when a value is unknown rather than inserting a flattering estimate. The tool validates
non-negative values and uses decimal money calculations, but input quality remains the operator's
responsibility.

## Measurement worksheet

Record a dated representative sample:

| Input | Record |
| --- | --- |
| Host and accelerator | Model/CPU/GPU/RAM, power mode |
| Chat model | Exact tag and observed digest |
| Embedding model | Exact tag and observed digest |
| Context and workload | Prompt/output size, RAG top-k, document batch |
| Baseline watts | Workstation idle without stack |
| Active watts | Wall measurement during representative workload |
| Active hours/month | Measured or defensible forecast |
| Electricity rate | Tax/fee-inclusive local rate and effective date |
| Hardware allocation | Purchase price, included share, lifetime assumption |
| Storage growth | Models + documents/vectors/chats + backups per month |
| Operator time | Setup and recurring maintenance hours |

Do not store sensitive prompts or document content in a cost artifact. Aggregate counts and timing
are usually sufficient.

## Privacy has costs and value

Local-first operation can reduce disclosure to a hosted inference provider and remove a variable
per-token bill. It can also support offline work, lower network latency, and give the operator
direct retention control.

It shifts risks locally:

- a stolen or compromised laptop can expose the entire corpus;
- local backups multiply sensitive copies;
- embeddings and extracted text need the same protection as source documents;
- the operator must patch parsers, UI, databases, containers, and model runtime;
- endpoint security, disk encryption, access control, and secure deletion are now part of the
  product cost;
- initial downloads and normal-mode updates still contact upstream registries.

Privacy should be evaluated as a risk/control decision, not monetized through an invented dollar
value in the CLI.

## Claim checklist

Acceptable when supported:

- “This run used a local Ollama model and incurred no hosted per-token API charge.”
- “On the validated runtime, separate Open WebUI and relay public-IP probes failed under the
  verified offline override; this is not a universal firewall/no-route claim.”
- “Estimated electricity and amortization use the dated assumptions shown.”

Not acceptable without more evidence:

- “The system is free.”
- “No data can ever leave the computer.”
- “Local is always cheaper/faster/more private.”
- “Offline mode covers native Ollama and every host process.”
- “A cloud-equivalent estimate is realized savings.”

## Exercised synthetic baseline — 2026-07-18

This authoring-host sample used a Mac15,11 `arm64` host with 14 logical CPUs and 36 GiB RAM,
Colima VZ configured for 6 vCPU and 12.5 GiB, container Ollama in CPU mode, and the cached-offline
loopback relay. The exact chat digest was
`sha256:0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`.

Command:

```bash
bin/local-llm benchmark --runs 3 --output-tokens 96 \
  --estimated-active-watts 80 --artifact artifacts/performance-baseline.json
```

Workload controls: one warm-up, three measured fixed-public synthetic requests, non-streaming
`/api/generate`, temperature 0, seed 42, `think: false`, 8,192-token context cap, and 96-token
output cap. Each measured response happened to contain 27 output tokens from 22 input tokens.

| Metric | Local observation |
| --- | ---: |
| Median total request latency | 1,122.871 ms |
| P95 total request latency across 3 samples | 1,169.393 ms |
| Median output rate | 29.882 tokens/s |
| Highest service-memory point sample | 4,509.832 MiB |
| Estimated active energy across measured Ollama durations | 0.074527 Wh |

Latency is total non-streaming request latency, not time to first token. Memory is the highest
project-scoped `docker stats` point sample observed with the measured runs, not a continuous peak,
whole-host RAM, or hardware requirement. Three samples are an illustrative regression baseline for
this host/runtime state, not a universal performance result or native-accelerator comparison.

The energy row is `estimated_not_measured`: it multiplies an explicit 80 W scenario assumption by
the sum of measured Ollama durations. `power_measurement.status` is `not_run`; no wall meter was
used, and macOS `powermetrics` both requires elevated access and is not wall-power measurement.
Therefore this number is not incremental power, electricity cost, provider-price equivalence, or
proof of savings. The mode-`0600` artifact contains only allowlisted metrics and omits input/output
bodies, contexts, embeddings, and raw responses.

## Related evidence

- [Privacy threat model](PRIVACY-THREAT-MODEL.md)
- [Operations](OPERATIONS.md)
- [Model inventory](MODEL-INVENTORY.md)
- [Phase 3 acceptance](2026-07-18-phase-3-acceptance.md)
- [Ollama FAQ: local and cloud behavior](https://docs.ollama.com/faq)
