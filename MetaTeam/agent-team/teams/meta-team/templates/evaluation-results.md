# Kết quả đánh giá

> Phần 1/2 của `report.json` (`evaluation_results`), lần đánh giá `<evaluation-id>`. Phần đi kèm: `improvement_analysis` (nguyên nhân và hướng cải thiện).
> Phần này chỉ ghi kết quả, điểm số và bằng chứng. Không viết đề xuất dài hay giải thích nguyên nhân ở đây.
> Không tự tạo điểm khi thiếu dữ liệu: ghi nhãn "chưa đánh giá được" (không ghi số, kể cả 0). Không ghi secret.

## 0. Mã lần đánh giá
- Mã (evaluation-id): `<YYYYMMDD-HHMM-ten-ngan>`
- Đối tượng: `<Agent hoặc Team được đánh giá>`
- Thời điểm đánh giá: `<ngày giờ>`
- Người/Agent lập báo cáo: Report Writer

## 1. Thông tin Agent hoặc Team được đánh giá
| Mục | Nội dung |
|---|---|
| Tên | `<tên>` |
| Loại | `<Agent / Team>` |
| Vai trò và nhiệm vụ | `<mô tả ngắn>` |
| Phiên bản hoặc đường dẫn | `<đường dẫn>` |

## 2. Phạm vi và thời điểm đánh giá
- Phạm vi: `<phần nào được đánh giá, phần nào không>`
- Thời điểm: `<ngày giờ>`

## 3. Nguồn dữ liệu đã sử dụng
| # | Nguồn | Vị trí để kiểm tra lại |
|---|---|---|
| 1 | `<nguồn>` | `<đường dẫn hoặc dòng>` |

## 4. Dữ liệu còn thiếu và giới hạn đánh giá
- Dữ liệu thiếu: `<danh sách>`
- Giới hạn: `<điều gì không thể kết luận vì thiếu dữ liệu>`

## 5. Bảng điểm từng Agent
Mỗi Agent một bảng. Điểm Agent, điểm Team và điểm cấu hình là ba loại riêng, không dùng thay nhau.

### Agent: `<tên>`
| Tiêu chí | Điểm tối đa | Điểm đạt được | Giải thích ngắn | Bằng chứng |
|---|---|---|---|---|
| `<tiêu chí>` | `<số>` | `<số 1-10 hoặc "chưa đánh giá được">` | `<vì sao>` | `<mã bằng chứng, vị trí>` |

- Độ phủ: `<số>`. Dưới 70: ghi "tạm tính". Dưới 50: không ghi tổng điểm.
- Tổng điểm Agent: `<số hoặc "không ghi">`

## 6. Tiêu chí chuyên môn riêng của từng Agent
| Agent | Tiêu chí chuyên môn | Điểm tối đa | Điểm đạt được | Bằng chứng |
|---|---|---|---|---|
| `<tên>` | `<tiêu chí do Specialist cung cấp>` | `<số>` | `<số 1-10 hoặc "chưa đánh giá được">` | `<vị trí>` |

## 7. Bằng chứng và giải thích cho từng điểm
| Mã bằng chứng | Điểm liên quan | Nội dung bằng chứng | Nguồn / vị trí |
|---|---|---|---|
| E1 | `<tiêu chí>` | `<trích ngắn>` | `<đường dẫn:dòng>` |

## 8. Điểm đánh giá toàn Team (bộ tiêu chí riêng của Team)
| Tiêu chí Team | Điểm tối đa | Điểm đạt được | Giải thích | Bằng chứng |
|---|---|---|---|---|
| `<tiêu chí>` | `<số>` | `<số 1-10 hoặc "chưa đánh giá được">` | `<vì sao>` | `<vị trí>` |

- Tổng điểm Team: `<số hoặc "không ghi">` (không lấy trung bình điểm Agent).

## 9. Điểm đánh giá cấu hình Agent, Skill, MCP và công cụ
| Thành phần | Tên | Điểm tối đa | Điểm đạt được | Kết luận | Bằng chứng |
|---|---|---|---|---|---|
| Agent | `<tên>` | `<số>` | `<số>` | `<nhãn kết luận>` | `<vị trí>` |
| Skill | `<tên>` | | | | |
| MCP | `<tên>` | | | | |
| Công cụ | `<tên>` | | | | |

## 10. Kết quả kiểm tra của Evidence Reviewer
- Kết luận chung: `<đạt / có mục bị loại / chưa đạt>`
- Mục bị đánh dấu UNSUPPORTED (đã loại hoặc ghi là chưa xác nhận): `<danh sách>`
- Mục còn mở: `<danh sách>`

## 11. Các nội dung chưa thể kết luận
| Nội dung | Lý do chưa kết luận | Cần thêm gì |
|---|---|---|
| `<nội dung>` | `<thiếu dữ liệu gì>` | `<dữ liệu cần bổ sung>` |

---
Liên kết: phân tích nguyên nhân và cải thiện nằm ở phần `improvement_analysis` cùng mã `<evaluation-id>`.
