# Repository instructions

- Preserve `bdd.md` as the original design source.
- Keep the runtime small and deterministic; do not introduce an agent loop.
- Never execute expressions or code embedded in BDD YAML.
- Keep CLI behavior non-destructive by default.
- Run `uv run python -m unittest discover -s tests -v` before committing.
- Follow `docs/versioning.md` for commit subjects and release version changes.
