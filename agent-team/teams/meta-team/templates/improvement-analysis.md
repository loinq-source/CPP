# Phân tích vấn đề và phương án cải thiện

> Phần 2/2 của `report.json` (`improvement_analysis`), lần đánh giá `<evaluation-id>`. Đối tượng: `<Agent hoặc Team>`. Phần đi kèm: `evaluation_results` (điểm số và bằng chứng).
> Viết cho người không trực tiếp xây dựng Agent: câu ngắn, ít thuật ngữ. Nếu dùng Skill hoặc MCP, giải thích một dòng.
> - Skill: hướng dẫn làm một việc cho Agent.
> - MCP: cổng nối Agent với công cụ bên ngoài.
> Điểm số và kết luận ở đây phải khớp phần 1. Nếu phần 1 ghi chưa đủ dữ liệu, ở đây chỉ ghi "chưa kết luận được", không biến thành kết luận chắc chắn. Không ghi secret.

## A. Tóm tắt tình trạng
- Hiện tại đang hoạt động thế nào: `<1-3 câu>`
- Điểm làm tốt: `<danh sách, kèm mục tương ứng trong phần 1>`
- Vấn đề quan trọng nhất: `<danh sách>`
- Cần xử lý trước: `<vấn đề số mấy và vì sao>`

## B. Phân tích từng vấn đề
Lặp lại khối này cho mỗi vấn đề.

### Vấn đề B1: `<tên ngắn>`
- Hiện trạng: `<đang xảy ra điều gì>`
- Bằng chứng: `<dữ liệu cho thấy vấn đề; ghi mã bằng chứng và điểm ở phần 1, ví dụ E3, mục 5>`
- Nguyên nhân: `<Agent / cơ cấu / Leader / quy trình / Skill / MCP / công cụ / dữ liệu / nguồn lực>`, giải thích: `<vì sao>`. Nhãn: `<PROVEN (đã có bằng chứng kiểm tra) hoặc HYPOTHESIS (cần thêm dữ liệu: ...)>`; PROVEN chỉ khi đã chạy lại hoặc có bằng chứng trực tiếp.
- Ảnh hưởng: `<giảm chất lượng / tăng thời gian / tăng chi phí / tạo rủi ro nào>`
- Mức độ ưu tiên: `<Cao / Trung bình / Thấp>`, lý do: `<vì sao>`

## C. Đề xuất cải thiện (nhãn: ĐỀ XUẤT)
Mỗi đề xuất cần có lý do và căn cứ. Không đề xuất đổi chỉ để giảm số lượng. Mọi dòng ở đây là ĐỀ XUẤT (chưa thử); lợi ích ghi "dự kiến". Kết quả đã kiểm chứng chỉ ghi ở mục H.
| # | Nhãn | Hành động cụ thể | Lý do và căn cứ (vấn đề B?, bằng chứng) |
|---|---|---|---|
| C1 | ĐỀ XUẤT | `<Agent cần bổ sung kiến thức, đổi nhiệm vụ; thêm, gộp, bỏ Agent>` | `<căn cứ>` |
| C2 | ĐỀ XUẤT | `<Skill: giữ / sửa / gộp / bổ sung / loại bỏ>` | `<căn cứ>` |
| C3 | ĐỀ XUẤT | `<MCP: giữ / thay / bổ sung / loại bỏ>` | `<căn cứ>` |
| C4 | ĐỀ XUẤT | `<Công cụ cần thêm hoặc thay>` | `<căn cứ>` |
| C5 | ĐỀ XUẤT | `<Leader đổi cách giao việc hoặc kiểm tra>` | `<căn cứ>` |
| C6 | ĐỀ XUẤT | `<Quy trình cần rút gọn hoặc bổ sung>` | `<căn cứ>` |

## D. So sánh phương án
Dùng khi có nhiều cách giải quyết. Lặp lại cho mỗi vấn đề cần chọn.
| Mục | Phương án hiện tại | Phương án thay thế |
|---|---|---|
| Mô tả | `<...>` | `<...>` |
| Ưu điểm | `<...>` | `<...>` |
| Hạn chế | `<...>` | `<...>` |
| Chi phí hoặc công sức | `<nếu xác định được, nếu không ghi "chưa xác định">` | `<...>` |
| Rủi ro | `<...>` | `<...>` |

- Phương án đề xuất: `<tên>`. Lý do: `<...>`
- Lưu ý: chỉ ghi "phù hợp nhất trong các phương án đã xem xét" và nêu giới hạn. Không khẳng định tốt nhất khi chưa đủ dữ liệu hoặc chưa thử.

## E. Cấu hình sau cải thiện
Phân biệt rõ cấu hình hiện tại và cấu hình đề xuất.
| Thành phần | Hiện tại | Đề xuất |
|---|---|---|
| Cơ cấu Agent | `<...>` | `<...>` |
| Vai trò và nhiệm vụ | `<...>` | `<...>` |
| Skill | `<...>` | `<...>` |
| MCP | `<...>` | `<...>` |
| Công cụ và quyền truy cập | `<...>` | `<...>` |
| Quy trình làm việc | `<...>` | `<...>` |

Trạng thái: cấu hình đề xuất chưa được thử nghiệm.

## F. Kế hoạch thực hiện
| # | Nội dung cần làm | Lý do | Ưu tiên | Thành phần phụ trách | Điều kiện cần có | Cách kiểm tra sau khi xong |
|---|---|---|---|---|---|---|
| F1 | `<...>` | `<...>` | `<Cao/TB/Thấp>` | `<...>` | `<...>` | `<...>` |

Mọi thay đổi cần Sếp tổng (người dùng) quyết định trước khi làm: `<danh sách hoặc "không có">`.

## G. Cách xác nhận cải thiện
So sánh trước và sau theo:
| Chỉ số | Trước (lấy từ phần 1) | Cách đo sau cải thiện |
|---|---|---|
| Chất lượng kết quả | `<...>` | `<...>` |
| Mức độ hoàn thành yêu cầu | `<...>` | `<...>` |
| Thời gian thực hiện | `<...>` | `<...>` |
| Số lỗi, số lần làm lại | `<...>` | `<...>` |
| Tài nguyên hoặc chi phí | `<nếu có dữ liệu>` | `<...>` |
| Độ ổn định | `<...>` | `<...>` |

Lưu ý: các lợi ích nêu trong phần này chỉ là dự kiến, chưa được xác nhận cho tới khi thử nghiệm cấu hình mới.

## H. ĐÃ KIỂM CHỨNG
Chỉ ghi thay đổi đã được Sếp tổng áp dụng và đã có lần đánh giá lại hoặc test cho thấy kết quả. Mỗi dòng: mục C liên quan, file và chỉ số của lần kiểm chứng.
| # | Nhãn | Mục C liên quan | Kết quả đo được | File / chỉ số |
|---|---|---|---|---|
| H1 | ĐÃ KIỂM CHỨNG | `<C?>` | `<...>` | `<...>` |

Nếu chưa có thay đổi nào được áp dụng và đo lại, giữ mục này và ghi: "chưa có".

---
Liên kết: điểm số, bằng chứng và phần chưa kết luận được nằm ở phần `evaluation_results` cùng mã `<evaluation-id>`.
