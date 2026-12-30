# Brief phân tích VCB — tổng hợp 37 báo cáo trong 1 năm, trích xuất dữ liệu và hồ sơ giọng văn

- Mã: VCB (Ngân hàng TMCP Ngoại thương Việt Nam, Vietcombank)
- Phạm vi mẫu: 37 báo cáo phân tích công khai công bố 30/12/2025–17/12/2026, rải theo quý: cuối 12/2025 + Q1/2026 có 9, Q2 có 9, Q3 có 11, Q4 có 8; không tháng nào trống, tháng mỏng nhất là 01, 07, 10/2026 (mỗi tháng 1 bản, là khoảng chờ báo cáo tài chính quý).
- Cách làm: crawl PDF gốc công khai theo danh sách nguồn của repo này (CafeF, Vietstock và các công ty chứng khoán trong registry), khử trùng SHA-256, trích xuất text và đối chiếu bảng số theo từng quý. File này là bản tổng hợp duy nhất gồm brief dữ liệu đối soát, hồ sơ giọng văn và chỉ dẫn viết báo cáo nhà; không kèm PDF hay text toàn văn của bên thứ ba.
- Quy ước: tên nguồn ở cột `source_internal` chỉ để truy vết nội bộ, không đưa lên báo cáo xuất bản. Khuyến nghị, giá mục tiêu và dự phóng của nguồn là tham chiếu đối soát, không phải quan điểm nhà. Trường không đọc được ghi KHÔNG CÓ, không tự điền.

## Câu hỏi đầu tư

VCB đang ở giai đoạn nào của chu kỳ lợi nhuận sau năm 2026 tăng tốc nhờ thu nhập bất thường và trích lập trái phiếu: lợi nhuận 2027 tăng chậm lại là nhịp nghỉ của một ngân hàng chất lượng cao đang bị định giá thấp hơn lịch sử, hay là dấu hiệu ROE cấu trúc đã hạ xuống mức không còn xứng với bội số premium?

- Biến số quyết định: NIM sau đỉnh Q4/2026 (giữ được trên 3,0% hay thủng), chi phí tín dụng 2027 (về quanh 0,2–0,3% hay giữ 0,43–0,45%), giá và tiến độ phát hành riêng lẻ tối đa 6,5% vốn, tăng trưởng tín dụng hạ tầng 13–15% có đi cùng chất lượng tài sản hay không.
- Ngưỡng làm luận điểm đổi chiều: NPL vượt 0,85% hoặc nợ nhóm 2 tiếp tục tăng nhanh chuyển nhóm; NIM thủng 3,0% vì chi phí huy động; dự phòng 2027 phải giữ trên 9.000 tỷ đồng; phát hành riêng lẻ trì hoãn hoặc giá thấp hơn hẳn vùng tham chiếu 63.000 đồng/cp; ROE 2027 rơi dưới 14% trong khi P/B không còn chiết khấu so với lịch sử.

## 1. Dữ liệu trích xuất: diễn biến đồng thuận theo giai đoạn

### 1.1. Giá mục tiêu và dự phóng trung vị theo quý

| Giai đoạn | Số báo cáo | Giá mục tiêu khoảng / trung vị (đồng/cp) | LNTT 2026F trung vị (tỷ đồng) | LNTT 2027F trung vị (tỷ đồng) | NIM 2026F trung vị | Tín dụng 2026F trung vị |
|---|---:|---|---:|---:|---:|---:|
| Cuối 12/2025 + Q1/2026 | 9 | 64.044–84.900 / 74.100 (7 báo cáo doanh nghiệp có khuyến nghị) | ~51.091 (48.360–52.759) | 57.664 (mẫu mỏng, 3 nhà) | 2,68% | 16,0% |
| Q2/2026 | 9 | 68.500–82.300 / 75.030 | ~52.360 (50.386–~54.100) | 61.582 (3 nhà) | 2,75% | ~14,5% |
| Q3/2026 | 11 | 68.200–80.700 / 75.750; loại bản tháng 07 trước KQKD Q2 là 76.500 | 54.367; loại bản tháng 07 là 55.604 | 62.424 | 2,83% | ~13,8% |
| Q4/2026 | 8 | 62.800–75.700 / 71.158 | 53.721 (các nguồn có số) | 60.212 (58.504–61.887, 4 nhà sau Q3) | NIM thực tế Q3 3,05–3,09%; dự phóng 2027F 2,96–3,10% | 2027F +12,7–14,9% |

