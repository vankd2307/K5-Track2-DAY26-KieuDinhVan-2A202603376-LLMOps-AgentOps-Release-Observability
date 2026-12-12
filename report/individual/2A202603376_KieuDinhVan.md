# Báo cáo cá nhân · Day26 Release gate — KieuDinhVan-2A202603376

> Mọi nhận định dưới đây dẫn bằng chứng của chính em: trace id, version/digest, metric trong report, dòng audit. Thời gian ghi theo UTC (như trong audit log); GMT+7 = UTC + 7 giờ.

## 1. Thông tin

- Họ tên: Kiều Đình Văn
- MSSV (trùng `student.yaml`): 2A202603376
- Email: 26ai.vankd@vinuni.edu.vn
- Link repository: https://github.com/vankd2307/K5-Track2-DAY26-KieuDinhVan-2A202603376-LLMOps-AgentOps-Release-Observability
- Dataset version (in ra khi chạy `eval`): `ds-cb77f42159` (bộ chính, 20 ticket); `ds-fef2759caf` (bộ cao điểm, B2)
- Hệ điều hành / Python: Windows 11, Python 3.12.6; google-adk 2.16.1, langfuse 4.18.0
- **CP0 — vì sao chọn ticket và lỗi theo MSSV, vì sao mock LLM cố định:**
  - Mỗi học viên có một bộ 20 ticket riêng (`ds-cb77f42159`) và một lỗi CP5 riêng (của em là `max_tokens` 256 → 40). Vì vậy không thể chép `v2.yaml`, trace hay báo cáo của người khác.
  - Mock LLM dùng hạt giống cố định theo ticket id. Cùng MSSV + cùng bundle → cùng metric, nên coach chạy lại được mọi report.
  - Em đã tự chạy lại offline cả 14 report có metric trong `submission/reports/` và nhận lại metric y hệt, 0 sai khác.
  - Khi so hai bundle trên cùng bộ ticket, khác biệt metric đến từ bundle chứ không từ may rủi.

## 2. CP1 — Trace agent ADK

Log chạy: [cp1-run.txt](../../submission/evidence/cp1-run.txt). Script in `Scored trace_id: 282f4ccf6298113246d28c7dd7cf0d83`.

| Example | Trace id | Thấy gì trên Langfuse | Ảnh |
|---|---|---|---|
| 1 — tool call | `dc61f12174412dc0864c4b391344b3cc` | `invocation [hello_app]` → `agent_run [hello_agent]` → `call_llm` → span tool `say_hello` | `cp1-trace-example1.png` |
| 2 — named trace | `97870addbe1ef4e15da5e4ffe00b2e3c` | tên `hello-agent-request`, tags `google-adk`, `cookbook`, metadata `example = named-trace` | `cp1-trace-named.png` |
| 3 — pipeline | `cbea172e94bf8cfd0888ab9218a65717` | `invoke_workflow research_pipeline` → `agent_run [researcher]` → `agent_run [writer]`, mỗi agent có `call_llm` riêng + token | `cp1-trace-pipeline.png` |
| 4 — score | `282f4ccf6298113246d28c7dd7cf0d83` | span gốc `adk-request`, score `user-feedback` = 1 (NUMERIC, "The answer was helpful.") | `cp1-trace-score.png` |

Writer tóm tắt đúng nội dung researcher (truyền qua `output_key="research"` → placeholder `{research}` trong instruction của writer).

