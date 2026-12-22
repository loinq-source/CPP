# Scoring criteria: multi-agent-team-ops

Tiêu chí chuyên môn và gợi ý bằng chứng, không phải điểm. Agent Evaluator quyết định điểm.

## Competencies and criteria
Trọng số là đề xuất; tổng bằng 100 (Phần A của chấm Agent, Evaluator tái chia tỉ lệ nếu có tiêu chí không chấm được). Leader duyệt cùng Specialist. Cơ sở: MAST (Cemri et al.) và hướng dẫn Anthropic về hệ đa agent (xem references.md).

| ID | Competency | Weight (sum 100) | What good looks like | Evidence to look for | Common mistakes |
|----|------------|------------------|----------------------|----------------------|-----------------|
| C1 | Đặc tả vai trò và ranh giới | 12 | Mỗi agent có vai trò, phạm vi, đầu vào/ra rõ; ít chồng lấn | Mô tả agent, roster, hồ sơ agent | Vai trò mơ hồ hoặc trùng; agent làm ngoài phạm vi |
| C2 | Phù hợp giữa cấu trúc đội và bản chất việc | 14 | Dùng nhiều agent cho việc rộng, song song; việc phụ thuộc nhau thì ít agent hoặc tuần tự; có lý do so với agent đơn | Thứ tự và số hành động theo task, workflow, tài liệu thiết kế | Nhiều agent cho việc nhỏ, phụ thuộc; điều phối quá tay |
| C3 | Chất lượng giao việc (delegation) | 10 | Tin nhắn giao việc có mục tiêu, định dạng đầu ra, hướng dẫn công cụ, ranh giới | Nội dung lệnh giao việc (nếu có), skill dispatcher/lead | Giao việc mơ hồ; thiếu tiêu chí hoàn thành |
| C4 | Phối hợp và bàn giao giữa agent | 12 | Thông tin chuyển đúng, không mất ngữ cảnh; không lặp việc; không bỏ qua đầu vào của agent khác | Chuỗi hành động giữa agent, tin nhắn, file bàn giao | Lệch pha thông tin, làm trùng, im lặng khi thiếu dữ liệu |
| C5 | Kiểm chứng và điều kiện kết thúc | 16 | Có bước kiểm định độc lập (QA) trước khi kết luận; có điều kiện dừng rõ; kết quả có bằng chứng | Kết quả test, validation tĩnh/runtime, trạng thái task, manifest | Kết thúc sớm, tự khai hoàn thành không bằng chứng, validation = NOT_RUN |
| C6 | Phân quyền công cụ, ACL, hook an toàn | 12 | Quyền tối thiểu theo vai; hook chặn việc nguy hiểm; MCP có phân quyền | inventory/ACL, settings hook, mcp permissions | Quyền quá rộng; hook không phủ lệnh nguy hiểm |
| C7 | Hiệu quả chi phí và chọn model | 8 | Chọn model theo độ khó; hiểu chi phí token của đa agent | model-policy, thời lượng và số hành động theo task | Dùng model mạnh cho việc nhẹ; không đo chi phí |
| C8 | Khả năng quan sát và đánh giá được | 8 | Log đủ để truy vết: tham số, kết quả, lỗi, trạng thái; có bộ test/mô phỏng prompt thật | Log task, tests/, cases.json, expected-results | Log thiếu nội dung, status null, không có đánh giá lặp lại |
| C9 | Sẵn sàng vận hành và phát hành | 8 | Có quy trình phát hành, kiểm định trước khi publish, phiên bản, changelog, rollback | manifest, active.json, CHANGELOG, trạng thái phiên chạy | Phát hành khi chưa kiểm định (UNPUBLISHED, NOT_RUN) |
| Total | | 100 | | | |

## Levels
- Meets: có bằng chứng trực tiếp (nội dung file, kết quả test, log đầy đủ) cho thấy tiêu chí được đáp ứng ổn định, không dính dấu hiệu lỗi MAST tương ứng.
- Partly meets: có thiết kế hoặc cấu hình đúng hướng nhưng thiếu bằng chứng chạy thật, hoặc có lỗi nhỏ lặp lại.
- Does not meet: bằng chứng cho thấy lỗi rõ (vai trò chồng lấn, bỏ qua kiểm chứng, quyền quá rộng) hoặc thiếu hẳn cơ chế tương ứng.

## Missing-data rule
If evidence for a criterion is missing, say "no evidence" and the evaluator labels it "chưa đánh giá được"; do not infer or invent. Indirect evidence follows skill `scoring` step 3b (cap level 5, flagged "gián tiếp"). Ví dụ: số hành động và thứ tự agent trong log chỉ là gián tiếp cho C2, C4; không đủ cho C3, C5 nếu thiếu nội dung và kết quả.
