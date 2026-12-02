# Tech to B2B

An agent researches a scientific or technical topic, finds a business step worth improving, and prepares a brief to help a product or consulting team decide whether to propose a pilot. Each option connects **a technical capability → a concrete task → the current approach → a test of the benefit**.

The sample case considers turning PDF purchase orders into draft sales orders for a parts distributor. The agent keeps the human-reviewed option under consideration pending verification and rejects automatic order confirmation because it falls outside the offline test's scope.

## Run the offline example

Use Python **3.11 or later**. Open a terminal in the directory that contains `README.md`. The CLI uses only the Python standard library. On Windows, you can use `py -3` in place of `python` if the Python Launcher is installed.

~~~powershell
python -m tech_to_b2b validate --case examples/order-intake.json
python -m tech_to_b2b demo --out runs/demo
~~~

The demo replays the saved data and results from each stage, then applies the same reference checks, decision rules, and reporting as research mode. It runs offline and reproduces the same content. Use a fresh `--out` directory each time.

You can also read the [rendered sample brief](examples/solution-brief.md).

A second case [suggests delivery routes with time windows](examples/dispatch-planning.json). It considers testing an option that keeps dispatcher approval against historical data. An option that writes routes automatically encounters a constraint of the simulated case.

~~~powershell
python -m tech_to_b2b demo --case examples/dispatch-planning.json --out runs/dispatch-demo
~~~

## Compare the current, off-the-shelf, and custom options

Run these two examples offline. The first scores options on simulated observations. The second enumerates all four possible conditions of two offcuts to calculate expected cost.

~~~powershell
python -m tech_to_b2b compare --file examples/comparison.json
python examples/offcut_value.py
~~~

`compare` requires a result for every option on each case. Compare the same quality requirements, cost scope, and input conditions. Include materials, the cost of labor time, per-use fees, and rework in `cost`. If you put fixed costs in `fixed_cost`, use the volume from the same period in `volume` and avoid double counting. Use `passed` to record whether the output met the case's requirements. Keep failed cases in the sample. Set the minimum case count, maximum defect rate, and minimum savings needed to switch in advance. Results inform selection on the measured dataset; for simulated inputs, they apply only under the stated assumptions.

The investigation addresses two practical decisions: **whether a cold pack can still absorb enough heat** before packing and **which offcut is worth taking down to inspect** before quoting. Each has a pre-build test, an incumbent comparator, and a stopping signal. [Two opportunities and rejected alternatives](docs/huong-dang-thu.md)

### Files in the research brief

| File | Contents |
|---|---|
| `solution-brief.md` | Draft solution, comparator, risks, KPIs, acceptance and stopping conditions, and the current recommendation. |
| `evidence.json` | Source register by stage, with IDs, URLs, provenance, and quotes or summaries. |
| `run.json` | Results by stage, source references, and the decision for each proposal. |

## Research a new topic

`research` uses a model service compatible with the Chat Completions API and JSON-object output. Set `OPENAI_API_KEY` in your shell environment and run the following example with two seed sources.

~~~powershell
python -m tech_to_b2b research `
  --topic "Extracting tables and line items from PDF purchase orders" `
  --industry "Industrial parts distribution" `
  --tech-url "https://github.com/docling-project/docling" `
  --business-url "https://signup.bizzi.vn/giai-phap-danh-cho-fmcg" `
  --out runs/order-intake-live
~~~

Repeat `--tech-url` or `--business-url` to supply independent sources. Optionally set `TAVILY_API_KEY` to search for additional sources. Explicit URLs still work with search enabled. With `--case examples/order-intake.json`, the case supplies the brief, seed material, and notes; the model produces new research results for each stage.

To repeat the offcut investigation, use the two seed sources from that study.

~~~powershell
python -m tech_to_b2b research `
  --topic "The value of inspection when choosing between an offcut and a new panel" `
  --industry "Custom furniture workshop" `
  --tech-url "https://github.com/fontanf/packingsolver" `
  --business-url "https://docs.homag.cloud/docs/en/productionassist-cutting-tutorial-handling-of-offcuts" `
  --out runs/offcut-research
~~~

The second planning pass narrows the business queries using the technical profile. The agent attempts to read the original sources for up to the first three search results per stage and marks cases where it uses a search snippet. GitHub repository and `/blob/` file URLs are supported. If the API returns the file, the result records its commit. Change the default of six sources per stage with `--max-sources`.

Once public technical and business evidence is available, three independent calls test transferring a principle from another domain, using an indirect signal, or recovering a discarded resource. Each receives the same seed material and can decline to propose an idea. A separate pass compares the closest alternatives by decision, signal, and mechanism. A hypothesis becomes a proposal only when an original-source excerpt and a testable difference are available. Unsupported results and equivalent existing solutions remain in the brief. Conventional options are still evaluated even if discovery finds nothing.

