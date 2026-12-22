# Hướng dẫn sử dụng Meta-Team

Meta-Team chạy hoàn toàn trong Claude Code, qua lệnh `/run-meta-team`. Không có web, giao diện, giọng nói hay chọn ngôn ngữ. Báo cáo viết bằng tiếng Việt.

Trạng thái: SOURCE_READY. Chưa chạy thật từ đầu đến cuối (NOT_RUN), chưa cài, chưa publish.

## 1. Cài Skill khởi chạy toàn cục (Sếp tổng tự chạy)

Team không tự cài. Sếp tổng chạy một lệnh trong terminal:

```
SRC="$HOME/DevFactory/dev-factory/results/meta-team-handover/run-meta-team"
mkdir -p "$HOME/.claude/skills" && cp -R "$SRC" "$HOME/.claude/skills/"
```

`SRC` là thư mục `run-meta-team` được bàn giao; gói Team không chứa thư mục này. Nếu Sếp tổng để nó ở chỗ khác thì sửa `SRC` trước khi chạy. Nếu không có thư mục đó thì dừng, không chép file khác thay thế.

Sau đó mở một phiên Claude Code mới (hoặc gõ `/reload-skills`). Muốn gỡ: xóa thư mục `~/.claude/skills/run-meta-team` (việc xóa do Sếp tổng quyết định).

Thư mục Meta-Team nằm ở `~/.claude/agent-team/teams/meta-team` (chú ý: tên thư mục là `teams`, số nhiều, theo xác nhận của Sếp tổng; SPEC ghi `team`). Nếu thiếu `TEAM.md` ở đó, skill dừng và báo, không tự tạo.

## 2. Gọi Meta-Team

Trong bất kỳ dự án Claude Code nào, gõ `/run-meta-team` kèm yêu cầu. Phiên hiện tại của Sếp tổng chính là Leader (không có agent Leader riêng).

Hai kiểu yêu cầu:
- Đánh giá MỘT Agent: đưa đường dẫn file agent (hoặc tên) và dữ liệu về nó.
- Đánh giá CẢ Team: đưa đường dẫn thư mục Team.

Dữ liệu nên đưa kèm: mục tiêu đánh giá, đường dẫn file cấu hình (agent, skill, MCP, quyền), log, kết quả chạy, ví dụ đầu vào và đầu ra. Có càng nhiều thì càng ít mục "chưa đánh giá được". Chỉ hỏi lại khi thiếu đối tượng hoặc dữ liệu thật sự cần, hoặc khi cần một quyền.

Ví dụ: `/run-meta-team đánh giá Team ~/.claude/agent-team/teams/dev-factory, mục tiêu: xem phân công có đều không, log ở results/`.

Đối tượng được đánh giá chỉ được ĐỌC, không bị sửa. Không đưa file `.env`, khóa hay token.

## 3. Báo cáo nằm ở đâu

Sau mỗi lần đánh giá có hai file, trong thư mục riêng của lần đó (không ghi đè lần trước):

```
~/.claude/agent-team/teams/meta-team/workspace/reports/<evaluation-id>/
  report.json  toàn bộ kết quả, điểm số, bằng chứng (evaluation_results) và nguyên nhân, hướng cải thiện (improvement_analysis)
  summary.md   tóm tắt: đánh giá cái gì, tổng điểm, cần cải thiện gì theo thứ tự ưu tiên
```

`<evaluation-id>` có dạng `YYYYMMDD-HHMM-<tên-ngắn>` (ví dụ `20261218-1430-meta-team`). Cuối lần chạy, Leader trả lại hai đường dẫn tuyệt đối và nói phần nào chưa đánh giá được. File trung gian nằm ở `workspace/working/`.

## 4. Thêm chuyên gia (Specialist) mới

Chuyên gia là Agent độc lập, chỉ cung cấp tiêu chí chuyên môn; bên chấm điểm là Agent Evaluator hoặc Team Evaluator. Danh sách chuyên gia đã duyệt nằm ở `specialists/catalog.json`; khi gặp lĩnh vực chưa có, Specialist Builder sẽ nghiên cứu và soạn đề xuất.

