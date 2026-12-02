# Design references

Tech to B2B draws on the workflows and evidence structures of the projects below. Each reference repository has its own license and terms. The sample case uses summaries of public documents to explore a hypothetical market.

| Reference | Design pattern | How it is used in this repository |
|---|---|---|
| [agent-planning-patent](https://github.com/Dan-T24n/agent-planning-patent) | Separates technology research, market research, concept generation, and concept evaluation. | Builds separate capability and business profiles, then connects them with structured references. |
| [Trinno](https://github.com/open1s/trinno) | Uses TRIZ and a hypothesis → execution → evaluation loop in technology research. | Records the mechanism and conditions of use to distinguish adopting an existing tool from transferring a principle to a new field. |
| [ARA Labs: artifact compiler](https://github.com/ARA-Labs/Agent-Native-Research-Artifact/blob/main/skills/compiler/SKILL.md) | Organizes papers, code, logs, and notes by claim, method, and evidence. | Links capability, problem, option, and critique records to a stable source catalog by ID. |
| [Open Deep Research: supervisor](https://github.com/langchain-ai/open_deep_research/blob/main/src/open_deep_research/deep_researcher.py) | Drafts a brief, delegates research questions, and synthesizes the answers. | Generates queries by phase and passes structured results to the next step. |
| [Opportunity Radar: scoring code](https://github.com/wushidiguo/opportunity-radar/blob/main/src/score.mjs) | Uses repository signals and reported issues to identify opportunities. | Uses public signals to formulate questions. A pilot recommendation requires direct customer evidence. |
| [Business Idea Multi-Agent](https://github.com/rhofkens/business-idea-multi-agent) | Researches competitors, critiques ideas, and synthesizes proposals. | Requires an incumbent or off-the-shelf option and the strongest argument against each option. |
| [ideate-skill: brief format](https://github.com/nelsonwerd/ideate-skill/blob/main/ideate/SKILL.md) | Develops a concept with success criteria and stopping conditions. | Uses a consistent brief format, records stopping conditions, and gives the recommendation a status. |
| [AWS ONE IDP](https://github.com/aws-samples/sample-agentic-idp-evaluation-framework) | Compares multiple document-processing approaches by output, cost, and latency. | The PO case designs a trial around the same documents, predefined ground truth, and per-action costs. |

Design by analogy informs the transfer of principles. Adoption readiness levels inform customer validation. [Function-Based Design-by-Analogy](https://dspace.mit.edu/entities/publication/fb9994e2-5cc1-4045-81f4-b4f65105950a) · [U.S. Department of Energy Adoption Readiness Levels](https://www.energy.gov/technologycommercialization/adoption-readiness-levels-arl-framework)

## Sources for converting purchase orders into draft sales orders

- PDF structure extraction and OCR tools inform the proposed line-item extraction step. [Docling](https://github.com/docling-project/docling) · [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR)
- An existing product with a related workflow in Vietnam serves as a benchmark against a custom build. [Bizzi](https://signup.bizzi.vn/giai-phap-danh-cho-fmcg)
- An existing XML order-import workflow serves as a benchmark when buyer and seller can exchange EDI documents. [Odoo 19 EDI](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/edi.html)
- A distribution-industry deployment informs interview questions. This case study was published by the vendor. [Conexiom and ADI Global Distribution](https://conexiom.com/case-studies/adi-global-distribution-helps-improve-sales-effectiveness-with-conexiom)
