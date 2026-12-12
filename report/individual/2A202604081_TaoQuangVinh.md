# Báo cáo cá nhân · Day26 Release gate — TaoQuangVinh-2A202604081

## 1. Thông tin

- Họ tên: Tào Quang Vinh
- MSSV (trùng `student.yaml`): 2A202604081
- Email: (tự điền)
- Link repository: https://github.com/qvinhh2312/K5-Track2-Day26-TaoQuangVinh-2A202604081-LLMOps-AgentOps-Release-Observability
- Dataset version (in ra khi chạy `eval`): `ds-d8c76b14b5`
- Hệ điều hành / Python: Windows 11 / Python 3.12.5 (CI dùng Python 3.11)

Bộ 20 ticket và lỗi ở CP5 được chọn theo MSSV nên mỗi người có số liệu riêng. Mock LLM là deterministic (seed theo ticket id), nên coach chạy lại cùng bundle và cùng MSSV sẽ ra đúng metric trong report, và khác biệt giữa hai bundle đến từ bundle chứ không từ may rủi.

## 2. CP1 — Trace agent ADK

Model dùng khi lấy trace: `gemini-3.5-flash-lite` (xem mục 8).

| Ví dụ | Trace id | Điều thấy được | Ảnh |
|---|---|---|---|
| 1 | `3797c7b2fda54c0a95376bf1478774fc` | span tool `say_hello`, 129 tokens | [ảnh](../../submission/evidence/cp1-trace-example1.png) |
| 2 | `14c5bfea182d83f4f24080d71a35c2ee` | tên `hello-agent-request`, tag `google-adk`, `cookbook`, metadata `example = named-trace` | [ảnh](../../submission/evidence/cp1-trace-named.png) |
| 3 | `2d154a73349aa6b1cf6321a08a4aac1d` | `researcher` và `writer` có span riêng, tổng 220 tokens | [ảnh](../../submission/evidence/cp1-trace-pipeline.png) |
| 4 | `36acc6abe188e12bdb9453b1bd898758` | trace `adk-request`, score `user-feedback` = 1.00 | [ảnh](../../submission/evidence/cp1-trace-score.png) |

