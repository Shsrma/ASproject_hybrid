## Summary
Describe the changes in this Pull Request and link any related issue or audit item.

## Checklist
- [ ] No secrets, tokens, `.env`, or local `blockchain.json` files committed
- [ ] Python tests pass (`python -m pytest tests/ -v`)
- [ ] Flake8 passes cleanly (`python -m flake8 --max-line-length=100 api/index.py python/blocksharecloud python/tests`)
- [ ] Java build and tests pass (`cd java && mvn clean test package`)
- [ ] `docker compose config --quiet` succeeds
- [ ] Relevant documentation under `README.md` / `docs/` updated
