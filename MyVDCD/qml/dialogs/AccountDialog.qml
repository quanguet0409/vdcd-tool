import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs
import "../styles"
import "../components"

Popup {
    id: dlg
    modal: true
    dim: true
    padding: 0
    width: 640
    height: 920
    anchors.centerIn: Overlay.overlay
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 200 } }
    exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 150 } }
    Overlay.modal: Rectangle { color: "#AA000000" }
    background: Rectangle { color: Theme.surf; radius: 16; border.color: Theme.border; border.width: 1 }

    property int editIndex: -1
    property string fEmail: ""
    property string fPass: ""
    property int fOffice: 0
    property string fPhoto: ""
    property string fProxy: ""
    property string fDays: "1,2,3,4,5,6"
    property string ciFrom: "07:30"
    property string ciTo: "07:59"
    property string coFrom: "18:00"
    property string coTo: "19:00"
    property bool fAuto: false
    property int fType: 1
    property bool fCloud: true
    property bool fOnlineIfApproved: false

    function openFor(index, acc) {
        editIndex = index
        if (index >= 0 && acc) {
            fEmail = acc.email || ""
            fPass = acc.password || ""
            fOffice = acc.office || 0
            fPhoto = acc.photoDir || ""
            ciFrom = acc.checkinFrom || "07:30"
            ciTo = acc.checkinTo || "07:59"
            coFrom = acc.checkoutFrom || "18:00"
            coTo = acc.checkoutTo || "19:00"
            fAuto = !!acc.auto
            fProxy = acc.proxy || ""
            fDays = acc.days || "1,2,3,4,5,6"
            fType = acc.attendanceType === 5 ? 5 : 1
            fCloud = acc.cloud === true
            fOnlineIfApproved = acc.onlineIfApproved === true
        } else {
            fEmail = ""; fPass = ""; fOffice = 0; fPhoto = ""
            ciFrom = "07:30"; ciTo = "07:59"; coFrom = "18:00"; coTo = "19:00"; fAuto = false
            fProxy = ""; fDays = "1,2,3,4,5,6"; fType = 1; fCloud = true; fOnlineIfApproved = false
        }
        open()
    }
    function localPath(url) {
        var s = url.toString().replace("file:///", "").replace("file://", "")
        return decodeURIComponent(s)
    }

    contentItem: ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            Text { text: dlg.editIndex < 0 ? "Thêm tài khoản" : "Sửa tài khoản"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(18); font.weight: Font.DemiBold }
            Item { Layout.fillWidth: true }
            Text { text: "✕"; color: Theme.txt2; font.pixelSize: Theme.fs(16) }
            MouseArea { width: 24; height: 24; cursorShape: Qt.PointingHandCursor; onClicked: dlg.close() }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            Field {
                Layout.fillWidth: true
                label: "Email"; placeholder: "user@gmail.com"; implicitHeight: 60
                text: dlg.fEmail
                onEdited: function (t) { dlg.fEmail = t }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            Field {
                Layout.fillWidth: true
                label: "Mật khẩu"; password: true; placeholder: "••••••"; implicitHeight: 60
                text: dlg.fPass
                onEdited: function (t) { dlg.fPass = t }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Vị trí GPS"; color: Theme.txt2; font.family: "Segoe UI"; font.pixelSize: Theme.fs(12) }
                Rectangle {
                    Layout.fillWidth: true; height: 38; radius: 10; color: Theme.bg; border.color: Theme.border; border.width: 1
                    ComboBox {
                        id: officeBox
                        anchors.fill: parent; anchors.leftMargin: 6; anchors.rightMargin: 6
                        model: bridge.offices.map(function (o) { return o.name })
                        currentIndex: dlg.fOffice
                        onActivated: function (i) { dlg.fOffice = i }
                        background: null
                        contentItem: Text { leftPadding: 8; text: officeBox.displayText; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(13); verticalAlignment: Text.AlignVCenter }
                        delegate: ItemDelegate {
                            width: officeBox.width - 12
                            contentItem: Text { text: modelData; color: Theme.txt; font.pixelSize: Theme.fs(13); font.family: "Segoe UI" }
                            background: Rectangle { color: highlighted ? Theme.elev : "transparent" }
                        }
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: "Hình thức chấm công"; color: Theme.txt2; font.family: "Segoe UI"; font.pixelSize: Theme.fs(12) }
                Rectangle {
                    Layout.fillWidth: true; height: 38; radius: 10; color: Theme.bg; border.color: Theme.border; border.width: 1
                    ComboBox {
                        id: typeBox
                        anchors.fill: parent; anchors.leftMargin: 6; anchors.rightMargin: 6
                        model: ["Văn phòng (check-in tại văn phòng)", "Online (chấm công online — cần người duyệt)"]
                        currentIndex: dlg.fType === 5 ? 1 : 0
                        onActivated: function (i) { dlg.fType = (i === 1) ? 5 : 1 }
                        background: null
                        contentItem: Text { leftPadding: 8; text: typeBox.displayText; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(13); verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
                        delegate: ItemDelegate {
                            width: typeBox.width - 12
                            contentItem: Text { text: modelData; color: Theme.txt; font.pixelSize: Theme.fs(12); font.family: "Segoe UI" }
                            background: Rectangle { color: highlighted ? Theme.elev : "transparent" }
                        }
                    }
                }
            }
        }
        Text {
            visible: dlg.fType === 5
            text: "Online: chấm công bằng attendanceType=5 (cùng endpoint /attendances/checkin). Sau khi chấm, trạng thái duyệt lấy từ giải trình của HR (Chờ duyệt / Đã duyệt — người duyệt / Từ chối / Cần bổ sung)."
            color: Theme.warning; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"; wrapMode: Text.WordWrap; Layout.fillWidth: true
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            Field {
                Layout.fillWidth: true
                label: "Thư mục ảnh xác thực"; placeholder: "C:\\anh\\user1"; implicitHeight: 60
                text: dlg.fPhoto
                onEdited: function (t) { dlg.fPhoto = t }
            }
            AppButton {
                text: "Chọn thư mục"; ghost: true; fontSize: 12
                Layout.alignment: Qt.AlignBottom
                onClicked: folderDlg.open()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            Field {
                Layout.fillWidth: true
                label: "Proxy riêng cho nick này (tuỳ chọn) — mỗi nick 1 IP"
                placeholder: "http://user:pass@ip:port  ·  socks5://ip:port"
                hint: "Để trống = đi IP thật. Có proxy = toàn bộ login / upload ảnh / check-in / check-out / status của nick đi qua proxy này."
                implicitHeight: 82
                text: dlg.fProxy
                onEdited: function (t) { dlg.fProxy = t }
            }
        }

        // Auto time windows
        Rectangle {
            Layout.fillWidth: true
            radius: 12; color: Theme.bg; border.color: Theme.border; border.width: 1
            implicitHeight: autoCol.implicitHeight + 24
            ColumnLayout {
                id: autoCol
                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                anchors.margins: 12
                spacing: 8
                RowLayout {
                    spacing: 10
                    Switch { checked: dlg.fAuto; onCheckedChanged: dlg.fAuto = checked }
                    Text { text: "Auto check-in / check-out theo khung giờ"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(13); font.weight: Font.DemiBold }
                    Item { Layout.fillWidth: true }
                    Field {
                        Layout.preferredWidth: 200; implicitHeight: 56
                        label: "Ngày (1=T2 … 7=CN, * = mọi ngày)"
                        placeholder: "1,2,3,4,5,6"; text: dlg.fDays
                        onEdited: function (t) { dlg.fDays = t }
                    }
                }
                RowLayout {
                    spacing: 8
                    Text { text: "Check-in từ"; color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"; Layout.preferredWidth: 84 }
                    Field { implicitWidth: 92; implicitHeight: 50; placeholder: "07:30"; text: dlg.ciFrom; onEdited: function (t) { dlg.ciFrom = t } }
                    Text { text: "đến"; color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI" }
                    Field { implicitWidth: 92; implicitHeight: 50; placeholder: "08:30"; text: dlg.ciTo; onEdited: function (t) { dlg.ciTo = t } }
                    Item { Layout.fillWidth: true }
                }
                RowLayout {
                    spacing: 8
                    Text { text: "Check-out từ"; color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"; Layout.preferredWidth: 84 }
                    Field { implicitWidth: 92; implicitHeight: 50; placeholder: "17:00"; text: dlg.coFrom; onEdited: function (t) { dlg.coFrom = t } }
                    Text { text: "đến"; color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI" }
                    Field { implicitWidth: 92; implicitHeight: 50; placeholder: "18:00"; text: dlg.coTo; onEdited: function (t) { dlg.coTo = t } }
                    Item { Layout.fillWidth: true }
                }
                Text {
                    text: "App kiểm tra mỗi 30 giây khi đang mở. Trong khung giờ, tài khoản chưa chấm công sẽ tự được chấm 1 lần/ngày (nhớ trong state.json)."
                    color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"; wrapMode: Text.WordWrap; Layout.fillWidth: true
                }
            }
        }

        // Cloud flag
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Switch { checked: dlg.fCloud; onCheckedChanged: dlg.fCloud = checked }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                Text { text: "☁ Chạy trên cloud (GitHub Actions)"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(13); font.weight: Font.DemiBold }
                Text {
                    text: "Bật ☁: khi bấm ☁ Đồng bộ ở Settings, nick này + ảnh được đẩy lên cloud. Tắt ☁: không đưa lên cloud (và lần đồng bộ tới sẽ gỡ khỏi cloud)."
                    color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"; wrapMode: Text.WordWrap; Layout.fillWidth: true
                }
            }
        }

        // Online theo đơn 'Làm online' đã duyệt
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Switch { checked: dlg.fOnlineIfApproved; onCheckedChanged: dlg.fOnlineIfApproved = checked }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                Text { text: "📝 Online nếu đơn \"Làm online\" đã duyệt"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(13); font.weight: Font.DemiBold }
                Text {
                    text: "Bật: trước khi check-in, app kiểm tra đơn \"Làm online\" của hôm nay đã được duyệt chưa → đã duyệt thì chấm công Online (5), chưa duyệt / không có đơn thì chấm công Văn phòng (1). Tắt: dùng Hình thức chấm công cố định ở trên."
                    color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"; wrapMode: Text.WordWrap; Layout.fillWidth: true
                }
            }
        }

        Item { Layout.fillHeight: true }
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Item { Layout.fillWidth: true }
            AppButton { text: "Huỷ"; ghost: true; implicitWidth: 100; onClicked: dlg.close() }
            AppButton {
                text: "Lưu tài khoản"; color: Theme.primary; implicitWidth: 150
                onClicked: {
                    bridge.saveAccount(dlg.editIndex, {
                        "email": dlg.fEmail, "password": dlg.fPass, "office": dlg.fOffice,
                        "photoDir": dlg.fPhoto, "checkinFrom": dlg.ciFrom, "checkinTo": dlg.ciTo,
                        "checkoutFrom": dlg.coFrom, "checkoutTo": dlg.coTo, "days": dlg.fDays,
                        "auto": dlg.fAuto,
                        "attendanceType": dlg.fType,
                        "proxy": dlg.fProxy,
                        "cloud": dlg.fCloud,
                        "onlineIfApproved": dlg.fOnlineIfApproved
                    })
                    dlg.close()
                }
            }
        }
    }

    FolderDialog {
        id: folderDlg
        title: "Chọn thư mục ảnh"
        onAccepted: dlg.fPhoto = dlg.localPath(selectedFolder)
    }
}