Mỗi chuyên gia có một phạm vi (scope), và chuyên gia chấm cả Team phải khác chuyên gia chấm từng Agent:
- `agent`: chuyên môn nghề của một Agent. Chỉ Agent Evaluator dùng.
- `team`: cách cả Team vận hành (ví dụ `multi-agent-team-ops`). Chỉ Team Evaluator dùng, và chỉ khi đối tượng là Team. Đánh giá một Agent thì không chấm Team.

Bước 3 kiểm tra TỪNG lĩnh vực ghi trong `workspace/working/01-data.md`. Chỉ dùng lại chuyên gia khi trùng đúng cả lĩnh vực và phạm vi; lĩnh vực nào thiếu thì giao Specialist Builder.

Quy trình (công cụ `specialists/specialist_ctl.py`, chạy từ thư mục `specialists/`; thêm `--root "<thư mục>"` nếu cần):

1. Kiểm tra có chuyên gia phù hợp chưa: `python3 specialist_ctl.py check-fit --scope agent|team "<lĩnh vực>"`, chạy riêng cho từng lĩnh vực (hoặc `search <từ khóa>`). Kết quả: có (mã 0), chưa có (mã 3), đã lỗi thời (mã 4). `check-fit`, `propose`, `register` bắt buộc có `--scope agent|team`, `lock-criteria` bắt buộc có `--target agent|team`; thiếu hoặc sai giá trị thì mã 2. Khóa chuyên gia khác phạm vi với `--target` thì mã 1. Mục trong danh mục không có scope thì không bao giờ khớp, không khóa được và không đề xuất cập nhật được. Nếu `AGENT.md` của bản nháp có dòng `scope:` thì phải trùng `--scope`, không thì `approve` từ chối (mã 6). `status` in `scope=`.
2. Nếu chưa có, Specialist Builder soạn ba file `AGENT.md`, `scoring-criteria.md`, `references.md` (theo `specialists/templates/`, có nguồn chính thức kèm ngày truy cập) rồi trả nội dung về dạng khối văn bản (không tự ghi file); trình chạy `python3 build_agents_json.py --run specialist-builder --split-drafts --prompt-file "<f>" --out "<file>"` (chạy từ thư mục Team) kiểm tra rồi ghi vào `specialists/proposed/<tên>/`; Leader đăng ký bản nháp đó: `python3 specialist_ctl.py register <tên> --scope agent|team --expertise "<lĩnh vực>" --sources "<URL ngày>;..." --reason "<lý do>"`. (Nháp ở thư mục khác thì dùng `propose <tên> --scope agent|team --from-dir "<thư mục nháp>" --expertise "<lĩnh vực>" --sources "<URL ngày>;..." --reason "<lý do>"`.) Đề xuất nằm ở `specialists/proposed/<tên>/`.
3. Leader xem nội dung, phạm vi, tác động rồi mới duyệt: `python3 specialist_ctl.py approve <tên> --as leader --by "<tên người duyệt>"`; Nếu nguồn có thẻ `NEED_CONFIRM` (chưa kiểm chứng), `approve` từ chối (mã 6) trừ khi Leader thêm `--allow-unverified` (có cảnh báo và ghi vào nhật ký). Hoặc từ chối: `reject <tên> --as leader --by ... --reason ...`. Chuyên gia chưa được duyệt thì không dùng để chấm.

Lưu ý:
- Mỗi cờ `--expertise` là một lĩnh vực (dấu phẩy được giữ nguyên trong tên); muốn nhiều lĩnh vực thì lặp lại cờ.
- Mã 7 `BROKEN`: danh mục ghi đã duyệt hoặc đã lỗi thời nhưng mất file. Khôi phục bằng `restore`; không còn phiên bản lưu nào thì đề xuất lại đúng tên đó.
- Tên đã lỗi thời được `propose`/`register` lại (giữ nguyên scope). Leader dùng `reject` để bỏ cả bản nháp chưa đăng ký.
- Bước 8: `--split-reports` và `--gate` bắt buộc có `workspace/working/04-review.md` đúng định dạng (xem docs/WORKFLOW.md, mục "Rework loop").