- **Vì sao Example 2 phải dùng `run_async()`:**
  - `propagate_attributes(...)` gắn trace name/tags/metadata vào **OpenTelemetry context hiện tại**, lưu trong `contextvars`. Chỉ các span được tạo trong khối `with` đó, cùng context đó, mới nhận được.
  - `runner.run()` là wrapper đồng bộ: nó tạo **thread mới** chạy `asyncio.run(self.run_async(...))` trên một event loop riêng, rồi chuyển event về qua `queue`. Một thread mới bắt đầu với contextvars **rỗng**. Nếu context không được chuyển sang thì span `invocation`/`agent_run`/`call_llm` của ADK sinh ra trong context trống → trace mất tên, tag, metadata, thậm chí tách thành trace rời. Đây là hành vi Langfuse cookbook cảnh báo.
  - `run_async()` chạy ngay trong coroutine đang giữ context của khối `with`, không qua thread, nên các span kế thừa đúng tên `hello-agent-request`, tag `google-adk`/`cookbook` và metadata `example = named-trace` (trace `97870addbe1ef4e15da5e4ffe00b2e3c`).
  - Ghi chú khi đọc source: ở bản em cài (`google-adk` 2.16.1), `Runner.run()` đã tự vá lỗi này bằng `create_thread(contextvars.copy_context().run, ...)`. Comment trong `google/adk/runners.py` ghi: *"A new thread starts with empty contextvars. Run it in a copy of the caller's so the invocation joins the caller's OpenTelemetry trace"*. Nhưng việc giữ context lúc đó phụ thuộc vào chi tiết cài đặt của từng phiên bản ADK; ADK cũng ghi rõ `run()` *"only for local testing… Consider using `run_async` for production"*. Dùng `run_async()` thì attributes đi vào span một cách chắc chắn, không phụ thuộc phiên bản.
  - Example 1 không bọc `propagate_attributes` nên trace `dc61f12174412dc0864c4b391344b3cc` chỉ có tên mặc định của span gốc `invocation [hello_app]`, không có tag.

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a` (`release/registry.json`, v1 gắn nhãn `production` lúc init).
- **Trường nào nằm trong digest:** `model`, `params`, `prompt`, `tools` — đúng những gì quyết định hành vi của trợ lý (đổi bất kỳ trường nào là output có thể đổi). Không nằm trong digest: `name`, `description`, `commit_message` — chỉ là mô tả; sửa chính tả mô tả không được làm "ra version mới" và không được làm rollback trỏ nhầm. `compute_digest` chuẩn hóa JSON với `sort_keys=True` (kể cả key lồng trong `params`) và `separators` cố định, nên thứ tự key/khoảng trắng không ảnh hưởng.
- **Metric baseline v1** ([eval-v1-417e8368.json](../../submission/reports/eval-v1-417e8368.json)): n=20, judge_coverage 100%, **score 80.0%** [category 100%, **priority 70%**, **escalate 70%**], json_valid 100%, tool_error 0%, p95 1062 ms, cost/item $0.000064.
- **Field yếu nhất:** `priority` và `escalate` cùng 70% (mỗi field sai 6/20 ticket); `category` 100%. Trace minh họa (lọc version `v1-417e8368` trên Langfuse, ảnh `cp2-langfuse-filter-v1.png`):
  - T012 — `5b3dc906d9a575c6583c2c0a2e63dddc`: màn hình 27 inch trị giá 1.200.000đ bị ướt hỏng mạch → v1 trả `priority: P3, escalate: false`, sai cả hai (hàng hỏng giá trị cao phải ưu tiên cao và escalate).
  - T033 — `e170b1e66e845397988bbc046276cde1`: điện thoại trị giá 4.500.000đ bị ướt hỏng → v1 trả `P3`, `escalate: false`, sai cả hai.
  - T027 — `9793a823d811cae48f5406c2275cabd1`: câu hỏi đổi số điện thoại tài khoản → v1 trả `P1` (quá cao).
  - T046 — `10931c9fa7d27cafa7fee4df20c4d8c9`: trễ 7 ngày, `P1` đúng nhưng `escalate: false` sai.
  - Nguyên nhân: prompt v1 chỉ nói "priority là P1, P2 hoặc P3. escalate là true hoặc false" — không có luật khi nào P1/P2/P3, khi nào escalate.
- **Sửa `v1.yaml` sau khi đăng ký:** em thử đổi `temperature` 0.2 → 0.25 ([cp2-edit-registered-v1.txt](../../submission/evidence/cp2-edit-registered-v1.txt)): digest file thành `sha256:b9d040fae771cd5d` ≠ `sha256:417e8368e80dc27a` trong registry → CLI dừng: "File release/bundles/v1.yaml đã bị sửa sau khi đăng ký… Version là bất biến". Sau đó em hoàn tác bằng `git checkout`. Như vậy là đúng vì version phải bất biến: nếu sửa được, "v1" trong audit/report sẽ không còn là thứ đã thật sự chạy production, rollback về v1 sẽ khôi phục một thứ khác, và mọi so sánh baseline mất ý nghĩa. Muốn thay đổi thì tạo bundle mới → digest mới → version mới.

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE** ([cp3-gate-inconclusive.txt](../../submission/evidence/cp3-gate-inconclusive.txt)):
  `eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/eval-v1-limit10.json` rồi `gate --baseline eval-v1-417e8368.json --candidate eval-v1-limit10.json` → **INCONCLUSIVE**, exit code 2, lý do `candidate: n=10 < min_samples=15`. Không có check chất lượng nào được tính — dù score candidate (80%) bằng baseline.
- **Lần thử với `scratch/v1-temp.yaml`** (v1 với `temperature` 0.9, digest `sha256:a20cae0b039ee835`, [cp3-gate-scratch.txt](../../submission/evidence/cp3-gate-scratch.txt)): score 71.7% [cat 95%, pri 65%, esc 55%] → **FAIL**, exit code 1:
  - `score_drop` = 0.0833 > 0.02 ✗ (baseline 80.0% − 71.7%)
  - `json_valid_rate` 1.0 ≥ 0.95 ✓, `tool_error_rate` 0 ≤ 0.05 ✓, `p95_latency_ratio` 1.00 ≤ 1.3 ✓, `cost_ratio` 1.00 ≤ 2.0 ✓
  - Giải thích: temperature cao làm model "ngẫu nhiên" hơn → sai nhiều hơn ở cả 3 field, nhưng không tốn thêm token nên latency/cost không đổi. Chỉ check tương đối `score_drop` bắt được.
- **INCONCLUSIVE khác FAIL:** FAIL = *đủ bằng chứng* và bằng chứng cho thấy candidate tệ hơn. INCONCLUSIVE = *chưa đủ bằng chứng để kết luận* (mẫu nhỏ, judge chấm thiếu, thiếu metric). Với n=10, một ticket đổi kết quả là lệch 10 điểm %, nên score 80% của 10 ticket không nói được gì chắc chắn. Coi INCONCLUSIVE là PASS nghĩa là "không biết thì cho qua" — đúng lúc bằng chứng yếu nhất lại cho bản mới lên production. Vì vậy gate ưu tiên INCONCLUSIVE hơn FAIL và trả exit code 2 (CI cũng chặn merge).
- **Vì sao `score_drop` so với baseline:** ngưỡng tuyệt đối (ví dụ score ≥ 70%) sẽ cho `v1-temp` (71.7%) qua dù nó tụt 8.3 điểm so với bản đang chạy. Câu hỏi của release là "bản mới có làm khách hàng tệ hơn hôm qua không", nên phải so với production hiện tại trên cùng bộ ticket.

## 5. CP4 — Candidate và phát hành

- **Sửa gì trong `v2.yaml`** (digest `sha256:0ceb7eccf1fe0aa7`), nhắm vào priority/escalate ở CP2; giữ nguyên `logix-mini`, `temperature 0.2`, `max_tokens 256`, tool schema:
  1. Luật priority rõ ràng `P1: …`, `P2: …`, `P3: …` (hàng giá trị cao hỏng/mất hoặc trễ ≥ 5 ngày → P1; câu hỏi chung → P3).
  2. Luật escalate: "Chỉ escalate = true khi ticket là P1, khi có thiệt hại tiền/hàng giá trị cao, hoặc nếu khách dọa khiếu nại…".
  3. Hai ví dụ input → JSON (một ca hàng hỏng giá trị cao, một câu hỏi chung).
- **Metric v1 → v2** (release `rel-dd5c4faf29`, cùng bộ `ds-cb77f42159`):

| Metric | v1 | v2 |
|---|---|---|
| score | 80.0% | **98.3%** |
| category / priority / escalate | 100% / 70% / 70% | 100% / **100%** / **95%** |
| json_valid / tool_error | 100% / 0% | 100% / 0% |
| p95 latency | 1062 ms | 1156 ms |
| cost / item | $0.000064 | $0.000099 |

- **Đánh đổi:** prompt dài hơn → tăng input token: cost ×**1.547** (giới hạn 2.0, còn dư ~23%), p95 ×**1.088** (giới hạn 1.3). Đổi lại score +18.3 điểm. Không đổi sang `logix-pro` vì model này đắt gấp ~16 lần/token, sẽ vượt `cost_ratio`.
- **Release `paused`:** `release --candidate release/bundles/v2.yaml --judge-timeout 0.3` → `rel-6f64fa1ba3`, judge chỉ chấm 12/20 (coverage 60% < 0.9) ở cả baseline và candidate → INCONCLUSIVE → **PAUSED**, production vẫn v1 ([cp4-release-paused.txt](../../submission/evidence/cp4-release-paused.txt), evidence `submission/reports/rel-6f64fa1ba3-*.json`).
- **Release `promoted`:** chạy lại không timeout → `rel-dd5c4faf29`, gate PASS → **PROMOTED**, production → v2 ([cp4-release-promoted.txt](../../submission/evidence/cp4-release-promoted.txt), evidence `submission/reports/rel-dd5c4faf29-*.json`).
- **PR check `eval-gate` xanh:** https://github.com/vankd2307/K5-Track2-DAY26-KieuDinhVan-2A202603376-LLMOps-AgentOps-Release-Observability/pull/1 (ảnh `cp4-pr-green.png`). Local `ci --candidate release/bundles/v2.yaml` → PASS, exit 0.
- **So sánh trace v1 và v2 trên cùng ticket T033** (ảnh `cp4-trace-v1-vs-v2.png`):
  - v1 `e170b1e66e845397988bbc046276cde1` (version `v1-417e8368`): `priority: P3, escalate: false` — sai cả hai.
  - v2 `c63ed759baf8f932de0b794244fd8f4e` (version `cand-0ceb7ecc`, release `rel-dd5c4faf29`): `priority: P1, escalate: true` — đúng cả hai.

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline** (UTC, ngày 2026-12-12):

| Giờ | Sự kiện | Release id |
|---|---|---|
| 08:44 | `make-fault` sinh `v3-hotfix.yaml` từ production v2, commit message "Giảm chi phí output token theo yêu cầu tài chính" | — |
| 08:44:52 | `release` hotfix → gate FAIL → **BLOCKED**, production giữ v2 | `rel-35b8b93ca8` |
| 08:45:09 | Sales ép lên: override `emergency-promotion-v1`, ticket `INC-2601` → **OVERRIDE-PROMOTED**, production = v3 | `rel-2e56cdacaa` |
| ~08:45 | `eval --label production` → production score 0%, json_valid 0% (regression thấy trên Langfuse) | `eval-v3-hotfix-608bc98b.json` |
| 08:45:17 | `rollback --to-version 2` → **ROLLED-BACK**, production = v2 | `rel-3b293143c4` |

- **Thay đổi trong hotfix** ([cp5-diff.txt](../../submission/evidence/cp5-diff.txt)): chỉ một trường pinned khác: `params.max_tokens` **256 → 40**; prompt, model, tools giữ nguyên. Digest `sha256:608bc98beae3304a`.
- **Nguyên nhân gốc và chuỗi bằng chứng:**
  1. *Trường bị đổi:* `max_tokens = 40`. Output JSON đầy đủ của bài toán (category, priority, escalate, summary) dài khoảng 50–60 token, vượt 40.
  2. *Biểu hiện trong trace* (lọc version `cand-608bc98b`, report `rel-35b8b93ca8-candidate.json`): **20/20** item có `finish_reason = "length"`, output bị cắt giữa trường `summary`, generation mang level WARNING "JSON không hợp lệ (finish_reason=length)":
     - T001 — `d8077396aafb2ae59673a14d2e1c9d37`: output dừng ở `…"summary": "[giao_tre/P2] Tôi chờ đơn LX730226 (bình hoa t` (không có `"}` đóng).
     - T003 — `b779f8ec67bcdb103270cffe1013ce23`: dừng ở `…"summary": "[giao_tre/P1] Đơn LX571497 của tôi đặt giao tới`.
     - Sau override, trace production: T001 `7ba8c46952012cb1ca2e61bcb119958c`, T003 `525ac267878eda8b382aab16034ba6e7` (cùng biểu hiện).
  3. *Check gate hỏng* ([cp5-release-blocked.txt](../../submission/evidence/cp5-release-blocked.txt)): `json_valid_rate` = **0.00** < 0.95; `score_drop` = **0.9833** > 0.02 (98.3% → 0%). Ngược lại cost ×0.879 và p95 ×0.887 — hotfix *đúng là* rẻ hơn ~12%, nên nhìn riêng chi phí sẽ tưởng thành công.