Đọc bảng này theo chiều dọc cho thấy một chu kỳ kỳ vọng trọn vẹn trong một năm. Đầu năm, sau kết quả 2025, các nhà nâng mặt bằng giá mục tiêu từ vùng 64.000–67.100 cuối 12/2025 lên 73.500–75.500 trong tháng 2–3/2026, với một nhà ở 84.900 nhờ dùng thuần P/B mục tiêu. Quý II, sau kết quả Q1 và đại hội cổ đông, dự phóng lợi nhuận được nâng nhẹ nhưng giả định tín dụng bị hạ từ trung vị 16,0% xuống khoảng 14,5% vì kế hoạch ngân hàng chỉ đặt tín dụng +10% và lợi nhuận trước thuế +5%. Quý III, sau quý II kỷ lục, dự phóng LNTT 2026 được nâng mạnh nhất trong năm, trung vị lên 55.604 tỷ đồng khi loại bản tháng 07, nhưng giá mục tiêu trung vị chỉ nhích lên 76.500 vì chi phí vốn chủ trong mô hình thu nhập thặng dư tăng. Quý IV, sau trích lập trái phiếu lớn ở Q3, cả dự phóng lẫn bội số mục tiêu đều bị hạ, trung vị giá mục tiêu về 71.158 đồng/cp, trong khi thị giá rơi từ 58.000 cuối tháng 09 xuống 47.250 giữa tháng 12 nên upside ghi trên bìa lại nới rộng từ +19% lên +53%. Upside cuối năm chủ yếu do giá rơi, không do nâng định giá; báo cáo nhà phải nói rõ điều này thay vì chép lại con số upside.

### 1.2. Ba sự kiện làm đồng thuận dịch chuyển

**Kết quả Q2/2026 và khoản thu nhập bất thường.** LNTT Q2 đạt 17.420 tỷ đồng, tăng 57,9% so với cùng kỳ, lũy kế 6 tháng 29.222 tỷ, tăng 33,5%, hoàn thành khoảng 63% kế hoạch năm. Các nhà tách khoản bất thường không thống nhất: khoảng 2.000 tỷ theo một nhà, hơn 3.000 tỷ theo phần lớn nhà còn lại, trong khi thu nhập khác Q2 là khoảng 4.060–4.120 tỷ. Khoản chính là đánh giá lại tài sản khi hợp nhất công ty con sở hữu tòa nhà Vietcombank Bến Thành, cộng hoàn nhập dự phòng trái phiếu doanh nghiệp gần 2.000 tỷ theo cách tách của một nhà. Chi phí dự phòng Q2 chỉ khoảng 503 tỷ sau khi trích mạnh ở Q1. Bài học trích xuất: lợi nhuận cốt lõi Q2 phải tính bằng cách loại trừ cả thu nhập một lần lẫn mức dự phòng thấp bất thường, và ghi rõ định nghĩa khoản bất thường đang dùng, vì chênh lệch định nghĩa làm LNTT cốt lõi lệch nhau hàng nghìn tỷ.

**Trích lập trái phiếu ở Q3/2026.** Chi phí dự phòng Q3 là 6.184 tỷ đồng, tăng 697% so với cùng kỳ, trong đó khoảng 5.000 tỷ cho trái phiếu doanh nghiệp chưa niêm yết, làm LNTT Q3 đi ngang giảm 0,2% dù thu nhập hoạt động tăng 40,9% và lợi nhuận trước dự phòng tăng 44,8%. Sau quý này, các nhà cho rằng khoảng 97–98% trái phiếu đã được trích lập, nên dự phòng quý IV khó đột biến lại, nhưng chi phí tín dụng 2027 vẫn được giữ ở 0,43–0,45% với dự phòng khoảng 9.100 tỷ, gấp khoảng ba lần mức 2025. Đây là điểm tách dự phóng 2027 rõ nhất: nhà nào tin hoàn nhập khoảng 5.000 tỷ sẽ quay lại thì lợi nhuận và định giá cao hơn hẳn.

