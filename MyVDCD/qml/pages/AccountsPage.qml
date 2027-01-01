import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../styles"
import "../components"
import "../dialogs"

Item {
    id: page
    signal requestAdd()
    signal requestEdit(int index)
    property var accounts: bridge.accounts
    property var offices: bridge.offices
    property string query: ""
    property int filterMode: 0     // 0 all, 1 checked-in, 2 not checked-in, 3 error
    property bool showPasswords: false

    Connections {
        target: bridge
        function onAccountsChanged() { page.accounts = bridge.accounts }
        function onOfficesChanged() { page.offices = bridge.offices }
    }
    function filtered() {
        var q = page.query.trim().toLowerCase()
        return page.accounts.filter(function (a) {
            if (q && a.email.toLowerCase().indexOf(q) < 0) return false
            if (page.filterMode === 1 && !a.checkedIn) return false
            if (page.filterMode === 2 && a.checkedIn) return false
            if (page.filterMode === 3 && a.statusOk) return false
            return true
        })
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            ColumnLayout {
                spacing: 2
                Text { text: "Account Management"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(22); font.weight: Font.DemiBold }
                Text { text: page.accounts.length + " tài khoản · " + page.accounts.filter(function (a) { return a.auto }).length + " bật auto"; color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI" }
            }
            Item { Layout.fillWidth: true }

            Rectangle {
                width: 260; height: 38; radius: 10
                color: Theme.bg; border.width: 1; border.color: searchIn.activeFocus ? Theme.primary : Theme.border
                TextInput {
                    id: searchIn
                    anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12
                    verticalAlignment: TextInput.AlignVCenter
                    color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(13)
                    onTextEdited: page.query = text
                    Text { anchors.fill: parent; verticalAlignment: Text.AlignVCenter; visible: searchIn.text.length === 0; text: "Tìm tài khoản…"; color: Theme.txt2; font: searchIn.font }
                }
            }
            AppButton {
                text: "＋  Thêm tài khoản"
                color: Theme.primary
                onClicked: page.requestAdd()
            }
        }

        // filter chips
        RowLayout {
            spacing: 8
            Repeater {
                model: ["Tất cả", "Đã check-in", "Chưa check-in", "Lỗi"]
                delegate: Rectangle {
                    required property int index
                    required property string modelData
                    height: 30
                    width: chipText.implicitWidth + 24
                    radius: 15
                    color: page.filterMode === index ? Qt.rgba(0.31, 0.55, 1.0, 0.2) : Theme.surf
                    border.width: 1
                    border.color: page.filterMode === index ? Theme.primary : Theme.border
                    Text { id: chipText; anchors.centerIn: parent; text: modelData; color: page.filterMode === index ? Theme.primary : Theme.txt2; font.family: "Segoe UI"; font.pixelSize: Theme.fs(12) }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: page.filterMode = index }
                }
            }
            Item { Layout.fillWidth: true }
            Text { text: "Hiện mật khẩu"; color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI" }
            Switch {
                id: pwdSwitch
                checked: page.showPasswords
                onCheckedChanged: page.showPasswords = checked
            }
        }

        // header row
        Rectangle {
            Layout.fillWidth: true
            height: 34; radius: 8
            color: "transparent"
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 12; anchors.rightMargin: 12
                spacing: 10
                Text { text: "EMAIL"; color: Theme.txt2; font.pixelSize: Theme.fs(10); font.weight: Font.DemiBold; Layout.preferredWidth: 230 }
                Text { text: "MẬT KHẨU"; color: Theme.txt2; font.pixelSize: Theme.fs(10); font.weight: Font.DemiBold; Layout.preferredWidth: 130 }
                Text { text: "GPS LOCATION"; color: Theme.txt2; font.pixelSize: Theme.fs(10); font.weight: Font.DemiBold; Layout.preferredWidth: 170 }
                Text { text: "ẢNH"; color: Theme.txt2; font.pixelSize: Theme.fs(10); font.weight: Font.DemiBold; Layout.preferredWidth: 60 }
                Text { text: "TRẠNG THÁI"; color: Theme.txt2; font.pixelSize: Theme.fs(10); font.weight: Font.DemiBold; Layout.fillWidth: true }
                Text { text: "AUTO"; color: Theme.txt2; font.pixelSize: Theme.fs(10); font.weight: Font.DemiBold; Layout.preferredWidth: 150 }
                Text { text: "ACTIONS"; color: Theme.txt2; font.pixelSize: Theme.fs(10); font.weight: Font.DemiBold; Layout.preferredWidth: 210 }
            }
        }

        ListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 8
            model: page.filtered()
            delegate: Rectangle {
                id: row
                required property var modelData
                width: list.width
                height: 58
                radius: 12
                color: rowMa.containsMouse ? Theme.elev : Theme.surf
                border.width: 1
                border.color: rowMa.containsMouse ? Qt.rgba(0.31, 0.55, 1.0, 0.35) : Theme.border
                Behavior on color { ColorAnimation { duration: 150 } }

                MouseArea { id: rowMa; anchors.fill: parent; hoverEnabled: true }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 12; anchors.rightMargin: 12
                    spacing: 10
                    ColumnLayout {
                        Layout.preferredWidth: 230
                        spacing: 0
                        RowLayout {
                            spacing: 4
                            Text {
                                visible: !!modelData.cloud
                                text: "☁"
                                color: Theme.primary; font.family: "Segoe UI"; font.pixelSize: Theme.fs(12)
                            }
                            Text {
                                visible: !!modelData.onlineIfApproved
                                text: "📝"
                                font.family: "Segoe UI"; font.pixelSize: Theme.fs(11)
                            }
                            Text { text: modelData.email; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(13); font.weight: Font.DemiBold; elide: Text.ElideRight; Layout.fillWidth: true }
                        }
                        Text {
                            visible: !!(modelData.proxy && modelData.proxy.length)
                            text: modelData.proxy ? ("proxy " + modelData.proxy) : ""
                            color: Theme.primary; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(9)
                            elide: Text.ElideMiddle; Layout.fillWidth: true
                        }
                    }
                    Text {
                        text: page.showPasswords ? "••••••••" : "••••••••"
                        color: Theme.txt2; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(12)
                        Layout.preferredWidth: 130
                    }
                    Text {
                        text: page.offices[modelData.office] ? page.offices[modelData.office].name : "—"
                        color: Theme.txt2; font.family: "Segoe UI"; font.pixelSize: Theme.fs(12)
                        elide: Text.ElideRight; Layout.preferredWidth: 170
                    }
                    Text {
                        text: modelData.photoCount + " ảnh"
                        color: modelData.photoCount > 0 ? Theme.txt2 : Theme.warning
                        font.family: "Segoe UI"; font.pixelSize: Theme.fs(12)
                        Layout.preferredWidth: 60
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Rectangle {
                            width: 8; height: 8; radius: 4
                            color: !modelData.statusOk ? Theme.warning : modelData.checkedIn ? Theme.success : Theme.border
                        }
                        Text {
                            text: modelData.statusText
                            color: modelData.statusOk ? Theme.txt2 : Theme.warning
                            font.family: "Segoe UI"; font.pixelSize: Theme.fs(12)
                            elide: Text.ElideRight; Layout.fillWidth: true
                        }
                    }
                    ColumnLayout {
                        visible: modelData.auto
                        Layout.preferredWidth: 150
                        spacing: 0
                        Text { text: modelData.checkinFrom + "–" + modelData.checkinTo; color: Theme.success; font.pixelSize: Theme.fs(10); font.family: "Cascadia Mono" }
                        Text { text: modelData.checkoutFrom + "–" + modelData.checkoutTo; color: Theme.danger; font.pixelSize: Theme.fs(10); font.family: "Cascadia Mono" }
                        Text { text: "T" + (modelData.days || "").replace(/,/g, ",T"); color: Theme.txt2; font.pixelSize: Theme.fs(9); font.family: "Segoe UI" }
                    }
                    Text {
                        visible: !modelData.auto
                        text: "Tắt"; color: Theme.border; font.pixelSize: Theme.fs(11); font.family: "Segoe UI"
                        Layout.preferredWidth: 150
                    }
                    RowLayout {
                        Layout.preferredWidth: 210
                        spacing: 6
                        AppButton { text: "Test"; ghost: true; fontSize: 11; implicitWidth: 56; implicitHeight: 30; onClicked: bridge.testAccount(modelData.index) }
                        AppButton { text: "Edit"; ghost: true; fontSize: 11; implicitWidth: 56; implicitHeight: 30; onClicked: page.requestEdit(modelData.index) }
                        AppButton { text: "Xoá"; ghost: true; fontSize: 11; textColor: Theme.danger; implicitWidth: 56; implicitHeight: 30; onClicked: confirmDelete.openFor(modelData.index, modelData.email) }
                    }
                }
            }
            Text {
                visible: page.filtered().length === 0
                anchors.centerIn: parent
                text: page.accounts.length === 0 ? "Chưa có tài khoản nào — bấm ＋ Thêm tài khoản" : "Không có tài khoản khớp bộ lọc"
                color: Theme.txt2; font.pixelSize: Theme.fs(13); font.family: "Segoe UI"
            }
        }
    }

    ConfirmDialog {
        id: confirmDelete
        onConfirmed: bridge.removeAccount(pendingIndex)
    }
}
