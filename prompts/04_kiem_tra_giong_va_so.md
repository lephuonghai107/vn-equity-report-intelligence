# Prompt: kiểm tra giọng văn và số liệu trước khi trình bày

Rà soát bản nháp phân tích mã <MÃ> đối chiếu `knowledge/<MÃ>/BRIEF.md`,
`VOICE_PROFILE.md` và nguồn số liệu nhà. Trả về bảng lỗi theo mức độ:

1. **Số liệu**: con số không truy được nguồn, lẫn thực tế/dự phóng, thiếu YoY,
   so sánh khác hệ quy chiếu, giá mục tiêu tham chiếu bị dùng như quan điểm nhà.
2. **Giọng văn**: kết luận không ở đầu, đoạn thiếu chuỗi nhân quả, mật độ số
   thấp, câu nén khó hiểu, thuật ngữ Anh không giải thích, khẳng định quá mức
   so với bằng chứng.
3. **Cấu trúc**: thiếu luận điểm, rủi ro lẫn vào phần tích cực, tiêu đề là nhãn
   chủ đề thay vì kết luận có số.
4. **Đoạn văn chuyên sâu (bắt buộc)**: đoạn sáo rỗng không cơ sở số liệu/cơ chế, insights bị ghi thành nhãn/từ “insights” thay vì lồng ghép tự nhiên, slide nào (kể cả bìa và khuyến cáo) thiếu đoạn phân tích chuyên sâu.
5. **Sao chép**: câu/đoạn giống báo cáo nguồn, tên nguồn xuất hiện trong bản
   xuất bản.

Mỗi lỗi ghi vị trí, nguyên nhân, cách sửa cụ thể. Chấm tổng thể /100 và chỉ
kết luận đạt khi không còn lỗi số liệu trọng yếu.
