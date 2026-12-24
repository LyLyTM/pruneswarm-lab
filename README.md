# pruneswarm-lab

Phòng thí nghiệm mô hình nhỏ, chính xác (exact) về **điều khiển bầy agent
AI bằng kiểm tra không hoàn hảo + sao chép + loại bỏ** (auditor không giao
tiếp được với agent, không đổi được hành vi của chúng) — ý tưởng từ bài
*Pruning Control for AI Swarms* (Bogdan I. Gavrea, Spring Berman, Joel
Nishimura; arXiv:2612.38314, nộp 23/12/2026,
https://arxiv.org/abs/2612.38314). Tác giả khẳng định sơ đồ điều khiển đơn
giản như vậy vừa tăng khả năng hoàn thành nhiệm vụ vừa giảm vi phạm an
toàn, và điều khiển hiệu quả biến giao tiếp trong bầy từ rủi ro thành lợi
thế.

Lab này **chỉ đọc abstract**, không tái lập mô hình hay số liệu của tác
giả. Mô hình dưới đây do lab tự định nghĩa tường minh để kiểm chứng cơ chế
bằng số hữu tỉ exact (`Fraction`, thư viện chuẩn thuần).

## Mô hình

- Bầy là đa tập agent; mỗi agent có tiến độ `p ∈ 0..D` (`D=3` là tới đích)
  và mức an toàn `s ∈ 0..S-1` (`0` = an toàn). Bầy nền: 4 agent `(0,0)`,
  chân trời 6 tick.
- Mỗi tick: (1) auditor hành động theo chính sách, rồi (2) động lực học:
  agent gây vi phạm (breach) với xác suất `breach[s]` (nền `(0, 1/5)`), tiến
  `p→p+1` với xác suất `advance[p]` (nền `(1/2, 1/3, 1/4)` — địa hình khó
  dần), an toàn trôi `s→s+1` với xác suất `drift=1/10`.
- Giao tiếp (bật/tắt): agent dưới tiến độ tối đa của bầy được `+beta=1/4`
  xác suất tiến (chia sẻ đường đi); agent được `+gamma=1/4` xác suất trôi
  xấu khi có agent khác kém an toàn hơn (lây lan). Giao tiếp vừa giúp hoàn
  thành vừa hại an toàn khi không điều khiển.
- Audit không hoàn hảo: agent mức `s` bị gắn cờ và loại bỏ với xác suất
  `flag[s]` (nền `(1/10, 3/4)`; `flag[0]` là dương tính giả). Sao chép nhân
  bản nguyên trạng một agent có sẵn (cả `p` lẫn `s`); auditor không sửa
  được bản sao. Tiến độ coi như quan sát được, an toàn thì không (trừ biến
  thể oracle ghi rõ).
- Chính sách: `none`, `prune` (chỉ loại bỏ), `copy` (thay agent kém tiến
  độ nhất bằng bản sao agent tiến xa nhất), `prune_copy` (audit loại bỏ rồi
  bù đủ quân số bằng sao chép), `oracle_prune_copy`, `random_prune_copy`
  (loại bỏ mù cùng kỳ vọng số lượng), `audit_one_copy` (mỗi tick chỉ audit
  agent tiến xa nhất). Phân phối bầy lan truyền exact trên trạng thái
  (đa tập, đã hoàn thành, đã vi phạm).

## Phát hiện chính (số exact từ benchmark)

1. **Cắt vi phạm ~5 lần là chắc chắn; tăng hoàn thành thì có điều kiện.**
   Giao tiếp bật: `prune_copy` đưa P(vi phạm) 0,686 → 0,143 nhưng
   P(hoàn thành) 0,882 → 0,866. Giao tiếp tắt thì thắng cả hai
   (0,805 → 0,835 và 0,589 → 0,122). Khẳng định "vừa tăng hoàn thành vừa
   giảm vi phạm" trong mô hình này đúng khi: giao tiếp tắt, chân trời ngắn
   (≤4 tick: 0,484/0,082 so 0,460/0,399), bầy lớn (N=6: 0,969/0,212 so
   0,966/0,848), hoặc audit yếu mà ít dương tính giả (mục 4). Census toàn
   bộ 56 thành phần khởi tạo N=3 (chân trời 5): vi phạm giảm 56/56,
   hoàn thành tăng 0/56.
2. **Sao chép là thứ cứu hoàn thành, vì bản sao mang theo tiến độ.**
   Chỉ prune: vi phạm 0,077 nhưng hoàn thành sụp 0,494, quân số còn 1,23.
   Prune rồi bù bằng agent mới tinh: 0,655/0,124. Prune rồi sao chép agent
   tiến xa nhất còn sống: 0,866/0,143. Nguồn sao chép ngẫu nhiên
   0,825/0,157; nguồn "an toàn nhất" (oracle) 0,782/0,132; nguồn oracle
   an-toàn-rồi-tiến-xa chỉ hơn nguồn tiến-xa 0,132 so 0,143 vi phạm —
   biết an toàn thật để chọn nguồn đáng giá ít hơn nhiều so với sao chép
   đúng tiến độ.
3. **Chỉ sao chép thì hoàn thành cao nhất nhưng sao chép cả rủi ro.**
   `copy`: 0,957/0,370 — tiến xa nhất thường cũng là agent đã trôi xấu.
   Biên Pareto của mô hình: none (0,882/0,686), copy (0,957/0,370),
   prune_copy (0,866/0,143), prune (0,494/0,077), oracle (0,885/0 đúng 0).
4. **Chất lượng audit tác động không đơn điệu lên hoàn thành.** Lưới
   detection × dương-tính-giả: d=1/4, f=0 cho hoàn thành 0,884 (thắng cả
   hai mặt, vi phạm 0,522); d=3/4, f=1/10 cho 0,866/0,143; d=1, f=0 cho
   0,885/0. Âm tính giả giữ lại agent tiến xa nhưng kém an toàn nên giúp
   hoàn thành: audit không hoàn hảo còn hoàn thành cao hơn oracle khi
   giao tiếp tắt (0,835 so 0,833). Dương tính giả mới là thứ đắt:
   f=1/2 kéo hoàn thành xuống 0,658 ở mọi d.
5. **Điều khiển làm giao tiếp bớt hại — và bớt lợi.** Bật giao tiếp:
   none +0,077 hoàn thành / +0,097 vi phạm; prune_copy chỉ +0,031/+0,021
   (delta vi phạm bị cắt ~5 lần); copy +0,002/+0,054 — sao chép thay thế
   lợi ích giao tiếp nhưng không thay thế rủi ro. Giao tiếp cực mạnh
   (beta=gamma=1) thì prune_copy hoàn thành quay âm (−0,004) trong khi vi
   phạm +0,103: lây lan vượt khả năng audit.
6. **Bầy nhỏ và audit thưa là hai điểm gãy.** N=1: prune_copy hoàn thành
   0,197 so none 0,335 (prune chính agent duy nhất rồi bù agent mới);
   điểm giao nhau ở N=6. Audit mỗi 2 tick: vi phạm 0,384; mỗi 3 tick:
   0,516; mỗi tick: 0,143 — tần suất audit quan trọng hơn nhiều so với
   lượng loại bỏ: prune mù cùng kỳ vọng số lượng (thậm chí loại nhiều hơn,
   6,12 so 4,35) vẫn vi phạm 0,474, và audit một agent tiến xa nhất mỗi
   tick vi phạm 0,459. Giá trị nằm ở nhắm đúng agent, không nằm ở loại bỏ
   nhiều.
7. **Ngưỡng prune theo mức an toàn và hình địa hình.** Ba mức an toàn:
   chỉ prune mức cao nhất (flag=(0,0,1)) giữ hoàn thành 0,884, vi phạm
   0,475, chỉ loại 0,49 agent; prune gắt cả mức giữa đưa vi phạm xuống
   0,220 với hoàn thành 0,870. Địa hình thắt cổ chai ở giữa
   (advance=(3/4,1/8,3/4)): prune_copy hoàn thành tụt 0,840 → 0,769 vì
   loại bỏ xoá mất agent đã qua cổ chai; thắt ở cuối (3/4,3/4,1/8) chỉ
   tụt 0,848 → 0,845.
8. **Chuyển chính sách thích ứng đáng giá lớn (cận trên oracle-state).**
   DP tối ưu chân trời hữu hạn (N=3, 5 tick, thưởng hoàn thành − λ·vi
   phạm; trạng thái DP thấy an toàn thật nên là cận trên, auditor thật
   không thấy): λ=1 tối ưu 0,704 so chính sách cố định tốt nhất 0,593;
   λ=4: 0,599 so 0,231; λ=0 tối ưu ≈ copy thuần (0,787). Khoảng cách chủ
   yếu là giá trị của việc đổi chế độ theo trạng thái bầy, không phải một
   chính sách cố định khéo hơn.

## Chạy

```bash
python3 -m unittest discover -s tests   # 21 test
python3 -m benchmarks.bench             # 9 bảng, khoảng 3-4 phút
```

## Giới hạn

Mô hình tự định nghĩa, tham số chọn tay; agent đồng nhất ngoài `(p, s)`,
giao tiếp chỉ qua hai hiệu ứng toàn cục (tiến độ tối đa, agent kém an toàn
hơn), audit độc lập từng agent, sao chép nguyên trạng không đột biến, vi
phạm không làm dừng nhiệm vụ. DP tối ưu thấy trạng thái thật (cận trên).
Chưa đọc toàn văn bài gốc nên không đối chiếu được mô hình/số liệu của tác
giả. Hướng v0.2: đọc toàn văn đối chiếu, auditor chỉ thấy kết quả audit
(POMDP niềm tin exact trên bầy nhỏ), sao chép có đột biến/di truyền an
toàn, ngân sách audit theo chi phí, agent dị biệt kỹ năng, vi phạm có hậu
quả dừng/leo thang, giao tiếp theo đồ thị thay vì toàn cục.

## English summary

Exact rational lab on pruning control of AI swarms (inspired by
arXiv:2612.38314, abstract only; model defined here). An auditor that can
only imperfectly audit, copy an existing agent, or remove an agent —
never communicate or change behaviour — cuts breach probability about
fivefold (0.686 → 0.143 with communication on) by prune-and-copy, but the
completion gain is conditional: it holds with communication off
(0.805 → 0.835), short horizons, large swarms (N=6), or weak-but-clean
audits, while a census of all 56 initial compositions at N=3 shows breach
down 56/56 and completion up 0/56. Copying is what rescues completion
because copies carry progress (fresh refill 0.655 vs copy-most-progressed
0.866); copy-only completes most (0.957) but copies the risk too (breach
0.370). Completion is non-monotone in detection — false negatives keep
progressed unsafe agents — while false positives are the expensive error.
Control dampens communication's harm about fivefold and its benefit too;
copying substitutes for communication's benefit but not its risk. Audit
frequency and targeting matter far more than removal volume (blind
pruning at matched volume: breach 0.474 vs 0.143). Adaptive switching
between policies is worth a large gap over any fixed policy in an
oracle-state DP upper bound (λ=1: 0.704 vs 0.593).

## Giấy phép

MIT.
