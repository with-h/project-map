# Project Map reverse IDE links (development extension)

Start `python standalone.py` on loopback. Open this directory in VS Code and run it using **Run Extension** (F5 with the provided launch configuration). In the extension host, open your project folder. Use the command palette and select `Project Map: Reveal Current File`, `Explain Current Component`, `Show Dependencies`, `Export AI Context`, or `Compare Current Branch`.

The first four commands open a global exact-relative-path search; choose the matching node, then use its inspector actions. Compare opens the branch preview for the active canvas. Set `projectMap.sourceRoot` if your workspace folder differs from the attached root; set `projectMap.port` to the standalone port. Only the relative path is passed in the loopback URL. No file contents, IDE credentials, Git writes, or remote requests. This is a development extension, not a published marketplace package.
