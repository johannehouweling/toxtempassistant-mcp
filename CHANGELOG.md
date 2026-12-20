# CHANGELOG

<!-- version list -->

## v1.2.0 (2026-12-20)

### Documentation

- **mcp**: Explain approval, persistent working copies and recovery
  ([`07ee45a`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/07ee45a103dfe1a271d41bdd81b6ae25ba51596e))

### Features

- **mcp**: Isolate durable online sessions and reconcile explicitly resumed checkouts
  ([`55ebc3f`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/55ebc3fb23cefb0b48db2bcb9704cde3fa934e80))

- **mcp**: Pause work without losing it and require browser confirmation to discard
  ([`684a773`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/684a773f22c51f5aef7d4f636cd45b98aaa9cf50))

- **mcp**: Queue exact browser-approved answers and sync independently of host polls
  ([`034aea9`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/034aea955b427b7dd4cb41c12a01e86377b5e1b4))

- **review**: Let researchers reject individual unsent proposals without uploading them
  ([`bbc2ceb`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/bbc2ceb8b09594b99f56818f585b5fe6559a5b8b))


## v1.1.0 (2026-12-20)

### Bug Fixes

- **import**: Treat explicit file selection as consent and retain folder review
  ([`9161ad1`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/9161ad1b55b2942c3d514ad2df98ecbe29f350ca))

- **scope**: Label the online destination with the configured site in parentheses
  ([`5ae4a8a`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/5ae4a8acdcdec7b281d09006106e63edc8223b5d))

- **ui**: Align browser approvals and evidence review with Bootstrap 6
  ([`a8a37ac`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/a8a37acc2c98bba138ae90e9efd395db23ccd3e0))

### Documentation

- Make MCP setup and compatibility guidance host-neutral
  ([`67eeab5`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/67eeab5f8be384208392db8139d66e18f8a73cfc))

### Features

- **approval**: Show the verified submitting email before online writes
  ([`5186840`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/51868404b68b135fc8898c8755a62e8ef144bc0b))

- **online**: Create ISA paths in one request with optional staging and quota guidance
  ([`8923bb7`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/8923bb7c9dbf1f04f21a8b19e8d158c4a3ec55db))

- **ui**: Distinguish MCP browser tabs with a violet envelope-heart favicon
  ([`4486f3f`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/4486f3fdb896600b3ca29b0c5fc6202a9ff18baf))


## v1.0.2 (2026-12-20)

### Bug Fixes

- **auth**: Verify pending sign-in on context checks and default to stable tool discovery
  ([`189f096`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/189f096db1008889fb949de6e24ffcdbbe0beec8))


## v1.0.1 (2026-12-20)

### Bug Fixes

- **scope**: Start sign-in from the named site choice and support cached Cline tools
  ([`252502f`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/252502fa5f58f75735e4a7bdbb9518d3b9e7629e))


## v1.0.0 (2026-12-20)

### Bug Fixes

- **import**: Keep MCP responsive during selection and use Windows dialogs on WSL
  ([`3f837c1`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/3f837c1707a807ed90c1617d479bd61877469f38))

### Features

- **desktop**: Replace Tkinter with native pickers and local Bootstrap review
  ([`0e4f216`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/0e4f216cda8a3e32a6c2c92a6dceec107c38cc18))

- **drafts**: Require a local investigation and study for every new assay
  ([`de27ca4`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/de27ca4f5e6ceb869be2332792740932ff96b9a3))

- **isa**: Rank all local candidates and confirm ambiguous matches before creation
  ([`00deca3`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/00deca30dd148643955949e2f9e9cc2c29ddec16))

- **online**: Create ISA records and submit evidence-backed drafts with browser approval
  ([`1e266b6`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/1e266b6bd01016c27c72754e0915acd4df0e2ab6))

- **online**: Require matching API contract and guide researchers through updates
  ([`d5253dd`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/d5253ddd95e61a605a367915b9ed9aa79b8fe83d))