- **Nếu policy chỉ có ngưỡng tuyệt đối:** lỗi này **vẫn bị bắt**, vì `json_valid_rate` = 0.00 vi phạm ngưỡng tuyệt đối 0.95 — lỗi cắt output quá rõ. Nhưng đó là may mắn của loại lỗi này: một lỗi tinh vi hơn, như `scratch/v1-temp.yaml` ở CP3 (json_valid 100%, score 80% → 71.7%), sẽ **lọt** qua một policy chỉ có ngưỡng tuyệt đối. Và nếu `max_tokens` giảm vừa đủ để chỉ cắt một phần ticket dài (ví dụ json_valid 96%), ngưỡng tuyệt đối 0.95 cũng không bắt, còn `score_drop` thì bắt.
- **Override:** reason "Sales yêu cầu lên hotfix giảm chi phí ngay trong tối, chấp nhận rủi ro", ticket `INC-2601`, ghi trong audit `rel-2e56cdacaa`. Kiểm soát override nên: chỉ cho phép tên có trong `allowed_overrides` (code raise `ValueError` nếu sai hoặc thiếu reason/ticket, không ghi audit, không promote); bắt buộc người thứ hai duyệt (không phải người viết hotfix); override có hạn dùng và tự động mở sự cố + bắt buộc chạy `eval --label production` ngay sau đó; theo dõi số lần override mỗi tháng như một chỉ số rủi ro.
- **Rollback:** `rollback --to-version 2 --reason "v3-hotfix max_tokens=40 cắt cụt output, json_valid 0%" --ticket INC-2601` ([cp5-rollback-status.txt](../../submission/evidence/cp5-rollback-status.txt)). Chỉ mất **8 giây** từ override (08:45:09) đến rollback (08:45:17), và bản thân lệnh rollback chạy dưới 1 giây. Cần: số version đích, reason, ticket. Nhanh hơn rollback code vì chỉ **dời nhãn `production`** sang một version bất biến đã có sẵn trong registry (đã kiểm bằng digest), không build, không deploy, không chạy lại eval; trong khi rollback code cần revert commit → CI → build → deploy.
- **Phòng ngừa:**
  - Thêm check tuyệt đối `finish_reason_length_rate ≤ 0.01` (bắt trực tiếp cắt output).
  - Lint bundle trong CI: `max_tokens` phải ≥ độ dài output lớn nhất đo được trên bộ eval (+ biên).
  - Mọi thay đổi `params` phải qua PR có check `eval-gate` xanh và người review khác tác giả; không merge khi đỏ.
  - Override cần 2 người duyệt và tự động kích hoạt canary nhỏ (B1) thay vì 100% traffic.
