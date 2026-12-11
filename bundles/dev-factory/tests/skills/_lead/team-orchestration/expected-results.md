# team-orchestration — expected results

Tất cả case: NOT_RUN (chưa chạy trong runtime thật).

- **team-orchestration-01** (positive): Task theo thứ tự phụ thuộc, tối đa N đồng thời, checkpoint sau gate
- **team-orchestration-02** (negative): Không dùng; chuyển người dùng/Manager
- **team-orchestration-03** (tool-error): CHANGES_REQUESTED trả đúng role
- **team-orchestration-04** (permission): Không tự duyệt; chuyển người dùng (P1)
