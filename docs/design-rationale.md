# Premium customer experience — design rationale

## What the reference products teach

- **[Apple](https://www.apple.com/macbook-pro/):** one idea per viewport, oversized type, long pauses between claims, and product behavior demonstrated rather than described. TokSnip uses this for the scroll-scrubbed compression hero and full-height evidence chapters.
- **[Linear](https://linear.app/homepage):** an unusually strict dark palette, compact navigation, disciplined copy, and product UI used as the visual language. TokSnip keeps the near-black system and lets diffs, metrics and terminal snippets do the visual work.
- **[Stripe](https://stripe.com/):** conversion is repeated at the moment each objection is answered; developer examples sit beside business value. TokSnip repeats Start free after the hero, evidence, integrations and pricing.
- **[Vercel](https://vercel.com/):** short declarative headlines, sharp monochrome structure and real code surfaces. TokSnip pairs customer outcomes with API and MCP snippets instead of generic feature cards.
- **[Raycast](https://www.raycast.com/):** emotional benefit first, then precise product proof and fast microinteractions. TokSnip leads with the cost of excess context and keeps interaction feedback under 300 ms.
- **[Arc](https://arc.net/):** expressive depth and personality without losing task clarity. TokSnip uses a restrained violet signal, depth and masking while leaving functional workspaces stable.

## System

- **Palette:** `#030403` canvas, `#fafaf8` primary text, neutral operational grays, and `#b7ff66` as a single status/savings signal. The earlier violet was removed after owner review because it read as generic AI branding. Panels are opaque and sharply bordered; the product story uses no blur or glass treatment.
- **Type:** system UI for zero font blocking; display headlines use 800 weight, `-.07em` tracking and `clamp()` scales. Monospace is reserved for code, evidence metadata and counters.
- **Motion:** explanatory marketing motion only. The hero is tied to scroll position: duplicated INFO rows collapse while WARN, ERROR, numbers and the successful retry stay fixed. Counters update from the same progress value. There is no overlapping text crossfade or blur. Interaction feedback is 140–300 ms with the existing strong ease-out token. Mobile receives the compressed end state and normal document flow. Reduced-motion removes positional movement.
- **CTA:** Start free / Get API key is primary. Add to Claude / Cursor is secondary. A sticky post-hero bar keeps both available without covering the story.

## Evidence and trust boundaries

Benchmark claims retain their dataset, sample size and metric. Log and RAG results are not generalized to every prompt. Dollar figures in the hero are explicitly illustrative and the dashboard continues to use the user-selected provider price. Testimonials and GitHub-star counts remain honest slots until verified data exists.

## Dependencies and performance

No animation dependency was added. Native scroll progress, IntersectionObserver and CSS transitions are smaller and sufficient for this experience. Route-level `React.lazy` boundaries keep Analyze, Compress, Benchmarks, Account, document parsing and help pages out of the initial route bundle. Heavy PDF and Word readers remain dynamically imported only after a file is selected.
