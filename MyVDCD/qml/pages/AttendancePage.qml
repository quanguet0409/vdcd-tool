import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs
import "../styles"
import "../components"

Item {
    id: page
    property var accounts: bridge.accounts
    property var offices: bridge.offices
    property int accIndex: 0
    property var selected: (accIndex >= 0 && accIndex < accounts.length) ? accounts[accIndex] : null

    Connections {
        target: bridge
        function onAccountsChanged() { page.accounts = bridge.accounts; page.syncIndex() }
        function onOfficesChanged() { page.offices = bridge.offices }
    }
    function syncIndex() {
        if (accIndex >= accounts.length) accIndex = Math.max(0, accounts.length - 1)
    }
    function fileUrl(p) { return p ? "file:///" + p.replace(/\\/g, "/") : "" }
    function localPath(url) {
        var s = url.toString()
        s = s.replace("file:///", "").replace("file://", "")
        return decodeURIComponent(s)
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                spacing: 2
                Text { text: "Attendance Center"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(22); font.weight: Font.DemiBold }
                Text { text: "Chấm công thủ công cho từng tài khoản"; color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI" }
            }
            Item { Layout.fillWidth: true }
            // account selector
            Rectangle {
                height: 40; width: 300; radius: 10; color: Theme.surf; border.color: Theme.border; border.width: 1
                ComboBox {
                    id: accCombo
                    anchors.fill: parent
                    anchors.leftMargin: 6; anchors.rightMargin: 6
                    model: page.accounts.map(function (a) { return a.email })
                    currentIndex: page.accIndex
                    onActivated: function (i) { page.accIndex = i }
                    background: null
                    contentItem: Text {
                        leftPadding: 8
                        text: accCombo.displayText || "Chọn tài khoản"
                        color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(13); verticalAlignment: Text.AlignVCenter
                    }
                    delegate: ItemDelegate {
                        width: accCombo.width - 12
                        contentItem: Text { text: modelData; color: Theme.txt; font.pixelSize: Theme.fs(13); font.family: "Segoe UI" }
                        background: Rectangle { color: highlighted ? Theme.elev : "transparent" }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 14
            Layout.fillHeight: true

            // LEFT: GPS + image
            ColumnLayout {
                Layout.fillHeight: true
                Layout.fillWidth: true
                Layout.minimumWidth: 480
                spacing: 14

                // GPS location card
                Rectangle {
                    Layout.fillWidth: true
                    radius: 14; color: Theme.surf; border.color: Theme.border; border.width: 1
                    implicitHeight: gpsCol.implicitHeight + 28
                    ColumnLayout {
                        id: gpsCol
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 14
                        spacing: 8
                        RowLayout {
                            Text { text: "GPS LOCATION"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(14); font.weight: Font.DemiBold }
                            Item { Layout.fillWidth: true }
                            Rectangle {
                                visible: page.selected !== null
                                height: 22; width: 78; radius: 11
                                color: Qt.rgba(0.06, 0.72, 0.5, 0.15)
                                Text { anchors.centerIn: parent; text: "GPS sẵn sàng"; color: Theme.success; font.pixelSize: Theme.fs(10); font.family: "Segoe UI" }
                            }
                        }
                        Text {
                            text: page.selected && page.offices[page.selected.office]
                                  ? page.offices[page.selected.office].name + "  ·  " + page.offices[page.selected.office].lat.toFixed(6) + ", " + page.offices[page.selected.office].lon.toFixed(6)
                                  : "Chưa chọn vị trí"
                            color: Theme.txt2; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(11)
                        }
                        RowLayout {
                            spacing: 8
                            Rectangle {
                                Layout.fillWidth: true
                                height: 38; radius: 10; color: Theme.bg; border.color: Theme.border; border.width: 1
                                ComboBox {
                                    id: officeCombo
                                    anchors.fill: parent
                                    anchors.leftMargin: 6; anchors.rightMargin: 6
                                    model: page.offices.map(function (o) { return o.name })
                                    currentIndex: page.selected ? page.selected.office : 0
                                    onActivated: function (i) { if (page.selected) bridge.setAccountOffice(page.accIndex, i) }
                                    background: null
                                    contentItem: Text { leftPadding: 8; text: officeCombo.displayText; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(13); verticalAlignment: Text.AlignVCenter }
                                    delegate: ItemDelegate {
                                        width: officeCombo.width - 12
                                        contentItem: Text { text: modelData; color: Theme.txt; font.pixelSize: Theme.fs(13); font.family: "Segoe UI" }
                                        background: Rectangle { color: highlighted ? Theme.elev : "transparent" }
                                    }
                                }
                            }
                            AppButton {
                                text: "Mở bản đồ chọn điểm"; ghost: true; fontSize: 12
                                onClicked: {
                                    var o = page.selected ? page.offices[page.selected.office] : null
                                    var q = o ? (o.lat + "," + o.lon) : "21.0133,105.8278"
                                    Qt.openUrlExternally("https://www.openstreetmap.org/?mlat=" + (o ? o.lat : 21.0133) + "&mlon=" + (o ? o.lon : 105.8278) + "#map=17/" + q)
                                }
                            }
                        }
                        Text {
                            text: "Muốn đổi điểm chấm công: mở bản đồ, chuột phải → 'Show coordinates', nhập lat/lon ở Settings → GPS → Lưu vị trí tùy chọn, rồi chọn lại ở đây."
                            color: Theme.border; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"; wrapMode: Text.WordWrap; Layout.fillWidth: true
                        }
                    }
                }

                // Authentication image card
                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: 14; color: Theme.surf; border.color: Theme.border; border.width: 1
                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 14
                        spacing: 8
                        Text { text: "AUTHENTICATION IMAGE"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(14); font.weight: Font.DemiBold }

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            spacing: 12
                            // preview
                            Rectangle {
                                width: 132; height: 132; radius: 12
                                color: Theme.bg; border.color: Theme.border; border.width: 1
                                clip: true
                                Image {
                                    anchors.fill: parent
                                    anchors.margins: 4
                                    fillMode: Image.PreserveAspectCrop
                                    source: (page.selected && page.selected.photos && page.selected.photos.length) ? page.fileUrl(page.selected.photos[0]) : ""
                                    visible: status === Image.Ready
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: !(page.selected && page.selected.photos && page.selected.photos.length)
                                    text: "Chưa có ảnh"
                                    color: Theme.border; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                Text {
                                    text: page.selected && page.selected.photos && page.selected.photos.length
                                          ? page.selected.photos[0].split(/[\\/]/).pop() + "  (" + page.selected.photoCount + " ảnh trong thư mục)"
                                          : "Chưa cấu hình thư mục ảnh"
                                    color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(12); elide: Text.ElideRight; Layout.fillWidth: true
                                }
                                Text {
                                    text: page.selected ? page.selected.photoDir : ""
                                    color: Theme.txt2; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(10); elide: Text.ElideMiddle; Layout.fillWidth: true
                                }
                                Text {
                                    text: "Mỗi lần check-in tool chọn ngẫu nhiên 1 ảnh, không lặp ảnh vừa dùng. Có 1 ảnh thì dùng ảnh đó."
                                    color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"; wrapMode: Text.WordWrap; Layout.fillWidth: true
                                }
                                RowLayout {
                                    spacing: 8
                                    AppButton { text: "Browse…"; ghost: true; fontSize: 12; onClicked: folderDlg.open() }
                                    AppButton { text: "Remove"; ghost: true; textColor: Theme.danger; fontSize: 12; onClicked: if (page.selected) bridge.setAccountPhoto(page.accIndex, "") }
                                }
                            }
                        }
                    }
                }
            }

            // RIGHT: actions
            ColumnLayout {
                Layout.preferredWidth: 360
                Layout.minimumWidth: 330
                Layout.maximumWidth: 420
                Layout.fillHeight: true
                spacing: 14

                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: 14; color: Theme.surf; border.color: Theme.border; border.width: 1
                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 18
                        spacing: 12
                        Text { text: "ATTENDANCE ACTIONS"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(14); font.weight: Font.DemiBold }
                        Text {
                            text: page.selected ? page.selected.email : "—"
                            color: Theme.txt2; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(12)
                        }
                        Rectangle {
                            Layout.fillWidth: true
                            radius: 10; color: Theme.bg; border.color: Theme.border; border.width: 1
                            implicitHeight: metaCol.implicitHeight + 16
                            ColumnLayout {
                                id: metaCol
                                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                                anchors.margins: 8
                                spacing: 3
                                Text {
                                    text: "Hình thức: " + (page.selected && page.selected.attendanceType === 5 ? "Online" : "Văn phòng")
                                    color: page.selected && page.selected.attendanceType === 5 ? Theme.warning : Theme.txt
                                    font.family: "Segoe UI"; font.pixelSize: Theme.fs(12)
                                }
                                Text {
                                    text: "Duyệt: " + (page.selected ? (page.selected.approvalText || "Chưa có giải trình") : "—")
                                    color: page.selected && page.selected.approvalHas ? Theme.success : Theme.txt2
                                    font.family: "Segoe UI"; font.pixelSize: Theme.fs(12)
                                    wrapMode: Text.WordWrap; Layout.fillWidth: true
                                }
                            }
                        }
                        Item { Layout.fillHeight: true }

                        AppButton {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 64
                            text: "✓   CHECK-IN"
                            color: Theme.success
                            fontSize: 17
                            loading: bridge.busy
                            onClicked: if (page.selected) bridge.runAccount(page.accIndex, "checkin")
                        }
                        AppButton {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 64
                            text: "⏻   CHECK-OUT"
                            color: Theme.danger
                            fontSize: 17
                            loading: bridge.busy
                            onClicked: if (page.selected) bridge.runAccount(page.accIndex, "checkout")
                        }
                        AppButton {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 46
                            text: "⟳   CHECK STATUS"
                            color: Theme.elev
                            fontSize: 13
                            loading: bridge.busy
                            onClicked: if (page.selected) bridge.runAccount(page.accIndex, "status")
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            height: 58; radius: 10
                            color: Theme.bg; border.color: Theme.border; border.width: 1
                            Column {
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.left: parent.left; anchors.leftMargin: 12
                                spacing: 2
                                Text { text: "Kết quả gần nhất"; color: Theme.txt2; font.pixelSize: Theme.fs(10); font.family: "Segoe UI" }
                                Text {
                                    text: page.selected ? page.selected.statusText : "—"
                                    color: page.selected && page.selected.statusOk ? Theme.txt : Theme.warning
                                    font.family: "Segoe UI"; font.pixelSize: Theme.fs(12)
                                    elide: Text.ElideRight
                                    width: parent.parent.width - 24
                                }
                            }
                        }
                        Item { Layout.fillHeight: true }
                    }
                }
            }
        }
    }

    FolderDialog {
        id: folderDlg
        title: "Chọn thư mục ảnh (hoặc huỷ rồi chọn theo thư mục)"
        onAccepted: if (page.selected) bridge.setAccountPhoto(page.accIndex, page.localPath(selectedFolder))
    }
}