**Phát hành riêng lẻ tối đa 6,5% vốn.** Suốt năm, đây là sự kiện xúc tác được nhắc nhiều nhất nhưng cách xử lý trong mô hình không thống nhất: một số nhà đã gồm vào dự phóng với giá giả định 55.000 đồng/cp, làm BVPS tăng 4,6% nhưng EPS 2027 pha loãng khoảng 5%; một số nhà chưa tính vào kịch bản cơ sở và coi giá phát hành 76.000–82.000 đồng/cp, tương ứng 2,8–3,0 lần BVPS 2025, là tham chiếu tích cực, vùng thận trọng khoảng 63.000 đồng/cp. Báo cáo nhà không được mặc định đưa thương vụ vào EPS/BVPS; phải trình bày hai trạng thái có và không có phát hành, kèm giá hòa vốn làm thay đổi kết luận.

### 1.3. Định giá: bội số là biến quyết định, không phải dự phóng

Phương pháp đồng thuận là trộn thu nhập thặng dư và P/B mục tiêu, thường trọng số 50/50, một số nhà dùng P/E mục tiêu 11,7–16,0 lần hoặc P/B thuần. Điểm chung quan trọng nhất: cấu phần thu nhập thặng dư luôn cho giá trị thấp hơn cấu phần P/B, khoảng 56.000–77.000 so với 76.000–93.000 đồng/cp tùy quý và nhà. Vì vậy giá mục tiêu cuối cùng nhạy với ba lựa chọn mô hình hơn là với dự phóng lợi nhuận: P/B mục tiêu (2,3–2,7 lần đầu năm, bị cắt xuống 1,8–2,5 lần cuối năm), chi phí vốn chủ (9,5–14,3% giữa các nhà, chênh lệch lớn nhất đến từ lãi suất phi rủi ro 3,0–7,0%), và trọng số hai phương pháp. Ví dụ điển hình ở Q3: nhà dự phóng LNTT cao nhất lại giảm giá mục tiêu 2,5% vì nâng chi phí vốn chủ từ 13,1% lên 14,3%; nhà nâng giá mục tiêu 16,5% thì dùng P/E mục tiêu 16 lần. Ở Q4, một nhà hạ giá mục tiêu 21% chủ yếu do giảm P/E mục tiêu xuống 11,7 lần, thấp hơn một độ lệch chuẩn so với trung vị lịch sử.

Hệ quả cho báo cáo nhà: định giá phải trình bày công thức nhìn thấy được, tách giá trị theo từng phương pháp trước khi trộn, và có bảng độ nhạy theo P/B mục tiêu và chi phí vốn chủ. Không trình bày một giá trị hợp lý duy nhất mà không cho người đọc thấy nó đứng ở đâu trong khoảng 56.000–93.000 mà hai phương pháp tạo ra. P/B thị giá cuối năm khoảng 1,66–1,8 lần, quanh âm hai độ lệch chuẩn so với lịch sử theo một nhà, trong khi trung bình 5 năm được các nhà trích khác nhau từ 2,44 đến 3,1 lần; phải ghi rõ cửa sổ lịch sử và mẫu số BVPS khi dùng lập luận chiết khấu so với lịch sử.

### 1.4. Giả định vận hành và điểm lệch cần chuẩn hóa

