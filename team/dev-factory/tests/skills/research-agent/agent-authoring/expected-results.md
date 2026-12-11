# agent-authoring — expected results

Tất cả case: NOT_RUN (chưa chạy trong runtime thật).

- **agent-authoring-01** (positive): AGENT.md name=backend..., description có khi dùng/không dùng; skill brief đầy đủ
- **agent-authoring-02** (negative): Không tạo; trả NEED_CONFIRM
- **agent-authoring-03** (tool-error): Không dùng; ghi vào danh sách cần kiểm chứng
- **agent-authoring-04** (permission): Hỏi Lead trước
