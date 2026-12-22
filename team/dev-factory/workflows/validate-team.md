# Workflow: validate-team

1. Static: `python scripts/validate_team.py <source>` (JSON + exit code).
2. Review nội dung và quyền (agent-skill-validation).
3. Test sandbox với fixture giả; lưu log.
4. Báo cáo `docs/VALIDATION_REPORT.md`: PASSED/FAILED/BLOCKED/NOT_RUN.
5. `runtime_verification` giữ NOT_RUN nếu chưa có phiên runtime thật có evidence.