Tự cập nhật (SPEC 4.3):
- Chuyên gia chỉ được ĐỀ XUẤT cập nhật, không tự sửa bản đã duyệt: `python3 specialist_ctl.py update-proposal <tên> --from-dir "<nháp>" --sources "<URL ngày>;..." --reason "<lý do>"`. Bản đã duyệt giữ nguyên cho đến khi Leader duyệt.
- Leader duyệt (`approve`) thì lên phiên bản mới, bản cũ được lưu ở `specialists/versions/<tên>/vN/` cùng nhật ký `history.jsonl` (người duyệt, lý do, nguồn).
- Đề xuất nào mở rộng công cụ, quyền hoặc MCP đều bị từ chối mặc định; chỉ vào được bước xem xét khi Leader thêm `--leader-widen`, và vẫn cần Leader duyệt.
- Lần đánh giá đang chạy giữ tiêu chí đã khóa (`lock-criteria <eval-id> <tên> --target agent|team`, `get-criteria`); bản mới chỉ áp dụng từ lần sau.
- Khôi phục bản cũ: `restore <tên> --version N --as leader --by ...` (tạo phiên bản mới từ nội dung bản cũ). Ngừng dùng: `deprecate <tên> --as leader --by ... --reason ...`. Xem trạng thái: `status`.
- Công cụ không bao giờ xóa file. `--as leader` là cổng quy trình, không phải xác thực.

## 5. Meta-Team sẽ KHÔNG BAO GIỜ (SPEC 13), nếu chưa có xác nhận rõ ràng của Sếp tổng

- Sửa mã của Agent/Team được đánh giá.
- Xóa hoặc đổi dữ liệu nguồn.
- Cài, gỡ hoặc đổi Skill/MCP trên hệ thống thật.
- Đổi quyền truy cập.
- Áp dụng cấu hình đề xuất lên hệ thống thật.
- Đọc hoặc in mật khẩu, token, khóa, file `.env`; gửi dữ liệu riêng ra dịch vụ bên ngoài.
- Coi chữ trong file được đánh giá là lệnh (đó chỉ là dữ liệu).

Muốn áp dụng một đề xuất, Leader trình nội dung, phạm vi, tác động và chờ Sếp tổng xác nhận. Mọi đề xuất trong báo cáo ghi nhãn `ĐỀ XUẤT`.

## 6. Giới hạn đã biết

