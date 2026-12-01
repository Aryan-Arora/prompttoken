# Toksnip 90-day launch plan

> **Positioning correction — 2026-12-01:** Toksnip is a prompt analysis, compression, and evaluation tool for developers, with a future MCP interface. RAG is one use case, not the product category. The acquisition assumptions below are retained for later review and should not be used as current product positioning.

**Recommendation:** Launch Toksnip as an inspectable prompt compression tool for developers. Fund a **$3,978 cash discovery phase** first. Set aside another **$6,785** for launch and acquisition tests that pass the readiness checks. Total base cash is **$10,763**. The plan also allocates **270 internal hours**, valued at **$26,800** for planning.

## First audience

Start with English-speaking AI engineers and technical founders at teams of roughly 2–20 engineers, wherever they work. Look for teams that already run RAG evaluations and regularly revise long retrieval contexts. Prioritize support search, internal documentation assistants, and technical Q&A. This initial targeting is an acquisition hypothesis. Recruit across time zones and review demand by region before localizing. The plan assumes English-language product material and support. Localization, regional deployment compliance, and international billing require separate decisions.

**Lead with one job:** Shorten a retrieved passage before an evaluation run. Compare encodings, mark text that must survive, and inspect what changed. Then run the edited prompt against the team’s own evaluation set. The current tool supports local use via the web stack and an Apple Silicon app. Offer the reproducible benchmark as a separate way to see how known methods performed on specific datasets.

