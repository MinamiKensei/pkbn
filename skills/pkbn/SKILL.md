---
name: pkbn
description: Use PKBN CLI/MCP to control Unity projects safely with compact JSON reports, protected/writable path boundaries, greybox/spell/house specs, and Bob/TsubuNova integration.
---

# PKBN — AI Agent Guide

Always run `pkbn spec` once per session to see all commands on one screen.

## Golden Rules
1. **Work on a git branch `ai/...`** — never auto-merge into `main`.
2. **Respect `pkbn.toml` boundaries:**
   - Never edit `paths.protected` (gameplay, monsters, characters, `SpellRules.asset`).
   - Propose protected changes in `Docs/AI_DeXuat.md`.
   - Write only inside `paths.writable` (`Assets/_AI/*`, `Assets/_Greybox`, `Builds`).
3. **Prefer high-level JSON specs over dozens of tiny calls:**
   - `pkbn greybox apply <spec.json>`
   - `pkbn spell new <spell.json>`
   - `pkbn house new <house.json>`
4. **Never pass `-quit` when running Unity tests** — `pkbn test` handles this automatically.
5. **Read compact logs:** use `pkbn log --grep <pattern>` instead of reading full `Editor.log`.
6. **Before committing:** run `pkbn guard check --staged` (or install hook via `pkbn guard install-hook`).
7. **Always run `pkbn taste check <file>` on new 3D/map assets:**
   - Avoid pure `#000000`/`#ffffff`; keep non-emissive colors restrained (60-30-10 rule).
   - Add `round=`/`bevel()` edge softness, subtle `dirt=`/`wear=` weathering, warm-key vs cool-fill lighting.
   - Avoid bare `cone`/`icosphere` foliage and grid-rigid `rot=0°` layouts.
