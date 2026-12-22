# References: multi-agent-team-ops

Official / primary sources only. Separate verified facts from assumptions. Never invent a source.

Ghi chú: cả nguồn dưới đây Leader chỉ đọc qua đoạn trích WebSearch (workspace/working/web-multi-agent-eval.md), chưa mở trang đầy đủ. Vì vậy "Verified" nghĩa là nguồn có thật và đoạn trích khớp; các con số cần xác nhận trên trang gốc trước khi dùng làm căn cứ chấm.

## Verified
| # | Source title | URL | Accessed (YYYY-MM-DD) | What it supports |
|---|--------------|-----|-----------------------|------------------|
| 1 | Cemri et al., "Why Do Multi-Agent LLM Systems Fail?" (preprint, MAST) | https://arxiv.org/abs/2503.13657 | 2026-12-18 | Phân loại 14 kiểu lỗi trong 3 nhóm: đặc tả/thiết kế hệ thống, lệch pha giữa agent, kiểm chứng/kết thúc task (C1, C4, C5). Là preprint; cần kiểm lại số liệu. |
| 2 | Anthropic Engineering, "How we built our multi-agent research system" (2025-06) | https://www.anthropic.com/engineering/multi-agent-research-system | 2026-12-18 | Orchestrator-worker hợp việc rộng, song song; kém hợp việc phụ thuộc/dùng chung ngữ cảnh; khoảng 15 lần token so với chat; tin nhắn giao việc cần mục tiêu, định dạng đầu ra, hướng dẫn công cụ, ranh giới; mô tả công cụ quan trọng; đánh giá bằng mô phỏng prompt thật (C2, C3, C7, C8). |
| 3 | Anthropic, "Building multi-agent systems: when and how to use them" (2026-01) | https://claude.com/resources/articles/building-multi-agent-systems-when-and-how-to-use-them | 2026-12-18 | Agent đơn với prompt tốt thường ngang đa agent; có chi phí phối hợp (C2, C7). |

## Assumed (not verified)
- Các preprint arXiv 2604.07821, 2606.08340, 2605.03310 (benchmark phối hợp, baseline agent đơn ngang chi phí thấp hơn): NEED_CONFIRM. Mới thấy qua đoạn trích thứ cấp, chưa kiểm URL, tiêu đề, tác giả. Không dùng làm căn cứ chấm.
- Con số "khoảng 15 lần token": NEED_CONFIRM trên trang gốc.
- Trọng số C1 đến C9 là đề xuất của Specialist Builder dựa trên mức độ rủi ro theo MAST và dữ liệu thiếu của đối tượng (nhiều tiêu chí chất lượng khó chấm do log không ghi kết quả); không có nguồn nào quy định trọng số. Leader cần duyệt.
- Ánh xạ tiêu chí C6 (ACL, hook) và C9 (phát hành) dựa trên kinh nghiệm vận hành chung, chưa có nguồn chính thức riêng: NEED_CONFIRM.

## Change log (update proposals only)
- v0.1 (đề xuất đầu): tạo mới theo evaluation 20261218-1535-dev-factory, miền vận hành đội đa agent.
