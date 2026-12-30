import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../styles"
import "../components"

Flickable {
    id: page
    contentWidth: width
    contentHeight: col.implicitHeight + 30
    clip: true
    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

    property var settings: bridge.settings
    property var offices: bridge.offices
    property real fontScale: settings.fontScale || 1.0
    property bool animations: settings.animations !== undefined ? settings.animations : true
    property string latText: ""
    property string lonText: ""
    property string ghToken: ""
    property string ghRepo: "quanguet0409/vdcd-tool"
    property string tgToken: ""
    property string tgChat: ""

    Connections {
        target: bridge
        function onSettingsChanged() {
            page.settings = bridge.settings
            page.fontScale = bridge.settings.fontScale
            page.animations = bridge.settings.animations
            page.ghRepo = bridge.settings.ghRepo || "quanguet0409/vdcd-tool"
        }
        function onOfficesChanged() { page.offices = bridge.offices }
    }
    function save() {
        bridge.saveSettings({ "fontScale": page.fontScale, "animations": page.animations })
    }

    ColumnLayout {
        id: col
        width: page.width
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        anchors.margins: 22
        spacing: 14

        Text { text: "Settings"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(22); font.weight: Font.DemiBold }

        // Appearance
        Rectangle {
            Layout.fillWidth: true
            radius: 14; color: Theme.surf; border.color: Theme.border; border.width: 1
            implicitHeight: appear.implicitHeight + 28
            ColumnLayout {
                id: appear
                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                anchors.margins: 14
                spacing: 10
                Text { text: "APPEARANCE"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(14); font.weight: Font.DemiBold }
                RowLayout {
                    spacing: 12
                    Text { text: "Cỡ chữ"; color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI"; Layout.preferredWidth: 120 }
                    Slider {
                        id: scaleSlider
                        Layout.preferredWidth: 320
                        from: 0.8; to: 1.4; stepSize: 0.05
                        value: page.fontScale
                        onValueChanged: { page.fontScale = value; Theme.scale = value }
                    }
                    Text { text: Math.round(page.fontScale * 100) + "%"; color: Theme.txt; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(12) }
                }
                RowLayout {
                    spacing: 12
                    Text { text: "Animations"; color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI"; Layout.preferredWidth: 120 }
                    Switch { checked: page.animations; onCheckedChanged: page.animations = checked }
                    Text { text: "Hiệu ứng chuyển động (hover, toast, progress)"; color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI" }
                }
                RowLayout {
                    spacing: 12
                    Text { text: "Dark theme"; color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI"; Layout.preferredWidth: 120 }
                    Text { text: "Premium Dark (mặc định)"; color: Theme.txt; font.pixelSize: Theme.fs(12); font.family: "Segoe UI" }
                }
                RowLayout {
                    Item { Layout.fillWidth: true }
                    AppButton { text: "Lưu thay đổi"; color: Theme.primary; onClicked: page.save() }
                }
            }
        }

        // GPS configuration
        Rectangle {
            Layout.fillWidth: true
            radius: 14; color: Theme.surf; border.color: Theme.border; border.width: 1
            implicitHeight: gpsCol.implicitHeight + 28
            ColumnLayout {
                id: gpsCol
                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                anchors.margins: 14
                spacing: 10
                Text { text: "GPS CONFIGURATION"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(14); font.weight: Font.DemiBold }
                Repeater {
                    model: page.offices
                    delegate: RowLayout {
                        required property var modelData
                        required property int index
                        spacing: 12
                        Rectangle { width: 6; height: 6; radius: 3; color: Theme.primary }
                        Text { text: modelData.name; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(12); Layout.preferredWidth: 250 }
                        Text { text: modelData.lat.toFixed(6) + ", " + modelData.lon.toFixed(6); color: Theme.txt2; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(11) }
                    }
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border }
                Text { text: "Thêm vị trí tùy chọn (lat, lon) — dùng cho check-in khi văn phòng thay đổi:"; color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI" }
                RowLayout {
                    spacing: 10
                    Field { id: latField; label: "Latitude"; placeholder: "21.013375"; Layout.preferredWidth: 200; implicitHeight: 56; onTextChanged: page.latText = text }
                    Field { id: lonField; label: "Longitude"; placeholder: "105.827864"; Layout.preferredWidth: 200; implicitHeight: 56; onTextChanged: page.lonText = text }
                    AppButton {
                        text: "Lưu vị trí tùy chọn"; color: Theme.primary
                        onClicked: {
                            var la = parseFloat(page.latText), lo = parseFloat(page.lonText)
                            if (isNaN(la) || isNaN(lo)) { bridge.toast.emit("Nhập lat/lon hợp lệ", "error"); return }
                            bridge.saveCustomLocation(la, lo)
                        }
                    }
                    AppButton {
                        text: "Mở bản đồ"; ghost: true
                        onClicked: Qt.openUrlExternally("https://www.openstreetmap.org/#map=16/21.0133/105.8278")
                    }
                }
            }
        }

        // GitHub Actions (cloud auto — server miễn phí)
        Rectangle {
            Layout.fillWidth: true
            radius: 14; color: Theme.surf; border.color: Theme.border; border.width: 1
            implicitHeight: ghCol.implicitHeight + 28
            ColumnLayout {
                id: ghCol
                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                anchors.margins: 14
                spacing: 10
                RowLayout {
                    Text { text: "GITHUB ACTIONS — CLOUD AUTO"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(14); font.weight: Font.DemiBold }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: page.settings.ghTokenSet ? "● đã lưu token" : "○ chưa có token"
                        color: page.settings.ghTokenSet ? Theme.success : Theme.warning
                        font.family: "Segoe UI"; font.pixelSize: Theme.fs(11)
                    }
                }
                Text {
                    text: "Token GitHub (fine-grained hoặc classic) có quyền Actions: read & write trên repo. Token chỉ lưu trong config.json ở máy — không ghi log, không lên git."
                    color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"; wrapMode: Text.WordWrap; Layout.fillWidth: true
                }
                RowLayout {
                    spacing: 10
                    Field {
                        Layout.preferredWidth: 360
                        label: "GitHub token"; password: true; placeholder: "ghp_… / github_pat_…"; implicitHeight: 60
                        text: page.ghToken
                        onEdited: function (t) { page.ghToken = t }
                    }
                    Field {
                        Layout.preferredWidth: 260
                        label: "Repo (owner/name)"; placeholder: "quanguet0409/vdcd-tool"; implicitHeight: 60
                        text: page.ghRepo
                        onEdited: function (t) { page.ghRepo = t }
                    }
                    AppButton {
                        text: "Lưu & kiểm tra"; color: Theme.primary
                        Layout.alignment: Qt.AlignBottom
                        onClicked: bridge.saveGitHub(page.ghToken, page.ghRepo)
                    }
                    AppButton {
                        text: "Mở Actions ↗"; ghost: true
                        Layout.alignment: Qt.AlignBottom
                        onClicked: Qt.openUrlExternally("https://github.com/" + page.ghRepo + "/actions")
                    }
                    AppButton {
                        text: "Tạo token ↗"; ghost: true
                        Layout.alignment: Qt.AlignBottom
                        onClicked: Qt.openUrlExternally("https://github.com/settings/tokens")
                    }
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border }
                RowLayout {
                    spacing: 10
                    ColumnLayout {
                        spacing: 1
                        Text { text: "Lịch auto trên cloud (theo account đầu tiên):"; color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI" }
                        Text { text: page.settings.cloudScheduleText || "—"; color: Theme.txt; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(12) }
                    }
                    Item { Layout.fillWidth: true }
                    AppButton {
                        text: "☁ Đồng bộ tài khoản + ảnh"; color: Theme.success; fontSize: 12
                        onClicked: bridge.syncCloudAccounts()
                    }
                    AppButton {
                        text: "☁ Đẩy lịch auto lên cloud"; color: Theme.primary; fontSize: 12
                        onClicked: bridge.syncScheduleToCloud()
                    }
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border }
                RowLayout {
                    spacing: 8
                    Text { text: "CLOUD ACCOUNTS — tài khoản chạy trên cloud"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(13); font.weight: Font.DemiBold }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: page.settings.cloudSyncedAt ? ("Đồng bộ lần cuối: " + page.settings.cloudSyncedAt) : "Chưa đồng bộ lần nào"
                        color: Theme.txt2; font.family: "Segoe UI"; font.pixelSize: Theme.fs(11)
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Repeater {
                        model: bridge.cloudAccounts
                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            implicitHeight: 42
                            radius: 10; color: Theme.bg; border.color: Theme.border; border.width: 1
                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 12; anchors.rightMargin: 8
                                spacing: 10
                                Text { text: "☁"; color: Theme.primary; font.family: "Segoe UI"; font.pixelSize: Theme.fs(12) }
                                Text { text: modelData.email; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(12); font.weight: Font.DemiBold; elide: Text.ElideRight; Layout.fillWidth: true }
                                Text { text: modelData.typeName; color: Theme.txt2; font.family: "Segoe UI"; font.pixelSize: Theme.fs(11) }
                                Text { text: modelData.scheduleText; color: Theme.txt; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(10) }
                                Text { text: modelData.photoCount + " ảnh"; color: modelData.photoCount > 0 ? Theme.txt2 : Theme.warning; font.family: "Segoe UI"; font.pixelSize: Theme.fs(11) }
                                Text { text: modelData.synced ? "● đã đồng bộ" : "○ chưa đồng bộ"; color: modelData.synced ? Theme.success : Theme.warning; font.family: "Segoe UI"; font.pixelSize: Theme.fs(11) }
                                AppButton {
                                    text: "Gỡ khỏi cloud"; ghost: true; textColor: Theme.danger; fontSize: 11
                                    implicitHeight: 30
                                    onClicked: bridge.removeFromCloud(modelData.email)
                                }
                            }
                        }
                    }
                    Text {
                        visible: bridge.cloudAccounts.length === 0
                        text: "Chưa có tài khoản nào bật cờ ☁ — vào Accounts → Edit, bật \"Chạy trên cloud\". Bấm ☁ Đồng bộ tài khoản + ảnh khi danh sách trống sẽ xoá sạch tài khoản trên cloud."
                        color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"; wrapMode: Text.WordWrap; Layout.fillWidth: true
                    }
                }
                Text {
                    text: "☁ Đồng bộ tài khoản + ảnh chỉ đẩy các nick đang bật cờ ☁ (Accounts → Edit). Gỡ 1 nick khỏi cloud: bấm \"Gỡ khỏi cloud\" ở danh sách trên (app tắt cờ ☁ rồi đẩy lại secret + ảnh ngay) — nick vẫn giữ nguyên trong danh sách local."
                    color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"; wrapMode: Text.WordWrap; Layout.fillWidth: true
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: Theme.border }
                RowLayout {
                    spacing: 8
                    ColumnLayout {
                        spacing: 1
                        Layout.fillWidth: true
                        Text { text: "TRÊN CLOUD THẬT — kiểm tra bằng workflow chỉ đọc (không chấm công):"; color: Theme.txt2; font.family: "Segoe UI"; font.pixelSize: Theme.fs(11); font.weight: Font.DemiBold }
                        Text {
                            text: {
                                var list = bridge.cloudInfo
                                if (list && list.length > 0) {
                                    return list.map(function (a) {
                                        var ph = a.photoCount ? (" · " + a.photoCount + " ảnh") : ""
                                        return a.email + " (" + (a.typeName || "Văn phòng") + ph + ")"
                                    }).join("   |   ")
                                }
                                return page.settings.cloudInfoAt
                                    ? ("Trống — 0 tài khoản (kiểm tra lúc " + page.settings.cloudInfoAt + ")")
                                    : "Chưa kiểm tra — bấm ☁ Kiểm tra cloud"
                            }
                            color: (bridge.cloudInfo && bridge.cloudInfo.length > 0) ? Theme.txt : Theme.txt2
                            font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(11)
                            wrapMode: Text.WordWrap; Layout.fillWidth: true
                        }
                    }
                    AppButton {
                        text: page.settings.cloudChecking ? "Đang kiểm tra…" : "☁ Kiểm tra cloud"
                        ghost: true; fontSize: 12
                        enabled: !page.settings.cloudChecking
                        onClicked: bridge.checkCloud()
                    }
                    AppButton {
                        text: "⏹ Hủy tác vụ cloud"; ghost: true; textColor: Theme.danger; fontSize: 12
                        onClicked: bridge.cancelCloudRuns()
                    }
                }
                Text {
                    text: "Đổi khung giờ/ngày trong Accounts → Edit (vd 07:30–07:59, 18:00–19:00, ngày 1,2,3,4,5,6) rồi bấm Đẩy lịch auto lên cloud để lịch GitHub chạy đúng khung mới. Sau đó bấm ☁ AUTO CHECK-IN / ☁ AUTO CHECK-OUT ở Overview để chạy ngay — máy nhà không cần treo, kết quả hiện progress + toast + Console."
                    color: Theme.border; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"; wrapMode: Text.WordWrap; Layout.fillWidth: true
                }

                Text {
                    text: "Hỏi đáp: hôm nay bấm rồi thì mai có phải bấm lại không? KHÔNG — lịch cloud tự chạy hằng ngày (T2–T7, 07:30–07:59 & 18:00–19:00); bấm chỉ để chạy ngay lập tức."
                    color: Theme.border; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"; wrapMode: Text.WordWrap; Layout.fillWidth: true
                }
            }
        }

        // Telegram notifications
        Rectangle {
            Layout.fillWidth: true
            radius: 14; color: Theme.surf; border.color: Theme.border; border.width: 1
            implicitHeight: tgCol.implicitHeight + 28
            ColumnLayout {
                id: tgCol
                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                anchors.margins: 14
                spacing: 10
                RowLayout {
                    Text { text: "TELEGRAM — THÔNG BÁO KẾT QUẢ AUTO"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(14); font.weight: Font.DemiBold }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: page.settings.tgSet ? ("● đã lưu · chat " + (page.settings.tgChat || "")) : "○ chưa cấu hình"
                        color: page.settings.tgSet ? Theme.success : Theme.warning
                        font.family: "Segoe UI"; font.pixelSize: Theme.fs(11)
                    }
                }
                Text {
                    text: "Tạo bot: nhắn @BotFather → /newbot → copy token. Lấy chat id: nhắn /start bot rồi mở api.telegram.org/bot<TOKEN>/getUpdates tìm chat.id (hoặc nhắn @userinfobot). Mỗi lần auto checkin/out (cloud hoặc app) + cảnh báo miss-window sẽ nhắn về Telegram."
                    color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"; wrapMode: Text.WordWrap; Layout.fillWidth: true
                }
                RowLayout {
                    spacing: 10
                    Field {
                        Layout.preferredWidth: 360
                        label: "Bot token"; password: true; placeholder: "123456:ABC…"; implicitHeight: 60
                        text: page.tgToken
                        onEdited: function (t) { page.tgToken = t }
                    }
                    Field {
                        Layout.preferredWidth: 220
                        label: "Chat id"; placeholder: "123456789"; implicitHeight: 60
                        text: page.tgChat
                        onEdited: function (t) { page.tgChat = t }
                    }
                    AppButton {
                        text: "Lưu & gửi thử"; color: Theme.primary
                        Layout.alignment: Qt.AlignBottom
                        onClicked: bridge.saveTelegram(page.tgToken, page.tgChat)
                    }
                }
            }
        }

        // Application info
        Rectangle {
            Layout.fillWidth: true
            radius: 14; color: Theme.surf; border.color: Theme.border; border.width: 1
            implicitHeight: infoCol.implicitHeight + 28
            ColumnLayout {
                id: infoCol
                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                anchors.margins: 14
                spacing: 8
                Text { text: "APPLICATION INFORMATION"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(14); font.weight: Font.DemiBold }
                GridLayout {
                    columns: 2; columnSpacing: 16; rowSpacing: 4
                    Text { text: "Phiên bản"; color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI" }
                    Text { text: "MyVDCD 2.0.0 — PySide6 + Qt Quick"; color: Theme.txt; font.pixelSize: Theme.fs(12); font.family: "Cascadia Mono" }
                    Text { text: "Thư mục dữ liệu"; color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI" }
                    Text { text: page.settings.dataDir || ""; color: Theme.txt; font.pixelSize: Theme.fs(12); font.family: "Cascadia Mono" }
                    Text { text: "Auto scheduler"; color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI" }
                    Text { text: "Chạy khi app mở · kiểm tra mỗi 30s · theo khung giờ từng tài khoản"; color: Theme.txt; font.pixelSize: Theme.fs(12); font.family: "Segoe UI" }
                }
            }
        }
    }
}
