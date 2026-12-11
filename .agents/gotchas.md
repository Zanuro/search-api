# Agent Mistake Tracker

Add an entry when an agent makes the same mistake twice. Review periodically:
promote recurring issues to a lint rule, a test, or an `.agents/docs/` update, then delete the entry.

Entry format:

```
### <short title> (YYYY-MM-DD)
What happened → what to do instead. Promotion target, if any.
```

## Known patterns

### Skipping /tdd or batching tests
Writing implementation first, or all tests first, produces tests of imagined behaviour. Follow `.agents/skills/tdd/SKILL.md`: one failing test → minimal code → repeat.

## Log

<!-- newest first -->

### run-tasks.sh hung after a finished task (2026-12-11)
On macOS bash 3.2, `${result// }` over an 818 KB stream-json capture ran at 100% CPU for 50+ min after
TASK-001 had already merged. → Never load large command output into a bash variable for checks; grep the
file. Fixed in `.agents/scripts/run-tasks.sh`.
