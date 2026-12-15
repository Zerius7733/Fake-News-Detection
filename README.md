# Fake-News-Detection

Explainable NLP classification of English-language news text. Accept short claims and complete articles through one shared API and web interface, with complete articles as the primary research target. Evaluate the two input types separately and mark unevaluated uses experimental. Model predictions do not independently verify facts.

The repository is currently at the planning stage; application setup and run commands will be added as implementation milestones are completed.

- [Project plan](PROJECT_PLAN.md): scope, datasets, shared API contract, evaluation, development sequence and worktree guidance.
- [Frontend design](FRONTEND_DESIGN.md): web/extension layouts, shared components and integration requirements.

Start with reproducible dataset preparation and a TF-IDF baseline. Agree the API contract before concurrent backend/frontend work, integrate a real web prediction flow, then prioritise model evaluation and transformer comparison before the browser extension.