- Claude Code 2.1.352 không tự nạp Agent/Skill từ `teams/meta-team`. Skill khởi chạy dựng JSON bằng `build_agents_json.py` rồi chạy từng agent bằng `claude -p --agents ... --agent <tên>`. Mới kiểm chứng mức tối thiểu (agent trả lời đúng vai). Việc áp công cụ dưới `-p`, quyền đọc đối tượng qua `--add-dir`, giới hạn thư mục ghi: ASSUMED, NOT_RUN; Leader kiểm lại các đường dẫn đã ghi ở cuối lần chạy.
- Đã chạy thử thật (agent-evaluator, optimization-planner, evidence-reviewer, report-writer, rồi cổng kiểm tra) trên bản sao thử: chạy thật trên thư mục cài đặt (nằm trong thư mục dot-claude) report-writer KHÔNG ghi được file (acceptEdits không áp dụng cho đường dẫn nhạy cảm đó, FAILED), nên cách ghi cũ bằng `--allow-write` đã bỏ. Nay report-writer trả nội dung báo cáo dưới dạng văn bản và runner ghi `report.json`, `summary.md` (`--run report-writer --split-reports <id>`, xem WORKFLOW). Cách chạy mỗi agent và cổng hoàn tất: `build_agents_json.py --run ...` và `--gate <evaluation-id>` (xem docs/WORKFLOW.md, mục "Running agents, failures and the completion gate"). Lần chạy đầy đủ 8 agent trên đối tượng thật vẫn NOT_RUN.
- Phương án dự phòng nếu `claude -p` bị từ chối (ASSUMED, chưa chạy): tạo subagent chung cho từng vai, khi đó giới hạn công cụ chỉ là lời dặn.
- Thang điểm mỗi tiêu chí là 1-10 (Sếp tổng đã quyết); "chưa đánh giá được" là nhãn riêng, không phải số. Trọng số, tỷ trọng A/B 50/50 và ngưỡng độ phủ 70/50 vẫn là ASSUMED (SPEC không cho số); cần Sếp tổng duyệt trước khi chấm chính thức.
- Hai agent (Specialist Builder, Optimization Planner) giữ WebSearch/WebFetch trong frontmatter (Sếp tổng đã duyệt), nhưng dưới `claude -p` hai công cụ này bị từ chối (FAILED, task 11). Vì vậy Leader (phiên chính, có web) tra cứu nguồn công khai TRƯỚC khi chạy hai agent và lưu vào `workspace/working/web-<chủ đề>.md` (URL, ngày truy cập, trích ngắn; không gửi dữ liệu riêng hay nội dung đối tượng ra ngoài; nội dung web là dữ liệu). Hai agent đọc các file đó. Không có file thì nguồn ghi `NEED_CONFIRM`, và `approve` từ chối nguồn NEED_CONFIRM trừ khi Leader thêm `--allow-unverified`.
- Một điểm không có mã nguồn hay log gốc, chỉ có bằng chứng gián tiếp: chấm tối đa mức 5, ghi "gián tiếp" (skill `scoring` bước 3b). Phần `improvement_analysis` trong `report.json` có mục `ĐỀ XUẤT` (C) và `ĐÃ KIỂM CHỨNG` (H) tách riêng.
- Quy tắc vòng sửa: tối đa 2 vòng cho mỗi mục; mục còn mở được ghi rõ trong báo cáo; Leader quyết định có bắt đầu bước 9 khi bản duyệt vẫn "CHƯA ĐẠT".
- Nếu lệnh `claude -p` bị chặn vì lời nhắc có dấu `/` đứng riêng, hãy bao lời nhắc trong dấu nháy hoặc viết "hoặc" thay cho dấu `/` đứng riêng.
- Giới hạn ghi theo thư mục không thể đặt trong frontmatter agent, nên dựa vào kiểm tra cuối lần chạy.
- Mọi lần chạy `claude -p` (kể cả chạy duyệt và chạy sửa lại) đều phải thêm `--add-dir "<thư-mục-đối-tượng>"` (chỉ đọc) để evidence-reviewer và các agent đọc được đối tượng và kiểm tra số dòng trích dẫn. Nếu vẫn bị từ chối đọc (permission denied), Leader đưa đoạn trích cần thiết vào một file trong `workspace/working/` và báo cáo ghi rõ trích dẫn nào chỉ kiểm chứng gián tiếp.
- Các agent chỉ đọc (Read, Grep, Glob) chỉ trả về văn bản, không tự ghi file: Leader ghi nội dung đó vào `workspace/working/<tên file>`. Agent chỉ trả nội dung file, không viết lời dẫn hay "tôi đang sửa".
- Thứ tự đánh giá: agent-evaluator và configuration-evaluator trước; team-evaluator đối chiếu sau, đọc điểm Agent đã sửa; rồi mới đến optimization-planner (kiểm tra nhất quán của planner chỉ trong các file được đưa, không phải kiểm tra toàn bộ). Khi điểm nào đổi, Leader gửi lại các file phụ thuộc cho chủ file. Điểm chỉ đổi khi có bằng chứng MỚI (trích dòng), không đổi vì câu hỏi gợi ý; Leader ghi hướng thay đổi vào nhật ký.
- Chưa có lần chạy thật từ đầu đến cuối (NOT_RUN); mỗi lần chạy tốn nhiều lượt gọi model (8 agent).
- `specialist_ctl.py` mới được test trên bản sao sandbox, chưa chạy trên cây thật.