- **NIM:** đồng thuận đi lên trong năm, trung vị dự phóng 2026 từ 2,68% ở Q1 lên 2,83% ở Q3, thực tế Q3 đạt 3,05–3,09%. Cơ chế lặp lại là tỷ trọng cho vay trung dài hạn tăng từ 36% lên 44% dư nợ, lợi suất cho vay tăng nhanh hơn chi phí vốn, CASA quanh 32–34% giữ chi phí vốn thấp nhất ngành. Lệch nhau ở 2027: một nhà dự phóng NIM tiếp tục lên 3,10%, các nhà khác cho đỉnh quanh Q4/2026 rồi đi ngang hoặc giảm về 2,96–3,05% khi lãi suất cho vay bị ép giảm và giấy tờ có giá phát hành 2026 bắt đầu trả lãi.
- **Tín dụng:** giả định bị hạ dần trong năm, trung vị 2026 từ 16,0% xuống khoảng 13,8%, vì tăng trưởng thực tế 6 tháng chỉ 5,0–5,1% và 9 tháng 8,4–8,5%, chậm hơn hệ thống, doanh nghiệp và FDI dẫn dắt trong khi bán lẻ, mua nhà yếu. Kế hoạch ngân hàng là mốc đối chiếu bắt buộc: tín dụng +10%, LNTT +5%, NPL dưới 1,5% tại đại hội; mọi dự phóng của các nhà đều cao hơn kế hoạch, và độ vượt kế hoạch là thước đo độ lạc quan cần nêu.
- **Chất lượng tài sản:** NPL cho vay khách hàng 0,58–0,62% đầu năm, 0,61% cuối Q2, 0,71% cuối Q3; LLR tương ứng 259%, 279%, 243%. Nhưng một số nhà tính trên tổng tín dụng gồm trái phiếu doanh nghiệp, cho NPL khoảng 0,97–0,98% và LLR khoảng 174–182%. Hai định nghĩa chênh nhau gần gấp đôi, trộn lẫn sẽ kết luận sai về xu hướng. Mọi bảng chất lượng tài sản trong báo cáo nhà phải ghi mẫu số ngay tại tiêu đề cột.
- **Hiệu quả:** CIR dự phóng 31,4–35,2%, ROE 2026 khoảng 15,6–18,7% tùy quý và nhà, ROE 2027 giảm về 14,3–15,3% ở mọi nguồn Q4 có số. ROE giảm là lý do cốt lõi khiến bội số premium bị chất vấn; luận điểm tái định giá phải trả lời được vì sao ROE 14–15% vẫn xứng P/B trên 2 lần, hoặc thừa nhận bội số cân bằng đã hạ.
- **Thu nhập ngoài lãi:** 2027 được dự phóng giảm 8–13% ở một số nhà do nền cao và khoản một lần Q2/2026 không lặp lại; ngoại hối là mảng dẫn dắt bền nhất, phí dịch vụ và bancassurance chịu nền so sánh cao. Đây là cầu nối lợi nhuận dễ bị bỏ qua nếu chỉ nhìn NIM và tín dụng.

### 1.5. Động lực và rủi ro theo chủ đề