**Demand signal:** In the 2026 Stack Overflow Developer Survey, 48.0% of the 14,304 respondents to the trust question said they trust AI output when they can easily verify it. Only 6.6% said they trust it for many tasks including important work decisions. This survey supports testing the message around verifiability. Willingness to adopt or pay for Toksnip remains an open question. [Stack Overflow Developer Survey, 2026, Trust in AI tools](https://survey.stackoverflow.co/2026/ai/data/ai-trust)

## Competitive landscape

| Alternative | Job it already handles | Implication for Toksnip |
| --- | --- | --- |
| OpenAI tiktoken | Programmatic counting using OpenAI encodings. [OpenAI Cookbook](https://developers.openai.com/cookbook/examples/how_to_count_tokens_with_tiktoken) | A token count can attract search traffic. Repeat use depends on giving engineers another reason to return. |
| PromptCompression.com | On-device token counts and compression, with change review, protection by sentence, and a deeper path based on LLMLingua-2. [Product site](https://promptcompression.com/) | This is a direct alternative. Test the appeal of side-by-side encodings, exact-span protection, and reproducible benchmark evidence in a single workflow. |
| Microsoft LLMLingua | Research-derived prompt compression library, including long-context and task-agnostic variants. [Microsoft Research](https://www.microsoft.com/en-us/research/project/llmlingua/overview/) | Compare methods on equivalent workloads with settings and baselines visible. |
| Promptfoo | A CLI and library for project-specific LLM evaluations. [Promptfoo docs](https://www.promptfoo.dev/docs/intro/) | Make the edited prompt easy to copy into an existing evaluation workflow. A packaged integration would depend on repeated demand. |
| Provider prompt caching | Reuse of eligible prompt prefixes when the same content recurs. [OpenAI prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching) | Report input tokens separately from provider billing. Ask teams to distinguish stable prefixes from newly retrieved content. |
| RTK | Automatically filters common development-command output and can integrate with agent workflows. [RTK project](https://github.com/rtk-ai/rtk) | Treat coding-agent command output as a later segment. Launch around reviewable edits to retrieved passages. |

### Launch claims and evidence

- **Use now:** Compare tokenizer output, protect exact text, inspect a diff and token totals, and reproduce archived benchmark runs. For hosted copies, describe where processing occurs according to the actual deployment.
- **Evidence with its setup:** On one SQuAD run, question-aware sentence selection saved **30.76%** of input tokens and retained **92.69%** of baseline F1 (95% CI **87.97–97.29%**). The DistilBERT baseline was **0.8879**, the compressed result was **0.8231**, and the run used 200 examples and seed 0. [SQuAD run](../../backend/results/squad_n200_seed0_distilbert-base-cased-distilled-squad.json)
- **Counterevidence:** On GSM8K, medium LM pruning lowered accuracy from **41% to 12%** at **36.02%** tokens saved. The run used Qwen2.5-0.5B-Instruct, 100 examples, and seed 0. The early HotpotQA baseline of **0.1638 F1** makes its ratios unsuitable as efficacy evidence. [GSM8K run](../../backend/results/gsm8k_n100_seed0_Qwen2.5-0.5B-Instruct.json) · [HotpotQA run](../../backend/results/hotpotqa_n100_seed0_distilbert-base-cased-distilled-squad.json)
- **Keep claims within the measurement:** A single prompt diff shows edits and token counts. Task-level quality comes from separate evaluation results. Avoid guaranteed savings, cost or accuracy claims, unsupported security or compliance language, and implied customer traction.

## Acquisition and release plan

Targets below are decision thresholds. They are not market benchmarks, promises, or forecasts.

| Days | Execution | Decision at the end of the period |
| --- | --- | --- |
| 1–30 | Recruit 12 RAG builders for 45-minute interviews and first-use walkthroughs. Ask half to use approved sanitized examples and half to run an equivalent prompt locally. Ship a first-run guide, one click-through sample, a benchmark reproduction guide, and an installation checklist. Run 8 independent download, keyboard, and mobile checks. | At least 8 of 12 complete a protected diff within 5 minutes without help, at least 4 confirm a second real use within 14 days, and 3 teams agree to continue the pilot. Fix onboarding if the observed funnel falls short. |
| 31–60 | Have the founder publish the reproducible SQuAD and GSM8K results after review. Run one community workshop, document the feedback, then run a second. Post on Show HN only after users can try the project directly. Prepare one Product Hunt launch for a usable release. | At least 30 opted-in, non-incentivized real activators and at least 25% repeat use in the matured 14-day cohort. Verify deployment and privacy decisions before testing paid acquisition. |
| 61–90 | Test high-intent Search and one Reddit traffic campaign on the same verified sample flow. Negotiate one developer newsletter placement. Interview 10 additional users about the workflow, alternatives and willingness to pay. | Reach 100 opted-in real activators in total and evaluate their matured cohorts. Consider incremental media only when one paid channel yields at least 50 activators, costs at most $35 of media per activated user, and reaches at least 25% 14-day repeat use. Review monetization separately after the interviews. |

### Channel briefs

| Channel | Asset and audience | Primary measure |
| --- | --- | --- |
| Search and GitHub | Publish a comparison of tokenizers, a recipe for preserving system instructions, and an engineering write-up that includes both positive and negative benchmark results. Link directly to a sample and the reproduction steps. | First protected diffs from each guide or referral. Review non-branded impressions and clicks as direction indicators. |
| Communities | Lead with reproducibility, invite feedback, and hold two short workshops in existing developer communities that approve the format. Show HN asks posters to let people try the product with minimal barriers. Product Hunt provides a separate launch checklist. [Show HN guidelines](https://news.ycombinator.com/showhn.html) · [Product Hunt launch guide](https://help.producthunt.com/en/collections/19793093-launch-guide) | Activated referral cohort and repeat use. Votes, page views, and stars are diagnostic only. |
| Google Search | One exact or phrase-match test around prompt compression, RAG context and token count. Use clear exclusions, one sample landing route, and a $1,500 planning envelope. Monitor charges and pause before exhausting the envelope. [Google Ads spending limits](https://support.google.com/google-ads/answer/10486637) | Media cost per activated user and matured repeat use. |
| Reddit | Start with a single traffic campaign targeting relevant development topics, two evidence-led creative variants, and an average $50/day planning allocation for 20 days. Reddit suggests a traffic objective around that daily budget and 7–14 days for learning. [Reddit Ads budget guidance](https://www.business.reddit.com/learning-hub/articles/advertising-budget-planning) | Media cost per activated user and matured repeat use, by creative. |
| Developer newsletter | Buy one placement only if a relevant publisher can explain audience mix and quote a price within the $1,250 allowance. Use a plain-text benchmark summary and a direct sample link. | Activated referral cohort and 14-day follow-up. Separate unique placements from repeat traffic. |

### Release and measurement

- **Entry points:** A public-facing sample can use synthetic text. Offer the local setup instructions or a separately validated Apple Silicon release for real prompts. Complete Developer ID signing, notarization and an installation check before recommending a public Mac download. Decide the license and applicable third-party notices before distributing code or binaries. [Apple notarization documentation](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)
- **Activation:** A distinct consenting user completes a protected diff on their own prompt. Track sample-only completion separately. Count users once per cohort and report the number observed.
- **Repeat use:** An activated user completes another qualifying session on a different day within 14 days. Use fully matured cohorts, and report web and local/desktop data separately. Exclude compensated usability sessions from acquisition and retention thresholds.
- **Instrumentation:** Start with opt-in follow-up and named recruitment cohorts. Current Toksnip has no acquisition telemetry or CRM. Before adding instrumentation, decide data retention, consent, vendors, deployment regions and access controls. If approved, use minimal channel tags and event metadata. Keep prompt text, output text, selected spans and token IDs out of analytics. A GitHub asset download can indicate interest, while a local activation requires separate opt-in confirmation.
- **Paid pause:** Use channel budgets and manual alerts. After at least 30 verified activators or 10 days, review failed onboarding paths and spending. Reallocate within the test envelope only where the result plausibly clears the activation threshold. A media cost per activation has no relationship to customer acquisition cost until a separate paid conversion is measured.

## Cost model

All amounts are **USD** and exclude sales tax, GST/VAT, and currency conversion. Vendor prices are US list prices checked on December 1, 2026. Quotes and taxes depend on the purchasing entity and region. Unquoted figures below are internal planning allowances. Domain availability, supplier terms, public distribution and paid promotion all require confirmation before making commitments. Budget authorizes no purchase.

| Days 1–30 cash item | Unit | Cost | Basis |
| --- | --- | ---: | --- |
| Pilot participant incentives | 12 × $100 | $1,200 | Self-recruiting allowance, paid for time and task feedback |
| Privacy, terms and release-license counsel | 6 hours × $250 | $1,500 | Estimated professional services, one time |
| Independent installation, keyboard and mobile QA | 8 hours × $80 | $640 | Estimated contractor time, one time |
| Apple Developer Program | 1 membership year × $99 | $99 | US list price, billed annually. [Apple enrollment](https://developer.apple.com/programs/enroll/) |
| Domain | 1 year × $20 | $20 | Planning allowance, billed annually |
| Static site and release delivery | 1 pilot × $0 | $0 | Assumes free static allowances and GitHub release file limits. Verify artifact size and license. [Cloudflare Pages limits](https://developers.cloudflare.com/pages/platform/limits/) · [GitHub releases limits](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases#storage-and-bandwidth-quotas) |
| **Subtotal** | | **$3,459** | |
| Contingency | 15% × $3,459, rounded | $519 | Reasonable coverage for changes in testing or distribution |
| **Days 1–30 cash** | | **$3,978** | |

The first $3,978 assumes direct participant recruitment. If the team uses Prolific for a suitable study with the same $1,200 in participant rewards, its published corporate platform fee is 42.8%, adding $513.60 before screening charges and any VAT. Requote the recruitment line to avoid spending the whole contingency on the platform alone. [Prolific pricing](https://researcher-help.prolific.com/en/articles/445239-what-is-your-pricing)

| Days 31–90 cash item | Unit | Cost | Basis |
| --- | --- | ---: | --- |
| Search test | $1,500 campaign allowance | $1,500 | Media allocation. Actual bids and inbound volume vary. |
| Reddit test | 20 planned days × $50 | $1,000 | Media allocation. Actual charges depend on delivery and settings. |
| Developer newsletter | 1 placement × $1,250 | $1,250 | Unquoted ceiling. Obtain written terms and audience details. |
| Community workshops | 2 × $375 | $750 | Production and host support allowance |
| Screen capture, editing and captions | 1 package × $900 | $900 | Estimated contractor allowance |
| Reproducible evaluation | 1 batch allowance × $300 | $300 | Independent benchmark compute and storage allowance |
| Optional pilot tooling | 2 months × $100 | $200 | Maximum planning allowance for approved monitoring and a small sample service only |
| **Subtotal** | | **$5,900** | |
| Contingency | 15% × $5,900 | $885 | |
| **Days 31–90 additional cash** | | **$6,785** | |

Illustrative components of the optional $100/month ceiling are a $25/month Render 2 GB service for a load-tested sample-only flow, Sentry Team at $29/month if multi-user error monitoring is necessary, and $46/month of headroom. Sentry Developer can start free, and Buttondown lists the first 100 subscribers free if approved opt-in email becomes useful. Public model-serving capacity, paid billing, compliance certifications, and production infrastructure for user prompts require separate estimates and decisions. [Render published compute comparison](https://render.com/docs/render-vs-heroku-comparison) · [Sentry pricing](https://sentry.io/pricing/) · [Buttondown pricing](https://buttondown.com/pricing)

| Internal time | Assumed loaded rate | Days 1–30 | Days 31–90 | Total value |
| --- | ---: | ---: | ---: | ---: |
| Founder and product | $100/hour | 45h | 55h | $10,000 |
| Release and engineering | $120/hour | 45h | 45h | $10,800 |
| Developer relations and content | $75/hour | 25h | 55h | $6,000 |
| **Total** | | **115h / $11,775** | **155h / $15,025** | **270h / $26,800** |

**Total investment:** Discovery costs $3,978 cash plus $11,775 internal time, for $15,753 of planned resource value. The full base plan costs **$10,763 cash plus $26,800 internal time, or $37,563**. Labor uses planning rates and is not a contractor quote or incremental payroll estimate. The optional pilot tooling can add up to $100 to monthly operating cost if continued. The domain and Apple membership assumptions imply $119 of annual renewals at current rates. Base plan media ends after testing.

**Optional scale tranche:** Add **$10,000 cash** if the paid threshold holds and support capacity has been confirmed. Allocate $5,000 to the best channel, $2,500 to two newsletter placements at up to $1,250 each, $1,500 to three partner workshops at up to $500 each, and $1,000 to a reserve. This would take cumulative cash to **$20,763**, before any added hiring or contractor time.

### Paid traffic sensitivity

The $2,500 Search and Reddit allocation can produce very different outcomes. The scenarios below are planning assumptions for combined media, with no Toksnip conversion history available. Use actual platform delivery records and opted-in first-use research to replace the inputs as soon as possible.

| Scenario | Assumed average CPC | Clicks to activation | Activated users who return within 14 days | Approx. paid activations / returns | Media per activation / return |
| --- | ---: | ---: | ---: | ---: | ---: |
| Weak | $6.00 | 8% | 20% | 33 / 7 | $75 / $375 |
| Base | $3.00 | 15% | 30% | 125 / 38 | $20 / $67 |
| Strong | $1.50 | 22% | 40% | 367 / 147 | $6.82 / $17.05 |

Counts are rounded for presentation. Acquisition cost is calculated from the unrounded forecast. Per activation = CPC ÷ activation rate. Per return = CPC ÷ (activation rate × repeat rate). These are media-only learning metrics. They exclude labor, site work, other channels, and any future paid subscription conversion.