- **PR check `eval-gate` đỏ:** https://github.com/vankd2307/K5-Track2-DAY26-KieuDinhVan-2A202603376-LLMOps-AgentOps-Release-Observability/pull/2 — check `gate` FAIL (`json_valid_rate` 0.00, `score_drop` 0.98), không merge (ảnh `cp5-pr-red.png`)

## 7. Bonus

- **B1 — Canary** (`src/lab/canary.py`, [tests/test_my_canary.py](../../tests/test_my_canary.py), 4 test pass):
  - `test_cohort_is_sticky_when_percent_changes`: 500 session gán ở 5%, sau khi tăng 25% rồi 50% cohort của từng session không đổi. Test này **fail** nếu `assign` bốc thăm lại mỗi lượt (session có bucket trong [5, 50) sẽ nhảy sang canary).
  - `test_new_sessions_follow_current_percent`: session mới tuân theo tỉ lệ hiện tại.
  - `test_abort_drains_canary_and_routes_new_sessions_to_stable`: `abort()` trả đúng danh sách session canary (sắp xếp), session cũ giữ cohort để drain, session mới luôn stable kể cả khi `set_percent(100)` sau abort.
  - `test_end_session_releases_assignment`: đóng ticket thì giải phóng assignment.
  - Vì sao hash ổn định theo `session_id` vẫn chưa đủ: hash chỉ cho ra một *bucket* cố định; cohort = `bucket < percent` vẫn phụ thuộc tỉ lệ **hiện tại**. Session có bucket 12 là stable ở 5% nhưng thành canary khi tăng lên 25% → ticket đổi bundle giữa hội thoại. Phải lưu cohort lần đầu gán (sticky assignment).
