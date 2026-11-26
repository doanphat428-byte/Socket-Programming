# Lan P2P Chat & File Sharing

Ứng dụng giao tiếp ngang hàng (Peer to Peer) qua mạng nội bộ LAN 

## Tính năng chính

1. Tự động phát hiện và cập nhật trạng thái
    - Broadcast gói hiện diện 3s trên cổng ccoos định.
    - Giữ danh sách online: tên,IP, cổng TCP, trạng thái.
    - Quá 10s không nghe thấy thì xoá và báo offline.

2. Trạng thái của người dùng trong mạng
    - Người dùng có thể tuỳ chỉnh trạng thái của họ: online hoặc offline
    - Status(trạng thái) được hiện thị trong the online list (danh sách trực tuyến).

3. Nhắn tin văn bản cho nhau
    - Người dùng có thể chọn một ai đó trong mạng đang online, khi này chương trình sẽ mở kết nối TCP tới người đó.
    - Người dùng có thể gửi tin nhắn ở bất kì thời điểm nào, một tin nhắn trên một dòng hoặc nhiều nếu người dùng muốn.
    - Tin nhắn sẽ được gửi đến và hiện thị nội dung nếu hai người đang nhắn tin với nhau.
    - Trong trường hợp 2 người đang không nhắn tin với nhau, tin nhắn xuất phát từ một người sẽ được hiện thị dưới thông báo ngay lập tức, thậm chí trong lúc người dùng được nhận tin nhắn đang nhắn tin với một người nào đó khác không phải là người gửi.

4. Thực hiện truyền file
    - Người dùng gửi một file đến người dùng hiện tại đang nhắn với họ.
    - Có phần trăm (%) thể hiện tiến trình gửi tin nhắn.
    - File mà bên nhận sẽ được lưu vào folder tên là downloads.
    - Chat với nhau phải được giữ hoạt động trong lúc file được truyền

## Các lệnh

| Lệnh                     | Ý nghĩa          |
|--------------------------|------------------|
|/list                      |Danh sách online; số thứ tự, tên ,IP, trạng thái|
|/chat <têm/số>            | Mở chat với người được chọn (kết nối TCP) |
|<văn bản>                 | Gửi tin cho đối tác hiện tại |
|/send <file>              | Gửi file cho đối tác hiện tại |
|/leave                    | Đóng cuộc chat hiện tại |
|/status <online|away>     | Đổi trạng thái gửi qua (UDP)
|/help                     | Xem danh sách lệnh |
|/quit                     | Thoát trường chương trình |