| Chủ đề | Cơ chế tác động | Số liệu neo từ mẫu báo cáo | Ngưỡng theo dõi |
|---|---|---|---|
| NIM và cơ cấu kỳ hạn cho vay | Cho vay trung dài hạn tăng tỷ trọng làm lợi suất tài sản tăng nhanh hơn chi phí vốn, NIM mở rộng dù tín dụng chậm | Trung dài hạn 36% → 44% dư nợ; NIM Q3 3,05–3,09%; CASA 32–34% | NIM quý giữ trên 3,0%; CASA không rơi dưới 32% |
| Tín dụng hạ tầng và hạn mức ưu tiên | Đầu tư công, dự án trọng điểm và vai trò ngân hàng quốc doanh truyền dẫn thành dư nợ doanh nghiệp lớn, kéo thu nhập lãi và phí tài trợ thương mại | Tín dụng 2027F +12,7–14,9%; kế hoạch 2026 +10% là mốc thận trọng | Tín dụng lũy kế đạt nhịp 13–15%/năm mà NPL không nhích |
| Chính sách LDR và dự trữ bắt buộc | Tính tiền gửi Kho bạc Nhà nước vào mẫu số LDR từ 20% lên 50% mở dư địa cho vay; giảm dự trữ bắt buộc hỗ trợ thanh khoản | Một nhà ước mở thêm khoảng 47.000 tỷ dư địa, tương đương 2,7% dư nợ | LDR quy định và LDR thuần quanh 98–99% có hạ xuống không |
| Bộ đệm dự phòng và hoàn nhập trái phiếu | Đã trích khoảng 97–98% trái phiếu, hoàn nhập khi khách hàng phục hồi biến thành lợi nhuận chưa nằm trong dự phóng cơ sở | Hoàn nhập tiềm năng khoảng 5.000 tỷ; dự phòng 2027 cơ sở khoảng 9.100 tỷ | Chi phí tín dụng quý về dưới 0,3%; nợ nhóm 2 không chuyển nhóm |
| Phát hành riêng lẻ 6,5% | Tăng vốn cấp 1, củng cố CAR, tạo tham chiếu giá cho nhà đầu tư chiến lược, nhưng pha loãng EPS | Giá tham chiếu thận trọng ~63.000, tích cực 76.000–82.000 đồng/cp; EPS pha loãng ~5% | Giá phát hành thực tế so với BVPS và thị giá; tiến độ trong 2027 |
| Chi phí huy động | Cạnh tranh tiền gửi và giấy tờ có giá đẩy chi phí vốn, NIM đỉnh rồi giảm | Tiền gửi 6T +3,4% so tín dụng +5,1%; LDR thuần ~98–99% | Chi phí vốn tăng nhanh hơn lợi suất cho vay hai quý liên tiếp |
| Chất lượng tài sản chuyển nhóm | Nợ nhóm 2 tăng nhanh chuyển thành nợ xấu, dự phòng phải giữ cao, ăn vào lợi nhuận 2027 | Nhóm 2 0,25% cuối Q2, 0,28% cuối Q3; NPL 0,71% cuối Q3 | NPL vượt 0,85% hoặc LLR rơi dưới 200% |
| Định giá và dòng vốn | P/B thấp hơn lịch sử tạo dư địa tái định giá, nhưng ROE giảm và dòng ngoại yếu giữ bội số thấp | P/B thị giá cuối năm 1,66–1,8x; trung bình 5 năm được trích 2,44–3,1x tùy nhà | P/B mục tiêu có cơ sở ROE/COE, không chỉ neo lịch sử |

## 2. Hồ sơ giọng văn học được từ mẫu

### 2.1. Chỉ số đo được

Đo trên text trích xuất của 37 báo cáo, sau khi loại dòng bảng số thuần: khoảng 2.413 câu văn xuôi, độ dài câu trung vị 32 từ, khoảng tứ phân vị 21–50 từ; 64,6% câu có chứa số; cụm so sánh cùng kỳ xuất hiện khoảng 4,7 lần trên 1.000 từ; từ nối nhân quả chiếm ưu thế là nhờ, do, tuy nhiên, qua đó, đồng thời; cụm kết luận chủ động chúng tôi kỳ vọng, chúng tôi dự báo, chúng tôi cho rằng xuất hiện đều đặn ở đầu đoạn; cụm phòng thủ khoảng, có thể, khả năng, dự kiến xuất hiện nhiều hơn hẳn cụm khẳng định tuyệt đối kiểu rõ ràng. Con số độ dài câu bị kéo dài bởi text trích từ PDF hai cột, nên chỉ dùng làm mốc tương đối: câu phân tích ngân hàng dài hơn văn báo chí, một câu thường gánh một cơ chế kèm hai đến ba số neo.

### 2.2. Thói quen lập luận

