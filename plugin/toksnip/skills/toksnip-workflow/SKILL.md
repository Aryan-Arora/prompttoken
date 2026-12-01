---
name: toksnip-workflow
description: Use when a user asks to analyze, shorten, optimize, or compare the token cost of a prompt.
---

Use Toksnip as a local analysis and preview layer.

1. When the user asks to analyze or optimize a prompt, call `analyze_prompt`. You may also call `compress_prompt` to prepare a preview when compression is part of the request.
2. Treat every compression result as `preview_only`. Show the original and compressed text, token savings, protected-span status, and risk findings.
3. Never replace the user's original message, paste the compressed text into a composer, send it to another chatbot or API, or use it as a downstream instruction without the user's explicit approval after seeing the preview.
4. Do not claim that answer quality was measured for a single prompt. Quality-retained figures are valid only for recorded benchmark runs.
5. If the user approves the preview, return the approved text for them to copy or use through a separately authorized action. Toksnip itself does not transmit it.
