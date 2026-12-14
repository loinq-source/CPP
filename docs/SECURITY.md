# Security model and honest limits

> **Tóm tắt cho người dùng:** hiện chưa có sandbox cấp hệ điều hành cho team, nên trước khi chạy team hỏi bạn một câu (có cho phép Claude truy cập đầy đủ máy tính không, mặc định là có). Team có thể chạm tới những gì tài khoản của bạn chạm được; hook và luật chỉ là lớp phụ. Đừng mở team trong thư mục chứa bí mật hay dữ liệu quan trọng. Phần dưới là chi tiết kỹ thuật (tiếng Anh). Xem thêm [README](../README.md) và [USAGE](USAGE.md).

**Layers (strongest first)**
1. OS sandbox / permissions for the Main Session and every teammate — **NOT implemented or verified** (P0 PoC needs macOS and an interactive Claude Code session). Until proven, strict mode is `BLOCKED` and the Factory cannot reach `READY`.
2. Trusted Manager side: path policy (`manager/security.py`), bundle verification, ownership ledger, **delete broker** (`manager/broker.py`) with P0/P1/P2, capability tokens for approvers, re-verification before acting, quarantine + audit. The broker's state must live outside the agent-writable workspace (enforced).
3. Hooks (`team/dev-factory/.claude/hooks/`) and rules: second layer. Hooks fail closed (exit 2 on any internal error) but are heuristic and are not a security boundary (Claude Code docs say to use the permission system for hard allow/deny).

**Known gaps**
- An agent that can run arbitrary processes can bypass hooks and the broker unless the OS sandbox denies it. Hook tests prove behaviour of the hook, not of the sandbox.
- Grep over a directory is blocked only when secret-like file names are found; secrets hidden under innocent names are not detected (content is never read to classify).
- Unsigned bundles: no trust root is defined; signing is `BLOCKED`.
- Approval tokens are in-process capabilities; a production approval UI/channel is not built.

**Tests:** `tests/test_installer.py`, `tests/test_broker.py` (DEL-01..10 logic), `team/dev-factory/tests/security/test_hooks.py` (SEC-01..06, 08, 10 at hook level). SEC-07 is covered by installer tests. Evidence logs are in `docs/evidence/`.
