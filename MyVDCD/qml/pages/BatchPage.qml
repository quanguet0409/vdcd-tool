import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../styles"
import "../components"
import "../dialogs"

Item {
    id: page
    property int done: 0
    property int total: 0
    property int ok: 0
    property int fail: 0
    property string current: ""
    property string mode: ""
    property string summary: ""
    property int summaryKind: 0      // 0 none, 1 ok, 2 err

    // live per-account results
    property var rows: []
    property int maxMs: 1

    Connections {
        target: bridge
        function onBatchProgress(d, t, o, f, cur) {
            if (d === 0) { page.rows = []; page.summary = ""; page.maxMs = 1 }
            page.done = d; page.total = t; page.ok = o; page.fail = f; page.current = cur
            page.mode = bridge.busy ? page.mode : page.mode
        }
        function onBatchRow(email, status, result, ms) {
            page.rows = page.rows.concat([{ email: email, status: status, result: result, ms: ms }])
            page.maxMs = Math.max(page.maxMs, ms, 1)
        }
        function onBatchDone(m, o, f) {
            page.summary = "Batch " + m.toUpperCase() + ": " + o + " thành công, " + f + " lỗi"
            page.summaryKind = f === 0 ? 1 : 2
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            ColumnLayout {
                spacing: 2
                Text { text: "Batch Automation"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(22); font.weight: Font.DemiBold }
                Text { text: "Chạy đồng loạt cho toàn bộ " + bridge.stats.total + " tài khoản · song song 8 luồng"; color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI" }
            }
            Item { Layout.fillWidth: true }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            AppButton {
                Layout.fillWidth: true; Layout.preferredHeight: 54
                text: "✓  BATCH CHECK-IN"; color: Theme.success; fontSize: 15
                onClicked: confirmBatch.openFor(-1, "checkin", "Xác nhận Batch Check-in", "Check-in cho toàn bộ " + bridge.stats.total + " tài khoản ngay bây giờ?")
            }
            AppButton {
                Layout.fillWidth: true; Layout.preferredHeight: 54
                text: "⏻  BATCH CHECK-OUT"; color: Theme.danger; fontSize: 15
                onClicked: confirmBatch.openFor(-1, "checkout", "Xác nhận Batch Check-out", "Check-out cho toàn bộ " + bridge.stats.total + " tài khoản ngay bây giờ?")
            }
            AppButton {
                Layout.fillWidth: true; Layout.preferredHeight: 54
                text: "⟳  BATCH STATUS"; color: Theme.elev; fontSize: 15
                onClicked: bridge.runBatch("status")
            }
        }

        // progress card
        Rectangle {
            Layout.fillWidth: true
            radius: 14; color: Theme.surf; border.color: Theme.border; border.width: 1
            implicitHeight: 108
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 8
                RowLayout {
                    Text { text: page.total > 0 ? ("Đang xử lý " + page.done + "/" + page.total + (page.current ? " · " + page.current : "")) : "Chưa chạy"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(13); font.weight: Font.DemiBold }
                    Item { Layout.fillWidth: true }
                    Text { text: page.total > 0 ? Math.round(100 * page.done / page.total) + "%" : "0%"; color: Theme.primary; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(14); font.weight: Font.DemiBold }
                }
                // progress track
                Rectangle {
                    Layout.fillWidth: true
                    height: 10; radius: 5; color: Theme.bg
                    Rectangle {
                        width: page.total > 0 ? Math.max(6, parent.width * page.done / page.total) : 6
                        height: parent.height; radius: 5
                        color: page.fail > 0 && page.done === page.total ? Theme.danger : Theme.primary
                        Behavior on width { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                    }
                }
                RowLayout {
                    spacing: 14
                    Text { text: "Total: " + page.total; color: Theme.txt2; font.pixelSize: Theme.fs(11); font.family: "Segoe UI" }
                    Text { text: "Success: " + page.ok; color: Theme.success; font.pixelSize: Theme.fs(11); font.family: "Segoe UI" }
                    Text { text: "Failed: " + page.fail; color: Theme.danger; font.pixelSize: Theme.fs(11); font.family: "Segoe UI" }
                    Text { text: "Processing: " + (bridge.busy && page.total > 0 ? Math.max(0, page.total - page.done) : 0); color: Theme.warning; font.pixelSize: Theme.fs(11); font.family: "Segoe UI" }
                }
                Text {
                    visible: page.summary.length > 0
                    text: page.summary
                    color: page.summaryKind === 1 ? Theme.success : Theme.danger
                    font.family: "Segoe UI"; font.pixelSize: Theme.fs(12); font.weight: Font.DemiBold
                }
            }
        }

        // results list
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: 14; color: Theme.surf; border.color: Theme.border; border.width: 1
            ListView {
                id: rowsView
                anchors.fill: parent
                anchors.margins: 10
                clip: true
                spacing: 6
                model: page.rows
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                delegate: Rectangle {
                    required property var modelData
                    width: rowsView.width - 14
                    height: 42; radius: 9; color: Theme.elev
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12; anchors.rightMargin: 12
                        spacing: 10
                        Text { text: modelData.email; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(12); font.weight: Font.DemiBold; Layout.preferredWidth: 250; elide: Text.ElideRight }
                        Rectangle {
                            height: 20; width: 74; radius: 10
                            color: modelData.status === "success" ? Qt.rgba(0.06, 0.72, 0.5, 0.18) : Qt.rgba(0.94, 0.27, 0.27, 0.18)
                            Text { anchors.centerIn: parent; text: modelData.status === "success" ? "success" : "failed"; color: modelData.status === "success" ? Theme.success : Theme.danger; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(10) }
                        }
                        Text { text: modelData.result; color: Theme.txt2; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(11); elide: Text.ElideRight; Layout.fillWidth: true }
                        Text { text: modelData.ms + " ms"; color: Theme.border; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(11) }
                    }
                }
                Text {
                    visible: page.rows.length === 0
                    anchors.centerIn: parent
                    text: "Bấm một nút Batch để chạy — kết quả từng tài khoản sẽ hiện ở đây"
                    color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI"
                }
            }
        }
    }

    ConfirmDialog {
        id: confirmBatch
        onConfirmed: if (pendingEmail === "checkin" || pendingEmail === "checkout") bridge.runBatch(pendingEmail)
    }
}