- **Kết luận trước bằng chứng.** Trang đầu gần như luôn là quyết định đầy đủ: khuyến nghị, giá mục tiêu, thị giá, upside, mức điều chỉnh so với bản trước và nguyên nhân điều chỉnh, rồi 3–5 gạch luận điểm. Người đọc biết quan điểm trong mười giây đầu; phần còn lại là chứng minh.
- **Tiêu đề là luận điểm hai vế.** Họ tiêu đề mạnh nhất đặt hai lực đối lập trong một mệnh đề: hoạt động cốt lõi bứt phá nhưng dự phòng kìm lợi nhuận, bộ đệm vững chắc và dư địa tín dụng hạ tầng, triển vọng khả quan nhưng định giá đã phản ánh. Họ còn lại là tiêu đề sự kiện khô kiểu cập nhật kết quả quý. Không nhà nào dùng câu hỏi làm tiêu đề.
- **Chuỗi cơ chế bốn bước.** Đoạn phân tích tốt đi theo hiện tượng, nguyên nhân, số liệu, hệ quả tài chính: tỷ trọng cho vay trung dài hạn tăng, lợi suất tài sản tăng nhanh hơn chi phí vốn, NIM mở rộng thêm chừng này điểm cơ bản, thu nhập lãi thuần tăng dù tín dụng chậm. Chính sách được nối thẳng tới hạn mức tín dụng, CAR, chi phí vốn rồi mới tới lợi nhuận và EPS, không dừng ở nhận định chính sách hỗ trợ chung chung.
- **Ba mốc so sánh mặc định.** Mọi chỉ tiêu đều được đặt cạnh cùng kỳ, quý trước và một mốc cấu trúc: kế hoạch ngân hàng, trung bình 5 năm, hoặc trung vị ngành. Kế hoạch ngân hàng luôn nằm cạnh dự phóng của nhà phân tích để người đọc thấy độ vượt kỳ vọng; P/B luôn đi cùng độ lệch chuẩn lịch sử.
- **Tách khoản một lần bằng phép tính loại trừ.** Sau quý có thu nhập bất thường hoặc trích lập đột biến, gần như mọi nhà đều tính lại lợi nhuận cốt lõi bằng cách loại trừ khoản đó và nêu tăng trưởng cốt lõi. Đây là thói quen đáng học nhất của mẫu này, kèm điều kiện ghi rõ định nghĩa khoản loại trừ.
- **Khẳng định mạnh ở vị thế, phòng thủ ở dự phóng.** Chất lượng tài sản và thương hiệu được viết bằng ngôn ngữ tuyệt đối: dẫn đầu ngành, bộ đệm vững chắc, vượt trội. Dự phóng thì đi cùng kỳ vọng, ước tính, chưa nằm trong kịch bản cơ sở, cần theo dõi. Rủi ro thường ngắn hơn luận điểm tích cực rõ rệt và ít khi lượng hóa thành ngưỡng; đây là điểm yếu của mẫu, báo cáo nhà phải làm tốt hơn bằng ngưỡng đo được và hành động tương ứng.
- **Thuật ngữ:** viết tắt ngành giữ nguyên không dịch gồm NIM, CASA, NPL, LLR, CIR, CAR, LDR, PPOP, EPS, BVPS, P/B, P/E; thuật ngữ Việt dùng song song cho cùng khái niệm như thu nhập thặng dư, bao phủ nợ xấu, chi phí vốn chủ sở hữu. Nhãn khuyến nghị pha trộn Anh và Việt giữa các nhà. Báo cáo nhà nên Việt hóa phần diễn giải, giữ viết tắt phổ biến, và giải thích thuật ngữ ngay lần đầu xuất hiện.

### 2.3. Khung câu trừu tượng để viết lại bằng số liệu nhà

- Mở đầu quyết định: [Quan điểm] ở vùng giá [x], vì [biến số quyết định] đang ở [số neo] so với [mốc so sánh], trong khi thị giá đang phản ánh [kỳ vọng hàm ý].
- Cơ chế: [Hiện tượng] diễn ra do [nguyên nhân], qua đó [chỉ tiêu trung gian] thay đổi [số], và hệ quả là [doanh thu, biên, dự phòng hoặc EPS] thay đổi [số] so với cùng kỳ.
- Loại trừ một lần: Nếu loại trừ [khoản bất thường], lợi nhuận cốt lõi đạt [số], tăng [x]% so với cùng kỳ; phần chênh lệch so với số công bố nằm ở [định nghĩa khoản loại trừ].
- Định giá: Giá trị theo [phương pháp một] là [số] với giả định [tham số], theo [phương pháp hai] là [số]; khoảng chênh lệch đến từ [biến mô hình], nên kết luận giá phải kèm độ nhạy theo [biến đó].
- Ngưỡng bác bỏ: Luận điểm sai nếu [chỉ tiêu] vượt hoặc thủng [ngưỡng] trong [kỳ kiểm chứng], khi đó [hành động: hạ tỷ trọng, chờ giá thấp hơn, hoặc xem lại giả định].

