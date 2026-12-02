# Architecture

- Frontend: semantic HTML, CSS custom properties, vanilla JS modules-style organization.
- Backend: FastAPI serving static assets, JSON curriculum data and on-demand PDFs.
- Learning data: `frontend/data/lessons.json`, `chapters.json`, `tags.json`.
- Browser persistence: localStorage for progress and code drafts.
- Preview isolation: iframe sandbox with `allow-scripts` only.
- PDF: WeasyPrint generates Arabic-capable chapter PDFs from the same chapter model.

## Performance choices

- No heavy framework required for the core shell.
- Static assets served directly by FastAPI.
- Curriculum stored as JSON so content can be expanded without rewriting UI.
- On-demand PDF generation avoids shipping 12 PDFs in the initial page payload.
- Responsive layout collapses the split IDE on small screens.
