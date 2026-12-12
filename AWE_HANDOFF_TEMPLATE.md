# AWE session handoff

## Goal
Continue building and validating Autonomous Work Engine (AWE) across the user's projects.

## Repository
- Repository: Shvvit/ai-agent
- Working branch: feature/autonomous-work-engine
- Base branch: master

## Rules
- Inspect current repository state before editing.
- Work in small, reviewable commits.
- After every development stage, trigger/check the relevant GitHub Actions workflow.
- Inspect logs and artifacts; never claim tests passed without evidence.
- Do not merge to master, publish content, delete data, or perform external irreversible actions without explicit approval.
- Maintain bounded retries, command timeouts, cost limits and a circuit breaker.
- If context is low, update this handoff and generate a continuation prompt.

## Chat continuity limitation
AWE can save project state and generate a prompt, but cannot open a new ChatGPT chat itself. The user must create the new chat and paste the generated prompt or attach the handoff file.

## Immediate next actions
1. Inspect all files on the feature branch.
2. Check the AWE CI workflow run and fix failures.
3. Add a CLI command to export a handoff prompt.
4. Add a project registry with explicit approved paths.
5. Add a planner adapter only after the deterministic worker and recovery tests pass.
6. Integrate OS, YouTube and AI-agent repositories one at a time.