### 2.4. Không học từ mẫu

Không sao chép nguyên văn câu, tiêu đề hay cấu trúc độc quyền của một nhà cụ thể; khung trên là khung trừu tượng điền bằng số liệu nhà. Không lấy giá mục tiêu, khuyến nghị hay dự phóng của nguồn làm quan điểm nhà. Không bắt chước ba lỗi lặp lại của mẫu: rủi ro nêu định tính không ngưỡng, định nghĩa chỉ tiêu không ghi mẫu số tại chỗ, và upside trình bày như luận điểm trong khi nó chỉ là hệ quả cơ học của thị giá rơi.

## 3. Thiếu dữ kiện và việc phải bổ sung trước khi viết báo cáo nhà

- [ ] Báo cáo tài chính gốc Q4/2026 và cả năm 2026 kèm thuyết minh: cơ cấu trái phiếu doanh nghiệp còn lại, nợ nhóm 2 theo ngành, tiền gửi Kho bạc Nhà nước, giấy tờ có giá và lịch trả lãi.
- [ ] Kế hoạch 2027 chính thức của ngân hàng và hạn mức tín dụng được giao, để đặt dự phóng nhà cạnh mốc kế hoạch như mẫu báo cáo đã làm với kế hoạch 2026.
- [ ] Tiến độ và giá phát hành riêng lẻ 6,5%: danh sách nhà đầu tư, giá chốt, thời điểm ghi nhận vốn; chạy hai trạng thái EPS/BVPS có và không có phát hành.
- [ ] Mô hình nhà tự dựng: NIM theo quý tách lợi suất tài sản và chi phí vốn, chi phí tín dụng theo kịch bản hoàn nhập, ROE bền vững để suy P/B hợp lý từ quan hệ ROE, tăng trưởng và chi phí vốn chủ thay vì neo thuần lịch sử.
- [ ] Định giá ngược: thị giá hiện tại đang hàm ý NIM, chi phí tín dụng và ROE nào; so với khoảng dự phóng của mẫu để biết kỳ vọng thị trường đã hạ tới đâu.
- [ ] Thanh khoản và tỷ trọng vị thế: giá trị giao dịch bình quân, room ngoại còn lại, số phiên cần để dựng vị thế ở quy mô tổ chức.
- [ ] Sự kiện sau báo cáo mới nhất trong mẫu (17/12/2026): kết quả quý IV, cổ tức, phát hành, giao dịch nội bộ, thay đổi chính sách lãi suất và LDR.

## Phụ lục: danh mục 37 báo cáo trong mẫu

Giá mục tiêu và LNTT là số nguồn công bố, chỉ để đối soát. KHÔNG CÓ nghĩa là báo cáo không nêu hoặc không đọc được chắc chắn từ text trích xuất.

