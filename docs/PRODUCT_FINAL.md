# CodeArabia Omega Pro v7 — Product Final

## What changed
- Adaptive Learning Engine with mastery + confidence.
- Static HTML/CSS/JS quality evaluator with actionable feedback.
- Project submission history.
- Real project starter ZIPs.
- 180 lessons and 9 readable Arabic PDF books.
- Certificate eligibility requires 180 completed lessons + passed final exam.
- Optional OpenAI-compatible AI adapter via server environment variables.
- Responsive UI preserving the original CodeArabia navbar and IDE identity.

## Quality boundary
The evaluator is intentionally static and safe. It does not execute arbitrary student code on the server. Live execution remains inside a sandboxed iframe in the browser.

## AI configuration
Set `AI_BASE_URL`, `AI_API_KEY`, and `AI_MODEL` on the server to connect an OpenAI-compatible provider. Never put the API key in frontend code.
