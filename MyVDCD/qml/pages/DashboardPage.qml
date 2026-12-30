import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../styles"
import "../components"

Flickable {
    id: page
    contentWidth: width
    contentHeight: col.implicitHeight + 24
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

    property var stats: bridge.stats
    property var accounts: bridge.accounts
    property var logs: bridge.logs
    property var settings: bridge.settings
    property string cloudPhase: ""
    property string cloudText: ""
    property bool cloudActive: cloudPhase === "dispatch" || cloudPhase === "queued" || cloudPhase === "running"

    Connections {
        target: bridge
        function onStatsChanged() { page.stats = bridge.stats }
        function onAccountsChanged() { page.accounts = bridge.accounts }
        function onLogsChanged() { page.logs = bridge.logs }
        function onSettingsChanged() { page.settings = bridge.settings }
        function onCloudState(phase, text) { page.cloudPhase = phase; page.cloudText = text }
    }

    ColumnLayout {
        id: col
        width: page.width
        spacing: 14
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 22

        // welcome
        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                spacing: 2
                Text { text: "Tổng quan hệ thống"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(22); font.weight: Font.DemiBold }
                Text {
                    color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI"
                    text: page.logs.length ? ("Hoạt động cuối: " + page.logs[page.logs.length - 1].time + " · " + page.logs[page.logs.length - 1].msg) : "Chưa có hoạt động"
                }
            }
            Item { Layout.fillWidth: true }
            AppButton { text: "📋  Kiểm tra công"; color: Theme.elev; onClicked: bridge.checkSummary(); enabled: !bridge.busy }
            AppButton { text: "⟳  Làm mới trạng thái"; color: Theme.elev; onClicked: bridge.refreshStatus(); enabled: !bridge.busy }
        }

        // stat cards
        RowLayout {
            Layout.fillWidth: true
            spacing: 14
            StatCard { Layout.fillWidth: true; title: "Total Accounts"; value: String(page.stats.total ?? 0); glyph: "◈"; accent: Theme.primary; sub: "tài khoản đã cấu hình" }
            StatCard { Layout.fillWidth: true; title: "Checked In"; value: String(page.stats.checkedIn ?? 0); glyph: "✓"; accent: Theme.success; sub: "đã vào ca hôm nay" }
            StatCard { Layout.fillWidth: true; title: "Checked Out"; value: String(page.stats.checkedOut ?? 0); glyph: "⏻"; accent: Theme.primary; sub: "đã kết thúc ca" }
            StatCard { Layout.fillWidth: true; title: "Failed Tasks"; value: String(page.stats.failed ?? 0); glyph: "!"; accent: Theme.danger; sub: "tác vụ lỗi gần nhất" }
        }

        // cloud auto (GitHub Actions — server miễn phí)
        Rectangle {
            Layout.fillWidth: true
            radius: 14; color: Theme.surf; border.color: Theme.border; border.width: 1
            implicitHeight: cloudCol.implicitHeight + 26
            ColumnLayout {
                id: cloudCol
                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                anchors.margins: 13
                spacing: 8

                RowLayout {
                    spacing: 12
                    ColumnLayout {
                        spacing: 1
                        Text { text: "CLOUD AUTO — GitHub Actions (server miễn phí, không cần bật máy 24/7)"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(13); font.weight: Font.DemiBold }
                        Text {
                            text: page.settings.ghTokenSet
                                  ? ("Token ✓ · " + page.settings.ghRepo + " · " + (page.settings.nextAuto || ""))
                                  : "Chưa cấu hình GitHub token — vào Settings → GitHub Actions để nhập token"
                            color: page.settings.ghTokenSet ? Theme.txt2 : Theme.warning
                            font.family: "Segoe UI"; font.pixelSize: Theme.fs(11)
                        }
                    }
                    Item { Layout.fillWidth: true }
                    AppButton {
                        text: "☁ AUTO CHECK-IN"; color: Theme.success; fontSize: 13; implicitHeight: 44; implicitWidth: 190
                        loading: page.cloudActive && page.cloudPhase !== "idle"
                        onClicked: bridge.cloudAuto("checkin")
                    }
                    AppButton {
                        text: "☁ AUTO CHECK-OUT"; color: Theme.danger; fontSize: 13; implicitHeight: 44; implicitWidth: 190
                        loading: page.cloudActive && page.cloudPhase !== "idle"
                        onClicked: bridge.cloudAuto("checkout")
                    }
                    AppButton {
                        text: "Actions ↗"; ghost: true; fontSize: 12; implicitHeight: 44
                        onClicked: Qt.openUrlExternally("https://github.com/" + page.settings.ghRepo + "/actions")
                    }
                }

                // progress track (chạy khi đang dispatch/queued/running)
                Rectangle {
                    id: cloudTrack
                    visible: page.cloudActive
                    Layout.fillWidth: true
                    height: 5; radius: 3; color: Theme.bg
                    clip: true
                    Rectangle {
                        width: 120; height: parent.height; radius: 3; color: Theme.primary
                        NumberAnimation on x {
                            from: -120; to: cloudTrack.width
                            duration: 1100; loops: Animation.Infinite
                            running: page.cloudActive
                        }
                    }
                }

                // dòng trạng thái / lỗi
                Text {
                    visible: page.cloudText.length > 0
                    Layout.fillWidth: true
                    text: page.cloudText
                    color: page.cloudPhase === "success" ? Theme.success
                         : (page.cloudPhase === "failed" || page.cloudPhase === "error") ? Theme.danger
                         : (page.cloudPhase === "running" || page.cloudPhase === "queued" || page.cloudPhase === "dispatch") ? Theme.infoLog
                         : Theme.txt2
                    font.family: "Segoe UI"; font.pixelSize: Theme.fs(11); wrapMode: Text.WordWrap
                }
            }
        }

        // two columns
        RowLayout {
            Layout.fillWidth: true
            spacing: 14
            Layout.preferredHeight: 380

            // left: recent activity + automation
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 3
                spacing: 14

                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: 14; color: Theme.surf; border.color: Theme.border; border.width: 1
                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 14
                        spacing: 8
                        RowLayout {
                            Text { text: "Hoạt động gần đây"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(14); font.weight: Font.DemiBold }
                            Item { Layout.fillWidth: true }
                            Text { text: "console →"; color: Theme.primary; font.pixelSize: Theme.fs(11) }
                        }
                        Column {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true
                            spacing: 6
                            Repeater {
                                model: page.logs.slice(-7).reverse()
                                delegate: RowLayout {
                                    required property var modelData
                                    width: parent.width
                                    spacing: 8
                                    Text { text: modelData.time; color: "#3E4A63"; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(11) }
                                    Text {
                                        text: modelData.level
                                        color: modelData.level === "SUCCESS" ? Theme.success : modelData.level === "ERROR" ? Theme.danger : modelData.level === "WARN" ? Theme.warning : Theme.infoLog
                                        font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(11)
                                    }
                                    Text { text: modelData.msg; color: Theme.txt2; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(11); elide: Text.ElideRight; Layout.fillWidth: true }
                                }
                            }
                            Text { visible: page.logs.length === 0; text: "Chưa có log nào"; color: Theme.txt2; font.pixelSize: Theme.fs(12) }
                        }
                    }
                }
            }

            // right: today's attendance per account
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 2
                radius: 14; color: Theme.surf; border.color: Theme.border; border.width: 1
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 8
                    Text { text: "Chấm công hôm nay"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(14); font.weight: Font.DemiBold }
                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 6
                        model: page.accounts
                        delegate: Rectangle {
                            required property var modelData
                            width: ListView.view.width
                            height: 48
                            radius: 10
                            color: Theme.elev
                            Column {
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.left: parent.left
                                anchors.leftMargin: 12
                                spacing: 1
                                Text { text: modelData.email; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(12); font.weight: Font.DemiBold }
                                Text { text: modelData.statusText; color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI" }
                            }
                            Rectangle {
                                width: 9; height: 9; radius: 5
                                anchors.right: parent.right
                                anchors.rightMargin: 12
                                anchors.verticalCenter: parent.verticalCenter
                                color: !modelData.statusOk ? Theme.warning : modelData.checkedIn ? Theme.success : Theme.border
                            }
                        }
                        Text {
                            visible: page.accounts.length === 0
                            anchors.centerIn: parent
                            text: "Chưa có tài khoản — vào mục Accounts để thêm"
                            color: Theme.txt2; font.pixelSize: Theme.fs(12)
                        }
                    }
                }
            }
        }

        // automation status
        Rectangle {
            Layout.fillWidth: true
            radius: 14; color: Theme.surf; border.color: Theme.border; border.width: 1
            implicitHeight: autoCol.implicitHeight + 28
            ColumnLayout {
                id: autoCol
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: 14
                spacing: 6
                Text { text: "Trạng thái Automation"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(14); font.weight: Font.DemiBold }
                Text {
                    text: {
                        var auto = page.accounts.filter(function (a) { return a.auto })
                        return auto.length
                            ? auto.length + " tài khoản bật auto · ví dụ: " + auto[0].email + " — check-in " + auto[0].checkinFrom + "–" + auto[0].checkinTo + ", check-out " + auto[0].checkoutFrom + "–" + auto[0].checkoutTo
                            : "Chưa bật auto cho tài khoản nào — vào Accounts → Edit để đặt khung giờ check-in/check-out"
                    }
                    color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI"; wrapMode: Text.WordWrap; Layout.fillWidth: true
                }
            }
        }
    }
}
