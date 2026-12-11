# Rule: honest reporting

- Use exactly: PASSED (with a log), FAILED, BLOCKED (with cause and the smallest user decision that unblocks it), NOT_RUN, NEED_CONFIRM.
- Static validation, a test that ran, and runtime evidence are different things. Say which one you have.
- Never mark READY, PASSED or "native" without evidence. Never invent sources, tools, frontmatter fields or capabilities.
- push, merge, publish, install of dependencies, creating credentials: ask first, every time.
