# Premium customer experience — design rationale

## What the reference products teach

- **[Apple](https://www.apple.com/macbook-pro/)** — one idea per viewport, oversized type, long pauses between claims, and demonstrations of the product in use. Toksnip leads from a folding sculpture into a working compression example, then shows the token difference on a receipt.
- **[Linear](https://linear.app/homepage)** — an unusually strict dark palette, compact navigation, disciplined copy, and product UI used as the visual language. Toksnip keeps the near-black system and lets diffs, metrics and terminal snippets do the visual work.
- **[Stripe](https://stripe.com/)** — developer examples sit beside business value. Toksnip puts a next step within reach of the sample, integrations and plans.
- **[Vercel](https://vercel.com/)** — short declarative headlines, sharp monochrome structure and real code surfaces. Toksnip pairs customer outcomes with API and MCP snippets.
- **[Raycast](https://www.raycast.com/)** — emotional benefit first, then precise product proof and fast microinteractions. Toksnip shows how much room a specific input can free up. Copy confirms the action in place.
- **[Arc](https://arc.net/)** — expressive depth and personality without losing task clarity. Toksnip uses tonal contrast and depth while leaving functional workspaces stable.

## Homepage hierarchy

The first action opens a real server log example. A visitor can switch to a prompt, a document or their own draft. That choice carries into one receipt. The same four choices used to appear twice. A single control beside the receipt now sets the number of calls per month.

The header keeps the logo as the way home. Pricing links to the plans from any website route. The account action fits beside the phone menu. A second sticky bar, product preview and closing pitch all repeated actions that were already available. Removing them leaves space to read the playground, the receipt, one evidence section, install commands and prices.

## Type and surfaces

- Schibsted Grotesk Variable is bundled through `@fontsource-variable/schibsted-grotesk` under the SIL Open Font License. Preload Latin and let the browser request Latin Extended for ₹. The fallback is system UI. The serifs on the capital I distinguish it in AI.
- `HomeHero.css` holds the homepage scale. The two-line headline is about 72 px at 1440 and 39 px at 390. Section headings are 44 and 30 px respectively. Subheadings stay at 20 px. Lead text ranges from 16 to 19 px. Body text is 16 px and small text is 14 px.
- On `/account`, the title leads at 44 px on desktop and 32 px on phones. The two sign-in panel headings share a smaller scale of 30 to 24 px. The title uses weight 700 and section headings use 650. Saved runs and account controls use sentence case. Weekly totals keep their larger scale.
- Prices and the monthly count use proportional figures up to 40 px. The count also scales with the available paper width and number of characters. Keep monospace for logs, commands and line items on the receipt.
- Near-black and white frame the Foldcut sculpture. Light paper appears in two places, the receipt and the evidence strips below it. Both end in the same slanted cut. Flat sections separate evidence and plans with rules. Actions use pill shapes. Controls have 8 to 10 px corners and panels have 14 px corners.
- The evidence section hangs one paper strip per test. All strips start at the same length and the paper that remains is drawn to scale, so the difference between texts is visible before any figure is read. The eight log strips use the LogHub rows in `measurements.json`. The printed lines are drawn shapes, never text from a dataset. The paper feeds once while the numbers stay still. On phones the logs form two rows of four. Each method, result and limitation stays together. The three plans share a baseline and the same space on desktop. Prices precede allowances. The free plan is available now.

## Motion

The sculpture folds toward the playground as the visitor scrolls. The playground shows its finished result and plays the removals only after someone picks a text, compresses their own or presses replay. Sections stay in normal flow.

The folded stack acts like a small working model of compression. Pressing it squeezes the plates together in 140 ms. They spring apart on release. Two split SVG paths put the white stream behind the upper plates and across the front edge. A passing crest reacts to a tap or pointer entry. The stream follows a turn more slowly than the plates, then contracts as the stack folds. The opening motion settles within five seconds.

The same white edge fills the selected example, call volume and integration. It reverses the text color as it crosses the label. The benchmark strips feed to their measured lengths in a 45 ms stagger. The figures never move. Reduced motion shows the settled state and keyboard selection skips the fill transition.

As soon as the slot is on screen, the paper feeds for 700 ms, so nobody scrolls past an empty slot. The straight top stays in the soft shadow inside the slot. The lower strip stays attached while the visitor reads. Only when the feed has ended and the whole strip has 3rem of falling room does the 150 ms pause begin. A thin line crosses the five-pixel slope for 250 ms. The strip drops and fades over 450 ms. The receipt reserves its final space throughout. The strip uses synthetic log lines and the actual per-call difference. It never displays a draft.

On very short screens the cut starts while the blade still clears the sticky header. A jump past the paper leaves it finished on return. Focus anywhere in the section, reduced motion and disabled scripting show the finished state. The strip stays hidden for unchanged or longer inputs. Changing the volume just updates the figures.

## Evidence and trust

The playground and calculator share examples. Rule-based cleanup shortens a code review prompt from 34 to 20 GPT-4o tokens. Auto at Medium trims the 56-line log from 1,812 to 751 and a policy document from 333 to 202. These are recorded examples. The calculator multiplies a single token difference by the selected call count. Only an explicit compression submits custom text. A measured saving on one input says nothing about its answer quality. The evidence strips report each LogHub sample, the IFEval interval and the share of SQuAD passages that still contain the answer. Benchmarks gives the IFEval baseline, experiment settings and results files.

## Review captures

Chrome measured 7,705 to 4,472 px at 1440 px wide and 9,772 to 6,658 px at 390 px wide. The first image in each pair is the live site captured before the change. The second uses the local production build. Both use reduced motion.

- Desktop [before](images/homepage-cut/before1440.webp) and [after](images/homepage-cut/after1440.webp)
- Phone [before](images/homepage-cut/before390.webp) and [after](images/homepage-cut/after390.webp)
- [Receipt during the cut](images/homepage-cut/offcut.png)

## One action at the top of the home page (2027-01-01)

The main action is a paper ticket, in the same paper as the receipt and the evidence strips. Its perforated stub says Copy. It lifts when pointed at and tears off when pressed, because cutting a piece off is what Toksnip does. The stub comes back after six seconds. People who do not use a coding agent get a quiet link to the editor. The sample log needs no button, because the demo starts right below.

On phones the line for a coding agent is no use, so the first button opens the editor and the ticket comes second.

## The result comes first on Compress (2027-01-01)

After a compression the page shows one line with the saving, any warning, and then the shorter text with Copy. Token counts per model, the method and the checks are under Details. On phones, Shorter text and Changes are two tabs instead of two long columns. Warnings are never placed under Details.

[Before and after on a phone](images/launch-fixes/2-result-first-phone.webp)