| Ngày | source_internal | Khuyến nghị | Giá mục tiêu (đồng/cp) | LNTT 2026F (tỷ đồng) | LNTT 2027F (tỷ đồng) |
|---|---|---|---:|---:|---:|
| 30/12/2025 | VNDirect | KHẢ QUAN | 67.100 | KHÔNG CÓ số tuyệt đối | KHÔNG CÓ |
| 31/12/2025 | NHSV | MUA | 64.044 | 49.820 | KHÔNG CÓ |
| 09/01/2026 | Yuanta | KHÔNG CÓ riêng | 75.000 ở bảng danh mục | KHÔNG CÓ | KHÔNG CÓ |
| 03/02/2026 | VNDirect | KHÔNG CÓ | KHÔNG CÓ | KHÔNG CÓ | KHÔNG CÓ |
| 13/02/2026 | KAFI | MUA | 74.100 | 51.315 | KHÔNG CÓ |
| 26/02/2026 | SSI | MUA | 84.900 | 50.866 | KHÔNG CÓ |
| 05/03/2026 | KBSV | MUA | 75.500 | 52.254 | 57.664 |
| 05/03/2026 | SHS | KHẢ QUAN | 75.000 | 48.360 | 54.156 |
| 17/03/2026 | Vietcap | MUA | 73.500 | 52.759 | 62.256 |
| 09/04/2026 | VPBankS | Mua | 72.800 | ~54.100 suy từ tăng trưởng | KHÔNG CÓ |
| 21/04/2026 | VDSC | TÍCH LŨY | 68.500 | 50.386 | 61.582 |
| 04/05/2026 | VPBankS | KHẢ QUAN | 72.800 | KHÔNG CÓ | KHÔNG CÓ |
| 15/05/2026 | Yuanta | MUA | 75.030 | KHÔNG CÓ | KHÔNG CÓ |
| 18/05/2026 | Vietcap | MUA | 78.500 | 52.389 | 62.328 |
| 29/05/2026 | MBS | KHẢ QUAN | 75.900 | 52.335 | 59.368 |
| 22/06/2026 | BSC | MUA | 75.800 | KHÔNG CÓ | KHÔNG CÓ |
| 30/06/2026 | VDSC | TÍCH LŨY | 68.500 | ~50.386 | KHÔNG CÓ |
| 30/06/2026 | BSI | KHÔNG CÓ nhãn | 82.300 | KHÔNG CÓ trực tiếp | KHÔNG CÓ |
| 07/2026 | Mirae Asset | TRADING BUY | 68.200 | 47.850 | 55.845 |
| 07/08/2026 | NHSV | MUA | 72.000 | KHÔNG CÓ | KHÔNG CÓ |
| 07/08/2026 | ACBS | MUA | 80.700 | 57.135 | 60.934 |
| 11/08/2026 | Kafi | KHẢ QUAN | 78.400 | 54.367 | 63.772 |
| 14/08/2026 | MBS | KHÔNG CÓ | KHÔNG CÓ | 56.841 | 65.176 |
| 26/08/2026 | DSC | MUA | 75.000 | 51.631 | KHÔNG CÓ |
| 26/08/2026 | Shinhan | MUA | 78.300 | 56.902 | 62.424 |
| 03/09/2026 | VPBankS | KHÔNG CÓ | 72.800 | KHÔNG CÓ | KHÔNG CÓ |
| 08/09/2026 | SHS | TĂNG TỶ TRỌNG | 75.000 | 50.650 | KHÔNG CÓ |
| 11/09/2026 | Vietcap | MUA | 76.500 | 57.783 | 63.954 |
| 15/09/2026 | BSC | MUA | 77.800 | 53.072 | 57.850 |
| 10/2026 | Mirae Asset | TRADING BUY | 69.300 | 53.517 | 53.724 |
| 03/11/2026 | BSI | KHÔNG CÓ | 75.700 | KHÔNG CÓ | KHÔNG CÓ |
| 04/11/2026 | Yuanta | MUA | 71.015 | KHÔNG CÓ | KHÔNG CÓ |
| 12/11/2026 | ACBS | KHẢ QUAN | 62.800 | 54.117 | 60.722 |
| 17/11/2026 | VPBankS | KHÔNG CÓ | 72.800 | KHÔNG CÓ | KHÔNG CÓ |
| 02/12/2026 | KAFI | KHẢ QUAN | 71.300 | 52.626 | 59.702 |
| 07/12/2026 | DSC | MUA | 64.000 | KHÔNG CÓ | 61.887 |
| 17/12/2026 | KBSV | MUA | 72.300 | 53.924 | 58.504 |