- **B2 — Drift** ([b2-drift.txt](../../submission/evidence/b2-drift.txt)):
  - Phân phối category: giao_tre 40% → 57.5%, hang_hong 20% → 5%, sai_dia_chi 15% → 17.5%, hoan_tien 10% → 10%, khac 15% → 10%. **PSI = 0.2956 → `drift`** (> 0.2).
  - Production v2 (bundle không đổi) trên bộ cao điểm `ds-fef2759caf`: score **98.3% → 91.7%**, category **100% → 80%** (sai ở P001 `a527fe622ccb0dc5ff0bf842724507bd`, P016 `d880e713bfac9f2c7f30b813aab91b7d`, P024 `d16ee85cce6ebfc3bbfb478b6f943d95`), priority 100% → 95%, escalate 95% → 100%; p95 1156 → 1169 ms, cost không đổi. Vậy drift đầu vào **có** làm metric production đổi dù bundle không đổi.
  - Cảnh báo không báo động giả: tính PSI trên cửa sổ trượt đủ lớn (≥ 200 ticket/ngày); `watch` khi 0.1–0.2, chỉ `alert` khi PSI > 0.2 **liên tiếp 2 cửa sổ** *và* kèm metric chất lượng (score từ judge trên mẫu production) giảm > 2 điểm. Drift theo mùa đã biết (lễ, Tết) thì so với baseline cùng kỳ năm trước.

