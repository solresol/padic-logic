# p-adic logic

`padic-logic` is the browser implementation and teaching demonstration for
compiling Boolean CSP/SAT and Sudoku instances into signed integer p-adic
regression data.

The deployed application is:

- <https://padic-logic.symmachus.org>
- <https://padic-logic.symmachus.org/#sudoku>

The companion paper, paper-specific Python experiments, and frozen
reproducibility material live in the separate public repository:

- <https://github.com/solresol/sudoku-padic-regression>

## What the application does

- Compiles Boolean constraints into signed affine residual rows.
- Compiles Sudoku into the finite-domain all-different construction.
- Evaluates the induced p-adic objectives in the browser.
- Runs representative exhaustive, local-search, Zubarev-walk, and deliberately
  mismatched Mihara comparison paths.
- Optionally stages natural-language-to-CNF extraction when the browser exposes
  a compatible on-device Prompt API.

The optional language-model path is not part of the browser-independent
reproducibility claim.

## Development

```sh
npm ci
npm test
npm run lint
npm run build
```

Run the development server with:

```sh
npm run dev
```

## Deployment

Pushes to `main` are tested, built, and deployed to the static OpenBSD vhost on
`merah`. See [`DEPLOYMENT.md`](DEPLOYMENT.md) for the deployment contract and
manual fallback.

## Repository history

This repository was extracted from the former
`padic-logic.symmachus.org/` subtree of
`solresol/sudoku-padic-regression`. The relevant application history was
preserved during the split.