`research` runs discovery by default. With Tavily, it collects up to two documents from up to two queries for each hypothesis by default. Set `--prior-art-sources 0` to sketch hypotheses without resolving the prior-art comparison, or use `--no-discovery` to run the v0.2 workflow. Discovery uses only the brief and material marked public. When search is enabled, keep `topic`, `industry`, `market`, and public-source content safe to include in search queries. The discovery pass is a limited survey of the closest alternatives found; measure business value separately with `compare`, covering the current approach, an off-the-shelf option, and a custom build.

The design borrows Scideator's multi-lens ideation and comparison with similar work. AI-Researcher's expert study documents limitations in model diversity and self-evaluation. This repository retains citations, gaps, and control tests so readers can inspect them. [Scideator](https://arxiv.org/abs/2409.14634) · [AI-Researcher](https://github.com/NoviScl/AI-Researcher)

When Tavily is available, after the initial review the agent searches for up to two more sources on existing options and implementation constraints. Queries, new sources, and the original review remain in the output. Use `--challenge-sources 0` to disable this pass, or choose 1–3 sources.

| Environment variable | Purpose |
|---|---|
| `OPENAI_API_KEY` | Authenticate with a compatible model service. |
| `OPENAI_MODEL` | Select the model. The default is `gpt-4.1-mini`. |
| `OPENAI_BASE_URL` | Set the model API base URL. The default is `https://api.openai.com/v1`. |
| `TAVILY_API_KEY` | Find web sources. Optional when both stages have supplied sources. |
| `GITHUB_TOKEN` | Authenticate GitHub API reads. Optional for public sources within rate limits. |

Research mode sends your brief, source excerpts, stage contents, and any customer notes you provide to the configured model service. Include only data that may be shared with that service. For papers or PDFs, prefer an abstract page, an HTML version, or a verified excerpt in the JSON case.

## Workflow and decision criteria

| Stage | Deliverable |
|---|---|
| Planning | Research question, scope, stage-specific queries, and stopping conditions. |
| Technical research | Mechanism, inputs and outputs, constraints, failure modes, usage rights, and supporting evidence. The agent flags implementation reuse versus principle transfer. |
| Business research | Segment, buyer, operator, current steps, bottlenecks, available data, and alternatives. |
| Proposal | New steps, exceptions, integration, comparator, KPIs, cost formula, and pilot design. |
| Review | The strongest case against each option, missing evidence, and the next verification step. |
| Reporting | A brief that references source IDs and applies explicit decision rules. |

Each option must address five conditions: **owner**, **data**, **baseline**, **usage rights**, and **an advantage to test**. Based on the review and structured customer information, the system recommends one of three actions:

- **Propose a pilot** when all five conditions have suitable evidence, reviews and attestations match the exact proposal version, and the test specifies cases, a comparator, units, and a numerical threshold.
- **Verify further** when sources are missing or conflict, the test is incomplete, or options are equally supported. The brief records what to verify next.
- **Stop** when an attestation confirms that the exact proposal fails, or a source excerpt establishes a conflicting project constraint. For example, the pilot may permit only reading a copy of the data.

Use `examples/order-intake.json` as a template. The older `customer_inputs` field supplies context; the decision uses `customer_scope` and `customer_attestations`. Research notes may go in `customer_notes`. Customer evidence and project constraints may leave `url` blank if `excerpt` and `provenance` state the evidence and its origin.

### Reassess a saved case

1. Set `customer_scope` to an anonymous case identifier from the first session. It contributes to the proposal identity.
2. Save the `stages` from `run.json` into the case. Use the source groups from `evidence.json`. If present, merge `prior_art_sources` and `challenge_sources` into the business sources without changing their IDs.
3. Add a `customer` source to `business_sources`. For each gate, record an entry in `customer_attestations` with the `proposal_sha256` from `run.json`, the `gate`, a `state` of `confirmed` or `failed`, the `source_id`, and a verbatim `quote`. Do not change the proposal text. Changing the text or customer scope creates a new proposal identity that needs new attestations.
4. Record how the source relates to the gate in `stages.review` once an owner has reviewed it. Use `grounding` as in the example case and retain contrary excerpts when evidence conflicts. Recalculate the decision from the saved record with:

~~~powershell
python -m tech_to_b2b assess --case examples/order-intake.json --out runs/assessment
~~~

The validator compares quoted text with the saved source and checks the scope of each attestation. Readers still need to decide whether the quotes support the conclusions in practice.

## Tests and references

~~~powershell
python -m unittest discover -s tests -v
~~~

Read the [design comparison with reference repositories](docs/research-references.md) and the [initial audit](docs/audit.md) to trace sources and reproduce reported issues. The repository gathers and analyzes evidence and renders a brief. The example's OCR, ERP, and benchmark work are test designs described in the brief, not implemented or completed measurements.