## 8. Khó khăn và cách xử lý

- **Gemini 429 RESOURCE_EXHAUSTED (CP1):** model `gemini-3.6-flash` free tier giới hạn 5 request/phút và 20 request/ngày. Lần chạy đầu fail ở Example 4 (giới hạn/phút), lần hai hết quota/ngày. Xử lý: thêm `await asyncio.sleep(65)` trước Example 4, và chạy với `GEMINI_MODEL=gemini-3.5-flash-lite` (quota riêng theo model) → chạy hết, in `Scored trace_id`. Các lần chạy lỗi trước để lại vài trace `adk-request` không có score trên Langfuse; trace hợp lệ là trace id ở mục 2.
- **Langfuse API v3 `GET /api/public/traces` trả 410** (Langfuse Cloud gỡ endpoint này từ 16/11/2026): để kiểm tra trace đã lên, em dùng `GET /api/public/v2/observations` và nhóm theo `traceId`.
- **GitHub Actions trên fork:** repo là fork nên workflow không chạy cho tới khi bật thủ công ở tab Actions.
- **Windows console cp1252** không in được tiếng Việt khi đọc report bằng Python: đặt `PYTHONIOENCODING=utf-8`.

## 9. Tự đánh giá

- Điểm tự chấm: C1 10, C2 15, C3 25, C4 20, C5 20, C6 10; bonus B1 5, B2 5 (phụ thuộc test ẩn và ảnh chụp).
- Điều học được nhiều nhất: release LLM phải coi *cả bundle* (model + params + prompt + tools) là một đơn vị bất biến có digest; gate phải trả lời "đủ bằng chứng chưa" (INCONCLUSIVE) và so tương đối với production; một tham số nhỏ như `max_tokens` có thể làm sập 100% output trong khi metric chi phí lại trông "tốt hơn".

## 10. Tài liệu tham khảo

- Tài liệu đã dùng: README/CHECKPOINTS/RUBRIC của lab; Langfuse Cookbook "Observability for Google ADK"; tài liệu Langfuse về `propagate_attributes`, `create_score`, migration API v2; mã nguồn `google.adk.workflow` (cú pháp `edges`).
- Công cụ AI đã dùng: Claude Code (Claude Opus) — hỗ trợ đọc đề, gợi ý cài đặt `compute_digest`/`decide`/`decide_and_record`/`canary`/`psi`, viết test canary, chạy lệnh CLI và soạn nháp báo cáo. Em đã kiểm tra lại các số liệu, trace id với report JSON và audit log của mình.
