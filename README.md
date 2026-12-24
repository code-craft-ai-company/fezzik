# Fezzik

A web browser for Linux, macOS and Windows, written in [Loup](https://github.com/code-craft-ai-company/loup), down to the
libraries it depends on.

**Status:** specification only. There is no code yet.

The plan is to port [Ladybird](https://github.com/LadybirdBrowser/ladybird), at a pinned commit, subsystem by subsystem onto
the packages Loup already has for HTML, UI, graphics, fonts and cryptography.

| Read | For |
|---|---|
| [Requirements](specs/browser/requirements.md) | scope, decisions, what the first version leaves out |
| [Design](specs/browser/design.md) | the layers, what is ported or extended, memory, platforms, processes, risks |
| [Tasks](specs/browser/tasks.md) | the phases, and the test that ends each step |

The first work is phase 0: it proves the risky parts, above all the traced heap for script and page objects.