- **scope**: Enforce session-local working context and notify hosts of tool changes
  ([`1dfb00c`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/1dfb00c11d49296418591177341da73af2d73f64))


## v0.4.1 (2026-12-20)

### Bug Fixes

- **auth**: Wait for browser sign-in instead of requesting chat confirmation
  ([`31976d3`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/31976d36ddfc814782ea314b4a95a5147c4614ce))

- **signin**: Avoid duplicate WSL launches and open access in a compact window
  ([`643979d`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/643979d1edc58f75b4399a9753b588d7c15edab7))


## v0.4.0 (2026-12-20)

### Bug Fixes

- **mcp**: Avoid client timeouts during sign-in and retry transient reads twice
  ([`2cc0a4f`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/2cc0a4fda7c66636bfdab6a915a5da5f74e972cc))

- **signin**: Confirm browser load, prefer Windows on WSL and communicate storage availability
  ([`3c75425`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/3c75425dea225329a8b60fc6ea190e3853ce22be))

### Documentation

- Explain the new 12-hour grant and copy action
  ([`d6184a6`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/d6184a6fa622193376e48cc6ae0ba1a1c9c5f1b8))

### Features

- **account**: Remember verified grants across restarts with native keyring backends
  ([`08403dc`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/08403dca0f8552bc744425cacd91f3c879bf6a23))

- **desktop**: Replace the Tk sign-in prompt with a local Bootstrap 6 browser tab
  ([`e3b67f7`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/e3b67f7bdeb2cdd4ac66441e32c706637652d13f))


## v0.3.0 (2026-12-20)

### Features

- **mcp**: Connect privately and browse live online ToxTemps from chat
  ([`43dc73c`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/43dc73c0b7779780e707a5f67c422e5b9eb1b00b))


## v0.2.0 (2026-12-20)

### Documentation

- Explain one-time setup, file selection and human review
  ([`b88cf0d`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/b88cf0d426c0d34949859fa08c5c59c41bc613e7))

- Guide researchers through a first draft and separate engineering notes
  ([`ff1f1f3`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/ff1f1f30316f9e07266d1db58f76c22eaa29a0db))

- Put one-command setup and first draft directly in the README
  ([`097f33c`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/097f33c5199aa0e1889585846ebedf95dae4974f))

- Reference the personal MCP grant migration after the v1 rollback
  ([`94b9f69`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/94b9f69ff7abbf84a15cf417c15e3064ac9bf2a4))

### Features

- **desktop**: Select original documents and export to a chosen location
  ([`4467d6e`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/4467d6e744c2e4a47d9f3764821e9bebe6c4e65a))

- **mcp**: Give every tool actionable recovery errors and stop on user cancellation
  ([`bdeb341`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/bdeb341abb69a2a3c4f0f4006b268f5c41b3ca64))

- **mcp**: Manage and resume independent drafts from one stdio installation
  ([`2d958e4`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/2d958e498f81279aea6bd7d5bfb324cb67c24675))

- **review**: Open a local human review window without exposing decisions to MCP
  ([`10ecd02`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/10ecd0249238c14cffdd7a322187f3df6eea4121))


## v0.1.0 (2026-12-19)

### Continuous Integration

- Automate coordinated semantic releases and test installed desktop packages
  ([`f7cdc29`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/f7cdc29eaa40e5555c62b715113cfc1495ae37ee))

### Documentation

- Cite the published questionnaire snapshot and correct the API migration
  ([`6b132b6`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/6b132b6b9ea6f8c0ba93d24f10ef410aa5525d99))

### Features

- Extract standalone ToxTemp core and MCP desktop packages
  ([`487e345`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/487e345e29429af39a4126a65560b258990ddd3b))

### Testing

- Validate standalone wheels and connected desktop workflow in CI
  ([`4594bc8`](https://github.com/johannehouweling/toxtempassistant-mcp/commit/4594bc83ce1ce58354e7490fee8f55449948f82c))