**Vì sao Example 2 phải dùng `run_async()`:** `propagate_attributes` lưu tên, tag, metadata vào context của luồng đang chạy. `runner.run()` chạy agent trên một thread khác nên context không đi theo, còn `run_async()` chạy trong cùng luồng async nên các span nhận được thuộc tính. Trace Example 1 (`3797c7b2…`, gọi bằng `run()`) chỉ có tên mặc định `invocation [hello_app]`, còn trace Example 2 (`14c5bfea…`) có đủ tên, tag và metadata. Lưu ý: Example 1 không được bọc `propagate_attributes`, nên hai trace này minh họa kết quả chứ chưa phải thí nghiệm đối chứng giữa `run()` và `run_async()`.

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a`
- **Trong digest:** `model`, `params`, `prompt`, `tools`, vì chúng quyết định hành vi. **Ngoài digest:** `name`, `description`, `commit_message`, vì chỉ mô tả, sửa câu chữ không được tạo ra version mới. Dữ liệu được chuẩn hóa thành JSON sắp xếp key (kể cả key lồng) rồi băm SHA-256, nên thứ tự key trong YAML không đổi digest.
- **Metric baseline v1** ([report](../../submission/reports/eval-v1-417e8368.json)): score 71.7%, category 90%, priority 60%, escalate 65%, json_valid 95%, tool_error 0%, p95 1052 ms, cost $0.000064/ticket.
- **Field yếu nhất: `priority` (60%).**

| Trace id | Ticket | Sai ở đâu |
|---|---|---|
| `63b46aae7c1337080264ab84765a7925` | T003: trễ 5 ngày, khách VIP | trả `P3`, đúng là `P1` ([ảnh](../../submission/evidence/cp2-trace-v1-T003.png)) |
| `16ebf9d52ce358a49cf1987d8f7076b6` | T012: hỏng mạch, dọa báo chí | trả `P3` và `escalate=false`, đúng là `P1` và `true` |

Ảnh lọc trace theo version `v1-417e8368`: [ảnh](../../submission/evidence/cp2-langfuse-filter-v1.png).

- **Sửa `v1.yaml` sau khi đã đăng ký** (temperature 0.2 → 0.3): CLI từ chối chạy vì digest `sha256:f749318531a3be89` khác `sha256:417e8368e80dc27a` trong registry ([log](../../submission/evidence/cp2-tamper-v1.txt)). Như vậy là đúng: nếu version sửa được thì "rollback về v1" không còn bảo đảm khôi phục đúng thứ đã chạy, và các trace gắn version v1 không còn biết ứng với cấu hình nào. Version bất biến, chỉ nhãn `production` di động.

## 4. CP3 — Eval gate

**Lần INCONCLUSIVE** ([log](../../submission/evidence/cp3-gate-inconclusive.txt)):

```
python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10.json
→ INCONCLUSIVE (exit 2): candidate: n=10 < min_samples=15
```

**Lần thử với `scratch/v1-temp.yaml`** (temperature 0.7, [log](../../submission/evidence/cp3-gate-scratch.txt)):

```
python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp.json
→ FAIL (exit 1)
```

Chỉ `score_drop` hỏng (0.0333 > 0.02). `json_valid_rate` 0.95, `tool_error_rate` 0, `p95_latency_ratio` 1.0 và `cost_ratio` 1.0 đều đạt. Temperature cao làm priority giảm 60% → 55% và escalate 65% → 60%.

- **INCONCLUSIVE khác FAIL:** FAIL là đủ bằng chứng và kết quả không đạt. INCONCLUSIVE là chưa đủ bằng chứng để nói đạt hay không. Ở lần trên, 10 ticket thì mỗi ticket đã chiếm 10 điểm phần trăm của một field, lớn hơn nhiều so với ngưỡng tụt 2 điểm. Coi nó là PASS tức là phát hành khi chưa kiểm tra.
- **Vì sao `score_drop` so với baseline:** để bắt trường hợp tụt chất lượng nhưng vẫn trên mọi ngưỡng tuyệt đối. Bản temperature 0.7 đạt cả `json_valid_rate` lẫn `tool_error_rate`, chỉ phép so với v1 mới chặn được.

## 5. CP4 — Candidate và phát hành

**Sửa trong [v2.yaml](../../release/bundles/v2.yaml):** thêm định nghĩa 5 category, luật P1/P2/P3, luật `escalate` (true khi P1) và 2 ví dụ, nhắm vào `priority` (60%) và `escalate` (65%). Model, params và tools giữ nguyên.

| Metric | v1 | v2 |
|---|---|---|
| score | 71.7% | 88.3% |
| category / priority / escalate | 90% / 60% / 65% | 90% / 90% / 85% |
| json_valid | 95% | 95% |
| p95 latency | 1052 ms | 1148 ms |
| cost / item | $0.000064 | $0.000100 |

- **Đánh đổi:** prompt dài hơn nên p95 tăng ×1.09 (giới hạn 1.3) và cost tăng ×1.56 (giới hạn 2.0).
- **Hạn chế:** luật priority được suy ra từ nhãn đúng trong `data/tickets.jsonl`, gồm cả các ticket dùng để chấm, nên 88.3% có thể lạc quan hơn kết quả trên ticket hoàn toàn mới. Lẽ ra cần tách một tập riêng không dùng khi viết prompt.
- **`paused`:** `rel-1430f06b0e`, `--judge-timeout 0.3`, judge_coverage 0.65 < 0.9 ([log](../../submission/evidence/cp4-release-paused.txt), [gate report](../../submission/reports/rel-1430f06b0e-gate.json)).
- **`promoted`:** `rel-b2791c1ead` ([log](../../submission/evidence/cp4-release-promoted.txt), [gate report](../../submission/reports/rel-b2791c1ead-gate.json)).
- **PR check xanh:** https://github.com/qvinhh2312/K5-Track2-Day26-TaoQuangVinh-2A202604081-LLMOps-AgentOps-Release-Observability/pull/1 ([ảnh](../../submission/evidence/cp4-pr-green.png)).
- **So trace trên ticket T003:** v1 `63b46aae7c1337080264ab84765a7925` trả `P3` ([ảnh](../../submission/evidence/cp2-trace-v1-T003.png)); v2 `ff11f5d7bbd34a3146c752cad461a697` trả `P1`, `field_accuracy` 1.00 ([ảnh](../../submission/evidence/cp4-trace-v1-vs-v2.png)).

## 6. CP5 — Báo cáo sự cố hotfix

**Timeline** (ngày 12/12/2026, giờ GMT+7):

| Giờ | Sự kiện | Release id |
|---|---|---|
| 22:08 | PR thêm `v3-hotfix.yaml`, check `eval-gate` đỏ | |
| 22:10:06 | `release` → BLOCKED, production vẫn v2 | `rel-80569ef5a1` |
| 22:10:13 | Override khẩn cấp → production là v3 | `rel-7adef1cf61` |
| 22:10:15 | `eval --label production` phát hiện regression (score 0%) | |
| 22:10:19 | Rollback → production v2 | `rel-d2add3208e` |

**Thay đổi trong hotfix** (`diff` với v2, [log](../../submission/evidence/cp5-diff.txt)): chỉ một trường, `params.max_tokens` 256 → 40 (temperature giữ 0.2). Commit message của đồng nghiệp: "Giảm chi phí output token theo yêu cầu tài chính". Digest `sha256:1bf91074182618ed`.

**Nguyên nhân gốc:** câu trả lời JSON dài hơn 40 token nên bị cắt giữa chừng (20/20 ticket), không parse được.

- Trace `5427e2a23e492d27a4e4c710ccd8c376` (T003): `finish_reason=length`, output đứt ở "…đặt giao tới", `json_valid` 0.00 ([ảnh](../../submission/evidence/cp5-trace-hotfix-1.png)).
- Trace `17843d6ca2315e68a3a4230938809f27` (T012): `finish_reason=length`, output đứt ở "…trong đơn LX2" ([ảnh](../../submission/evidence/cp5-trace-hotfix-2.png)).
- Check hỏng ([log](../../submission/evidence/cp5-release-blocked.txt)): `json_valid_rate` 0.0000 < 0.95 và `score_drop` 0.8833 > 0.02.

**Tác động:** nếu chạy thật, mọi ticket trong thời gian v3 giữ nhãn production không phân loại được. Đổi lại cost chỉ giảm từ $0.000100 xuống $0.000087 (13%).

**Nếu policy chỉ có ngưỡng tuyệt đối:** lỗi này **vẫn bị bắt**, vì `json_valid_rate` 0% thấp hơn ngưỡng 95%. Các check còn lại đều đạt (`tool_error_rate` 0, p95 ×0.89, cost ×0.87), nên chỉ nhìn latency và cost thì v3 trông còn tốt hơn v2. So với baseline cần cho lỗi nhẹ hơn, như bản temperature 0.7 ở CP3.

**Override:** tên `emergency-promotion-v1`, ticket `INC-2601`, reason: "Sales yeu cau phat hanh ngay trong toi; chap nhan rui ro du gate FAIL, se theo doi va rollback ve v2 neu co regression". Đây là thao tác bắt buộc của bài lab; ngoài đời tôi sẽ từ chối override khi `json_valid_rate` bằng 0. Kiểm soát nên có: người thứ hai duyệt, thời hạn tự hết hiệu lực, và không cho override khi hỏng check tuyệt đối.

**Rollback:** `python src/run.py rollback --to-version 2 --reason "..." --ticket INC-2601` ([log](../../submission/evidence/cp5-rollback.txt)). Lệnh chạy khoảng 2 giây, từ override đến rollback là 6 giây (môi trường lab, các lệnh chạy liền nhau; ngoài đời còn thời gian phát hiện). Cần số version đích, lý do, ticket và version cũ còn trong registry. Nhanh hơn rollback code vì chỉ dời nhãn, không revert commit, build hay deploy.

**Phòng ngừa:**
1. Thêm check `finish_reason=length` (tỉ lệ cắt cụt) vào gate.
2. Cấm override khi `json_valid_rate` hoặc `tool_error_rate` không đạt.
3. Đặt `eval-gate` làm required status check để GitHub không cho merge khi đỏ. Hiện nút Merge vẫn bấm được.
4. Sửa workflow: khi PR thêm bundle đã có trên `main`, gate bị bỏ qua và báo xanh (xem mục 8).

**PR check đỏ:** https://github.com/qvinhh2312/K5-Track2-Day26-TaoQuangVinh-2A202604081-LLMOps-AgentOps-Release-Observability/pull/3 (không merge; [log CI](https://github.com/qvinhh2312/K5-Track2-Day26-TaoQuangVinh-2A202604081-LLMOps-AgentOps-Release-Observability/actions/runs/48990838312), [ảnh](../../submission/evidence/cp5-pr-red.png)). PR #2 là lần mở đầu tiên của cùng nhánh, cũng đỏ.

## 7. Bonus

### B1 — Canary

[canary.py](../../src/lab/canary.py): session chưa được gán thì tính cohort một lần và lưu lại. `abort` đưa tỉ lệ về 0 và trả danh sách session canary để drain.

[test_my_canary.py](../../tests/test_my_canary.py) có 3 test:
- cohort không đổi khi tăng 5% → 25% → 50%;
- abort trả đúng danh sách canary, session mới đi stable, session đang mở giữ cohort;
- đóng ticket thì assignment được giải phóng.

Khi thay `assign` bằng bản tính lại ở mỗi lượt, 2 trong 3 test fail.

**Vì sao hash ổn định theo session_id vẫn chưa đủ:** hash chỉ cố định bucket (0–99), còn cohort là `bucket < canary_percent`. Session có bucket 20 là stable ở 5% nhưng thành canary ở 25% nếu tính lại, nên ticket đổi bundle giữa hội thoại. Phải lưu quyết định đã gán.

### B2 — Drift

`python src/run.py drift` ([log](../../submission/evidence/b2-drift.txt)): **PSI = 0.2942 → `drift`** (> 0.2).

| Category | Bộ của tôi | Cao điểm |
|---|---|---|
| giao_tre | 35% | 57.5% |
| hang_hong | 15% | 5% |
| sai_dia_chi | 20% | 17.5% |
| hoan_tien | 10% | 10% |
| khac | 20% | 10% |

Metric production v2 trên dữ liệu cao điểm ([log](../../submission/evidence/b2-eval-peak.txt), [report](../../submission/reports/eval-v2-d1113529.json), dataset `ds-aaecaec967`):

| Metric | Dữ liệu thường | Cao điểm |
|---|---|---|
| score | 88.3% | 88.3% |
| category | 90% | 80% |
| priority | 90% | 90% |
| escalate | 85% | 95% |
| p95 | 1148 ms | 1166 ms |

Bundle không đổi nhưng `category` giảm 10 điểm, trong khi score tổng giữ nguyên vì `escalate` tăng bù. Chỉ theo dõi score tổng sẽ không thấy. Số ticket thường lấy từ report candidate của `rel-b2791c1ead`. Mỗi bộ chỉ 20 ticket (1 ticket = 5 điểm) nên chênh lệch này chưa đủ kết luận chắc.

**Ngưỡng cảnh báo đề xuất:** tính PSI trên cửa sổ trượt ít nhất 200 ticket; 0.1–0.2 ghi nhận để theo dõi; chỉ cảnh báo khi > 0.2 trong 3 cửa sổ liên tiếp. Khi cảnh báo thì gán nhãn mẫu và chạy lại eval theo từng field. Lịch cao điểm biết trước nên dùng baseline riêng cho mùa đó để tránh báo động giả.

## 8. Khó khăn và cách xử lý

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| CP1: `503 UNAVAILABLE ... This model is currently experiencing high demand` với `gemini-3.5-flash` | Model quá tải phía Google | Chạy lại với `GEMINI_MODEL=gemini-3.5-flash-lite` |
| PR #1 không tự chạy CI lúc đầu | Repo là fork; chưa xác định chắc nguyên nhân (có thể do Actions chưa được bật trên web) | Kiểm tra tab Actions, chạy thử `workflow_dispatch`, rồi close/reopen PR |
| `release` v3 báo `No such file or directory` | File hotfix chỉ có trên nhánh PR, chưa có trên `main` | Lấy file sang `main` bằng `git checkout hotfix-v3 -- <file>` |
| PR #3 báo **xanh** cho bản hotfix | `main` đã có sẵn `v3-hotfix.yaml` nên diff của PR rỗng, workflow in "PR không thêm/sửa bundle nào -> bỏ qua gate" | Tạm gỡ file khỏi `main`, close/reopen để CI chấm thật (đỏ), rồi khôi phục |

Vì dòng cuối, tab Checks của PR #3 có hai lần xanh (gate bị bỏ qua) bên cạnh hai lần đỏ (gate chấm thật) trên cùng commit.

## 9. Tự đánh giá

- Điểm tự chấm: C1 10/10 · C2 15/15 · C3 25/25 · C4 20/20 · C5 20/20 · C6 8/10 · bonus 10/10. Đây là dự kiến; test ẩn của coach chưa chạy.
- Điều bạn học được nhiều nhất: (tự viết)

## 10. Tài liệu tham khảo

- Tài liệu đã dùng: README, CHECKPOINTS, RUBRIC, RULES của repo đề; [Langfuse Cookbook cho Google ADK](https://colab.research.google.com/github/langfuse/langfuse-docs/blob/main/cookbook/integration_google_adk.ipynb).
- Công cụ AI đã dùng: **Claude Code (Claude Sonnet 5.5)**, dùng để viết code CP1–CP5 và bonus, thiết kế `v2.yaml`, viết test canary, chạy lệnh CLI và thao tác Git/PR, soạn nháp báo cáo này. Tôi tự tạo key, bật Actions, chụp ảnh Langfuse và GitHub, và tạo PR #3.
