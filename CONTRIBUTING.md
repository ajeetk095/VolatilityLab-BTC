# Contributing

1. Fork and create a branch.
2. `make install` then `make lint test smoke`.
3. Keep changes focused; add tests for new logic in `volatilitylab/`.
4. Pages in `views/` should stay thin: put calculations in `volatilitylab/`, drawing in `volatilitylab/ui/charts.py`.
5. Open a pull request using the template.

Style: sentence-case UI text, plain language, no emoji in the interface, errors that say what happened and what to do next.
