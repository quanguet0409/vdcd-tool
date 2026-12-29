import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../styles"
import "../components"

Item {
    id: page
    property var logs: bridge.logs
    property string query: ""
    property string levelFilter: "ALL"
    property bool paused: false

    Connections {
        target: bridge
        function onLogsChanged() {
            page.logs = bridge.logs
            if (!page.paused) Qt.callLater(function () { logView.positionViewAtEnd() })
        }
        function onLogsCleared() { page.logs = [] }
    }
    function filteredLogs() {
        var q = page.query.trim().toLowerCase()
        return page.logs.filter(function (l) {
            if (page.levelFilter !== "ALL" && l.level !== page.levelFilter) return false
            if (q && l.msg.toLowerCase().indexOf(q) < 0) return false
            return true
        })
    }
    function levelColor(lv) {
        return lv === "SUCCESS" ? Theme.success : lv === "ERROR" ? Theme.danger : lv === "WARN" ? Theme.warning : Theme.infoLog
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            ColumnLayout {
                spacing: 2
                Text { text: "Activity Console"; color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(22); font.weight: Font.DemiBold }
                Text { text: page.logs.length + " dòng log · realtime"; color: Theme.txt2; font.pixelSize: Theme.fs(12); font.family: "Segoe UI" }
            }
            Item { Layout.fillWidth: true }
            Rectangle {
                width: 220; height: 36; radius: 10; color: Theme.bg; border.width: 1; border.color: logSearch.activeFocus ? Theme.primary : Theme.border
                TextInput {
                    id: logSearch
                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                    verticalAlignment: TextInput.AlignVCenter
                    color: Theme.txt; font.family: "Segoe UI"; font.pixelSize: Theme.fs(12)
                    onTextEdited: page.query = text
                    Text { anchors.fill: parent; verticalAlignment: Text.AlignVCenter; visible: logSearch.text.length === 0; text: "Tìm trong log…"; color: Theme.txt2; font: logSearch.font }
                }
            }
            AppButton { text: page.paused ? "▶ Tiếp tục" : "⏸ Pause"; ghost: true; fontSize: 12; onClicked: page.paused = !page.paused }
            AppButton { text: "⧉ Copy"; ghost: true; fontSize: 12; onClicked: { clip.text = page.filteredLogs().map(function (l) { return "[" + l.time + "] " + l.level + " " + l.msg }).join("\n"); clip.selectAll(); clip.copy() } }
            AppButton { text: "⇩ Export"; ghost: true; fontSize: 12; onClicked: bridge.exportLogs() }
            AppButton { text: "Clear"; ghost: true; textColor: Theme.danger; fontSize: 12; onClicked: bridge.clearLogs() }
        }

        RowLayout {
            spacing: 8
            Repeater {
                model: ["ALL", "INFO", "SUCCESS", "WARN", "ERROR"]
                delegate: Rectangle {
                    required property string modelData
                    height: 28; width: lvlText.implicitWidth + 22; radius: 14
                    color: page.levelFilter === modelData ? Qt.rgba(0.31, 0.55, 1.0, 0.2) : Theme.surf
                    border.width: 1
                    border.color: page.levelFilter === modelData ? Theme.primary : Theme.border
                    Text { id: lvlText; anchors.centerIn: parent; text: modelData; color: page.levelFilter === modelData ? Theme.primary : Theme.txt2; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(10) }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: page.levelFilter = modelData }
                }
            }
            Item { Layout.fillWidth: true }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: 14
            color: Theme.consoleBg
            border.color: Theme.border
            border.width: 1

            ListView {
                id: logView
                anchors.fill: parent
                anchors.margins: 10
                clip: true
                spacing: 2
                model: page.filteredLogs()
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                delegate: RowLayout {
                    required property var modelData
                    width: logView.width - 14
                    spacing: 10
                    Text { text: modelData.time; color: "#3E4A63"; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(12) }
                    Text { text: modelData.level; color: page.levelColor(modelData.level); font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(12); Layout.preferredWidth: 66 }
                    Text { text: modelData.msg; color: Theme.txt; font.family: "Cascadia Mono"; font.pixelSize: Theme.fs(12); wrapMode: Text.WrapAnywhere; Layout.fillWidth: true }
                }
                Text {
                    visible: page.filteredLogs().length === 0
                    anchors.centerIn: parent
                    text: "Không có log"
                    color: Theme.txt2; font.pixelSize: Theme.fs(13)
                }
            }
        }
    }

    TextEdit { id: clip; visible: false }
}
