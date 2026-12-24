# Security

Report a vulnerability privately through [GitHub's advisory form](https://github.com/Mustafa-elsherif/sahaba-cloud/security/advisories/new).

- **The download** comes from one fixed HTTPS address and is refused unless its SHA-256 matches the pinned digest. Only plain CSV files at the top of the archive are unpacked, by name: no folders, parent paths or links.
- **The simulator** reads only its own binary format, checks the header, sizes and offsets, and stops on a truncated file. Its tests run under AddressSanitizer and UndefinedBehaviorSanitizer.
- **Commands** take policies as numbers only; anything else is refused before the simulator runs. The simulator is started without a shell.
- **The page** has a strict content security policy, makes no third-party requests and stores nothing.
- **The pipeline**: actions pinned to full commits, no persisted checkout token, CodeQL over Python, JavaScript and C, pip-audit and Dependabot.
