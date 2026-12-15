# Contributing to Stanley

Thanks for helping. Stanley is small on purpose: one HTML page, one Python server, and notes in plain Markdown. Most changes are a few lines.

## Ways to help

- **Report a bug.** Open an issue with your macOS version, your chip (M1, M2, ...) and the last lines of the server window (`tmux attach -t stanley`, then the `server` window). Remove anything private from your notes before you paste.
- **Pick a good first issue.** They are small and each says where to look and how to check it: [good first issues](https://github.com/Anthony-Zou/stanley/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22).
- **Build on the open format.** The vault layout, persona packs and plugin hooks are written down in [docs/spec](docs/spec/v0.1/README.md). Persona packs and plugin hooks need no change to Stanley itself, so you can ship them on your own.
- **Share a character or voice setup.** A `.vrm` model or a voice setting that works well is welcome, together with its license.

## Run it from source

```bash
git clone https://github.com/Anthony-Zou/stanley.git
cd stanley
./install.sh
export STANLEY_VAULT_DIR=/tmp/stanley-dev-vault   # keeps your real notes out of dev runs
./up.sh                                           # opens http://localhost:7788 (settings can live in a local .env)
./down.sh                                         # stops it
```

You need an Apple Silicon Mac. There is no build step: the page is plain HTML + three.js in `avatar/`, and the server is `server.py`, Python standard library only.

## Before you open a pull request

- Run the checks:
  ```bash
  python3 tests/test_vault_format.py
  python3 tools/check_vault.py /tmp/stanley-dev-vault
  ```
- Keep pull requests small and focused: one fix or one feature each.
- Use a test vault only. Never commit notes, recordings or `.state`.
- If you change how notes are written, update [docs/spec/v0.1](docs/spec/v0.1/) and the example vault in the same pull request.
- Only add `.vrm` models that may be redistributed, and list each one in [avatar/models/LICENSES.md](avatar/models/LICENSES.md).
- English for code, UI, prompts and docs. Chinese appears only as speech data (what people say).
- Stanley is a digital twin, not an agent front end: it never types into a terminal and its Claude calls run with no tools. Changes that add command or tool access will not be merged.
- The phone port only serves routes on the allowlist in `server.py`. Add a route there only if it is safe to reach from the internet behind the login.
- `main` is protected: every change goes through a pull request and a maintainer review.

## Code of conduct

Be kind, assume good intent, and keep feedback about the work, not the person. Harassment of any kind gets you removed from the project.

## License

By contributing you agree that your contributions are licensed under the [MIT License](LICENSE).
