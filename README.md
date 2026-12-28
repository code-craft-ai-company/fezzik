# Fezzik

A web browser for Linux, macOS and Windows, written in [Loup](https://github.com/code-craft-ai-company/loup), down to the
libraries it depends on.

**Status:** early work, not for everyday use, and not for sites where you have an account. On Linux the window shows real pages with
their scripts, from local files and the hosts that you list ([app](app/README.md)). macOS and Windows have not run.

The plan is to port [Ladybird](https://github.com/LadybirdBrowser/ladybird), at a pinned commit, subsystem by subsystem onto
the packages Loup already has for HTML, UI, graphics, fonts and cryptography.

| Read | For |
|---|---|
| [Requirements](specs/browser/requirements.md) | scope, decisions, what the first version leaves out |
| [Design](specs/browser/design.md) | the layers, what is ported or extended, memory, platforms, processes, risks |
| [Tasks](specs/browser/tasks.md) | the phases, and the test that ends each step |

## Licence

MIT, see [LICENSE](LICENSE). Parts ported from others, above all Ladybird (BSD 2-Clause), and some data tables keep their authors' notices and
terms: see [LICENSES](LICENSES/README.md) and the `LICENSE-*` files in `packages/`. Loup, which Fezzik is written in, has a licence of its own.
