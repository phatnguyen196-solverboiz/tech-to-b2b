# Tech to B2B

Tech to B2B helps a product or consulting team decide whether a technology is worth piloting for a specific business task. It connects a technical capability to the person doing the work, the current process, and a measurable test. Each research run produces a solution brief, a source register, and a decision for each proposal.

## Try the offline example

The first case studies a parts distributor that receives PDF purchase orders. The team considers drafting sales orders for human review. Automatic confirmation falls outside the scope of the offline trial. A [second case](examples/dispatch-planning.json) examines delivery routes with time windows and dispatcher approval.

From the repository root, run the examples with Python 3.11 or later. The offline demo uses the standard library and replays the included evidence.

```sh
python -m tech_to_b2b validate --case examples/order-intake.json
python -m tech_to_b2b demo --out runs/demo
python -m tech_to_b2b compare --file examples/comparison.json
```

Use a fresh output directory for each demo. Open the [sample solution brief](examples/solution-brief.md) to see the baseline, proposed workflow, risks, success criteria, and next decision.

## Research a new opportunity

The live research workflow reads technical and business sources, proposes options, and challenges each option against existing alternatives. It recommends a pilot, further verification, or stopping, based on evidence for ownership, data, baseline performance, usage rights, and the advantage to be tested.

The `research` command uses a Chat Completions-compatible model service. Seed URLs can supply sources for both phases. An optional Tavily connection adds web search. The `compare` command evaluates current, off-the-shelf, and custom approaches against the same cases and cost assumptions.

See the [full Vietnamese guide](GUIDE.vi.md) for live research commands, model settings, output formats, and how to reassess a proposal with new customer evidence.
